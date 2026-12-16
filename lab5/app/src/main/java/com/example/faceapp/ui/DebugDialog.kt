package com.example.faceapp.ui

import android.app.Dialog
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.ViewGroup
import android.widget.Button
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.example.faceapp.MainActivity
import com.example.faceapp.R
import com.example.faceapp.config.AppConfig
import com.example.faceapp.ipc.IFaceEngine
import com.example.faceapp.metrics.FrameStats
import com.example.faceapp.metrics.IpcLog
import com.example.faceapp.metrics.SystemStats
import com.example.faceapp.service.FaceEngineService

/**
 * "系统运行状态 / 调试"面板（对话框形式，保证主界面不被 onStop，统计数据实时刷新）。
 */
class DebugDialog(
    private val activity: AppCompatActivity,
    private val onConfigChanged: () -> Unit,
) : Dialog(activity) {

    private lateinit var text: TextView
    private val handler = Handler(Looper.getMainLooper())

    private val ticker = object : Runnable {
        override fun run() {
            render()
            handler.postDelayed(this, 500)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.dialog_debug)
        window?.setLayout(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
        )
        window?.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))

        text = findViewById(R.id.textDebug)

        findViewById<Button>(R.id.btnMode).setOnClickListener {
            val p = activity.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE)
            p.edit().putBoolean(MainActivity.KEY_DUAL, !p.getBoolean(MainActivity.KEY_DUAL, false)).apply()
            dismiss()
            onConfigChanged()
        }

        findViewById<Button>(R.id.btnPool).setOnClickListener {
            val p = activity.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE)
            val cur = p.getInt(MainActivity.KEY_POOL, 1)
            val next = when (cur) { 1 -> 2; 2 -> 4; else -> 1 }
            p.edit().putInt(MainActivity.KEY_POOL, next).apply()
            dismiss()
            onConfigChanged()
        }

        findViewById<Button>(R.id.btnBounded).setOnClickListener {
            val p = activity.getSharedPreferences(MainActivity.PREFS, Context.MODE_PRIVATE)
            p.edit().putBoolean(MainActivity.KEY_BOUNDED, !p.getBoolean(MainActivity.KEY_BOUNDED, true)).apply()
            dismiss()
            onConfigChanged()
        }

        findViewById<Button>(R.id.btnKill).setOnClickListener { killServiceForTest() }

        // 检测输入尺寸：服务加载模型时读取，需先杀服务再重建
        findViewById<Button>(R.id.btnDetSize).setOnClickListener {
            val p = activity.getSharedPreferences(AppConfig.PREFS, Context.MODE_PRIVATE)
            val cur = p.getInt(AppConfig.KEY_DET_SIZE, AppConfig.DET_SIZE_DEFAULT)
            val next = if (cur == 640) 320 else 640
            p.edit().putInt(AppConfig.KEY_DET_SIZE, next).apply()
            killServiceForTest()
            handler.postDelayed({
                dismiss()
                onConfigChanged()
            }, 1500)
        }

        findViewById<Button>(R.id.btnSkip).setOnClickListener {
            val p = activity.getSharedPreferences(AppConfig.PREFS, Context.MODE_PRIVATE)
            val cur = p.getInt(AppConfig.KEY_SKIP, AppConfig.SKIP_DEFAULT)
            p.edit().putInt(AppConfig.KEY_SKIP, if (cur <= 1) 2 else 1).apply()
            dismiss()
            onConfigChanged()
        }

        findViewById<Button>(R.id.btnTransport).setOnClickListener {
            val p = activity.getSharedPreferences(AppConfig.PREFS, Context.MODE_PRIVATE)
            val cur = p.getString(AppConfig.KEY_TRANSPORT, AppConfig.TRANSPORT_SHM)
            val next = if (cur == AppConfig.TRANSPORT_SHM) AppConfig.TRANSPORT_JPEG else AppConfig.TRANSPORT_SHM
            p.edit().putString(AppConfig.KEY_TRANSPORT, next).apply()
            dismiss()
            onConfigChanged()
        }

        // 识别阈值：按标定结果切换，便于现场展示不同阈值下的未知/命中变化
        findViewById<Button>(R.id.btnThreshold).setOnClickListener {
            val p = activity.getSharedPreferences(AppConfig.PREFS, Context.MODE_PRIVATE)
            val cur = p.getFloat(AppConfig.KEY_REC_THRESHOLD, AppConfig.REC_THRESHOLD_DEFAULT)
            val candidates = floatArrayOf(0.30f, 0.35f, 0.40f, 0.45f, 0.50f, 0.60f)
            val next = candidates.firstOrNull { it > cur + 1e-4f } ?: candidates[0]
            p.edit().putFloat(AppConfig.KEY_REC_THRESHOLD, next).apply()
            dismiss()
            onConfigChanged()
        }
        findViewById<Button>(R.id.btnReset).setOnClickListener { SystemStats.resetIpc() }
        findViewById<Button>(R.id.btnClearTrace).setOnClickListener {
            FrameStats.resetCsv(activity)
            IpcLog.resetCsv(activity)
            SystemStats.resetIpc()
        }
        findViewById<Button>(R.id.btnClose).setOnClickListener { dismiss() }
    }

    /** 绑定到 :ai 服务并让它自杀，用于验证断连/重连（也可用 adb shell am force-stop 整包）。 */
    private fun killServiceForTest() {
        val intent = Intent(activity, FaceEngineService::class.java)
        val conn = object : ServiceConnection {
            override fun onServiceConnected(name: ComponentName?, service: IBinder?) {
                val stub = IFaceEngine.Stub.asInterface(service)
                runCatching { stub?.crashForTest() }
                runCatching { activity.unbindService(this) }
            }

            override fun onServiceDisconnected(name: ComponentName?) = Unit
        }
        runCatching { activity.bindService(intent, conn, Context.BIND_AUTO_CREATE) }
    }

    private fun render() {
        val s = SystemStats
        val rt = Runtime.getRuntime()
        val heapMb = (rt.totalMemory() - rt.freeMemory()) / 1024 / 1024
        val maxMb = rt.maxMemory() / 1024 / 1024

        text.text = buildString {
            appendLine("===== 进程 =====")
            appendLine("模式：${s.modeName}")
            appendLine("主进程 PID：${s.appPid}")
            appendLine("推理进程 PID：${s.servicePid}")
            appendLine("服务连接：${if (s.serviceConnected) "已连接" else "未连接/重连中"}")
            val cfg = activity.getSharedPreferences(AppConfig.PREFS, Context.MODE_PRIVATE)
            val detSize = cfg.getInt(AppConfig.KEY_DET_SIZE, AppConfig.DET_SIZE_DEFAULT)
            val skip = cfg.getInt(AppConfig.KEY_SKIP, AppConfig.SKIP_DEFAULT)
            val transport = cfg.getString(AppConfig.KEY_TRANSPORT, AppConfig.TRANSPORT_SHM)
            val recThreshold = cfg.getFloat(AppConfig.KEY_REC_THRESHOLD, AppConfig.REC_THRESHOLD_DEFAULT)
            appendLine("配置：det=$detSize · 跳帧 $skip · 阈值 ${"%.2f".format(recThreshold)} · 传输 ${if (transport == AppConfig.TRANSPORT_SHM) "共享内存" else "JPEG"}")
            appendLine()
            appendLine("===== IPC（Binder）=====")
            appendLine("请求次数：${s.ipcCount}")
            appendLine("失败次数：${s.ipcErrors}")
            appendLine("最近延迟：${s.ipcLastMs} ms")
            appendLine("平均延迟：${"%.1f".format(s.ipcAvgMs)} ms")
            appendLine("P50 延迟：${s.ipcP50Ms} ms")
            appendLine("-- 拆分 --")
            appendLine("JPEG 编码：平均 ${"%.1f".format(s.ipcEncodeAvg)} · P50 ${s.ipcEncodeP50} ms")
            appendLine("传输 send→recv：平均 ${"%.1f".format(s.ipcTransferAvg)} · P50 ${s.ipcTransferP50} ms")
            appendLine("服务 recv→done：平均 ${"%.1f".format(s.ipcServiceAvg)} · P50 ${s.ipcServiceP50} ms（含解码+推理）")
            if (s.lastError.isNotEmpty()) appendLine("最近错误：${s.lastError}")
            appendLine("IPC CSV：${IpcLog.csvPath}")
            appendLine()
            appendLine("===== 每帧五段耗时（P50 / P95）=====")
            val p50 = FrameStats.p50
            val p95 = FrameStats.p95
            appendLine("总延迟  ：${p50[0]} / ${p95[0]} ms")
            appendLine("排队    ：${p50[1]} / ${p95[1]} ms")
            appendLine("推理    ：${p50[2]} / ${p95[2]} ms")
            appendLine("UI 渲染 ：${p50[3]} / ${p95[3]} ms")
            appendLine("样本数  ：${FrameStats.count}")
            appendLine("CSV     ：${FrameStats.csvPath}")
            appendLine()
            appendLine("===== 同步（Semaphore，进程内）=====")
            appendLine("策略：${if (s.bounded) "有界在途（许可=${s.poolSize}）" else "无限流（对照）"}")
            appendLine("可用许可：${s.permits}")
            appendLine("在途任务：${s.inFlight}")
            appendLine("已处理帧：${s.processed}")
            appendLine("丢弃帧：${s.dropped}")
            appendLine("主动跳帧：${s.skipped}")
            appendLine()
            appendLine("===== 线程 =====")
            appendLine("UI：main")
            appendLine("采集：camera-analysis")
            appendLine("推理：infer-1 .. infer-${s.poolSize}")
            appendLine("IPC ：ipc-call（双进程时）")
            appendLine()
            appendLine("===== 内存（本进程）=====")
            appendLine("堆：$heapMb MB / $maxMb MB")
        }
    }

    override fun onStart() {
        super.onStart()
        handler.post(ticker)
    }

    override fun onStop() {
        super.onStop()
        handler.removeCallbacks(ticker)
    }
}
