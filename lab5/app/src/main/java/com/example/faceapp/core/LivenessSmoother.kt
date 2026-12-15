package com.example.faceapp.core

/**
 * 活体分数的多帧平滑：对最近 window 帧的概率取平均，抑制单帧抖动（作业要求的"连续帧适度稳定处理"）。
 */
class LivenessSmoother(private val window: Int = 5) {

    private val history = ArrayDeque<FloatArray>()

    fun push(probs: FloatArray): FloatArray {
        history.addLast(probs.copyOf())
        if (history.size > window) history.removeFirst()
        val avg = FloatArray(probs.size)
        for (h in history) {
            for (i in h.indices) avg[i] += h[i]
        }
        val n = history.size
        for (i in avg.indices) avg[i] /= n
        return avg
    }

    fun reset() = history.clear()

    fun size(): Int = history.size
}
