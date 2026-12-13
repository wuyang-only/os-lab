package com.example.faceapp.ipc

import android.os.Parcelable
import android.os.SharedMemory
import kotlinx.parcelize.Parcelize

/**
 * 跨进程数据结构（Binder/AIDL 传输）。
 *
 * 传输方式二选一：
 * - [shm] 非空：共享内存零拷贝（ARGB int 直接写/读，第 7 周优化）；
 * - [jpeg] 非空：JPEG 压缩字节（基线方案，约 40–60 KB）。
 *
 * 绝不传 Bitmap 本身（Binder 1MB 事务上限）。
 */

@Parcelize
data class FrameParcel(
    val jpeg: ByteArray,
    val shm: SharedMemory?,
    val width: Int,
    val height: Int,
    val requestId: Long,
    val sendTimeMs: Long,
) : Parcelable

@Parcelize
data class FaceResultParcel(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float,
    val score: Float,
    val landmarks: FloatArray,
    /** 3 类活体概率；仅最大人脸有值 */
    val liveProbs: FloatArray,
    /** 512 维特征；仅活体通过的最大人脸有值 */
    val embedding: FloatArray,
) : Parcelable

@Parcelize
data class EngineReply(
    val code: Int,
    val message: String,
    val requestId: Long,
    val recvTimeMs: Long,
    val doneTimeMs: Long,
    val servicePid: Int,
    val faces: List<FaceResultParcel>,
    val detMs: Int,
    val liveMs: Int,
    val recMs: Int,
) : Parcelable {
    companion object {
        const val CODE_OK = 0
        const val CODE_ERROR = -1
        const val CODE_NOT_READY = -2
        const val CODE_TIMEOUT = -3
    }
}
