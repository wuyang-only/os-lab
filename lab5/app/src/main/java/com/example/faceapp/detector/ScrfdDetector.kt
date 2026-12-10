package com.example.faceapp.detector

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.graphics.Bitmap
import com.example.faceapp.core.DetectedFace
import com.example.faceapp.core.FaceBox
import com.example.faceapp.core.clampBox
import com.example.faceapp.core.nms
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import kotlin.math.min

/**
 * SCRFD 人脸检测器（ONNX Runtime）。
 *
 * 模型：det_500m.onnx（9 个输出 = 3 stride × {score, bbox, kps}，2 anchors，5 关键点）。
 * 解码逻辑逐行对齐 insightface `python-package/insightface/model_zoo/scrfd.py`。
 */
class ScrfdDetector(modelBytes: ByteArray) {

    companion object {
        const val INPUT_SIZE = 640
        private val STRIDES = intArrayOf(8, 16, 32)
        private const val NUM_ANCHORS = 2
        private const val FMC = 3
        private const val MEAN = 127.5f
        private const val STD = 128.0f
        private const val PLANE = INPUT_SIZE * INPUT_SIZE
    }

    private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
    private val session: OrtSession =
        env.createSession(modelBytes, OrtSession.SessionOptions())

    private val inputName: String = session.inputNames.iterator().next()

    private val inputArray = FloatArray(3 * PLANE)
    private val inputBuffer: FloatBuffer =
        ByteBuffer.allocateDirect(3 * PLANE * 4).order(ByteOrder.nativeOrder()).asFloatBuffer()

    private val anchorCache = HashMap<Int, FloatArray>()

    var detectThreshold: Float = 0.5f
    var nmsThreshold: Float = 0.4f

    /**
     * 对一张（已旋转为正立方向的）Bitmap 做检测，返回原图坐标下的所有候选。
     */
    fun detect(bitmap: Bitmap): List<DetectedFace> {
        val detScale = preprocessLetterbox(bitmap)

        inputBuffer.clear()
        inputBuffer.put(inputArray)
        inputBuffer.rewind()
        val tensor = OnnxTensor.createTensor(env, inputBuffer, longArrayOf(1, 3, INPUT_SIZE.toLong(), INPUT_SIZE.toLong()))
        val result = try {
            session.run(mapOf(inputName to tensor))
        } finally {
            tensor.close()
        }
        return try {
            decode(result, detScale, bitmap.width, bitmap.height)
        } finally {
            result.close()
        }
    }

    fun close() {
        session.close()
    }

    // ---------------------------------------------------------------- 预处理

    /** letterbox + (x-127.5)/128，RGB 通道顺序，填充 inputArray，返回缩放比。 */
    private fun preprocessLetterbox(bitmap: Bitmap): Float {
        val imgW = bitmap.width
        val imgH = bitmap.height
        val pixels = IntArray(imgW * imgH)
        bitmap.getPixels(pixels, 0, imgW, 0, 0, imgW, imgH)

        // 与 scrfd.py _detect_candidates 一致：保持宽高比，长边贴到 640
        val imRatio = imgH.toFloat() / imgW
        val newH: Int
        val newW: Int
        if (imRatio > 1f) {
            newH = INPUT_SIZE
            newW = (newH / imRatio).toInt()
        } else {
            newW = INPUT_SIZE
            newH = (newW * imRatio).toInt()
        }
        val detScale = newH.toFloat() / imgH

        // 填充区：黑边 → 归一化后为 (0-127.5)/128
        val pad = (0f - MEAN) / STD
        inputArray.fill(pad)

        // 双线性采样填充 letterbox 区域
        for (oy in 0 until newH) {
            val sy = oy.toFloat() * imgH / newH
            val y0 = min(sy.toInt(), imgH - 1)
            val y1 = min(y0 + 1, imgH - 1)
            val fy = sy - y0
            for (ox in 0 until newW) {
                val sx = ox.toFloat() * imgW / newW
                val x0 = min(sx.toInt(), imgW - 1)
                val x1 = min(x0 + 1, imgW - 1)
                val fx = sx - x0

                val p00 = pixels[y0 * imgW + x0]
                val p01 = pixels[y0 * imgW + x1]
                val p10 = pixels[y1 * imgW + x0]
                val p11 = pixels[y1 * imgW + x1]

                val r = bilinear((p00 shr 16) and 0xFF, (p01 shr 16) and 0xFF, (p10 shr 16) and 0xFF, (p11 shr 16) and 0xFF, fx, fy)
                val g = bilinear((p00 shr 8) and 0xFF, (p01 shr 8) and 0xFF, (p10 shr 8) and 0xFF, (p11 shr 8) and 0xFF, fx, fy)
                val b = bilinear(p00 and 0xFF, p01 and 0xFF, p10 and 0xFF, p11 and 0xFF, fx, fy)

                val off = oy * INPUT_SIZE + ox
                inputArray[off] = (r - MEAN) / STD
                inputArray[PLANE + off] = (g - MEAN) / STD
                inputArray[2 * PLANE + off] = (b - MEAN) / STD
            }
        }
        return detScale
    }

    private fun bilinear(v00: Int, v01: Int, v10: Int, v11: Int, fx: Float, fy: Float): Float {
        val top = v00 + (v01 - v00) * fx
        val bottom = v10 + (v11 - v10) * fx
        return top + (bottom - top) * fy
    }

    // ---------------------------------------------------------------- 解码

    private fun decode(result: OrtSession.Result, detScale: Float, imgW: Int, imgH: Int): List<DetectedFace> {
        // Result 按图输出顺序迭代：score_8/16/32, bbox_8/16/32, kps_8/16/32
        val buffers = result.map { (it.value as OnnxTensor).floatBuffer }

        val candBoxes = ArrayList<FloatArray>()
        val candScores = ArrayList<Float>()
        val candKps = ArrayList<FloatArray>()

        for (i in 0 until FMC) {
            val stride = STRIDES[i]
            val h = INPUT_SIZE / stride
            val w = INPUT_SIZE / stride
            val count = h * w * NUM_ANCHORS

            val scores = read(buffers[i], count)
            val bbox = read(buffers[i + FMC], count * 4)
            val kps = read(buffers[i + FMC * 2], count * 10)
            val anchors = getAnchors(stride, h, w)

            for (a in 0 until count) {
                val s = scores[a]
                if (s < detectThreshold) continue

                val cx = anchors[a * 2]
                val cy = anchors[a * 2 + 1]

                val x1 = (cx - bbox[a * 4] * stride) / detScale
                val y1 = (cy - bbox[a * 4 + 1] * stride) / detScale
                val x2 = (cx + bbox[a * 4 + 2] * stride) / detScale
                val y2 = (cy + bbox[a * 4 + 3] * stride) / detScale

                val kp = FloatArray(10)
                for (p in 0 until 5) {
                    kp[2 * p] = (cx + kps[a * 10 + 2 * p] * stride) / detScale
                    kp[2 * p + 1] = (cy + kps[a * 10 + 2 * p + 1] * stride) / detScale
                }

                val clamped = clampBox(floatArrayOf(x1, y1, x2, y2), imgW, imgH)
                candBoxes.add(clamped)
                candScores.add(s)
                candKps.add(kp)
            }
        }

        if (candScores.isEmpty()) return emptyList()

        val keep = nms(candBoxes, candScores.toFloatArray(), nmsThreshold)
        val out = ArrayList<DetectedFace>(keep.size)
        for (idx in keep) {
            val b = candBoxes[idx]
            out.add(
                DetectedFace(
                    box = FaceBox(b[0], b[1], b[2], b[3], candScores[idx]),
                    landmarks = candKps[idx],
                )
            )
        }
        return out
    }

    private fun read(buf: FloatBuffer, n: Int): FloatArray {
        val a = FloatArray(n)
        val base = buf.position()
        for (i in 0 until n) a[i] = buf.get(base + i)
        return a
    }

    /** 预计算 anchor 中心（× stride，按 num_anchors 复制）。 */
    private fun getAnchors(stride: Int, h: Int, w: Int): FloatArray {
        anchorCache[stride]?.let { return it }
        val anchors = FloatArray(h * w * NUM_ANCHORS * 2)
        var idx = 0
        for (y in 0 until h) {
            for (x in 0 until w) {
                repeat(NUM_ANCHORS) {
                    anchors[idx++] = x * stride.toFloat()
                    anchors[idx++] = y * stride.toFloat()
                }
            }
        }
        anchorCache[stride] = anchors
        return anchors
    }
}
