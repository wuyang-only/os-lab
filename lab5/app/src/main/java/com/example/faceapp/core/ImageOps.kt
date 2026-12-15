package com.example.faceapp.core

import android.graphics.Bitmap
import kotlin.math.max
import kotlin.math.min

/**
 * 图像预处理工具。
 *
 * 活体裁剪参考 Silent-Face-Anti-Spoofing 的 `src/generate_patches.py`（CropImage）。
 * 注意：MiniFASNet 的输入是 **BGR、[0,255] 的 float32**（其 `ToTensor` 不做 /255、不换通道，
 * 见 `src/data_io/functional.py` 的 `to_tensor`）。Android 端喂给 ONNX 时必须保持一致。
 */

/** SFAS 模型 2.7_80x80 的框外扩倍数（由模型文件名 `2.7_80x80_MiniFASNetV2` 解析得到）。 */
const val LIVENESS_SCALE = 2.7f
const val LIVENESS_SIZE = 80

/**
 * 复刻 SFAS `_get_new_box`：以检测框中心为轴，把 [x,y,w,h] 外扩 scale 倍，并把越界部分平移回图像内。
 * @return IntArray [x1, y1, x2, y2]，右/下边界为闭区间（与 cv2 切片 [y1:y2+1] 一致）
 */
fun livenessCropBox(srcW: Int, srcH: Int, xywh: FloatArray, scale: Float = LIVENESS_SCALE): IntArray {
    val x = xywh[0]; val y = xywh[1]
    val boxW = xywh[2]; val boxH = xywh[3]
    if (boxW <= 0f || boxH <= 0f) return intArrayOf(0, 0, srcW - 1, srcH - 1)

    // 上限：不超出图像
    val s = min((srcH - 1f) / boxH, min((srcW - 1f) / boxW, scale))

    val newW = boxW * s
    val newH = boxH * s
    val cx = boxW / 2f + x
    val cy = boxH / 2f + y

    var x1 = cx - newW / 2f
    var y1 = cy - newH / 2f
    var x2 = cx + newW / 2f
    var y2 = cy + newH / 2f

    if (x1 < 0f) { x2 -= x1; x1 = 0f }
    if (y1 < 0f) { y2 -= y1; y1 = 0f }
    if (x2 > srcW - 1f) { x1 -= x2 - srcW + 1f; x2 = srcW - 1f }
    if (y2 > srcH - 1f) { y1 -= y2 - srcH + 1f; y2 = srcH - 1f }

    return intArrayOf(x1.toInt(), y1.toInt(), x2.toInt(), y2.toInt())
}

/** 裁剪 [x1,y1,x2,y2]（闭区间）并缩放到 outW×outH（双线性）。 */
fun cropResizeBitmap(src: Bitmap, x1: Int, y1: Int, x2: Int, y2: Int, outW: Int, outH: Int): Bitmap {
    val w = (x2 - x1 + 1).coerceAtLeast(1)
    val h = (y2 - y1 + 1).coerceAtLeast(1)
    val cropped = Bitmap.createBitmap(src, x1.coerceIn(0, src.width - 1), y1.coerceIn(0, src.height - 1), w, h)
    return Bitmap.createScaledBitmap(cropped, outW, outH, true)
}

/**
 * Bitmap → BGR、[0,255] 的 float32，布局 CHW。
 * 与 SFAS `ToTensor` 对 ndarray 的处理一致（不做归一化、不交换通道，B 在通道 0）。
 */
fun bitmapToBgr255Chw(bmp: Bitmap): FloatArray {
    val w = bmp.width
    val h = bmp.height
    val pixels = IntArray(w * h)
    bmp.getPixels(pixels, 0, w, 0, 0, w, h)
    val out = FloatArray(3 * w * h)
    val plane = w * h
    for (i in pixels.indices) {
        val p = pixels[i]
        out[i] = (p and 0xFF).toFloat()                    // B
        out[plane + i] = ((p shr 8) and 0xFF).toFloat()    // G
        out[2 * plane + i] = ((p shr 16) and 0xFF).toFloat() // R
    }
    return out
}

/**
 * 完整活体预处理：检测框 → 外扩裁剪 → 80×80 → BGR[0,255] CHW float。
 * @return FloatArray 长度 3*80*80
 */
fun preprocessLiveness(frame: Bitmap, xywh: FloatArray): FloatArray {
    val box = livenessCropBox(frame.width, frame.height, xywh)
    val patch = cropResizeBitmap(frame, box[0], box[1], box[2], box[3], LIVENESS_SIZE, LIVENESS_SIZE)
    return bitmapToBgr255Chw(patch)
}

/** 把检测框限制在图像范围内。 */
fun clampBox(box: FloatArray, w: Int, h: Int): FloatArray {
    return floatArrayOf(
        box[0].coerceIn(0f, w - 1f),
        box[1].coerceIn(0f, h - 1f),
        box[2].coerceIn(0f, w - 1f),
        box[3].coerceIn(0f, h - 1f),
    )
}
