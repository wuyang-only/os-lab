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

    /** 传输段：sendTime → 服务 recvTime（Binder 往返 + 服务端排队） */
    @Volatile var ipcTransferAvg: Double = 0.0
    @Volatile var ipcTransferP50: Long = 0
    /** 服务推理段：recvTime → doneTime（含 JPEG 解码 + 三模型推理） */
    @Volatile var ipcServiceAvg: Double = 0.0
    @Volatile var ipcServiceP50: Long = 0
    /** 主进程 JPEG 编码耗时 */
    @Volatile var ipcEncodeAvg: Double = 0.0
    @Volatile var ipcEncodeP50: Long = 0

    @Volatile var permits: Int = 0
    @Volatile var inFlight: Int = 0
    @Volatile var processed: Long = 0
    @Volatile var dropped: Long = 0
    @Volatile var skipped: Long = 0

    @Volatile var poolSize: Int = 1
    @Volatile var bounded: Boolean = true

    @Volatile var lastError: String = ""

    private val totals = ArrayDeque<Long>()
    private val transfers = ArrayDeque<Long>()
    private val services = ArrayDeque<Long>()
    private val encodes = ArrayDeque<Long>()

    @Synchronized
    fun recordIpc(totalMs: Long, transferMs: Long, serviceMs: Long, encodeMs: Long) {
        ipcCount++
        ipcLastMs = totalMs
        totals.addLast(totalMs); if (totals.size > 120) totals.removeFirst()
        transfers.addLast(transferMs); if (transfers.size > 120) transfers.removeFirst()
        services.addLast(serviceMs); if (services.size > 120) services.removeFirst()
        encodes.addLast(encodeMs); if (encodes.size > 120) encodes.removeFirst()

        ipcAvgMs = avg(totals)
        ipcP50Ms = pct(totals, 50)
        ipcTransferAvg = avg(transfers)
        ipcTransferP50 = pct(transfers, 50)
        ipcServiceAvg = avg(services)
        ipcServiceP50 = pct(services, 50)
        ipcEncodeAvg = avg(encodes)
        ipcEncodeP50 = pct(encodes, 50)
    }

    @Synchronized
    fun recordIpcError() {
        ipcCount++
        ipcErrors++
    }

    @Synchronized
    fun resetIpc() {
        ipcCount = 0; ipcErrors = 0; ipcLastMs = 0; ipcAvgMs = 0.0; ipcP50Ms = 0
        ipcTransferAvg = 0.0; ipcTransferP50 = 0; ipcServiceAvg = 0.0; ipcServiceP50 = 0
        ipcEncodeAvg = 0.0; ipcEncodeP50 = 0
        totals.clear(); transfers.clear(); services.clear(); encodes.clear()
    }

    private fun avg(d: ArrayDeque<Long>): Double {
        if (d.isEmpty()) return 0.0
        var s = 0L
        for (v in d) s += v
        return s.toDouble() / d.size
    }

    private fun pct(d: ArrayDeque<Long>, p: Int): Long {
        if (d.isEmpty()) return 0
        val sorted = d.sorted()
        return sorted[(sorted.size - 1) * p / 100]
    }
}
