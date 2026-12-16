package com.example.faceapp.metrics

import android.content.Context
import java.io.File
import java.io.FileWriter
import java.util.Locale

/**
 * 每帧五段耗时：t0 帧到达 → t1 投递 → t2 推理开始 → t3 推理结束 → t4 UI 显示。
 *
 * - 内存里保留最近 200 帧，算 P50/P95；
 * - 同时追加写入 `Android/data/<pkg>/files/frame_trace.csv`，可用 adb pull 取回做统计。
 */
object FrameStats {

    private const val CAP = 200
    private val lock = Any()
    private val totals = ArrayDeque<Long>()
    private val queues = ArrayDeque<Long>()
    private val infers = ArrayDeque<Long>()
    private val uis = ArrayDeque<Long>()

    /** 下标：0=总延迟 1=排队 2=推理 3=UI */
    @Volatile var p50 = LongArray(4)
    @Volatile var p95 = LongArray(4)
    @Volatile var count = 0L
    @Volatile var csvPath: String = ""

    private var writer: FileWriter? = null
    private var pending = 0

    fun init(ctx: Context) {
        if (writer != null) return
        runCatching {
            val dir = ctx.getExternalFilesDir(null) ?: ctx.filesDir
            val f = File(dir, "frame_trace.csv")
            val fresh = !f.exists()
            writer = FileWriter(f, true)
            if (fresh) writer?.append("req_id,total_ms,queue_ms,infer_ms,ui_ms,det_ms,live_ms,rec_ms,face_count,code\n")
            csvPath = f.absolutePath
        }
    }

    fun add(
        reqId: Long,
        total: Long,
        queue: Long,
        infer: Long,
        ui: Long,
        det: Int = 0,
        live: Int = 0,
        rec: Int = 0,
        faceCount: Int = 0,
        code: Int = 0,
    ) {
        synchronized(lock) {
            totals.addLast(total); queues.addLast(queue); infers.addLast(infer); uis.addLast(ui)
            while (totals.size > CAP) {
                totals.removeFirst(); queues.removeFirst(); infers.removeFirst(); uis.removeFirst()
            }
            count++
            if (count % 5 == 0L) {
                p50 = longArrayOf(pct(totals, 50), pct(queues, 50), pct(infers, 50), pct(uis, 50))
                p95 = longArrayOf(pct(totals, 95), pct(queues, 95), pct(infers, 95), pct(uis, 95))
            }
            runCatching {
                writer?.append(
                    String.format(
                        Locale.US, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
                        reqId, total, queue, infer, ui, det, live, rec, faceCount, code,
                    )
                )
                if (++pending >= 20) { writer?.flush(); pending = 0 }
            }
        }
    }

    fun clear() {
        synchronized(lock) {
            totals.clear(); queues.clear(); infers.clear(); uis.clear()
            count = 0; p50 = LongArray(4); p95 = LongArray(4)
        }
    }

    /** 清空统计并删除 CSV，重新开始记录。 */
    fun resetCsv(ctx: Context) {
        synchronized(lock) {
            runCatching { writer?.flush(); writer?.close() }
            writer = null
            runCatching { File(ctx.getExternalFilesDir(null), "frame_trace.csv").delete() }
        }
        init(ctx)
    }

    private fun pct(d: ArrayDeque<Long>, p: Int): Long {
        if (d.isEmpty()) return 0
        val s = d.sorted()
        return s[(s.size - 1) * p / 100]
    }
}
