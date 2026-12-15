import os, ssl, time, urllib.request
import numpy as np, cv2, onnxruntime as ort

ROOT = r"D:\android_AI_facial_recognition"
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

# ---------- SCRFD 检测（复用第2周的解码） ----------
det_sess = ort.InferenceSession(os.path.join(ROOT, "app/src/main/assets/models/det_500m.onnx"), providers=["CPUExecutionProvider"])
DET_IN = det_sess.get_inputs()[0].name
DET_OUT = [o.name for o in det_sess.get_outputs()]
STRIDES, NA, FMC, SZ, MEAN, STD = [8, 16, 32], 2, 3, 640, 127.5, 128.0

def scrfd_detect(img, th=0.5, nms_th=0.4):
    ih, iw = img.shape[:2]
    im_ratio = ih / iw
    if im_ratio > 1:
        nh, nw = SZ, int(SZ / im_ratio)
    else:
        nw, nh = SZ, int(SZ * im_ratio)
    scale = nh / ih
    det = np.zeros((SZ, SZ, 3), np.uint8)
    det[:nh, :nw] = cv2.resize(img, (nw, nh))
    blob = cv2.dnn.blobFromImage(det, 1.0 / STD, (SZ, SZ), (MEAN, MEAN, MEAN), swapRB=True)
    outs = det_sess.run(DET_OUT, {DET_IN: blob})
    boxes, scores = [], []
    for i, s in enumerate(STRIDES):
        sc = outs[i][0] if outs[i].ndim == 3 else outs[i]
        bb = outs[i + FMC][0] if outs[i + FMC].ndim == 3 else outs[i + FMC]
        hh, ww = SZ // s, SZ // s
        anc = np.stack(np.mgrid[:hh, :ww][::-1], -1).astype(np.float32)
        anc = (anc * s).reshape(-1, 2)
        anc = np.stack([anc] * NA, 1).reshape(-1, 2)
        pos = np.where(sc >= th)[0]
        for p in pos:
            cx, cy = anc[p]
            boxes.append([(cx - bb[p, 0] * s) / scale, (cy - bb[p, 1] * s) / scale,
                          (cx + bb[p, 2] * s) / scale, (cy + bb[p, 3] * s) / scale])
            scores.append(sc[p])
    if not boxes: return None
    boxes = np.asarray(boxes, dtype=np.float32).reshape(-1, 4)
    scores = np.asarray(scores, dtype=np.float32).ravel()
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]; keep.append(i)
        rest = order[1:]
        if rest.size == 0: break
        xx1 = np.maximum(boxes[i, 0], boxes[rest, 0]); yy1 = np.maximum(boxes[i, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[i, 2], boxes[rest, 2]); yy2 = np.minimum(boxes[i, 3], boxes[rest, 3])
        w = np.maximum(0, xx2 - xx1 + 1); h = np.maximum(0, yy2 - yy1 + 1)
        inter = w * h
        a_i = (boxes[i, 2] - boxes[i, 0] + 1) * (boxes[i, 3] - boxes[i, 1] + 1)
        a_r = (boxes[rest, 2] - boxes[rest, 0] + 1) * (boxes[rest, 3] - boxes[rest, 1] + 1)
        ovr = inter / (a_i + a_r - inter)
        order = rest[ovr <= nms_th]
    return np.asarray(boxes[keep[0]], dtype=np.float32).ravel()[:4]

def get_new_box(sw, sh, bbox, scale):
    x, y, bw, bh = bbox
    scale = min((sh - 1) / bh, min((sw - 1) / bw, scale))
    nw, nh = bw * scale, bh * scale
    cx, cy = bw / 2 + x, bh / 2 + y
    x1, y1, x2, y2 = cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2
    if x1 < 0: x2 -= x1; x1 = 0
    if y1 < 0: y2 -= y1; y1 = 0
    if x2 > sw - 1: x1 -= x2 - sw + 1; x2 = sw - 1
    if y2 > sh - 1: y1 -= y2 - sh + 1; y2 = sh - 1
    return int(x1), int(y1), int(x2), int(y2)

liveness = ort.InferenceSession(os.path.join(ROOT, "app/src/main/assets/models/minifasnet_v2.onnx"), providers=["CPUExecutionProvider"])
LNAME = liveness.get_inputs()[0].name

def predict(patch_bgr, channel_order):
    img = patch_bgr if channel_order == "BGR" else cv2.cvtColor(patch_bgr, cv2.COLOR_BGR2RGB)
    inp = img.transpose(2, 0, 1)[None].astype(np.float32)  # [0,255]
    logits = liveness.run(None, {LNAME: inp})[0][0]
    p = np.exp(logits - logits.max()); p /= p.sum()
    return p

# ---------- 官方样例：T1=真人, F1=打印攻击 ----------
base = "https://raw.githubusercontent.com/minivision-ai/Silent-Face-Anti-Spoofing/master/images/sample"
for name, expect in [("image_T1.jpg", "真人(1)"), ("image_F1.jpg", "假脸(0/2)")]:
    path = os.path.join(ROOT, "refs", "sfas", name)
    if not os.path.exists(path):
        try:
            open(path, "wb").write(get(f"{base}/{name}"))
        except Exception as e:
            print(f"{name} 下载失败: {e}")
            continue
    img = cv2.imread(path)
    box = scrfd_detect(img)
    if box is None:
        print(f"{name}: 未检出人脸")
        continue
    xywh = [box[0], box[1], box[2] - box[0], box[3] - box[1]]
    x1, y1, x2, y2 = get_new_box(img.shape[1], img.shape[0], xywh, 2.7)
    patch = cv2.resize(img[y1:y2 + 1, x1:x2 + 1], (80, 80))
    print(f"\n{name}  期望={expect}  bbox={np.round(xywh,0)}")
    for order in ("BGR", "RGB"):
        p = predict(patch, order)
        print(f"   {order}: probs={np.round(p,3)}  argmax={int(p.argmax())}")
