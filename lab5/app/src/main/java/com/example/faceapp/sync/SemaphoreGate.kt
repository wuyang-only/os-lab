package com.example.faceapp.sync

import java.util.concurrent.Semaphore
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong

/**
 * 生产者（摄像头帧）—消费者（推理）之间的**有界在途任务**控制。
 *
 * [bounded] = false 时不做限流（用于"有限流 vs 无限流"对照实验）。
 *
 * 注意（答辩必答）：这是**进程内**的线程级信号量，不是跨进程共享信号量。
 * 跨进程请求的并发由 Binder 同步调用本身串行化，不共享此 Semaphore。
 */
class SemaphoreGate(private val permits: Int, private val bounded: Boolean = true) {

    private val semaphore: Semaphore? = if (bounded) Semaphore(permits) else null

    private val inFlightCount = AtomicInteger(0)
    val inFlight: Int get() = inFlightCount.get()

    val processed = AtomicLong(0)
    val dropped = AtomicLong(0)
    /** 主动跳帧数（第 7 周跳帧策略） */
    val skipped = AtomicLong(0)

    /** 可用许可数；无限流模式返回 -1 */
    fun availablePermits(): Int = semaphore?.availablePermits() ?: -1

    /** 非阻塞获取并发额度；有界模式失败即丢帧。 */
    fun tryAcquire(): Boolean {
        val ok = semaphore?.tryAcquire() ?: true
        if (ok) inFlightCount.incrementAndGet()
        return ok
    }

    /** 必须在 finally 中调用，覆盖正常/异常/超时所有路径。 */
    fun release() {
        inFlightCount.decrementAndGet()
        semaphore?.release()
    }

    fun recordDrop() {
        dropped.incrementAndGet()
    }

    fun recordProcessed() {
        processed.incrementAndGet()
    }

    fun recordSkip() {
        skipped.incrementAndGet()
    }
}
