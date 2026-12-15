# 操作系统实验：Git/Linux、Makefile、进程与区块链

本仓库用于《操作系统》实验一（Git 与 Linux 操作基础）、实验二（编译原理基础与文本编辑器）、实验三（进程管理与进程同步）、实验四（简单区块链实现）以及综合实验五（Android 端侧轻量化 AI 人脸检测 / 识别 / 活体检测）的练习与过程记录。

## 实验环境

| 项目 | 说明 |
| --- | --- |
| 操作系统 | Windows 10 (x64) |
| Git 版本 | 2.56.0.windows.4 |
| 代码托管平台 | GitHub |
| 终端 | Git Bash / PowerShell |

## 仓库结构

```
os-lab/
├── README.md            # 仓库说明
├── hello.c              # 示例 C 程序
├── test.sh              # 第一个 Shell 脚本
├── .gitignore           # 忽略规则
├── docs/
│   ├── lab1-git.md      # 任务 1 步骤记录
│   ├── lab1-linux.md    # 任务 2 步骤记录
│   ├── lab2-makefile.md # 实验二步骤记录
│   ├── lab3-process.md  # 实验三步骤记录
│   └── lab4-blockchain.md # 实验四步骤记录
├── lab2/
│   └── my_project/      # Makefile 示例工程
│       ├── Makefile
│       └── src/
├── lab3/                # 进程管理与同步示例
│   ├── Makefile
│   ├── task1_process/
│   ├── task2_socket/
│   ├── task3_thread/
│   ├── task4_sched/
│   ├── task5_semaphore/
│   ├── task6_monitor/
│   └── task7_dining/
└── lab4/
    └── simple_blockchain.py   # 简单区块链
└── lab5/                      # 综合实验：Android 端侧人脸分析
    ├── app/                   # Android 工程（Kotlin）
    ├── dist/                  # release APK v1.0.0
    ├── docs/                  # 实验文档与汇报 PPT
    └── tools/                 # 模型转换 / 数据统计脚本
```

## 任务 1 完成情况

- [x] 安装并配置 Git（user.name / user.email）
- [x] 生成 SSH Key 并添加到 GitHub
- [x] 创建本地仓库并与 GitHub 远程仓库关联
- [x] 本地代码与托管平台代码同步（add / commit / push / clone / pull）
- [x] Git 分支管理（创建、切换、修改、合并、删除分支）

## 任务 2 完成情况（Linux 操作基础）

- [x] 在根目录创建 `/test3` 及子目录 `AA`、`BB`，创建空文件 `file.txt`
- [x] 复制 `/etc/binfmt.d`、移动并重命名为 `tab`
- [x] 使用 `cat` 与 `vim` 查看文件内容
- [x] 在 `/etc` 下查找包含 `sys` 的文件并显示前 5 个
- [x] 删除目录 `AA` 和 `BB`
- [x] 更换 Ubuntu 20.04 为阿里云镜像源并 `apt update && apt upgrade`
- [x] 编写奇偶数判别 Shell 脚本

详见 [docs/lab1-linux.md](docs/lab1-linux.md)。

## 实验二完成情况（Makefile 与文本编辑器）

- [x] 创建 `my_project` 工程结构（`src/main.c`、`utils.c`、`utils.h`）
- [x] 编写 Makefile（变量、目标、依赖、TAB 缩进命令、`$@`/`$^`/`$<` 自动变量）
- [x] `make` 编译并运行，输出 `Hello, World!` 与 `Welcome, Student!`
- [x] 用 vim 修改 `utils.c` 后 `make`，验证只重编改动文件
- [x] 新增 `extra.c`/`extra.h` 并加入 Makefile 的 `SRCS`，重新编译运行
- [x] 验证预处理、编译、汇编、链接四个阶段
- [x] `make clean` 清理目标文件与可执行文件

详见 [docs/lab2-makefile.md](docs/lab2-makefile.md)，工程见 `lab2/my_project`。

## 实验三完成情况（进程管理与进程同步）

- [x] 任务 1：`fork()` 创建子进程，父子进程输出各自 PID
- [x] 任务 2：TCP Socket 服务器/客户端通信（8080 端口）
- [x] 任务 3：`pthread_create()` 创建多个线程
- [x] 任务 4：FCFS 与时间片轮转（RR）CPU 调度模拟
- [x] 任务 5：信号量解决生产者-消费者问题
- [x] 任务 6：互斥锁 + 条件变量模拟管程解决生产者-消费者问题
- [x] 任务 7：哲学家就餐问题，通过改变加锁顺序避免死锁

详见 [docs/lab3-process.md](docs/lab3-process.md)，代码见 `lab3/`（进入目录执行 `make`）。

## 实验四完成情况（简单区块链）

- [x] 定义 Block 类（index、timestamp、data、previous_hash、hash）
- [x] 用 SHA-256 计算区块哈希，哈希链逐块相连
- [x] Blockchain 类实现建块、追加、打印与完整性校验
- [x] 区块数据写入 `blockchain.txt`，启动时从文件恢复整条链
- [x] 篡改区块数据后校验失败，验证哈希链的防篡改特性

详见 [docs/lab4-blockchain.md](docs/lab4-blockchain.md)，代码见 `lab4/simple_blockchain.py`。

## 综合实验（实验五）：Android 端侧人脸检测 / 识别 / 活体检测

在 `lab5/` 目录下，基于 Android + ONNX Runtime 实现前摄实时：

- **人脸检测**：SCRFD-500M-KPS（解码 + NMS + 5 关键点）
- **人脸识别**：EdgeFace-XXS（5 点对齐 + 512 维特征 + 余弦匹配，注册 / 删除）
- **活体检测**：MiniFASNetV2（3 类分类 + 5 帧平滑）
- **操作系统机制**：双进程 `:ai` + AIDL/Binder、四类线程、线程池 1/2/4 对照、Semaphore 有界背压与丢帧
- **可观测性**：五段埋点 + CSV + Perfetto、系统调试面板
- **优化对照**：共享内存替代 JPEG、检测输入 640→320（端到端 P50 175→109 ms，FPS 6.2→10.8）

安装包：`lab5/dist/FaceLivenessApp-v1.0.0-release.apk`（已签名，arm64，Android 8.1+）
使用说明：`lab5/docs/08-使用说明.md`；验收对照：`lab5/docs/07-验收对照表.md`；
汇报 PPT：`lab5/docs/实验汇报.pptx`；总说明：`lab5/README.md`。

> 模型许可：SCRFD / EdgeFace 为非商用研究许可，MiniFASNet 为 Apache-2.0；本仓库仅用于课程学习。

## 常用命令

```bash
git status                 # 查看工作区状态
git add .                  # 添加改动到暂存区
git commit -m "message"    # 提交到本地仓库
git push origin main       # 推送到远程仓库
git pull origin main       # 拉取远程更新
git branch -a              # 查看所有分支
git log --oneline --graph  # 图形化查看提交历史
```

## 同步验证（克隆端）

本段由 git clone 得到的副本修改并推送，用于验证本地与远程仓库的双向同步。
