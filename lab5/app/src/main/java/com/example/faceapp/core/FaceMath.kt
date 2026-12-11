package com.example.faceapp.core

import kotlin.math.max
import kotlin.math.min

/**
 * 纯函数数学工具：NMS 与 SCRFD 解码（与 insightface `model_zoo/scrfd.py` 一一对应）。
 */

/**
 * 标准非极大值抑制（IoU 阈值）。
 * @param boxes 每个框 [x1,y1,x2,y2]
 * @param scores 对应分数
 * @return 保留下来的下标（按分数降序）
 */
fun nms(boxes: List<FloatArray>, scores: FloatArray, iouThreshold: Float): IntArray {
    val n = scores.size
    if (n == 0) return IntArray(0)
    val order = Array(n) { it }.sortedByDescending { scores[it] }
    val areas = FloatArray(n) {
        val b = boxes[it]
        (b[2] - b[0] + 1f) * (b[3] - b[1] + 1f)
    }
    val keep = ArrayList<Int>()
    val suppressed = BooleanArray(n)
    for (i in order) {
        if (suppressed[i]) continue
        keep.add(i)
        val bi = boxes[i]
        for (j in order) {
            if (j == i || suppressed[j]) continue
            val bj = boxes[j]
            val xx1 = max(bi[0], bj[0])
            val yy1 = max(bi[1], bj[1])
            val xx2 = min(bi[2], bj[2])
            val yy2 = min(bi[3], bj[3])
            val w = max(0f, xx2 - xx1 + 1f)
            val h = max(0f, yy2 - yy1 + 1f)
            val inter = w * h
            val ovr = inter / (areas[i] + areas[j] - inter + 1e-6f)
            if (ovr > iouThreshold) suppressed[j] = true
        }
    }
    return keep.toIntArray()
}

/**
 * distance2bbox / distance2kps 用的关键点解码：px = cx + dx, py = cy + dy。
 */
fun decodeKps(cx: Float, cy: Float, kpsDelta: FloatArray): FloatArray {
    val out = FloatArray(10)
    for (k in 0 until 5) {
        out[2 * k] = cx + kpsDelta[2 * k]
        out[2 * k + 1] = cy + kpsDelta[2 * k + 1]
    }
    return out
}

/** 余弦相似度（两向量均已 L2 归一化时，等价于点积）。 */
fun cosine(a: FloatArray, b: FloatArray): Float {
    var dot = 0f
    for (i in a.indices) dot += a[i] * b[i]
    return dot
}
