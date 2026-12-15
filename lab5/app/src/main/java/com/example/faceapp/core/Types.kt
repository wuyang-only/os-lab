package com.example.faceapp.core

/**
 * 人脸检测结果。坐标均为「原图像素坐标」，box 为 (x1, y1, x2, y2)。
 */
data class FaceBox(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float,
    val score: Float,
) {
    val width: Float get() = x2 - x1
    val height: Float get() = y2 - y1
    val centerX: Float get() = (x1 + x2) / 2f
    val centerY: Float get() = (y1 + y2) / 2f
    val area: Float get() = width * height

    /** 转为 SFAS 风格 [x, y, w, h]（用于活体裁剪）。 */
    fun toXywh(): FloatArray = floatArrayOf(x1, y1, width, height)
}

data class DetectedFace(
    val box: FaceBox,
    /** 5 个关键点，长度 10，顺序 x0,y0,x1,y1,...（左眼、右眼、鼻尖、左嘴角、右嘴角）。 */
    val landmarks: FloatArray,
)
