import numpy as np
import torch
import torch.nn as nn
import timm

CKPT = r"D:\android_AI_facial_recognition\refs\edgeface\edgeface_xxs.pt"
OUT  = r"D:\android_AI_facial_recognition\app\src\main\assets\models\edgeface_xxs.onnx"

# 权重来源（EdgeFace 官方仓库，非商用研究许可）：
#   https://github.com/otroshi/edgeface/blob/main/checkpoints/edgeface_xxs.pt
# 若 CKPT 不存在，可从这里下载后放到上述路径。

# ---- 模型定义（与 edgeface backbones/timmfr.py 的 TimmFRWrapperV2 一致）----
class TimmFRWrapperV2(nn.Module):
    def __init__(self, model_name="edgenext_xx_small", featdim=512, batchnorm=False):
        super().__init__()
        self.model = timm.create_model(model_name)
        self.model.reset_classifier(featdim)
    def forward(self, x):
        return self.model(x)

print("timm:", timm.__version__)
model = TimmFRWrapperV2("edgenext_xx_small", 512)

sd = torch.load(CKPT, map_location="cpu")
missing, unexpected = model.load_state_dict(sd)
print("missing:", missing)
print("unexpected:", unexpected)
model.eval()

x = torch.randn(1, 3, 112, 112)
with torch.no_grad():
    ref = model(x).numpy()
print("torch out shape:", ref.shape)

torch.onnx.export(
    model, x, OUT,
    opset_version=13,
    input_names=["input"],
    output_names=["embedding"],
    dynamic_axes={"input": {0: "batch"}, "embedding": {0: "batch"}},
    dynamo=False,
)
print("exported:", OUT)

# ---- 校验：.pt vs .onnx ----
import onnxruntime as ort
sess = ort.InferenceSession(OUT, providers=["CPUExecutionProvider"])
iname = sess.get_inputs()[0].name
onnx_out = sess.run(None, {iname: x.numpy()})[0]
print("onnx out shape:", onnx_out.shape)

r = ref.ravel(); o = onnx_out.ravel()
cos = float(np.dot(r, o) / (np.linalg.norm(r) * np.linalg.norm(o) + 1e-9))
print("cosine similarity (应 > 0.9999):", cos)

# 打印输入元信息，供 Android 端核对
print("input:", sess.get_inputs()[0].name, sess.get_inputs()[0].shape)
print("output:", sess.get_outputs()[0].name, sess.get_outputs()[0].shape)
