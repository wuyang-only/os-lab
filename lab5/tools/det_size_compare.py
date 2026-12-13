import json, os
import numpy as np, cv2, onnxruntime as ort

ROOT = r"D:\android_AI_facial_recognition"
MODEL = os.path.join(ROOT, "app/src/main/assets/models/det_500m.onnx")
sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
INAME = sess.get_inputs()[0].name
ONAMES = [o.name for o in sess.get_outputs()]
STRIDES, NA, FMC = [8, 16, 32], 2, 3
MEAN, STD = 127.5, 128.0

def detect(img, SZ, th=0.5, nms_th=0.4):
    ih, iw = img.shape[:2]
    r = ih / iw
    if r > 1:
        nh, nw = SZ, int(SZ / r)
    else:
        nw, nh = SZ, int(SZ * r)
    scale = nh / ih
    det = np.zeros((SZ, SZ, 3), np.uint8)
    det[:nh, :nw] = cv2.resize(img, (nw, nh))
    blob = cv2.dnn.blobFromImage(det, 1.0 / STD, (SZ, SZ), (MEAN, MEAN, MEAN), swapRB=True)
    outs = sess.run(ONAMES, {INAME: blob})
    boxes, scores = [], []
    for i, s in enumerate(STRIDES):
        sc = outs[i][0] if outs[i].ndim == 3 else outs[i]
        bb = outs[i + FMC][0] if outs[i + FMC].ndim == 3 else outs[i + FMC]
        h, w = SZ // s, SZ // s
        anc = np.stack(np.mgrid[:h, :w][::-1], -1).astype(np.float32)
        anc = (anc * s).reshape(-1, 2)
        anc = np.stack([anc] * NA, 1).reshape(-1, 2)
        pos = np.where(np.ravel(sc) >= th)[0]
        sc_flat = np.ravel(sc)
        for p in pos:
            cx, cy = anc[p]
            boxes.append([(cx - bb[p, 0] * s) / scale, (cy - bb[p, 1] * s) / scale,
                          (cx + bb[p, 2] * s) / scale, (cy + bb[p, 3] * s) / scale])
            scores.append(float(sc_flat[p]))
    if not boxes:
        return np.zeros((0, 5))
    boxes = np.array(boxes); scores = np.array(scores)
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
    return np.hstack([boxes[keep], scores[keep][:, None]])

def iou(a, b):
    xx1 = max(a[0], b[0]); yy1 = max(a[1], b[1]); xx2 = min(a[2], b[2]); yy2 = min(a[3], b[3])
    w = max(0, xx2 - xx1); h = max(0, yy2 - yy1)
    inter = w * h
    aa = (a[2] - a[0]) * (a[3] - a[1]); bb = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (aa + bb - inter + 1e-9)

for name in ["t1.jpg", "image_T1.jpg"]:
    path = os.path.join(ROOT, "refs", name)
    if not os.path.exists(path):
        path = os.path.join(ROOT, "refs", "sfas", name)
    if not os.path.exists(path):
        continue
    img = cv2.imread(path)
    d640 = detect(img, 640)
    d320 = detect(img, 320)
    print(f"\n===== {name} ({img.shape[1]}x{img.shape[0]}) =====")
    print(f"det640 检出 {len(d640)} 张，平均分数 {d640[:,4].mean():.3f}" if len(d640) else "det640 检出 0")
    print(f"det320 检出 {len(d320)} 张，平均分数 {d320[:,4].mean():.3f}" if len(d320) else "det320 检出 0")
    # 以 640 为基准，看 320 是否都能匹配上（IoU>=0.5）
    if len(d640) and len(d320):
        matched = 0
        for b in d640:
            best = max(iou(b[:4], c[:4]) for c in d320)
            if best >= 0.5:
                matched += 1
        print(f"320 相对 640 的召回：{matched}/{len(d640)}，平均 IoU {np.mean([max(iou(b[:4], c[:4]) for c in d320) for b in d640]):.3f}")
