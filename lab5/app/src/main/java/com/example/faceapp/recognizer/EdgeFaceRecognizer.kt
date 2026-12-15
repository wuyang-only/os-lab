package com.example.faceapp.recognizer

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.graphics.Bitmap
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import kotlin.math.sqrt

/**
 * EdgeFace-XXS 人脸识别（ONNX Runtime）。
 *
 * 模型：edgeface_xxs.onnx，输入 112×112 RGB，归一化 (x/255-0.5)/0.5 = x/127.5-1（范围 [-1,1]），
 * 输出 512 维特征（L2 归一化后用于余弦相似度）。
 */
class EdgeFaceRecognizer(modelBytes: ByteArray) {

    companion object {
        const val INPUT_SIZE = 112
        const val EMBEDDING_DIM = 512
        private const val PLANE = INPUT_SIZE * INPUT_SIZE
        private const val INV = 1f / 127.5f
    }

    private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
    private val session: OrtSession = env.createSession(modelBytes, OrtSession.SessionOptions())
    private val inputName: String = session.inputNames.iterator().next()

    private val inputArray = FloatArray(3 * PLANE)
    private val inputBuffer: FloatBuffer =
        ByteBuffer.allocateDirect(3 * PLANE * 4).order(ByteOrder.nativeOrder()).asFloatBuffer()

    /** 对齐后的 112×112 Bitmap → 512 维 L2 归一化特征。 */
    fun embed(aligned: Bitmap): FloatArray {
        val w = aligned.width
        val h = aligned.height
        val pixels = IntArray(w * h)
        aligned.getPixels(pixels, 0, w, 0, 0, w, h)

        for (i in pixels.indices) {
            val p = pixels[i]
            val r = ((p shr 16) and 0xFF).toFloat()
            val g = ((p shr 8) and 0xFF).toFloat()
            val b = (p and 0xFF).toFloat()
            inputArray[i] = r * INV - 1f
            inputArray[PLANE + i] = g * INV - 1f
            inputArray[2 * PLANE + i] = b * INV - 1f
        }

        inputBuffer.clear()
        inputBuffer.put(inputArray)
        inputBuffer.rewind()
        val tensor = OnnxTensor.createTensor(
            env, inputBuffer,
            longArrayOf(1, 3, INPUT_SIZE.toLong(), INPUT_SIZE.toLong()),
        )
        val result = try {
            session.run(mapOf(inputName to tensor))
        } finally {
            tensor.close()
        }
        return try {
            val out = result.first().value as OnnxTensor
            val buf = out.floatBuffer
            val emb = FloatArray(EMBEDDING_DIM)
            val base = buf.position()
            for (i in 0 until EMBEDDING_DIM) emb[i] = buf.get(base + i)
            l2Normalize(emb)
            emb
        } finally {
            result.close()
        }
    }

    private fun l2Normalize(v: FloatArray) {
        var sum = 0f
        for (x in v) sum += x * x
        val norm = sqrt(sum).coerceAtLeast(1e-12f)
        for (i in v.indices) v[i] /= norm
    }

    fun close() {
        session.close()
    }
}
