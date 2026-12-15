import json, ssl, time, urllib.request, os
import numpy as np, cv2, onnxruntime as ort

CTX = ssl.create_default_context()
HDR = {"User-Agent": "Mozilla/5.0"}

def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=40, context=CTX) as r:
                return r.read()
        except Exception as e:
            time.sleep(2 + i * 2)
    raise RuntimeError("download failed")

# 1) 样例图
img_path = r"D:\android_AI_facial_recognition\refs\t1.jpg"
if not os.path.exists(img_path):
    data = get("https://raw.githubusercontent.com/deepinsight/insightface/master/python-package/insightface/data/images/t1.jpg")
    open(img_path, "wb").write(data)
    print("downloaded t1.jpg", len(data))

img = cv2.imread(img_path)
print("img shape:", img.shape)

# 2) 参考解码（逐行对齐 insightface model_zoo/scrfd.py）
MODEL = r"D:\android_AI_facial_recognition\app\src\main\assets\models\det_500m.onnx"
sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
iname = sess.get_inputs()[0].name
onames = [o.name for o in sess.get_outputs()]
print("input:", iname, "outputs:", onames)

fmc = 3
strides = [8, 16, 32]
num_anchors = 2
use_kps = True
INPUT = 640
MEAN, STD = 127.5, 128.0

def distance2bbox(points, distance):
    x1 = points[:, 0] - distance[:, 0]
    y1 = points[:, 1] - distance[:, 1]
    x2 = points[:, 0] + distance[:, 2]
    y2 = points[:, 1] + distance[:, 3]
    return np.stack([x1, y1, x2, y2], axis=-1)

def distance2kps(points, distance):
    preds = []
    for i in range(0, distance.shape[1], 2):
        px = points[:, i % 2] + distance[:, i]
        py = points[:, i % 2 + 1] + distance[:, i + 1]
        preds.append(px); preds.append(py)
    return np.stack(preds, axis=-1)

def nms(dets, thresh):
    x1, y1, x2, y2, scores = dets[:, 0], dets[:, 1], dets[:, 2], dets[:, 3], dets[:, 4]
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = np.argsort(-scores, kind="stable")
    keep = []
    while order.size > 0:
        i = order[0]; keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1 + 1); h = np.maximum(0.0, yy2 - yy1 + 1)
        inter = w * h
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        order = order[np.where(ovr <= thresh)[0] + 1]
    return keep

def detect(img, det_thresh=0.5, nms_thresh=0.4):
    ih, iw = img.shape[:2]
    im_ratio = ih / iw
    model_ratio = 1.0
    if im_ratio > model_ratio:
        new_h, new_w = INPUT, int(INPUT / im_ratio)
    else:
        new_w, new_h = INPUT, int(INPUT * im_ratio)
    det_scale = new_h / ih
    resized = cv2.resize(img, (new_w, new_h))
    det_img = np.zeros((INPUT, INPUT, 3), dtype=np.uint8)
    det_img[:new_h, :new_w, :] = resized

    blob = cv2.dnn.blobFromImage(det_img, 1.0 / STD, (INPUT, INPUT), (MEAN, MEAN, MEAN), swapRB=True)
    outs = sess.run(onames, {iname: blob})

    scores_list, bboxes_list, kpss_list = [], [], []
    for idx, stride in enumerate(strides):
        scores = outs[idx][0] if len(outs[idx].shape) == 3 else outs[idx]
        bbox = outs[idx + fmc][0] if len(outs[idx + fmc].shape) == 3 else outs[idx + fmc]
        bbox = bbox * stride
        kps = outs[idx + fmc * 2][0] if len(outs[idx + fmc * 2].shape) == 3 else outs[idx + fmc * 2]
        kps = kps * stride
        h, w = INPUT // stride, INPUT // stride
        anchor = np.stack(np.mgrid[:h, :w][::-1], axis=-1).astype(np.float32)
        anchor = (anchor * stride).reshape((-1, 2))
        if num_anchors > 1:
            anchor = np.stack([anchor] * num_anchors, axis=1).reshape((-1, 2))
        pos = np.where(scores >= det_thresh)[0]
        boxes = distance2bbox(anchor, bbox)
        scores_list.append(scores[pos])
        bboxes_list.append(boxes[pos])
        if use_kps:
            kp = distance2kps(anchor, kps).reshape((-1, 5, 2))
            kpss_list.append(kp[pos])
    if not scores_list:
        return np.empty((0, 5)), None
    scores = np.vstack(scores_list).ravel()
    bboxes = np.vstack(bboxes_list) / det_scale
    kpss = np.vstack(kpss_list) / det_scale
    order = np.argsort(-scores, kind="stable")
    pre = np.hstack((bboxes, scores[:, None])).astype(np.float32)[order]
    kpss = kpss[order]
    keep = nms(pre, nms_thresh)
    return pre[keep], kpss[keep]

det, kps = detect(img)
print("\n=== 检测结果 ===")
print("人脸数:", len(det))
for i, d in enumerate(det):
    print(f"  #{i} box={[round(x,1) for x in d[:4]]} score={d[4]:.3f}")
    print(f"     kps={np.round(kps[i],1).tolist()}")

golden = {"image": img_path, "model": "det_500m.onnx", "input_size": INPUT,
          "detections": [{"box": [float(x) for x in d[:4]], "score": float(d[4]),
                          "kps": [[float(a), float(b)] for a, b in kps[i]]}
                         for i, d in enumerate(det)]}
out = r"D:\android_AI_facial_recognition\docs\golden_t1.json"
json.dump(golden, open(out, "w"), indent=2, ensure_ascii=False)
print("\ngolden saved ->", out)
