package com.example.faceapp.metrics

/**
 * 全局运行状态（同一进程内共享给调试页）。所有字段都是简单类型，调试页轮询读取。
 */
object SystemStats {

    @Volatile var modeName: String = "单进程"
    @Volatile var appPid: Int = -1
    @Volatile var servicePid: Int = -1
    @Volatile var serviceConnected: Boolean = false

    @Volatile var ipcCount: Long = 0
    @Volatile var ipcErrors: Long = 0
    @Volatile var ipcLastMs: Long = 0
    @Volatile var ipcAvgMs: Double = 0.0
    @Volatile var ipcP50Ms: Long = 0

    @Volatile var permits: Int = 0
    @Volatile var inFlight: Int = 0
    @Volatile var processed: Long = 0
    @Volatile var dropped: Long = 0

    @Volatile var poolSize: Int = 1
    @Volatile var bounded: Boolean = true

    @Volatile var lastError: String = ""

    private val latencies = ArrayDeque<Long>()

    @Synchronized
    fun recordIpc(ms: Long) {
        ipcCount++
        ipcLastMs = ms
        latencies.addLast(ms)
        if (latencies.size > 120) latencies.removeFirst()
        var sum = 0L
        for (v in latencies) sum += v
        ipcAvgMs = sum.toDouble() / latencies.size
        val sorted = latencies.sorted()
        ipcP50Ms = sorted[sorted.size / 2]
    }

    @Synchronized
    fun recordIpcError() {
        ipcErrors++
    }

    @Synchronized
    fun resetIpc() {
        ipcCount = 0; ipcErrors = 0; ipcLastMs = 0; ipcAvgMs = 0.0; ipcP50Ms = 0
        latencies.clear()
    }
}
