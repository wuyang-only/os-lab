# 线程 CPU/卡顿与 IPC 超时验证（#4 / #5）

> 本文补齐 PDF 的线程调度指标（CPU 负载、P50/P95、UI 卡顿）与 IPC 逐请求记录/超时/恢复证据。
> 真机：vivo V2362A（`PD2362`，8 核 arm64），Android 14（SDK 34），测试包为 debug APK。

## 1. 线程池 1/2/4：CPU、P50/P95 与 UI 卡顿

### 1.1 方法

- 配置固定：双进程 + 共享内存 + det320 + 有界 Semaphore + 跳帧 1；
- 每组 3 次运行；起 App 后预热 6 s，再测量 15 s；
- 每次测量前 `dumpsys gfxinfo <pkg> reset`；
- `CPU%`：`top -b -n 1` 在测量窗口内多次采样（约每 2 s 一次），取 `com.example.faceapp` + `com.example.faceapp:ai` 的均值；手机 `top` 顶部显示 `800%cpu`（8 核），因此“占 8 核总算力”= 应用 CPU 之和 / 8；
- `Janky`：`dumpsys gfxinfo` 的 `Janky frames (%)`（现代统计，不是 legacy）；
- 有效分析 FPS：15 s 内新增的 `frame_trace.csv` 行数 / 实际经过时间；
- 人脸保持在前摄画面内；`frame_trace.csv` 新增的 `face_count` 列用于检查（本组三次运行的 face_count 均值均为 1.0）。

原始数据：`docs/thread_pool_runs/p{1,2,4}_r{1,2,3}_frame.csv` 和 `..._ipc.csv`；合并表：`docs/thread_pool_metrics.csv`；汇总表：`docs/thread_pool_metrics_summary.csv`。采集脚本：`tools/collect_thread_metrics.ps1`，汇总脚本：`tools/summarize_thread_metrics.py`。

### 1.2 结果

| 指标 | pool=1 | pool=2 | pool=4 |
|---|---:|---:|---:|
| 有效分析 FPS（均值） | 8.75 | 9.39 | 9.19 |
| 端到端 P50 / P95（ms） | **133 / 152** | **235 / 276** | **452 / 525** |
| 推理 P50 / P95（ms） | 91 / 108 | 183 / 218 | 399 / 469 |
| 检测 / 活体 / 识别均值（ms） | 28 / 8.2 / 14.0 | 41.9 / 11.5 / 17.1 | 43.1 / 11.6 / 17.9 |
| UI 阶段 P50 / P95（ms） | 10 / 16 | 14 / 21 | 15 / 21 |
| 应用 CPU（:ai + main，%） | 472.6 | 557.8 | 558.1 |
| 其中 :ai CPU（%） | 299.8 | 375.1 | 374.2 |
| 占 8 核总算力（%） | 59.1 | 69.7 | 69.8 |
| UI Janky 帧占比（均值） | **15.6%** | **44.5%** | **48.8%** |
| gfxinfo 95th percentile（ms） | 18.0 | 26.0 | 28.7 |
| 运行次数 | 3 | 3 | 3 |

![线程池指标](thread_pool_metrics.png)

### 1.3 结论

- pool 从 1 增到 2/4，吞吐率只提高约 5–7%（8.75→9.39/9.19 FPS），但端到端 P50 从 133 ms 恶化到 235/452 ms，P95 到 276/525 ms；
- 应用 CPU 从 472.6% 升到 558% 左右（约 +18%），Janky 帧从 15.6% 升到 44.5%/48.8%；
- 推理阶段从 91 ms 变为 183/399 ms，检测/活体/识别各自的均值也明显变大：多线程在同一 CPU 上争抢，单帧反而变慢，并且把 UI 线程拖入卡顿；
- 与 `docs/06` 早先的 73/126/294 ms 方向一致，但绝对数值有差异（本轮固定了更多配置、包含人脸识别/活体、并采集了 CPU/jank）；这正好说明“线程数越多越快”的直觉不成立，应用层任务队列与内核 CPU 调度不是同一个概念：线程池里的排队/竞争不等于获得了更多算力。

## 2. IPC 逐请求日志与超时实测

### 2.1 逐请求日志

新增 `metrics/IpcLog.kt`，每次 `infer` 写一行到：

```
/sdcard/Android/data/com.example.faceapp/files/ipc_trace.csv
```

表头：

```
req_id,send_time_ms,recv_time_ms,done_time_ms,service_pid,code,message,encode_ms,transfer_ms,service_ms,total_ms
```

- 成功行：`send→recv`、`recv→done`、`servicePid`、`code=0`、分段耗时全部有值；
- 异常行：`code=-3`（TIMEOUT）/-2（NOT_READY）/-1（ERROR），`message` 记录原因，`send_time_ms` 保留，`recv/done` 为 0；
- 调试页显示 IPC 汇总和 CSV 路径；`IPC 请求次数`包含失败尝试，`失败次数`单独统计；`清空耗时数据`会同时重置 `frame_trace.csv` 与 `ipc_trace.csv`。

完整样例：`docs/ipc_timeout_trace.csv`（包含启动未连接、正常推理、超时、恢复后的全部行）。

### 2.2 超时实测（冻结推理服务进程）

方法：debug 包用 `run-as` 以 App 自身 UID 给 `:ai` 进程发 `SIGSTOP`，冻结 5 s，等待 `Future.get(2000ms)` 超时，再 `SIGCONT` 恢复：

```powershell
$svcPid = (adb shell pidof com.example.faceapp:ai).Trim()
adb shell "run-as com.example.faceapp kill -STOP $svcPid"
# 等待 5 s 后截图 / 读 ipc_trace.csv
adb shell "run-as com.example.faceapp kill -CONT $svcPid"
```

实测日志片段（服务 PID 17200）：

```
358,557767775,0,0,17200,-3,IPC 超时（>2000ms）,9,0,0,0
...
619,557778406,557778407,557778527,17200,0,ok,16,1,120,121
```

- 冻结期间连续出现 `-3` 超时行，主界面显示 **“推理失败 / IPC 超时（>2000ms）”**；
- 解冻后恢复 `code=0, ok`，界面恢复正常活体与识别结果；
- 服务进程仍存活（PID 未变），只是被暂停；断连/重连路径此前已用「杀死推理服务」验证（PID 变化 + 1.5 s 重连）。

截图证据：`docs/截图-IPC超时.png`（冻结时）、`docs/截图-IPC恢复.png`（解冻后）。

### 2.3 模型加载失败提示

- 单进程：`LocalEngine` 构造异常在 `model-loader` 线程被捕获，主界面显示“模型加载失败：… ”；
- 双进程：`FaceEngineService.onCreate()` 捕获加载异常，保持 `pipeline=null`，Binder 返回 `CODE_NOT_READY（-2, “模型未就绪”）`；
- 主界面现在对 `out.code != 0` 统一进入错误分支，显示“推理失败 + 具体 message”（此前只显示“无人脸”）；
- 已用**临时缺模型 APK**验证：复制 debug APK，删除 `assets/models/edgeface_xxs.onnx` 并重新用 debug key 签名安装；界面显示“推理失败 / 模型未就绪”，同时 `IPC 309 次 / 失败 309`；IPC 日志为 `code=-2, message=模型未就绪, total_ms=0`。截图：`docs/截图-模型加载失败.png`。测试后已恢复完整模型 APK。

## 3. 代码改动清单（对应 #5）

| 文件 | 改动 |
|---|---|
| `app/.../metrics/IpcLog.kt` | 新增逐请求 CSV 日志，逐行 flush |
| `app/.../engine/RemoteEngine.kt` | 成功/超时/异常/未连接均写 IpcLog；错误保留服务 PID |
| `app/.../MainActivity.kt` | `out.code != 0` 时显示“推理失败 + message”；阈值从 SharedPreferences 读取；FrameStats 增加分段耗时/人脸数/错误码 |
| `app/.../metrics/FrameStats.kt` | CSV 扩展为 `req_id,total_ms,queue_ms,infer_ms,ui_ms,det_ms,live_ms,rec_ms,face_count,code` |
| `app/.../ui/DebugDialog.kt` + `dialog_debug.xml` | 阈值切换按钮、阈值显示、IPC CSV 路径、清空日志同时清 IPC |
| `app/.../config/AppConfig.kt` | 新增 `KEY_REC_THRESHOLD`，默认 0.40 |
