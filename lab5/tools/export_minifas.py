import os, ssl, time, urllib.request, json
import numpy as np
import torch
import cv2
import onnxruntime as ort

CTX = ssl.create_default_context()
HDR = {"User-Agent": "Mozilla/5.0"}

def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=60, context=CTX) as r:
                return r.read()
        except Exception as e:
            last = e; time.sleep(2 + i * 2)
    raise last

ROOT = r"D:\android_AI_facial_recognition"
REF = os.path.join(ROOT, "refs", "sfas")
PTH = os.path.join(REF, "2.7_80x80_MiniFASNetV2.pth")

# 1) 下载权重
if not os.path.exists(PTH) or os.path.getsize(PTH) < 100000:
    url = "https://raw.githubusercontent.com/minivision-ai/Silent-Face-Anti-Spoofing/master/resources/anti_spoof_models/2.7_80x80_MiniFASNetV2.pth"
    data = get(url)
    open(PTH, "wb").write(data)
print("pth:", PTH, os.path.getsize(PTH), "bytes")

# 2) 构建模型（80x80 -> conv6_kernel=(5,5), embedding=128）
import sys
sys.path.insert(0, REF)
from src__model_lib__MiniFASNet import MiniFASNetV2  # 已扁平化的文件名

model = MiniFASNetV2(conv6_kernel=(5, 5))
sd = torch.load(PTH, map_location="cpu", weights_only=True)
try:
    model.load_state_dict(sd)
except Exception:
    # 可能带 module. 前缀
    from collections import OrderedDict
    new = OrderedDict()
    for k, v in sd.items():
        new[k[7:] if k.startswith("module.") else k] = v
    model.load_state_dict(new)
model.eval()
print("model loaded")

# 3) 导出 ONNX
OUT = os.path.join(ROOT, "app", "src", "main", "assets", "models", "minifasnet_v2.onnx")
x = torch.randn(1, 3, 80, 80)
with torch.no_grad():
    ref = model(x).numpy()
torch.onnx.export(model, x, OUT, opset_version=13, input_names=["input"],
                  output_names=["logits"], dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
                  dynamo=False)
print("exported:", OUT, os.path.getsize(OUT), "bytes")

# 4) 校验 ONNX vs PyTorch
sess = ort.InferenceSession(OUT, providers=["CPUExecutionProvider"])
iname = sess.get_inputs()[0].name
onnx_out = sess.run(None, {iname: x.numpy()})[0]
print("torch out:", ref, "\nonnx  out:", onnx_out)
print("max abs diff:", np.abs(ref - onnx_out).max())

# 5) 语义校验：用真实人脸做一次参考推理（SFAS 原始预处理）
golden = json.load(open(os.path.join(ROOT, "docs", "golden_t1.json"), encoding="utf-8"))
img = cv2.imread(golden["image"])
b = golden["detections"][0]["box"]
xywh = [b[0], b[1], b[2] - b[0], b[3] - b[1]]

def get_new_box(src_w, src_h, bbox, scale):
    x, y, box_w, box_h = bbox
    scale = min((src_h - 1) / box_h, min((src_w - 1) / box_w, scale))
    new_w, new_h = box_w * scale, box_h * scale
    cx, cy = box_w / 2 + x, box_h / 2 + y
    x1, y1 = cx - new_w / 2, cy - new_h / 2
    x2, y2 = cx + new_w / 2, cy + new_h / 2
    if x1 < 0: x2 -= x1; x1 = 0
    if y1 < 0: y2 -= y1; y1 = 0
    if x2 > src_w - 1: x1 -= x2 - src_w + 1; x2 = src_w - 1
    if y2 > src_h - 1: y1 -= y2 - src_h + 1; y2 = src_h - 1
    return int(x1), int(y1), int(x2), int(y2)

x1, y1, x2, y2 = get_new_box(img.shape[1], img.shape[0], xywh, 2.7)
patch = cv2.resize(img[y1:y2 + 1, x1:x2 + 1], (80, 80))
inp = torch.from_numpy(patch.transpose(2, 0, 1)).float().unsqueeze(0).numpy()  # SFAS ToTensor: BGR, [0,255]

with torch.no_grad():
    logits_t = model(torch.from_numpy(inp)).numpy()[0]
probs_t = np.exp(logits_t - logits_t.max()); probs_t /= probs_t.sum()
logits_o = sess.run(None, {iname: inp})[0][0]
probs_o = np.exp(logits_o - logits_o.max()); probs_o /= probs_o.sum()

print("\n真实人脸样例 probs(Torch):", np.round(probs_t, 4), "-> class", int(probs_t.argmax()))
print("真实人脸样例 probs(ONNX) :", np.round(probs_o, 4), "-> class", int(probs_o.argmax()))
print("(class: 0=打印攻击 1=真人 2=屏幕攻击)")

json.dump({"image": golden["image"], "crop_box": [x1, y1, x2, y2],
           "probs_torch": probs_t.tolist(), "probs_onnx": probs_o.tolist()},
          open(os.path.join(ROOT, "docs", "golden_liveness.json"), "w"), indent=2)
print("golden_liveness.json saved")
