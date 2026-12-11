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
import com.example.faceapp.core.DetectedFace
import com.example.faceapp.core.LivenessSmoother
import com.example.faceapp.core.TemplateStore
import com.example.faceapp.core.normCrop
import com.example.faceapp.core.preprocessLiveness
import com.example.faceapp.detector.ScrfdDetector
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.recognizer.EdgeFaceRecognizer
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/**
 * 第 2–4 周：前摄实时 检测 → 活体 → 识别 → 注册/删除。
 *
 * 流水线顺序：SCRFD 检测 → 取最大人脸 → MiniFASNet 活体（不通过则跳过识别）→ EdgeFace 特征 → 余弦匹配。
 * 当前仍为单线程同步执行（第 5 周拆成 UI/采集/推理三线程 + Semaphore）。
 */
class MainActivity : AppCompatActivity() {

    private lateinit var imageView: ImageView
    private lateinit var textStats: TextView
    private lateinit var editName: EditText

    private var detector: ScrfdDetector? = null
    private var recognizer: EdgeFaceRecognizer? = null
    private var liveness: MiniFASNetDetector? = null
    private val store = TemplateStore()
    private val liveSmoother = LivenessSmoother(5)

    private lateinit var analysisExecutor: ExecutorService
    private val mainHandler = Handler(Looper.getMainLooper())

    private var fps = 0f
    private var detMs = 0f
    private var liveMs = 0f
    private var recMs = 0f
    private var lastFpsAt = 0L
    private var frameCount = 0

    private val recognitionThreshold = 0.4f
    private val livenessThreshold = 0.5f
    private val minFaceWidth = 40f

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
            if (granted) loadModels() else textStats.text = "缺少摄像头权限，请在系统设置里授权"
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        imageView = findViewById(R.id.imageView)
        textStats = findViewById(R.id.textStats)
        editName = findViewById(R.id.editName)
        imageView.scaleX = -1f // 前摄镜像显示

        findViewById<Button>(R.id.btnRegister).setOnClickListener { onRegister() }
        findViewById<Button>(R.id.btnDelete).setOnClickListener { onDelete() }

        analysisExecutor = Executors.newSingleThreadExecutor { r -> Thread(r, "camera-analysis") }

        if (hasCameraPermission()) loadModels() else requestPermission.launch(Manifest.permission.CAMERA)
    }

    private fun hasCameraPermission(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    private fun loadModels() {
        textStats.text = "加载三个模型…"
        Thread({
            try {
                val detBytes = assets.open("models/det_500m.onnx").use { it.readBytes() }
                val recBytes = assets.open("models/edgeface_xxs.onnx").use { it.readBytes() }
                val liveBytes = assets.open("models/minifasnet_v2.onnx").use { it.readBytes() }
                detector = ScrfdDetector(detBytes)
                recognizer = EdgeFaceRecognizer(recBytes)
                liveness = MiniFASNetDetector(liveBytes)
                runOnUiThread { startCamera() }
            } catch (e: Exception) {
                runOnUiThread { textStats.text = "模型加载失败：${e.message}" }
            }
        }, "model-loader").start()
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

    private fun analyzeFrame(proxy: ImageProxy) {
        val det = detector ?: run { proxy.close(); return }
        try {
            val bitmap = imageProxyToBitmap(proxy)

            val t0 = SystemClock.elapsedRealtime()
            val faces = det.detect(bitmap)
            detMs = (SystemClock.elapsedRealtime() - t0).toFloat()

            val largest = faces.maxByOrNull { it.box.area }
            var liveText = "无人脸"
            var recText = ""
            var boxColor = Color.rgb(0, 255, 120)
            var isLive = false

            if (largest == null) {
                liveSmoother.reset()
                latestEmbedding = null
                liveMs = 0f
                recMs = 0f
            } else {
                // ---- 第 3 步：活体检测（在识别之前，攻击样本不做识别）----
                if (largest.box.width < minFaceWidth) {
                    liveText = "人脸太小（${largest.box.width.toInt()}px）"
                    latestEmbedding = null
                } else {
                    val patch = preprocessLiveness(bitmap, largest.box.toXywh())
                    val t2 = SystemClock.elapsedRealtime()
                    val p = liveness?.predict(patch)
                    liveMs = (SystemClock.elapsedRealtime() - t2).toFloat()
                    if (p != null) {
                        val smoothed = liveSmoother.push(p)
                        val real = smoothed[MiniFASNetDetector.CLASS_REAL]
                        isLive = real >= livenessThreshold
                        liveText = if (isLive) {
                            "活体：真人 ${"%.2f".format(real)}"
                        } else {
                            "活体：攻击 ${"%.2f".format(1f - real)}"
                        }
                        boxColor = if (isLive) Color.rgb(0, 255, 120) else Color.rgb(255, 60, 60)
                    }
                }

                // ---- 第 4 步：识别（仅活体通过时）----
                if (isLive) {
                    val aligned = normCrop(bitmap, largest.landmarks)
                    val t1 = SystemClock.elapsedRealtime()
                    val emb = recognizer?.embed(aligned)
                    recMs = (SystemClock.elapsedRealtime() - t1).toFloat()
                    if (emb != null) {
                        latestEmbedding = emb
                        val m = store.match(emb)
                        recText = when {
                            m == null -> "识别：未知（模板库为空）"
                            m.similarity >= recognitionThreshold ->
                                "识别：${m.name}（${"%.2f".format(m.similarity)}）"
                            else -> "识别：低于阈值 ${m.name} ${"%.2f".format(m.similarity)}"
                        }
                    }
                } else {
                    recText = "活体未通过 → 跳过识别"
                    latestEmbedding = null
                    recMs = 0f
                }
            }

            val canvasBmp = bitmap.copy(Bitmap.Config.ARGB_8888, true)
            val canvas = Canvas(canvasBmp)
            val scale = bitmap.width / 480f
            boxPaint.strokeWidth = 3f * scale
            kpsPaint.strokeWidth = 6f * scale
            textPaint.textSize = 26f * scale
            for (face in faces) {
                val isLargest = face === largest
                boxPaint.color = if (isLargest) boxColor else Color.rgb(0, 255, 120)
                drawFace(canvas, face, if (isLargest) boxLabel(liveText, recText) else null)
            }

            updateStats(faces.size, liveText, recText)
            mainHandler.post { imageView.setImageBitmap(canvasBmp) }
        } catch (e: Exception) {
            mainHandler.post { textStats.text = "帧处理异常：${e.message}" }
        } finally {
            proxy.close()
        }
    }

    private fun boxLabel(liveText: String, recText: String): String =
        if (recText.isEmpty()) liveText else "$liveText · $recText"

    private fun drawFace(canvas: Canvas, face: DetectedFace, label: String?) {
        val b = face.box
        canvas.drawRect(b.x1, b.y1, b.x2, b.y2, boxPaint)
        if (label != null) canvas.drawText(label, b.x1, b.y1 - 4f, textPaint)
        for (i in 0 until 5) {
            canvas.drawCircle(face.landmarks[2 * i], face.landmarks[2 * i + 1], kpsPaint.strokeWidth * 0.6f, kpsPaint)
        }
    }

    private fun updateStats(faceCount: Int, liveText: String, recText: String) {
        frameCount++
        val now = SystemClock.elapsedRealtime()
        if (lastFpsAt == 0L) lastFpsAt = now
        if (now - lastFpsAt >= 1000L) {
            fps = frameCount * 1000f / (now - lastFpsAt)
            frameCount = 0
            lastFpsAt = now
        }
        val text = buildString {
            appendLine("人脸：$faceCount  已注册：${store.size()}")
            appendLine(liveText)
            if (recText.isNotEmpty()) appendLine(recText)
            appendLine("检测 ${detMs.toInt()}ms · 活体 ${liveMs.toInt()}ms · 识别 ${recMs.toInt()}ms · FPS ${"%.1f".format(fps)}")
        }
        // 必须回到主线程改 UI，否则 requestLayout 不生效（多行会被裁掉）
        mainHandler.post { textStats.text = text }
    }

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

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }

    /** RGBA_8888 帧 → Bitmap（按 rotationDegrees 旋转为正立）。 */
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
        detector?.close()
        recognizer?.close()
        liveness?.close()
    }
}
