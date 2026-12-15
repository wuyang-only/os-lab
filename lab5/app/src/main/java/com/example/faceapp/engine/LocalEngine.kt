package com.example.faceapp.engine

import android.content.res.AssetManager
import android.graphics.Bitmap
import android.os.SystemClock
import com.example.faceapp.detector.ScrfdDetector
import com.example.faceapp.liveness.MiniFASNetDetector
import com.example.faceapp.pipeline.FacePipeline
import com.example.faceapp.recognizer.EdgeFaceRecognizer

/** 单进程实现：三个模型都在主应用进程内推理。 */
class LocalEngine(
    assets: AssetManager,
    private val detSize: Int = 640,
) : FaceEngine {

    private val detector = ScrfdDetector(read(assets, "models/det_500m.onnx"), detSize)
    private val liveness = MiniFASNetDetector(read(assets, "models/minifasnet_v2.onnx"))
    private val recognizer = EdgeFaceRecognizer(read(assets, "models/edgeface_xxs.onnx"))
    private val pipeline = FacePipeline(detector, liveness, recognizer)

    override val isReady: Boolean get() = true
    override val modeName: String get() = "单进程(det=$detSize)"

    override fun infer(bitmap: Bitmap, requestId: Long): EngineOutput =
        pipeline.process(bitmap, requestId, SystemClock.elapsedRealtime())

    override fun close() = pipeline.close()

    private fun read(assets: AssetManager, path: String): ByteArray =
        assets.open(path).use { it.readBytes() }
}
