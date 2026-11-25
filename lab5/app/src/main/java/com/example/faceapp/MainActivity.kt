package com.example.faceapp

import android.os.Build
import android.os.Bundle
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity

/**
 * 环境自检页：验证工程能编译、安装、运行，并读取设备与模型信息。
 * 第 1 周把这里替换成 CameraX 预览页。
 */
class MainActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val modelCount = runCatching { assets.list("models")?.size ?: 0 }.getOrDefault(0)

        findViewById<TextView>(R.id.textInfo).text = buildString {
            appendLine("✅ 工程构建成功，环境可用")
            appendLine()
            appendLine("设备：${Build.MANUFACTURER} ${Build.MODEL}")
            appendLine("系统：Android ${Build.VERSION.RELEASE}（API ${Build.VERSION.SDK_INT}）")
            appendLine("ABI：${Build.SUPPORTED_ABIS.joinToString(", ")}")
            appendLine("assets/models 中模型文件：$modelCount 个")
            appendLine()
            appendLine("下一步：CameraX 前置预览 + ImageAnalysis")
        }
    }
}
