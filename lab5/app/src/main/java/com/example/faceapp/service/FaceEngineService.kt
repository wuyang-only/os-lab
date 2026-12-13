package com.example.faceapp.service

import android.app.Service
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.IBinder
import android.os.Process
import android.os.SharedMemory
import android.os.SystemClock
import android.util.Log
import com.example.faceapp.config.AppConfig
import com.example.faceapp.detector.ScrfdDetector
import com.example.faceapp.ipc.EngineReply
import com.example.faceapp.ipc.FaceResultParcel
import com.example.faceapp.ipc.FrameParcel
import com.example.faceapp.ipc.IFaceEngine
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.pipeline.FacePipeline
import com.example.faceapp.recognizer.EdgeFaceRecognizer
import java.nio.ByteOrder

/**
 * 独立 AI 推理服务，运行在 `:ai` 进程（android:process=":ai"）。
 * 持有三个模型与活体平滑状态，通过 Binder 与主进程通信。
 */
class FaceEngineService : Service() {

    private var pipeline: FacePipeline? = null
    private var detSize = AppConfig.DET_SIZE_DEFAULT

    override fun onCreate() {
        super.onCreate()
        try {
            detSize = getSharedPreferences(AppConfig.PREFS, MODE_PRIVATE)
                .getInt(AppConfig.KEY_DET_SIZE, AppConfig.DET_SIZE_DEFAULT)

            pipeline = FacePipeline(
                ScrfdDetector(read("models/det_500m.onnx"), detSize),
                MiniFASNetDetector(read("models/minifasnet_v2.onnx")),
                EdgeFaceRecognizer(read("models/edgeface_xxs.onnx")),
            )
            Log.i(TAG, "模型加载完成 pid=${Process.myPid()} detSize=$detSize")
        } catch (e: Exception) {
            Log.e(TAG, "模型加载失败", e)
        }
    }

    private fun read(path: String): ByteArray = assets.open(path).use { it.readBytes() }

    /** 共享内存 → Bitmap（零拷贝路径）；失败则返回 null 走 JPEG 兜底。 */
    private fun decodeShm(mem: SharedMemory, w: Int, h: Int): Bitmap? = runCatching {
        val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val buf = mem.mapReadOnly()
        buf.order(ByteOrder.nativeOrder())
        bmp.copyPixelsFromBuffer(buf)
        SharedMemory.unmap(buf)
        bmp
    }.getOrNull()

    private val binder = object : IFaceEngine.Stub() {

        override fun infer(frame: FrameParcel): EngineReply {
            val p = pipeline ?: return reply(EngineReply.CODE_NOT_READY, "模型未就绪", frame.requestId)
            val recv = SystemClock.elapsedRealtime()

            val bmp = frame.shm?.let { decodeShm(it, frame.width, frame.height) }
                ?: BitmapFactory.decodeByteArray(frame.jpeg, 0, frame.jpeg.size)
                ?: return reply(EngineReply.CODE_ERROR, "帧解码失败", frame.requestId)

            return try {
                val out = p.process(bmp, frame.requestId, recv)
                EngineReply(
                    EngineReply.CODE_OK, out.message, out.requestId, out.recvTimeMs, out.doneTimeMs, out.servicePid,
                    out.faces.map {
                        FaceResultParcel(it.box.x1, it.box.y1, it.box.x2, it.box.y2, it.box.score,
                            it.landmarks, it.liveProbs, it.embedding)
                    },
                    out.detMs, out.liveMs, out.recMs,
                )
            } finally {
                bmp.recycle()
            }
        }

        override fun getServicePid(): Int = Process.myPid()

        override fun isReady(): Boolean = pipeline != null

        override fun crashForTest() {
            Log.w(TAG, "crashForTest：服务进程自杀 pid=${Process.myPid()}")
            Process.killProcess(Process.myPid())
        }
    }

    private fun reply(code: Int, msg: String, reqId: Long) =
        EngineReply(code, msg, reqId, 0, 0, Process.myPid(), emptyList(), 0, 0, 0)

    override fun onBind(intent: Intent?): IBinder = binder

    override fun onDestroy() {
        pipeline?.close()
        pipeline = null
        super.onDestroy()
    }

    companion object {
        private const val TAG = "FaceEngineService"
    }
}
