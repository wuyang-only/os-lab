package com.example.faceapp.core

import android.graphics.Bitmap
import kotlin.math.abs

/**
 * 5 点相似变换对齐（norm_crop），对齐 insightface `utils/face_align.py` 的 estimate_norm + cv2.warpAffine。
 * EdgeFace 与 insightface 共用同一套 ArcFace 参考点模板。
 */

/** ArcFace 112×112 参考点：左眼、右眼、鼻尖、左嘴角、右嘴角。 */
private val ARCFACE_DST_112 = floatArrayOf(
    38.2946f, 51.6963f,
    73.5318f, 51.5014f,
    56.0252f, 71.7366f,
    41.5493f, 92.3655f,
    70.7299f, 92.2041f,
)

/**
 * 由 5 对关键点估计相似变换（统一缩放 + 旋转 + 平移），等价 skimage `SimilarityTransform.estimate`。
 * 返回 2×3 行主序矩阵 M = [a, -b, tx, b, a, ty]，满足 dst = M · [sx, sy, 1]。
 */
fun estimateSimilarity(src: FloatArray, dst: FloatArray = ARCFACE_DST_112): FloatArray {
    // 未知数 [a, b, tx, ty]；对每个点：
    //   a*sx - b*sy + tx = dx
    //   b*sx + a*sy + ty = dy   （即 a*sy + b*sx + ty = dy）
    val N = FloatArray(16) // 4×4 法方程矩阵（行主序）
    val rhs = FloatArray(4)
    for (i in 0 until 5) {
        val sx = src[2 * i]; val sy = src[2 * i + 1]
        val dx = dst[2 * i]; val dy = dst[2 * i + 1]
        addRow(N, rhs, floatArrayOf(sx, -sy, 1f, 0f), dx)
        addRow(N, rhs, floatArrayOf(sy, sx, 0f, 1f), dy)
    }
    val x = solve4x4(N, rhs)
    return floatArrayOf(x[0], -x[1], x[2], x[1], x[0], x[3])
}

private fun addRow(N: FloatArray, rhs: FloatArray, row: FloatArray, y: Float) {
    for (i in 0 until 4) {
        rhs[i] += row[i] * y
        for (j in 0 until 4) {
            N[i * 4 + j] += row[i] * row[j]
        }
    }
}

/** 4×4 高斯消元求解。 */
private fun solve4x4(N: FloatArray, rhsIn: FloatArray): FloatArray {
    val A = N.copyOf()
    val b = rhsIn.copyOf()
    for (col in 0 until 4) {
        var pivot = col
        for (r in col + 1 until 4) {
            if (abs(A[r * 4 + col]) > abs(A[pivot * 4 + col])) pivot = r
        }
        if (pivot != col) {
            for (c in 0 until 4) {
                val t = A[col * 4 + c]; A[col * 4 + c] = A[pivot * 4 + c]; A[pivot * 4 + c] = t
            }
            val t = b[col]; b[col] = b[pivot]; b[pivot] = t
        }
        val d = A[col * 4 + col]
        for (r in 0 until 4) {
            if (r == col) continue
            val f = A[r * 4 + col] / d
            for (c in 0 until 4) A[r * 4 + c] -= f * A[col * 4 + c]
            b[r] -= f * b[col]
        }
    }
    val x = FloatArray(4)
    for (i in 0 until 4) x[i] = b[i] / A[i * 4 + i]
    return x
}

/**
 * 用相似变换 M（正向 dst = M·src）做反向双线性采样，越界填黑色透明。
 */
fun warpAffine(src: Bitmap, m: FloatArray, outW: Int, outH: Int): Bitmap {
    val sw = src.width
    val sh = src.height
    val pixels = IntArray(sw * sh)
    src.getPixels(pixels, 0, sw, 0, 0, sw, sh)

    val a = m[0]; val b = m[1]; val tx = m[2]
    val c = m[3]; val d = m[4]; val ty = m[5]
    val det = a * d - b * c

    val outPixels = IntArray(outW * outH)
    for (oy in 0 until outH) {
        for (ox in 0 until outW) {
            val px = ox - tx
            val py = oy - ty
            val sx = (d * px - b * py) / det
            val sy = (-c * px + a * py) / det
            if (sx < 0f || sy < 0f || sx > sw - 1f || sy > sh - 1f) {
                outPixels[oy * outW + ox] = 0xFF000000.toInt()
                continue
            }
            val x0 = sx.toInt().coerceIn(0, sw - 1)
            val y0 = sy.toInt().coerceIn(0, sh - 1)
            val x1 = (x0 + 1).coerceAtMost(sw - 1)
            val y1 = (y0 + 1).coerceAtMost(sh - 1)
            val fx = sx - x0
            val fy = sy - y0
            outPixels[oy * outW + ox] = bilinearArgb(
                pixels[y0 * sw + x0], pixels[y0 * sw + x1],
                pixels[y1 * sw + x0], pixels[y1 * sw + x1], fx, fy,
            )
        }
    }
    return Bitmap.createBitmap(outPixels, outW, outH, Bitmap.Config.ARGB_8888)
}

private fun bilinearArgb(p00: Int, p01: Int, p10: Int, p11: Int, fx: Float, fy: Float): Int {
    fun ch(v: Int, shift: Int): Float = ((v shr shift) and 0xFF).toFloat()
    fun interp(c00: Float, c01: Float, c10: Float, c11: Float): Float {
        val top = c00 + (c01 - c00) * fx
        val bot = c10 + (c11 - c10) * fx
        return top + (bot - top) * fy
    }
    val a = interp(ch(p00, 24), ch(p01, 24), ch(p10, 24), ch(p11, 24)).toInt().coerceIn(0, 255)
    val r = interp(ch(p00, 16), ch(p01, 16), ch(p10, 16), ch(p11, 16)).toInt().coerceIn(0, 255)
    val g = interp(ch(p00, 8), ch(p01, 8), ch(p10, 8), ch(p11, 8)).toInt().coerceIn(0, 255)
    val b = interp(ch(p00, 0), ch(p01, 0), ch(p10, 0), ch(p11, 0)).toInt().coerceIn(0, 255)
    return (a shl 24) or (r shl 16) or (g shl 8) or b
}

/** 便捷入口：SCRFD 5 关键点 → 对齐 112×112 人脸。 */
fun normCrop(frame: Bitmap, landmarks: FloatArray, size: Int = 112): Bitmap {
    val m = estimateSimilarity(landmarks)
    return warpAffine(frame, m, size, size)
}
