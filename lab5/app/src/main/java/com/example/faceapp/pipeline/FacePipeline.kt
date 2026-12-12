package com.example.faceapp.pipeline

import android.graphics.Bitmap
import android.os.Process
import android.os.SystemClock
import com.example.faceapp.core.FaceBox
import com.example.faceapp.core.LivenessSmoother
import com.example.faceapp.core.normCrop
import com.example.faceapp.core.preprocessLiveness
import com.example.faceapp.detector.ScrfdDetector
import com.example.faceapp.engine.EngineOutput
import com.example.faceapp.engine.FaceOutcome
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.recognizer.EdgeFaceRecognizer

/**
 * 三模型流水线：检测 → 取最大人脸 → 活体 →（通过才）识别。
 * 单进程与双进程共用同一实现（双进程时它运行在 :ai 服务进程里）。
 */
class FacePipeline(
    private val detector: ScrfdDetector,
    private val liveness: MiniFASNetDetector,
    private val recognizer: EdgeFaceRecognizer,
) {

    companion object {
        /** 真人概率阈值 */
        const val LIVE_THRESHOLD = 0.5f
        /** 小于该宽度的人脸不做活体/识别 */
        const val MIN_FACE_WIDTH = 40f
    }

    private val smoother = LivenessSmoother(5)

    fun process(bitmap: Bitmap, requestId: Long, recvTimeMs: Long): EngineOutput {
        val t0 = SystemClock.elapsedRealtime()
        val det = detector.detect(bitmap)
        val detMs = (SystemClock.elapsedRealtime() - t0).toInt()

        val largest = det.maxByOrNull { it.box.area }
        var liveProbs = FloatArray(0)
        var embedding = FloatArray(0)
        var liveMs = 0
        var recMs = 0

        if (largest == null) {
            smoother.reset()
        } else if (largest.box.width >= MIN_FACE_WIDTH) {
            val patch = preprocessLiveness(bitmap, largest.box.toXywh())
            val t1 = SystemClock.elapsedRealtime()
            val p = liveness.predict(patch)
            liveMs = (SystemClock.elapsedRealtime() - t1).toInt()
            liveProbs = smoother.push(p)

            if (liveProbs[MiniFASNetDetector.CLASS_REAL] >= LIVE_THRESHOLD) {
                val aligned = normCrop(bitmap, largest.landmarks)
                val t2 = SystemClock.elapsedRealtime()
                embedding = recognizer.embed(aligned)
                recMs = (SystemClock.elapsedRealtime() - t2).toInt()
            }
        }

        val faces = det.map { f ->
            val isLargest = f === largest
            FaceOutcome(
                box = FaceBox(f.box.x1, f.box.y1, f.box.x2, f.box.y2, f.box.score),
                landmarks = f.landmarks,
                liveProbs = if (isLargest) liveProbs else FloatArray(0),
                embedding = if (isLargest) embedding else FloatArray(0),
            )
        }

        return EngineOutput(
            code = 0,
            message = "ok",
            requestId = requestId,
            recvTimeMs = recvTimeMs,
            doneTimeMs = SystemClock.elapsedRealtime(),
            servicePid = Process.myPid(),
            faces = faces,
            detMs = detMs,
            liveMs = liveMs,
            recMs = recMs,
        )
    }

    fun close() {
        detector.close()
        liveness.close()
        recognizer.close()
    }
}
