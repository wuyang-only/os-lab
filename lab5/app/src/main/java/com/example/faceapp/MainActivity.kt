package com.example.faceapp

import android.Manifest
import android.content.Intent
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
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.content.ContextCompat
import com.example.faceapp.core.TemplateStore
import com.example.faceapp.engine.EngineOutput
import com.example.faceapp.engine.FaceEngine
import com.example.faceapp.engine.FaceOutcome
import com.example.faceapp.engine.LocalEngine
import com.example.faceapp.engine.RemoteEngine
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.metrics.SystemStats
import com.example.faceapp.pipeline.FacePipeline
import com.example.faceapp.sync.SemaphoreGate
import com.example.faceapp.ui.DebugDialog
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong

/**
 * 第 2–5 周主线：
 *   采集(采集线程) → Semaphore 限流 → 推理线程池 → 引擎(单进程 或 :ai 双进程) → UI 线程绘制。
 *
 * 三种线程严格分离：
 *   - camera-analysis：CameraX 帧回调（生产者）
 *   - infer-N：推理线程池（消费者）
 *   - main：只更新 UI，绝不做推理
 */
class MainActivity : AppCompatActivity() {

    companion object {
        const val PREFS = "facelab_prefs"
        const val KEY_DUAL = "dual"
        const val KEY_POOL = "pool"
        const val KEY_BOUNDED = "bounded"
        private const val REC_THRESHOLD = 0.4f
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

    private val store = TemplateStore()
    private var fps = 0f
    private var lastFpsAt = 0L
    private var frameCount = 0

    @Volatile private var latestEmbedding: FloatArray? = null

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
    private val textPaint = Paint().apply {
        color = Color.WHITE
        textSize = 28f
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
        dual = p.getBoolean(KEY_DUAL, false)
        poolSize = p.getInt(KEY_POOL, 1)
        bounded = p.getBoolean(KEY_BOUNDED, true)

        findViewById<Button>(R.id.btnRegister).setOnClickListener { onRegister() }
        findViewById<Button>(R.id.btnDelete).setOnClickListener { onDelete() }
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
            engine = RemoteEngine(this)
            startCamera()
        } else {
            textStats.text = "加载三个模型（单进程）…"
            Thread({
                try {
                    engine = LocalEngine(assets)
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

    // ------------------------------------------------ 生产者：采集线程

    private fun analyzeFrame(proxy: ImageProxy) {
        val eng = engine
        val g = gate
        val exec = inferenceExecutor
        if (eng == null || g == null || exec == null) {
            proxy.close()
            return
        }

        val bitmap = imageProxyToBitmap(proxy)
        proxy.close()

        // 有界在途控制：拿不到许可就丢帧（不排队）
        if (!g.tryAcquire()) {
            g.recordDrop()
            bitmap.recycle()
            return
        }

        val reqId = requestSeq.incrementAndGet()
        try {
            exec.execute {
                try {
                    val out = eng.infer(bitmap, reqId)
                    if (out.code == 0) g.recordProcessed() else SystemStats.lastError = out.message
                    handleResult(out, bitmap)
                } catch (e: Exception) {
                    SystemStats.lastError = "推理异常：${e.message}"
                } finally {
                    g.release()
                    bitmap.recycle()
                }
            }
        } catch (e: Exception) {
            // 线程池已关闭等：必须释放许可，避免许可证泄漏
            g.release()
            bitmap.recycle()
        }
    }

    // ------------------------------------------------ 消费者结果 → UI

    private fun handleResult(out: EngineOutput, bitmap: Bitmap) {
        val faces = out.faces
        val largest = faces.maxByOrNull { it.box.area }

        var liveText = "无人脸"
        var recText = ""
        var boxColor = Color.rgb(0, 255, 120)
        var isLive = false

        if (largest == null) {
            latestEmbedding = null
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
                latestEmbedding = largest.embedding
                val m = store.match(largest.embedding)
                recText = when {
                    m == null -> "识别：未知（模板库为空）"
                    m.similarity >= REC_THRESHOLD -> "识别：${m.name}（${"%.2f".format(m.similarity)}）"
                    else -> "识别：低于阈值 ${m.name} ${"%.2f".format(m.similarity)}"
                }
            } else {
                latestEmbedding = null
                recText = if (isLive) "" else "活体未通过 → 跳过识别"
            }
        }

        val canvasBmp = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        synchronized(drawLock) {
            val canvas = Canvas(canvasBmp)
            val scale = bitmap.width / 480f
            boxPaint.strokeWidth = 3f * scale
            kpsPaint.strokeWidth = 6f * scale
            textPaint.textSize = 26f * scale
            for (f in faces) {
                val isLargest = f === largest
                boxPaint.color = if (isLargest) boxColor else Color.rgb(0, 255, 120)
                drawFace(canvas, f, if (isLargest) (recText.ifEmpty { liveText }) else null)
            }
        }

        updateStats(faces.size, liveText, recText, out)
        mainHandler.post { imageView.setImageBitmap(canvasBmp) }
    }

    private fun drawFace(canvas: Canvas, f: FaceOutcome, label: String?) {
        val b = f.box
        canvas.drawRect(b.x1, b.y1, b.x2, b.y2, boxPaint)
        if (label != null) canvas.drawText(label, b.x1, b.y1 - 4f, textPaint)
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
        if (out.servicePid > 0) SystemStats.servicePid = out.servicePid

        val text = buildString {
            appendLine("${if (dual) "双进程" else "单进程"} · 推理进程 PID ${out.servicePid} · 本进程 ${Process.myPid()}")
            appendLine("人脸 $faceCount · 已注册 ${store.size()} · 线程池 $poolSize · ${if (bounded) "有界" else "无限流"}")
            appendLine(liveText)
            if (recText.isNotEmpty()) appendLine(recText)
            appendLine("检测 ${out.detMs} · 活体 ${out.liveMs} · 识别 ${out.recMs} ms · FPS ${"%.1f".format(fps)}")
            appendLine("在途 ${g?.inFlight ?: 0} · 许可 ${g?.availablePermits() ?: -1} · 已处理 ${g?.processed?.get() ?: 0} · 丢帧 ${g?.dropped?.get() ?: 0}")
            if (dual) appendLine("IPC ${SystemStats.ipcCount} 次 · 平均 ${"%.1f".format(SystemStats.ipcAvgMs)} ms")
        }
        mainHandler.post { textStats.text = text }
    }

    // ------------------------------------------------ 注册 / 删除

    private fun onRegister() {
        val emb = latestEmbedding
        if (emb == null) {
            toast("未通过活体或未检测到人脸，无法注册")
            return
        }
        val name = editName.text.toString().trim().ifEmpty { "user_${store.size() + 1}" }
        if (store.register(name, emb)) toast("已注册「$name」（共 ${store.size()} 人）")
        else toast("名字「$name」已存在")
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
        analysisExecutor.shutdown()
        inferenceExecutor?.shutdown()
        engine?.close()
    }
}
