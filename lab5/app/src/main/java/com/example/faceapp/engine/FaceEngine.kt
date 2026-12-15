package com.example.faceapp.engine

import android.graphics.Bitmap
import com.example.faceapp.core.FaceBox

/** 推理引擎的统一抽象：单进程（LocalEngine）与双进程（RemoteEngine）实现同一接口。 */

data class FaceOutcome(
    val box: FaceBox,
    val landmarks: FloatArray,
    /** 3 类活体概率；只有最大人脸非空 */
    val liveProbs: FloatArray,
    /** 512 维特征；只有活体通过的最大人脸非空 */
    val embedding: FloatArray,
)

data class EngineOutput(
    val code: Int,
    val message: String,
    val requestId: Long,
    val recvTimeMs: Long,
    val doneTimeMs: Long,
    /** 实际执行推理的进程 PID */
    val servicePid: Int,
    val faces: List<FaceOutcome>,
    val detMs: Int,
    val liveMs: Int,
    val recMs: Int,
)

interface FaceEngine {
    fun infer(bitmap: Bitmap, requestId: Long): EngineOutput
    val isReady: Boolean
    /** "单进程" / "双进程" */
    val modeName: String
    fun close()
}
