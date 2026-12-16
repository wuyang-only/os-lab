package com.example.faceapp.metrics

import android.content.Context
import java.io.File
import java.io.FileWriter
import java.util.Locale

/**
 * 逐请求 IPC 日志：请求编号、发送/接收/完成时间、服务 PID、返回码、异常信息与三段耗时。
 *
 * 写入 `Android/data/<pkg>/files/ipc_trace.csv`，可用 adb pull 取回分析。
 * 与 [SystemStats] 的聚合统计互补：前者用于逐条追溯，后者用于调试页实时显示。
 */
object IpcLog {

    private val lock = Any()
    private var writer: FileWriter? = null
    private var pending = 0

    @Volatile var csvPath: String = ""

    fun init(ctx: Context) {
        synchronized(lock) {
            if (writer != null) return
            runCatching {
                val dir = ctx.getExternalFilesDir(null) ?: ctx.filesDir
                val f = File(dir, "ipc_trace.csv")
                val fresh = !f.exists()
                writer = FileWriter(f, true)
                if (fresh) {
                    writer?.append("req_id,send_time_ms,recv_time_ms,done_time_ms,service_pid,code,message,encode_ms,transfer_ms,service_ms,total_ms\n")
                }
                csvPath = f.absolutePath
            }
        }
    }

    fun record(
        reqId: Long,
        sendTime: Long,
        recvTime: Long,
        doneTime: Long,
        servicePid: Int,
        code: Int,
        message: String,
        encodeMs: Long,
        transferMs: Long,
        serviceMs: Long,
        totalMs: Long,
    ) {
        synchronized(lock) {
            runCatching {
                val safe = message.replace(',', ' ').replace('\n', ' ').replace('\r', ' ')
                writer?.append(
                    String.format(
                        Locale.US, "%d,%d,%d,%d,%d,%d,%s,%d,%d,%d,%d\n",
                        reqId, sendTime, recvTime, doneTime, servicePid, code, safe,
                        encodeMs, transferMs, serviceMs, totalMs,
                    )
                )
                // 逐条刷盘，确保冻结服务/超时后也能立即取到证据
                writer?.flush()
                pending++
            }
        }
    }

    fun resetCsv(ctx: Context) {
        synchronized(lock) {
            runCatching { writer?.flush(); writer?.close() }
            writer = null
            runCatching { File(ctx.getExternalFilesDir(null), "ipc_trace.csv").delete() }
        }
        init(ctx)
    }
}
