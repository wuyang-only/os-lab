# FaceLivenessApp — 轻量化 AI 人脸检测 / 识别 / 活体检测（Android）

《操作系统》综合实验项目：在 Android 真机上离线完成 **人脸检测 → 活体检测 → 身份识别**，
并通过真实的进程、线程、Binder IPC 与 Semaphore 机制体现操作系统核心概念。

## 当前进度

| 阶段 | 状态 |
|---|---|
| 环境搭建（Studio / SDK / JDK / Gradle / Python） | ✅ 完成 |
| 工程骨架 + 可编译 APK | ✅ 完成 |
| 前置摄像头 CameraX 预览 | ✅ 完成（ImageAnalysis + 镜像显示） |
| SCRFD 人脸检测（det_500m，解码 + NMS） | ✅ 完成（官方样图验证检出 6 人脸） |
| 活体裁剪预处理（MiniFASNet 框外扩 2.7× → 80×80） | ✅ 完成 |
| EdgeFace-XXS 识别（5点对齐 + 512维特征 + 注册/匹配） | ✅ 完成（对齐误差 7.5e-9 验证） |
| MiniFASNetV2 活体推理 | ✅ 完成（导出误差 1.7e-6；BGR 预处理经官方样例验证） |
| 三模型串联（检测→活体→识别）+ 多帧平滑 | ✅ 完成（真机跑通） |
| 双进程 Binder/AIDL + 单/双进程切换 | ✅ 真机验证（主进程 + `:ai` 两个 PID） |
| 三线程分离 + 线程池 1/2/4 + 超时/重连 | ✅ 真机验证（服务 8382→10712 自动重连） |
| Semaphore 有界在途控制 + 丢帧 + 状态展示 | ✅ 真机验证（许可/在途/已处理/丢帧） |
| 系统状态/调试面板 | ✅ 完成（对话框形式，实时刷新） |
| 五段埋点 + CSV + Perfetto / 基线数据 | ✅ 完成（docs/05） |
| 多帧平均注册 + IPC 三段拆分 | ✅ 完成（相似度 0.34→0.93；Binder 仅 1.9ms） |
| 优化对照（模型侧 + 系统侧） | ✅ 完成（docs/06：总延迟 175→109ms，FPS 6.2→10.8） |
| 收尾：release APK / PPT / 演示 | ⬜ 待做（第 8 周） |

> **优化结论**：共享内存替代 JPEG（-23ms）+ 检测输入 640→320（-43ms，召回不变）；
> 并发推理是负优化（pool 1→4 延迟涨 3 倍）；跳帧只省资源不降延迟；
> 背压策略（有界 vs 无限流）造成 16 倍延迟差距。详见 `docs/06-优化对照.md`。

> **活体预处理要点**：MiniFASNet 输入是 **BGR、[0,255] float32**（不是 RGB、不是 /255）。
> 用官方样例 `image_T1.jpg`(真人) / `image_F1.jpg`(打印攻击) 实测：BGR 两者都判对；
> RGB 会把打印攻击判成真人(0.797)，属于安全失效。详见 `tools/validate_liveness.py`。

## 环境要求（本机已装好）

| 项 | 版本 / 位置 |
|---|---|
| Android Studio | 2025.1.2.12　`D:\Android\android-studio` |
| JDK | OpenJDK 21.0.6（Studio 内置 JBR） |
| Android SDK | `D:\Android\Sdk`（platform-tools 37.0.3、platform android-36、build-tools 36.0.0） |
| Gradle | 8.14　`D:\Android\tools\gradle\gradle-8.14` |
| AGP / Kotlin | 8.13.2 / 2.4.21 |
| compileSdk / minSdk / targetSdk | 36 / 26 / 36（只打 `arm64-v8a`） |
| Python | 3.13.9 venv　`D:\Android\venvs\facelab` |

详细安装记录与还原方法见 [docs/01-环境安装记录.md](docs/01-环境安装记录.md)，
实施路线见 [docs/00-环境与实施路线.md](docs/00-环境与实施路线.md)。

## 构建

```powershell
# 命令行（推荐，脚本已处理好 JAVA_HOME）
powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Install

# 或打开 Android Studio 直接 Run
```

产物：`app\build\outputs\apk\debug\app-debug.apk`

## 自检

```powershell
powershell -ExecutionPolicy Bypass -File tools\check_env.ps1
```

## 目录

```
app/src/main/
  java/com/example/faceapp/   源码（后续按 camera/core/detector/... 拆分）
  res/                        布局与资源
  assets/models/              三个 ONNX 模型（待放入）
docs/                         实验文档
tools/                        构建、自检、模型转换脚本
```

## 模型来源

| 模型 | 仓库 | 状态 |
|---|---|---|
| SCRFD-500M-KPS | https://github.com/deepinsight/insightface | 待下载 |
| EdgeFace-XXS | https://github.com/otroshi/edgeface | 待下载 |
| MiniFASNetV2 | https://github.com/minivision-ai/Silent-Face-Anti-Spoofing | 待下载 |

三个仓库许可证不同，交付时随代码附转换脚本并在本文件标注来源与许可。

## 已知限制

- 仅支持 `arm64-v8a` 真机，模拟器不可用（无前摄、性能无参考价值）。
- 依赖从阿里云镜像拉取；离线环境需预置 Gradle 缓存。
