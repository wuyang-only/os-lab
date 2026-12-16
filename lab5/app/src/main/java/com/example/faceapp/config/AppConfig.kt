package com.example.faceapp.config

/** 运行配置（SharedPreferences 键）。主进程与 :ai 服务进程都读同一份。 */
object AppConfig {
    const val PREFS = "facelab_prefs"

    /** 单进程 / 双进程 */
    const val KEY_DUAL = "dual"

    /** 推理线程池大小 1/2/4 */
    const val KEY_POOL = "pool"

    /** 是否启用 Semaphore 有界在途控制 */
    const val KEY_BOUNDED = "bounded"

    /** 检测输入边长：640（基线）或 320（模型侧优化） */
    const val KEY_DET_SIZE = "det_size"

    /** 跳帧：1=每帧都处理，2=每 2 帧处理 1 帧 */
    const val KEY_SKIP = "skip"

    /** 跨进程传输方式：shm（零拷贝）或 jpeg（基线） */
    const val KEY_TRANSPORT = "transport"

    /** 识别余弦阈值（教学数据集标定：同人最低 0.746，异人最高 0.301；0.31–0.74 区间 0 错，取 0.40 留余量） */
    const val KEY_REC_THRESHOLD = "rec_threshold"

    const val DET_SIZE_DEFAULT = 320
    const val SKIP_DEFAULT = 1
    const val REC_THRESHOLD_DEFAULT = 0.40f
    const val TRANSPORT_SHM = "shm"
    const val TRANSPORT_JPEG = "jpeg"

    /** 默认双进程（可在调试页切换为单进程对比） */
    const val DUAL_DEFAULT = true
    /** 默认为优化后的配置：共享内存 + det320 */
    const val TRANSPORT_DEFAULT = TRANSPORT_SHM
}
