package com.example.faceapp

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.Process
import android.os.SystemClock
import android.os.Trace
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.content.ContextCompat
import com.example.faceapp.config.AppConfig
import com.example.faceapp.core.TemplateStore
import com.example.faceapp.engine.EngineOutput
import com.example.faceapp.engine.FaceEngine
import com.example.faceapp.engine.FaceOutcome
import com.example.faceapp.engine.LocalEngine
import com.example.faceapp.engine.RemoteEngine
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.metrics.FrameStats
import com.example.faceapp.metrics.IpcLog
import com.example.faceapp.metrics.SystemStats
import com.example.faceapp.pipeline.FacePipeline
import com.example.faceapp.sync.SemaphoreGate
import com.example.faceapp.ui.DebugDialog
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong
import kotlin.math.sqrt

/**
 * 第 2–6 周主线：
 *   采集(camera-analysis) → Semaphore 限流 → 推理线程池(infer-N) → 引擎(单进程/双进程) → UI(main)
 *
 * 第 6 周：每帧五段埋点（t0..t4）+ Trace 打点 + P50/P95 + CSV 落盘。
 */
class MainActivity : AppCompatActivity() {

    companion object {
        const val PREFS = AppConfig.PREFS
        const val KEY_DUAL = AppConfig.KEY_DUAL
        const val KEY_POOL = AppConfig.KEY_POOL
        const val KEY_BOUNDED = AppConfig.KEY_BOUNDED
        /** 注册时用最近多少帧特征做平均 */
        private const val REGISTER_FRAMES = 5
    }

    private lateinit var imageView: ImageView
    private lateinit var textStats: TextView
    private lateinit var editName: EditText

    private var engine: FaceEngine? = null
    private var gate: SemaphoreGate? = null
    private var inferenceExecutor: ExecutorService? = null
    private val analysisExecutor: ExecutorService =
        Executors.newSingleThreadExecutor { r -> Thread(r, "camera-analysis") }
    private val mainHandler = Handler(Looper.getMainLooper())
    private val requestSeq = AtomicLong(0)
    private val threadSeq = AtomicInteger(0)
    private val drawLock = Any()

    private var dual = false
    private var poolSize = 1
    private var bounded = true
    private var detSize = AppConfig.DET_SIZE_DEFAULT
    private var skipFrames = AppConfig.SKIP_DEFAULT
    private var transport = AppConfig.TRANSPORT_SHM
    private var recThreshold = AppConfig.REC_THRESHOLD_DEFAULT
    private var frameNo = 0L

    private lateinit var store: TemplateStore
    /** 最近若干帧的活体通过特征，用于多帧平均注册 */
    private val liveEmbeddings = ArrayDeque<FloatArray>()

    private var fps = 0f
    private var lastFpsAt = 0L
    private var frameCount = 0

    private val boxPaint = Paint().apply {
        style = Paint.Style.STROKE
        color = Color.rgb(0, 255, 120)
        strokeWidth = 4f
        isAntiAlias = true
    }
    private val kpsPaint = Paint().apply {
        style = Paint.Style.FILL
        color = Color.rgb(255, 80, 80)
        isAntiAlias = true
    }

    private val requestPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) initEngine() else textStats.text = "缺少摄像头权限，请在系统设置里授权"
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        imageView = findViewById(R.id.imageView)
        textStats = findViewById(R.id.textStats)
        editName = findViewById(R.id.editName)
        imageView.scaleX = -1f

        val p = getSharedPreferences(PREFS, MODE_PRIVATE)
        dual = p.getBoolean(KEY_DUAL, AppConfig.DUAL_DEFAULT)
        poolSize = p.getInt(KEY_POOL, 1)
        bounded = p.getBoolean(KEY_BOUNDED, true)
        detSize = p.getInt(AppConfig.KEY_DET_SIZE, AppConfig.DET_SIZE_DEFAULT)
        skipFrames = p.getInt(AppConfig.KEY_SKIP, AppConfig.SKIP_DEFAULT)
        transport = p.getString(AppConfig.KEY_TRANSPORT, AppConfig.TRANSPORT_DEFAULT) ?: AppConfig.TRANSPORT_DEFAULT
        recThreshold = p.getFloat(AppConfig.KEY_REC_THRESHOLD, AppConfig.REC_THRESHOLD_DEFAULT)

        FrameStats.init(this)
        IpcLog.init(this)
        store = TemplateStore(applicationContext)

        findViewById<Button>(R.id.btnRegister).setOnClickListener { onRegister() }
        findViewById<Button>(R.id.btnDelete).setOnClickListener { onDelete() }
        findViewById<Button>(R.id.btnManage).setOnClickListener { showTemplateManager() }
        findViewById<Button>(R.id.btnDebug).setOnClickListener {
            DebugDialog(this) { recreate() }.show()
        }

        if (hasCameraPermission()) initEngine() else requestPermission.launch(Manifest.permission.CAMERA)
    }

    private fun hasCameraPermission(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    private fun initEngine() {
        SystemStats.modeName = if (dual) "双进程" else "单进程"
        SystemStats.appPid = Process.myPid()
        SystemStats.poolSize = poolSize
        SystemStats.bounded = bounded
        SystemStats.serviceConnected = false

        gate = SemaphoreGate(poolSize, bounded)
        inferenceExecutor = Executors.newFixedThreadPool(poolSize) { r ->
            Thread(r, "infer-${threadSeq.incrementAndGet()}")
        }

        if (dual) {
            engine = RemoteEngine(this, useShm = transport == AppConfig.TRANSPORT_SHM)
            startCamera()
        } else {
            textStats.text = "加载三个模型（单进程）…"
            Thread({
                try {
                    engine = LocalEngine(assets, detSize)
                    runOnUiThread { startCamera() }
                } catch (e: Exception) {
                    runOnUiThread { textStats.text = "模型加载失败：${e.message}" }
                }
            }, "model-loader").start()
        }
    }

    private fun startCamera() {
        val analysis = ImageAnalysis.Builder()
            .setTargetResolution(android.util.Size(640, 480))
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()
        analysis.setAnalyzer(analysisExecutor, ::analyzeFrame)

        val future = ProcessCameraProvider.getInstance(this)
        future.addListener({
            val provider = future.get()
            provider.unbindAll()
            provider.bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, analysis)
        }, ContextCompat.getMainExecutor(this))
    }

    // ------------------------------------------------ 生产者：采集线程（t0 → t1）

    private fun analyzeFrame(proxy: ImageProxy) {
        val eng = engine
        val g = gate
        val exec = inferenceExecutor
        if (eng == null || g == null || exec == null) {
            proxy.close()
            return
        }

        val reqId = requestSeq.incrementAndGet()
        val t0 = SystemClock.elapsedRealtime()

        // 跳帧策略：只处理每 skipFrames 帧中的第 1 帧
        frameNo++
        if (skipFrames > 1 && frameNo % skipFrames != 0L) {
            g.recordSkip()
            proxy.close()
            return
        }

        Trace.beginSection("cam.convert")
        val bitmap = imageProxyToBitmap(proxy)
        Trace.endSection()
        proxy.close()

        if (!g.tryAcquire()) {
            g.recordDrop()
            bitmap.recycle()
            return
        }
        val t1 = SystemClock.elapsedRealtime() // 投递时刻
        Trace.beginAsyncSection("frame", reqId.toInt())

        try {
            exec.execute {
                val t2 = SystemClock.elapsedRealtime() // 推理开始
                Trace.beginSection("infer.run")
                val out = try {
                    eng.infer(bitmap, reqId)
                } finally {
                    Trace.endSection()
                }
                val t3 = SystemClock.elapsedRealtime() // 推理结束
                try {
                    if (out.code == 0) g.recordProcessed() else SystemStats.lastError = out.message
                    handleResult(out, bitmap, reqId, t0, t1, t2, t3)
                } catch (e: Exception) {
                    SystemStats.lastError = "结果处理异常：${e.message}"
                } finally {
                    g.release()
                    bitmap.recycle()
                }
            }
        } catch (e: Exception) {
            // 线程池已关闭：必须释放许可
            g.release()
            bitmap.recycle()
        }
    }

    // ------------------------------------------------ 消费者结果 → UI（t3 → t4）

    private fun handleResult(
        out: EngineOutput,
        bitmap: Bitmap,
        reqId: Long,
        t0: Long,
        t1: Long,
        t2: Long,
        t3: Long,
    ) {
        val faces = out.faces
        val largest = faces.maxByOrNull { it.box.area }
        val errorMsg = if (out.code != 0) out.message.ifBlank { "推理错误(${out.code})" } else ""

        var liveText = if (errorMsg.isNotEmpty()) "推理失败" else "无人脸"
        var recText = errorMsg
        var boxColor = Color.rgb(0, 255, 120)
        var isLive = false

        if (errorMsg.isNotEmpty()) {
            SystemStats.lastError = errorMsg
            synchronized(liveEmbeddings) { liveEmbeddings.clear() }
        } else if (largest == null) {
            synchronized(liveEmbeddings) { liveEmbeddings.clear() }
        } else {
            val lp = largest.liveProbs
            if (lp.size >= 3) {
                val real = lp[MiniFASNetDetector.CLASS_REAL]
                isLive = real >= FacePipeline.LIVE_THRESHOLD
                liveText = if (isLive) "活体：真人 ${"%.2f".format(real)}" else "活体：攻击 ${"%.2f".format(1f - real)}"
                boxColor = if (isLive) Color.rgb(0, 255, 120) else Color.rgb(255, 60, 60)
            } else {
                liveText = if (largest.box.width < FacePipeline.MIN_FACE_WIDTH) "人脸太小" else "活体：待定"
            }

            if (largest.embedding.isNotEmpty()) {
                // 多帧缓冲：注册时取平均，降低单帧抖动
                synchronized(liveEmbeddings) {
                    liveEmbeddings.addLast(largest.embedding)
                    while (liveEmbeddings.size > REGISTER_FRAMES) liveEmbeddings.removeFirst()
                }
                val m = store.match(largest.embedding)
                recText = when {
                    m == null -> "识别：未知（模板库为空）"
                    m.similarity >= recThreshold -> "识别：${m.name}（${"%.2f".format(m.similarity)}）"
                    else -> "识别：低于阈值 ${"%.2f".format(recThreshold)}（${m.name} ${"%.2f".format(m.similarity)}）"
                }
            } else {
                if (!isLive) recText = "活体未通过 → 跳过识别"
            }
        }

        val canvasBmp = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        synchronized(drawLock) {
            val canvas = Canvas(canvasBmp)
            val scale = bitmap.width / 480f
            boxPaint.strokeWidth = 3f * scale
            kpsPaint.strokeWidth = 6f * scale
            for (f in faces) {
                boxPaint.color = if (f === largest) boxColor else Color.rgb(0, 255, 120)
                drawFace(canvas, f)
            }
        }

        updateStats(faces.size, liveText, recText, out)

        mainHandler.post {
            Trace.beginSection("ui.render")
            imageView.setImageBitmap(canvasBmp)
            Trace.endSection()
            val t4 = SystemClock.elapsedRealtime() // UI 显示完成
            Trace.endAsyncSection("frame", reqId.toInt())
            FrameStats.add(reqId, t4 - t0, t2 - t1, t3 - t2, t4 - t3, out.detMs, out.liveMs, out.recMs, faces.size, out.code)
        }
    }

    private fun drawFace(canvas: Canvas, f: FaceOutcome) {
        val b = f.box
        canvas.drawRect(b.x1, b.y1, b.x2, b.y2, boxPaint)
        for (i in 0 until 5) {
            canvas.drawCircle(f.landmarks[2 * i], f.landmarks[2 * i + 1], kpsPaint.strokeWidth * 0.6f, kpsPaint)
        }
    }

    private fun updateStats(faceCount: Int, liveText: String, recText: String, out: EngineOutput) {
        frameCount++
        val now = SystemClock.elapsedRealtime()
        if (lastFpsAt == 0L) lastFpsAt = now
        if (now - lastFpsAt >= 1000L) {
            fps = frameCount * 1000f / (now - lastFpsAt)
            frameCount = 0
            lastFpsAt = now
        }

        val g = gate
        SystemStats.permits = g?.availablePermits() ?: -1
        SystemStats.inFlight = g?.inFlight ?: 0
        SystemStats.processed = g?.processed?.get() ?: 0
        SystemStats.dropped = g?.dropped?.get() ?: 0
        SystemStats.skipped = g?.skipped?.get() ?: 0
        if (out.servicePid > 0) SystemStats.servicePid = out.servicePid

        val p50 = FrameStats.p50
        val p95 = FrameStats.p95
        val text = buildString {
            appendLine("${if (dual) "双进程" else "单进程"} · 推理 PID ${out.servicePid} · 本进程 ${Process.myPid()}")
            appendLine("人脸 $faceCount · 已注册 ${store.size()} · 池 $poolSize · ${if (bounded) "有界" else "无限流"} · 阈值 ${"%.2f".format(recThreshold)} · det=$detSize · 跳帧 ${skipFrames} · ${if (dual) if (transport == AppConfig.TRANSPORT_SHM) "共享内存" else "JPEG" else "—"}")
            appendLine(liveText)
            if (recText.isNotEmpty()) appendLine(recText)
            appendLine("检测 ${out.detMs} · 活体 ${out.liveMs} · 识别 ${out.recMs} ms · FPS ${"%.1f".format(fps)}")
            appendLine("在途 ${g?.inFlight ?: 0} · 许可 ${g?.availablePermits() ?: -1} · 处理 ${g?.processed?.get() ?: 0} · 丢帧 ${g?.dropped?.get() ?: 0} · 跳帧 ${g?.skipped?.get() ?: 0}")
            appendLine("P50 总 ${p50[0]} · 排队 ${p50[1]} · 推理 ${p50[2]} · UI ${p50[3]} ms")
            appendLine("P95 总 ${p95[0]} · 排队 ${p95[1]} · 推理 ${p95[2]} · UI ${p95[3]} ms")
            if (dual) appendLine("IPC ${SystemStats.ipcCount} 次 · 失败 ${SystemStats.ipcErrors} · 编码 ${"%.1f".format(SystemStats.ipcEncodeAvg)} · 传输 ${"%.1f".format(SystemStats.ipcTransferAvg)} · 服务 ${"%.1f".format(SystemStats.ipcServiceAvg)} ms")
        }
        mainHandler.post { textStats.text = text }
    }

    // ------------------------------------------------ 注册 / 删除

    private fun onRegister() {
        val samples = synchronized(liveEmbeddings) { liveEmbeddings.toList() }
        if (samples.isEmpty()) {
            toast("未通过活体或未检测到人脸，无法注册")
            return
        }
        val emb = averageEmbedding(samples)
        val name = editName.text.toString().trim().ifEmpty { "user_${store.size() + 1}" }
        if (store.register(name, emb)) {
            toast("已注册「$name」（${samples.size} 帧平均，共 ${store.size()} 人）")
        } else {
            toast("名字「$name」已存在")
        }
    }

    /** 多帧特征平均后再 L2 归一化（各帧已是单位向量）。 */
    private fun averageEmbedding(list: List<FloatArray>): FloatArray {
        val dim = list[0].size
        val sum = FloatArray(dim)
        for (e in list) {
            for (i in 0 until dim) sum[i] += e[i]
        }
        var norm = 0f
        for (v in sum) norm += v * v
        norm = sqrt(norm).coerceAtLeast(1e-12f)
        for (i in 0 until dim) sum[i] /= norm
        return sum
    }

    private fun onDelete() {
        val name = editName.text.toString().trim()
        if (name.isNotEmpty()) {
            if (store.delete(name)) toast("已删除「$name」") else toast("没有「$name」")
        } else {
            store.clear()
            toast("已清空模板库")
        }
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()

    // ------------------------------------------------ 注册信息管理（持久化的本地 CRUD）

    private fun showTemplateManager() {
        val names = store.names()
        if (names.isEmpty()) {
            toast("暂无注册信息")
            return
        }
        AlertDialog.Builder(this)
            .setTitle("注册信息管理（已保存 ${names.size} 人）")
            .setItems(names.toTypedArray()) { _, which -> showTemplateActions(names[which]) }
            .setNegativeButton("关闭", null)
            .show()
    }

    private fun showTemplateActions(name: String) {
        AlertDialog.Builder(this)
            .setTitle("「$name」")
            .setItems(arrayOf("修改姓名", "更新人脸模板", "删除")) { _, which ->
                when (which) {
                    0 -> showRenameDialog(name)
                    1 -> updateTemplateFace(name)
                    2 -> confirmDeleteTemplate(name)
                }
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun showRenameDialog(name: String) {
        val input = EditText(this).apply {
            setText(name)
            setSelection(name.length)
            hint = "新姓名"
        }
        AlertDialog.Builder(this)
            .setTitle("修改姓名")
            .setView(input)
            .setPositiveButton("保存") { _, _ ->
                val newName = input.text.toString().trim()
                when {
                    newName.isEmpty() -> toast("姓名不能为空")
                    newName == name -> toast("姓名未修改")
                    store.rename(name, newName) -> {
                        editName.setText(newName)
                        toast("已改名为「$newName」")
                    }
                    else -> toast("改名失败：新姓名已存在")
                }
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun updateTemplateFace(name: String) {
        val samples = synchronized(liveEmbeddings) { liveEmbeddings.toList() }
        if (samples.isEmpty()) {
            toast("未检测到活体人脸，请正脸对镜头后再试")
            return
        }
        val emb = averageEmbedding(samples)
        if (store.updateEmbedding(name, emb)) {
            toast("已更新「$name」的人脸模板（${samples.size} 帧平均）")
        } else {
            toast("更新失败：模板不存在")
        }
    }

    private fun confirmDeleteTemplate(name: String) {
        AlertDialog.Builder(this)
            .setTitle("删除注册信息")
            .setMessage("确定删除「$name」的本地注册信息？")
            .setPositiveButton("删除") { _, _ ->
                if (store.delete(name)) toast("已删除「$name」") else toast("模板不存在")
            }
            .setNegativeButton("取消", null)
            .show()
    }

    // ------------------------------------------------ 帧转换

    private fun imageProxyToBitmap(proxy: ImageProxy): Bitmap {
        val w = proxy.width
        val h = proxy.height
        val plane = proxy.planes[0]
        val buffer = plane.buffer
        val pixelStride = plane.pixelStride
        val rowStride = plane.rowStride

        val row = ByteArray(rowStride)
        val pixels = IntArray(w * h)
        var idx = 0
        val capacity = buffer.capacity()
        for (y in 0 until h) {
            val rowStart = y * rowStride
            val toRead = minOf(rowStride, capacity - rowStart)
            if (toRead <= 0) break
            buffer.position(rowStart)
            buffer.get(row, 0, toRead)
            for (x in 0 until w) {
                val off = x * pixelStride
                if (off + 3 >= toRead) continue
                val r = row[off].toInt() and 0xFF
                val g = row[off + 1].toInt() and 0xFF
                val b = row[off + 2].toInt() and 0xFF
                val a = row[off + 3].toInt() and 0xFF
                pixels[idx++] = (a shl 24) or (r shl 16) or (g shl 8) or b
            }
        }
        var bitmap = Bitmap.createBitmap(pixels, w, h, Bitmap.Config.ARGB_8888)

        val rotation = proxy.imageInfo.rotationDegrees
        if (rotation != 0) {
            val matrix = Matrix().apply { postRotate(rotation.toFloat()) }
            bitmap = Bitmap.createBitmap(bitmap, 0, 0, w, h, matrix, true)
        }
        return bitmap
    }

    override fun onDestroy() {
        super.onDestroy()
        // 先停采集，再等在途推理结束，最后才能关闭 ONNX 会话（避免 session.close 与 run 并发崩溃）
        analysisExecutor.shutdown()
        inferenceExecutor?.let { exec ->
            exec.shutdown()
            runCatching { exec.awaitTermination(3, TimeUnit.SECONDS) }
        }
        engine?.close()
    }
}
