# FaceLivenessApp — Android 端侧人脸检测 / 识别 / 活体检测

面向《操作系统》综合实验的 Android 应用：**前置摄像头实时完成人脸检测 → 活体检测 → 身份识别**，
三个深度学习模型全部在设备本地推理，并通过 **双进程 + Binder/AIDL + 线程池 + Semaphore 背压**
体现操作系统的进程、线程与同步机制。

- 语言：Kotlin｜推理：ONNX Runtime Mobile｜相机：CameraX
- 模型：SCRFD-500M-KPS + EdgeFace-XXS + MiniFASNetV2（均转 ONNX）
- 实测（vivo V2362A / Android 14）：**端到端 P50 91–109 ms，FPS 10–17**，全程离线

![主界面](docs/截图-最优配置.png)

## 功能

| 功能 | 说明 |
|---|---|
| 实时人脸检测 | SCRFD-500M-KPS，输出人脸框 + 5 关键点 + 置信度 |
| 活体检测 | MiniFASNetV2，区分真人 / 打印攻击 / 屏幕攻击，5 帧平滑 |
| 人脸识别 | EdgeFace-XXS，5 点对齐 + 512 维特征 + 余弦匹配，支持注册/删除 |
| 本地数据管理 | 注册信息持久化到 `files/templates.json`，重启 App 保留；点「管理」可改名、更新人脸模板、删除 |
| 双进程架构 | 主进程（采集/UI/匹配） + `:ai` 进程（三模型推理），AIDL 通信 |
| 有界并发 | Semaphore 控制"在途任务"，超限丢帧，杜绝延迟堆积 |
| 系统状态面板 | PID / IPC 次数与时延 / 信号量许可 / 在途 / 丢帧 / P50·P95 / 内存 |
| 可配置实验项 | 单/双进程、线程池 1/2/4、有界/无限流、检测输入 640/320、传输方式、跳帧 |

## 环境要求

| 项 | 要求 |
|---|---|
| 手机 | Android 8.1+（API 27+），arm64-v8a，带前置摄像头 |
| 构建 | Android Studio 2025.1+ / JDK 17+ / AGP 8.13 / Gradle 8.14 / compileSdk 36 |
| 依赖 | CameraX 1.7、ONNX Runtime Android 1.32、Coroutines 1.11 |

> 只打包 `arm64-v8a`：模拟器无法运行（无前摄、性能无参考价值）。

## 快速开始

### 方式一：直接安装（推荐给验收）

```bash
adb install dist/FaceLivenessApp-v1.0.0-release.apk
```

或把 APK 传到手机点击安装（需允许"未知来源"）。首次打开会请求摄像头权限。

### 方式二：源码构建

```bash
git clone <本仓库地址>
cd <仓库目录>
# 用 Android Studio 打开，或命令行：
./gradlew assembleDebug        # 产物 app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleRelease      # 产物 app/build/outputs/apk/release/app-release.apk（已签名）
```

> 国内网络建议保留 `settings.gradle.kts` 中的阿里云 Maven 镜像，否则拉取依赖会超时。
> 仓库内 `keystore/demo-release.jks` 是**课程演示用**签名（口令 `facelab123`），请勿用于正式发布。

## 使用说明（简版）

1. 打开 App → 授权摄像头 → 屏幕显示前摄画面（镜像）。
2. 正脸对准镜头：绿框出现，顶部显示 `活体：真人 0.9x`。
3. 输入姓名 → 点「注册」→ 提示注册成功（默认取最近 5 帧特征平均）。
4. 点「管理」→ 选择已注册的人 → 可修改姓名、用当前活体画面更新人脸模板、删除；注册信息会在重启后保留。
5. 脸移开再回来 → 显示 `识别：姓名（0.9x）`。
6. 用打印照片 / 另一块屏幕对着镜头 → 红框 + `活体：攻击`，并自动跳过识别。
7. 点「调试」→ 查看进程/IPC/信号量/耗时统计，并可切换单双进程、线程池、检测尺寸等。

完整操作与排障见 [docs/08-使用说明.md](docs/08-使用说明.md)。

## 运行配置（调试面板可切换）

| 配置 | 取值 | 默认 | 说明 |
|---|---|---|---|
| 单/双进程 | 单 / 双 | 双 | 双进程时模型在 `:ai` 进程 |
| 推理线程池 | 1 / 2 / 4 | 1 | 实测 **1 最优**，并发反而变慢 |
| 限流 | 有界 / 无限流 | 有界 | 无限流会导致延迟堆积（实测差 16 倍） |
| 检测输入 | 640 / 320 | 320 | 320 省 25ms，召回不变 |
| 传输方式 | 共享内存 / JPEG | 共享内存 | JPEG 多约 23ms 编解码开销 |
| 跳帧 | 1 / 2 | 1 | 只省 CPU，不降延迟 |

## 性能数据（同一手机、固定模型与输入尺寸）

| 配置（双进程 · pool1 · 有界） | 总延迟 P50 | P95 | 推理 P50 | FPS |
|---|---|---|---|---|
| 基线：JPEG + det640 | 175 ms | 214 ms | 139 ms | 6.2 |
| 共享内存 + det640 | 152 ms | 190 ms | 109 ms | 6.8 |
| **共享内存 + det320（默认）** | **109 ms** | **136 ms** | **73 ms** | **10.8** |
| 单进程 det320 | 117 ms | 137 ms | 71 ms | — |
| 无限流 pool4（反例） | 1823 ms | 4737 ms | 294 ms | 4.5 |

详细对照与结论见 [docs/06-优化对照.md](docs/06-优化对照.md)。

## 架构

```
主进程                                     :ai 进程
┌──────────────────────────────┐          ┌──────────────────────────┐
│ main：只更新 UI               │          │ FaceEngineService        │
│ camera-analysis：帧→Bitmap    │  Binder  │  ScrfdDetector           │
│   ↓ Semaphore.tryAcquire()    │ ───────► │  MiniFASNetDetector      │
│ infer-N：engine.infer()       │  AIDL    │  EdgeFaceRecognizer      │
│   ↓ release() in finally      │ ◄─────── │  + LivenessSmoother      │
│ ipc-call：2s 超时控制          │ 共享内存  │                          │
└──────────────────────────────┘          └──────────────────────────┘
```

- AIDL 接口：`app/src/main/aidl/.../IFaceEngine.aidl`
- 传输：`SharedMemory` 传整帧 ARGB（零拷贝），JPEG 作为对照/兜底
- 故障恢复：`onServiceDisconnected` + `linkToDeath`，1.5 s 自动重连

## 模型来源与许可

| 模型 | 来源 | 用途 | 许可 |
|---|---|---|---|
| det_500m.onnx（SCRFD-500M-KPS） | [insightface](https://github.com/deepinsight/insightface) | 检测 + 5 关键点 | 模型仅限**非商用研究** |
| edgeface_xxs.onnx | [EdgeFace](https://github.com/otroshi/edgeface) | 512 维人脸特征 | 见上游 LICENSE |
| minifasnet_v2.onnx | [Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing) | 活体分类 | Apache-2.0 |

三个模型均由 `tools/` 下的脚本从官方权重转换而来（`export_edgeface.py` / `export_minifas.py`），
仓库同时提供模型与转换脚本，便于复现。**本项目仅用于课程学习，禁止商用。**

## 目录结构

```
app/src/main/
  aidl/             IFaceEngine.aidl
  java/com/example/faceapp/
    camera 能力由 MainActivity 承担（采集/投递/绘制）
    core/           Types、FaceMath、ImageOps（活体裁剪）、NormCrop（5点对齐）、TemplateStore
    detector/       ScrfdDetector
    liveness/       MiniFASNetDetector
    recognizer/     EdgeFaceRecognizer
    pipeline/       FacePipeline（三模型串联）
    engine/         FaceEngine 接口 + LocalEngine / RemoteEngine
    service/        FaceEngineService（:ai 进程）
    sync/           SemaphoreGate
    metrics/        SystemStats、FrameStats（P50/P95 + CSV）
    ui/             DebugDialog
    config/         AppConfig
  assets/models/    三个 ONNX 模型
tools/              模型转换、golden 数据、CSV 统计、精度对比脚本
docs/               路线、环境、调研、OS 设计、调试记录、基线、优化、验收、使用说明
dist/               可安装 APK
```

## 已知限制

1. **活体误判**：脸贴镜头过近（占画面 >60%）时，外扩 2.7 倍裁剪越界，可能被判为"攻击"。
2. **单帧注册抖动**：已用 5 帧平均缓解，但极端姿态/光照下相似度仍会波动（0.3–0.9）。
3. **模板本地保存**：注册信息保存在应用私有目录 `files/templates.json`，重启 App 自动恢复；卸载 App 或清除应用数据会丢失。当前只保存姓名和 512 维特征（不保存照片），不做云端同步/加密。
4. **检测输入 320**：`det_500m.onnx` 输出维度按 640 静态导出，喂 320 时 ORT 会打 shape 警告（结果正确）。
5. **仅 arm64**：无 x86 支持，模拟器不可用。
6. **性能数据**来自单台中端以上机型，换机型需重新标定。

## 文档

| 文档 | 内容 |
|---|---|
| [00-环境与实施路线](docs/00-环境与实施路线.md) | 8 周路线与验收要点 |
| [01-环境安装记录](docs/01-环境安装记录.md) | 本机环境、还原方法 |
| [02-同类开源项目调研](docs/02-同类开源项目调研.md) | GitHub 同类项目对比 |
| [03-操作系统机制设计](docs/03-操作系统机制设计.md) | 进程/线程/Binder/Semaphore 设计 + 答辩要点 |
| [04-调试记录](docs/04-调试记录.md) | 真机调试过程与修复的问题 |
| [05-基线数据与IO事件链](docs/05-基线数据与IO事件链.md) | 五段埋点、基线、Perfetto |
| [06-优化对照](docs/06-优化对照.md) | 模型侧/系统侧优化实验 |
| [07-验收对照表](docs/07-验收对照表.md) | 逐条对照实验要求 |
| [08-使用说明](docs/08-使用说明.md) | 完整操作手册与排障 |
| [09-PPT大纲](docs/09-PPT大纲.md) | 汇报 15–20 页大纲 |
| [10-精度评测与阈值标定](docs/10-精度评测与阈值标定.md) | 同一教学测试集：检测、识别 FAR/FRR、活体分类与阈值 0.40 依据 |
| [11-线程CPU卡顿与IPC超时验证](docs/11-线程CPU卡顿与IPC超时验证.md) | pool 1/2/4 的 CPU/P50/P95/Jank；IPC 逐请求日志与超时实测 |
| [实验汇报.pptx](docs/实验汇报.pptx) | 汇报用 PPT（19 页，4 处现场截图留白并附操作说明） |

## 许可证

代码采用 MIT 许可；**模型权重来自上游，遵循各自许可（多为非商用研究用途）**。
本项目为课程作业，不对模型的商用可用性作任何保证。
