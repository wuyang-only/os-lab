package com.example.faceapp.engine

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.graphics.Bitmap
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SharedMemory
import android.os.SystemClock
import com.example.faceapp.core.FaceBox
import com.example.faceapp.ipc.EngineReply
import com.example.faceapp.ipc.FrameParcel
import com.example.faceapp.ipc.IFaceEngine
import com.example.faceapp.metrics.SystemStats
import com.example.faceapp.service.FaceEngineService
import java.io.ByteArrayOutputStream
import java.nio.ByteOrder
import java.util.concurrent.ExecutionException
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

/**
 * 双进程实现：通过 AIDL/Binder 把一帧送给 :ai 进程推理。
 *
 * 两种传输方式（第 7 周对照实验）：
 * - [useShm] = true：共享内存零拷贝，整帧 ARGB 直接写入（无 JPEG 编解码）；
 * - [useShm] = false：JPEG 压缩（基线，约 14 ms 编码开销）。
 *
 * 另有 2 s 调用超时 + 服务死亡后 1.5 s 自动重连。
 */
class RemoteEngine(
    context: Context,
    private val useShm: Boolean = true,
) : FaceEngine {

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
    @Volatile private var lastBindAt = 0L

    // 复用一个共享内存块（调用串行，无需池）
    private var shm: SharedMemory? = null
    private var shmBytes = 0
    private var pixelBuf = IntArray(0)

    private val conn = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, service: IBinder?) {
            val s = IFaceEngine.Stub.asInterface(service)
            stub = s
            connected = s != null
            android.util.Log.i("RemoteEngine", "onServiceConnected stub=${s != null}")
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
        val ok = runCatching {
            appContext.bindService(intent, conn, Context.BIND_AUTO_CREATE)
        }.getOrDefault(false)
        android.util.Log.i("RemoteEngine", "bindService -> $ok")
        lastBindAt = SystemClock.elapsedRealtime()
    }

    /** 兜底：若 infer 时还没拿到 stub，限流地重试绑定，避免首次回调丢失后永久不可用。 */
    private fun maybeRebind() {
        if (closed) return
        val now = SystemClock.elapsedRealtime()
        if (now - lastBindAt < 2000) return
        android.util.Log.w("RemoteEngine", "stub 为空，重试绑定")
        bind()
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
    override val modeName: String get() = "双进程(${if (useShm) "共享内存" else "JPEG"})"

    private fun acquireShm(bytes: Int): SharedMemory {
        var m = shm
        if (m == null || shmBytes != bytes) {
            runCatching { m?.close() }
            m = SharedMemory.create("frame", bytes)
            shm = m
            shmBytes = bytes
        }
        return m
    }

    override fun infer(bitmap: Bitmap, requestId: Long): EngineOutput {
        val s = stub
        if (s == null) {
            maybeRebind()
            return error(EngineReply.CODE_NOT_READY, "推理服务未连接", requestId)
        }

        val w = bitmap.width
        val h = bitmap.height
        val tEnc0 = SystemClock.elapsedRealtime()

        var jpeg = ByteArray(0)
        var memory: SharedMemory? = null
        if (useShm) {
            val need = w * h * 4
            val m = acquireShm(need)
            if (pixelBuf.size != w * h) pixelBuf = IntArray(w * h)
            bitmap.getPixels(pixelBuf, 0, w, 0, 0, w, h)
            val buf = m.mapReadWrite()
            buf.order(ByteOrder.nativeOrder())
            buf.asIntBuffer().put(pixelBuf, 0, w * h)
            SharedMemory.unmap(buf)
            memory = m
        } else {
            jpeg = ByteArrayOutputStream(64 * 1024).use { bos ->
                bitmap.compress(Bitmap.CompressFormat.JPEG, 80, bos)
                bos.toByteArray()
            }
        }
        val encodeMs = SystemClock.elapsedRealtime() - tEnc0

        val sendTime = SystemClock.elapsedRealtime()
        val frame = FrameParcel(jpeg, memory, w, h, requestId, sendTime)

        val future = callExecutor.submit<EngineReply> { s.infer(frame) }
        return try {
            val r = future.get(IPC_TIMEOUT_MS, TimeUnit.MILLISECONDS)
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
        runCatching { shm?.close() }
        shm = null
    }
}
