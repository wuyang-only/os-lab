package com.example.faceapp.liveness

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import kotlin.math.exp

/**
 * MiniFASNetV2 活体检测（ONNX Runtime）。
 *
 * 输入：80×80、**BGR、[0,255] float32**（与 Silent-Face-Anti-Spoofing 的 ToTensor 一致，
 *      已用官方样例验证 BGR 正确、RGB 会把打印攻击误判为真人）。
 * 输出：3 类 softmax 概率 [打印攻击, 真人, 屏幕攻击]。
 */
class MiniFASNetDetector(modelBytes: ByteArray) {

    companion object {
        const val INPUT_SIZE = 80
        const val NUM_CLASSES = 3
        /** 输出类别下标：真人 */
        const val CLASS_REAL = 1
        private const val PLANE = INPUT_SIZE * INPUT_SIZE
    }

    private val env: OrtEnvironment = OrtEnvironment.getEnvironment()
    private val session: OrtSession = env.createSession(modelBytes, OrtSession.SessionOptions())
    private val inputName: String = session.inputNames.iterator().next()

    private val inputBuffer: FloatBuffer =
        ByteBuffer.allocateDirect(3 * PLANE * 4).order(ByteOrder.nativeOrder()).asFloatBuffer()

    /** @param patch 长度 3*80*80，BGR [0,255] CHW（由 preprocessLiveness 生成） */
    fun predict(patch: FloatArray): FloatArray {
        inputBuffer.clear()
        inputBuffer.put(patch)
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
            val out = (result.first().value as OnnxTensor).floatBuffer
            val base = out.position()
            val logits = FloatArray(NUM_CLASSES) { out.get(base + it) }
            softmax(logits)
        } finally {
            result.close()
        }
    }

    private fun softmax(logits: FloatArray): FloatArray {
        var max = logits[0]
        for (v in logits) if (v > max) max = v
        var sum = 0f
        val e = FloatArray(logits.size)
        for (i in logits.indices) {
            e[i] = exp(logits[i] - max)
            sum += e[i]
        }
        for (i in e.indices) e[i] /= sum
        return e
    }

    fun close() {
        session.close()
    }
}
