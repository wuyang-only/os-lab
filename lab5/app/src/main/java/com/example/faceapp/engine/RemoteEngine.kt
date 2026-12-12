package com.example.faceapp.engine

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.graphics.Bitmap
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SystemClock
import com.example.faceapp.core.FaceBox
import com.example.faceapp.ipc.EngineReply
import com.example.faceapp.ipc.FrameParcel
import com.example.faceapp.ipc.IFaceEngine
import com.example.faceapp.metrics.SystemStats
import com.example.faceapp.service.FaceEngineService
import java.io.ByteArrayOutputStream
import java.util.concurrent.ExecutionException
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

/**
 * 双进程实现：通过 AIDL/Binder 把一帧送给 :ai 进程推理。
 *
 * - 传输用 JPEG（约 40–60KB），避免 Binder 1MB 事务上限；
 * - 调用带 2s 超时；
 * - 服务死亡（onServiceDisconnected / linkToDeath）后自动延迟重连。
 */
class RemoteEngine(context: Context) : FaceEngine {

    companion object {
        private const val IPC_TIMEOUT_MS = 2000L
        private const val RECONNECT_DELAY_MS = 1500L
    }

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())
    private val callExecutor = Executors.newSingleThreadExecutor { r -> Thread(r, "ipc-call") }

    @Volatile private var stub: IFaceEngine? = null
    @Volatile private var connected = false
    @Volatile private var closed = false

    private val conn = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, service: IBinder?) {
            val s = IFaceEngine.Stub.asInterface(service)
            stub = s
            connected = s != null
            SystemStats.serviceConnected = connected
            SystemStats.servicePid = runCatching { s?.servicePid ?: -1 }.getOrDefault(-1)
            runCatching { service?.linkToDeath({ onServiceDied() }, 0) }
        }

        override fun onServiceDisconnected(name: ComponentName?) = onServiceDied()
        override fun onBindingDied(name: ComponentName?) = onServiceDied()
    }

    init {
        bind()
    }

    private fun bind() {
        if (closed) return
        val intent = Intent(appContext, FaceEngineService::class.java)
        runCatching { appContext.bindService(intent, conn, Context.BIND_AUTO_CREATE) }
    }

    private fun unbindQuietly() {
        runCatching { appContext.unbindService(conn) }
    }

    private fun onServiceDied() {
        connected = false
        stub = null
        SystemStats.serviceConnected = false
        SystemStats.lastError = "推理服务断开，正在重连…"
        SystemStats.recordIpcError()
        if (!closed) {
            mainHandler.postDelayed({
                if (!connected && !closed) {
                    unbindQuietly()
                    bind()
                }
            }, RECONNECT_DELAY_MS)
        }
    }

    override val isReady: Boolean get() = connected
    override val modeName: String get() = "双进程"

    override fun infer(bitmap: Bitmap, requestId: Long): EngineOutput {
        val s = stub ?: return error(EngineReply.CODE_NOT_READY, "推理服务未连接", requestId)

        val tEnc0 = SystemClock.elapsedRealtime()
        val jpeg = ByteArrayOutputStream(64 * 1024).use { bos ->
            bitmap.compress(Bitmap.CompressFormat.JPEG, 80, bos)
            bos.toByteArray()
        }
        val encodeMs = SystemClock.elapsedRealtime() - tEnc0
        val sendTime = SystemClock.elapsedRealtime()
        val frame = FrameParcel(jpeg, bitmap.width, bitmap.height, requestId, sendTime)

        val future = callExecutor.submit<EngineReply> { s.infer(frame) }
        return try {
            val r = future.get(IPC_TIMEOUT_MS, TimeUnit.MILLISECONDS)
            // 分段：编码（主进程）/ 传输 send→recv / 服务 recv→done（含解码+推理）
            val transfer = (r.recvTimeMs - sendTime).coerceAtLeast(0)
            val service = (r.doneTimeMs - r.recvTimeMs).coerceAtLeast(0)
            SystemStats.recordIpc(r.doneTimeMs - sendTime, transfer, service, encodeMs)
            EngineOutput(
                code = r.code,
                message = r.message,
                requestId = r.requestId,
                recvTimeMs = r.recvTimeMs,
                doneTimeMs = r.doneTimeMs,
                servicePid = r.servicePid,
                faces = r.faces.map {
                    FaceOutcome(FaceBox(it.x1, it.y1, it.x2, it.y2, it.score), it.landmarks, it.liveProbs, it.embedding)
                },
                detMs = r.detMs,
                liveMs = r.liveMs,
                recMs = r.recMs,
            )
        } catch (e: TimeoutException) {
            future.cancel(true)
            SystemStats.recordIpcError()
            error(EngineReply.CODE_TIMEOUT, "IPC 超时（>${IPC_TIMEOUT_MS}ms）", requestId)
        } catch (e: ExecutionException) {
            SystemStats.recordIpcError()
            error(EngineReply.CODE_ERROR, "服务异常：${e.cause?.javaClass?.simpleName ?: "unknown"}", requestId)
        } catch (e: Exception) {
            SystemStats.recordIpcError()
            error(EngineReply.CODE_ERROR, "IPC 失败：${e.message}", requestId)
        }
    }

    private fun error(code: Int, msg: String, reqId: Long) = EngineOutput(
        code = code, message = msg, requestId = reqId,
        recvTimeMs = 0, doneTimeMs = 0, servicePid = -1,
        faces = emptyList(), detMs = 0, liveMs = 0, recMs = 0,
    )

    override fun close() {
        closed = true
        unbindQuietly()
        callExecutor.shutdown()
    }
}
