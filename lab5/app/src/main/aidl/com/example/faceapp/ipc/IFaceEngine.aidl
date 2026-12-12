package com.example.faceapp.ipc;

import com.example.faceapp.ipc.FrameParcel;
import com.example.faceapp.ipc.EngineReply;

/**
 * AI 推理服务的 Binder 接口。
 * 主进程（摄像头/UI）与 :ai 进程通过 AIDL 交换请求与结果。
 */
interface IFaceEngine {
    /** 提交一帧（JPEG）并同步返回检测/活体/特征结果 */
    EngineReply infer(in FrameParcel frame);

    /** 服务所在进程的 PID */
    int getServicePid();

    /** 模型是否加载完成 */
    boolean isReady();

    /** 仅用于实验：让服务进程自杀，验证断连/重连 */
    void crashForTest();
}
