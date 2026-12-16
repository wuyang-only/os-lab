# -*- coding: utf-8 -*-
"""教学测试集精度评测（检测 / 识别 FAR-FRR / 活体）。

测试集很小，结论仅适用于教学数据集：
- 检测：t1.jpg（6 脸，golden 框）+ 官方 T1/F1/F2（各 1 脸）+ 4 种光度增广；
- 识别：t1.jpg 的 6 个身份、每个身份 5 个对齐后增广样本，同人/异人两两比较；
- 活体：官方 T1（真人）与 F1/F2（攻击）+ 光度增广，单帧分类。

模型与 Android 端完全相同的 ONNX 文件和预处理。
"""
import csv
import json
import os
from itertools import combinations

import cv2
import numpy as np
import onnxruntime as ort

ROOT = r"D:\android_AI_facial_recognition"
MODELS = os.path.join(ROOT, "app", "src", "main", "assets", "models")
DOCS = os.path.join(ROOT, "docs")
STRIDES = [8, 16, 32]
NA = 2
FMC = 3
MEAN, STD = 127.5, 128.0
ARCFACE_DST = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
     [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32
)

det_sess = ort.InferenceSession(os.path.join(MODELS, "det_500m.onnx"), providers=["CPUExecutionProvider"])
det_in = det_sess.get_inputs()[0].name
det_out = [o.name for o in det_sess.get_outputs()]

edge_sess = ort.InferenceSession(os.path.join(MODELS, "edgeface_xxs.onnx"), providers=["CPUExecutionProvider"])
edge_in = edge_sess.get_inputs()[0].name

live_sess = ort.InferenceSession(os.path.join(MODELS, "minifasnet_v2.onnx"), providers=["CPUExecutionProvider"])
live_in = live_sess.get_inputs()[0].name


def variants(img):
    """固定、确定性的光度增广：原图/变暗/变亮/JPEG/噪声。"""
    out = [("orig", img.copy())]
    out.append(("dark085", np.clip(img.astype(np.float32) * 0.85, 0, 255).astype(np.uint8)))
    out.append(("bright115", np.clip(img.astype(np.float32) * 1.15, 0, 255).astype(np.uint8)))
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
    if ok:
        out.append(("jpeg50", cv2.imdecode(buf, cv2.IMREAD_COLOR)))
    rng = np.random.default_rng(1234)
    noise = rng.normal(0, 8, img.shape).astype(np.float32)
    out.append(("noise8", np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)))
    return out


def nms(dets, thresh):
    x1, y1, x2, y2, scores = dets[:, 0], dets[:, 1], dets[:, 2], dets[:, 3], dets[:, 4]
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = np.argsort(-scores, kind="stable")
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1 + 1)
        h = np.maximum(0.0, yy2 - yy1 + 1)
        inter = w * h
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        order = order[np.where(ovr <= thresh)[0] + 1]
    return keep


def scrfd_detect(img, size=640, th=0.5, nms_th=0.4):
    ih, iw = img.shape[:2]
    r = ih / iw
    if r > 1:
        nh, nw = size, int(size / r)
    else:
        nw, nh = size, int(size * r)
    scale = nh / ih
    canvas = np.zeros((size, size, 3), np.uint8)
    canvas[:nh, :nw] = cv2.resize(img, (nw, nh))
    blob = cv2.dnn.blobFromImage(canvas, 1.0 / STD, (size, size), (MEAN, MEAN, MEAN), swapRB=True)
    outs = det_sess.run(det_out, {det_in: blob})
    boxes_list, scores_list = [], []
    for i, stride in enumerate(STRIDES):
        sc = np.asarray(outs[i])
        if sc.ndim == 3:
            sc = sc[0]
        sc = sc.reshape(-1)
        bb = np.asarray(outs[i + FMC])
        if bb.ndim == 3:
            bb = bb[0]
        bb = bb * stride
        h, w = size // stride, size // stride
        anchor = np.stack(np.mgrid[:h, :w][::-1], -1).astype(np.float32)
        anchor = (anchor * stride).reshape((-1, 2))
        anchor = np.stack([anchor] * NA, 1).reshape((-1, 2))
        pos = np.where(sc >= th)[0]
        if pos.size == 0:
            continue
        x1 = (anchor[pos, 0] - bb[pos, 0]) / scale
        y1 = (anchor[pos, 1] - bb[pos, 1]) / scale
        x2 = (anchor[pos, 0] + bb[pos, 2]) / scale
        y2 = (anchor[pos, 1] + bb[pos, 3]) / scale
        boxes_list.append(np.stack([x1, y1, x2, y2], axis=-1))
        scores_list.append(sc[pos])
    if not boxes_list:
        return np.zeros((0, 5), dtype=np.float32)
    boxes = np.vstack(boxes_list)
    scores = np.concatenate(scores_list)
    order = np.argsort(-scores, kind="stable")
    pre = np.hstack([boxes, scores[:, None]]).astype(np.float32)[order]
    keep = nms(pre, nms_th)
    return pre[keep]


def iou(a, b):
    xx1 = max(a[0], b[0]); yy1 = max(a[1], b[1])
    xx2 = min(a[2], b[2]); yy2 = min(a[3], b[3])
    w = max(0.0, xx2 - xx1); h = max(0.0, yy2 - yy1)
    inter = w * h
    aa = (a[2] - a[0]) * (a[3] - a[1])
    bb = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (aa + bb - inter + 1e-9)


def aligned_variants(img):
    """对齐后的人脸增强：光度变化 + 轻度几何扰动（模拟对齐误差/姿态变化）。"""
    out = variants(img)
    h, w = img.shape[:2]
    m_rot = cv2.getRotationMatrix2D((w / 2, h / 2), 4.0, 1.0)
    out.append(("rot4", cv2.warpAffine(img, m_rot, (w, h), borderValue=0.0)))
    m_shift = np.float32([[1, 0, 3], [0, 1, 2]])
    out.append(("shift3", cv2.warpAffine(img, m_shift, (w, h), borderValue=0.0)))
    m_scale = cv2.getRotationMatrix2D((w / 2, h / 2), 0.0, 0.92)
    out.append(("scale92", cv2.warpAffine(img, m_scale, (w, h), borderValue=0.0)))
    return out


def match_boxes(ref, det, th=0.5):
    used = set()
    matched = 0
    for r in ref:
        best, best_i = 0.0, -1
        for j, d in enumerate(det):
            if j in used:
                continue
            v = iou(r, d[:4])
            if v > best:
                best, best_i = v, j
        if best >= th:
            matched += 1
            used.add(best_i)
    return matched, len(det) - matched


def estimate_similarity(src, dst=ARCFACE_DST):
    A = np.zeros((4, 4), dtype=np.float64)
    b = np.zeros(4, dtype=np.float64)
    for (sx, sy), (dx, dy) in zip(src, dst):
        for row, rhs in [
            (np.array([sx, -sy, 1.0, 0.0]), dx),
            (np.array([sy, sx, 0.0, 1.0]), dy),
        ]:
            A += np.outer(row, row)
            b += row * rhs
    a, bb, tx, ty = np.linalg.solve(A, b)
    return np.array([[a, -bb, tx], [bb, a, ty]], dtype=np.float32)


def align_face(img, kps):
    m = estimate_similarity(np.asarray(kps, dtype=np.float32))
    return cv2.warpAffine(img, m, (112, 112), borderValue=0.0)


def edge_embed(img_bgr):
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    inp = (rgb.astype(np.float32) / 127.5 - 1.0).transpose(2, 0, 1)[None]
    emb = edge_sess.run(None, {edge_in: inp})[0][0]
    return emb / (np.linalg.norm(emb) + 1e-12)


def get_new_box(sw, sh, bbox, scale=2.7):
    x, y, bw, bh = bbox
    scale = min((sh - 1) / bh, min((sw - 1) / bw, scale))
    nw, nh = bw * scale, bh * scale
    cx, cy = bw / 2 + x, bh / 2 + y
    x1, y1, x2, y2 = cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2
    if x1 < 0:
        x2 -= x1; x1 = 0
    if y1 < 0:
        y2 -= y1; y1 = 0
    if x2 > sw - 1:
        x1 -= x2 - sw + 1; x2 = sw - 1
    if y2 > sh - 1:
        y1 -= y2 - sh + 1; y2 = sh - 1
    return int(x1), int(y1), int(x2), int(y2)


def liveness_predict(img_bgr, box):
    x1, y1, x2, y2 = get_new_box(img_bgr.shape[1], img_bgr.shape[0],
                                 [box[0], box[1], box[2] - box[0], box[3] - box[1]])
    patch = cv2.resize(img_bgr[y1:y2 + 1, x1:x2 + 1], (80, 80))
    inp = patch.transpose(2, 0, 1)[None].astype(np.float32)  # BGR [0,255]
    logits = live_sess.run(None, {live_in: inp})[0][0]
    e = np.exp(logits - logits.max()); p = e / e.sum()
    return p


# ------------------------------------------------------------------ 检测
golden = json.load(open(os.path.join(DOCS, "golden_t1.json"), encoding="utf-8"))
base_images = {
    "t1": os.path.join(ROOT, "refs", "t1.jpg"),
    "T1": os.path.join(ROOT, "refs", "sfas", "image_T1.jpg"),
    "F1": os.path.join(ROOT, "refs", "sfas", "image_F1.jpg"),
    "F2": os.path.join(ROOT, "refs", "sfas", "image_F2.jpg"),
}
base_gt = {"t1": [d["box"] for d in golden["detections"]]}
for key in ("T1", "F1", "F2"):
    im = cv2.imread(base_images[key])
    base_gt[key] = scrfd_detect(im, 640)[:, :4].tolist()

det_rows = []
for key, path in base_images.items():
    img = cv2.imread(path)
    ref = base_gt[key]
    for vname, vimg in variants(img):
        for size in (640, 320):
            det = scrfd_detect(vimg, size)
            tp, fp = match_boxes(ref, det)
            det_rows.append(dict(
                image=key, variant=vname, det_size=size, ref_faces=len(ref),
                det_faces=len(det), matched=tp, fp=fp,
                recall=round(tp / len(ref), 4) if ref else 0.0,
                precision=round(tp / len(det), 4) if len(det) else 0.0,
                mean_score=round(float(det[:, 4].mean()), 4) if len(det) else 0.0,
            ))
with open(os.path.join(DOCS, "eval_teaching_detection.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(det_rows[0].keys()))
    w.writeheader(); w.writerows(det_rows)

# ------------------------------------------------------------------ 识别
t1 = cv2.imread(base_images["t1"])
face_imgs = []
for idx, d in enumerate(golden["detections"]):
    kps = np.asarray(d["kps"], dtype=np.float32)
    aligned = align_face(t1, kps)
    sample_paths = []
    for vname, vimg in aligned_variants(aligned):
        emb = edge_embed(vimg)
        face_imgs.append((idx, vname, emb))
    # save aligned originals for eyeballing only
# Similarity pairs
by_id = {}
for idx, vname, emb in face_imgs:
    by_id.setdefault(idx, []).append((vname, emb))
same, diff = [], []
for i in range(6):
    for (vn1, e1), (vn2, e2) in combinations(by_id[i], 2):
        same.append((round(float(np.dot(e1, e2)), 6), i, vn1, vn2))
for i, j in combinations(range(6), 2):
    for vn1, e1 in by_id[i]:
        for vn2, e2 in by_id[j]:
            diff.append((round(float(np.dot(e1, e2)), 6), i, j, vn1, vn2))

pair_rows = []
for s, i, vn1, vn2 in same:
    pair_rows.append(dict(pair_type="same", id1=i, id2=i, variant1=vn1, variant2=vn2, similarity=s))
for s, i, j, vn1, vn2 in diff:
    pair_rows.append(dict(pair_type="diff", id1=i, id2=j, variant1=vn1, variant2=vn2, similarity=s))
with open(os.path.join(DOCS, "eval_teaching_recognition_pairs.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["pair_type", "id1", "id2", "variant1", "variant2", "similarity"])
    w.writeheader(); w.writerows(pair_rows)

same_scores = np.array([s for s, *_ in same], dtype=np.float32)
diff_scores = np.array([s for s, *_ in diff], dtype=np.float32)
thresholds = np.round(np.arange(0.05, 0.951, 0.01), 2)
curve = []
for t in thresholds:
    far = float((diff_scores >= t).mean())
    frr = float((same_scores < t).mean())
    curve.append((float(t), far, frr))
with open(os.path.join(DOCS, "eval_teaching_threshold_curve.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["threshold", "far", "frr"])
    w.writerows(curve)
eer_t, eer_far, eer_frr = min(curve, key=lambda x: abs(x[1] - x[2]))
# 可选：FAR=1% 时的最低阈值（在满足 FAR≤1% 的前提下，尽量不误拒）
far1 = min((x for x in curve if x[1] <= 0.01), key=lambda x: x[0], default=(0, 1.0, 1.0))
far0 = min((x for x in curve if x[1] <= 1e-9), key=lambda x: x[0], default=(0, 1.0, 1.0))

# ------------------------------------------------------------------ 活体
# 同一套基础素材都参与：t1 的 6 张真人脸 + T1 真人 + F1/F2 攻击
live_images = {
    "live_T1": (base_images["T1"], "live", False),
    "attack_F1": (base_images["F1"], "attack", False),
    "attack_F2": (base_images["F2"], "attack", False),
    "live_t1": (base_images["t1"], "live", True),
}
live_rows = []
for key, (path, label, all_faces) in live_images.items():
    img = cv2.imread(path)
    for vname, vimg in variants(img):
        det = scrfd_detect(vimg, 640)
        if len(det) == 0:
            live_rows.append(dict(image=key, variant=vname, face_index=-1, label=label, predicted="no_face",
                                  real_prob=0.0, fake_class=-1, correct=0))
            continue
        if all_faces:
            boxes = det[:, :4]
        else:
            boxes = [max(det, key=lambda x: (x[2] - x[0]) * (x[3] - x[1]))[:4]]
        for fi, box in enumerate(boxes):
            p = liveness_predict(vimg, box)
            real_p = float(p[1])
            pred = "live" if real_p >= 0.5 else "attack"
            live_rows.append(dict(image=key, variant=vname, face_index=fi, label=label, predicted=pred,
                                  real_prob=round(real_p, 6), fake_class=int(np.argmax(p)),
                                  correct=int(pred == label)))
with open(os.path.join(DOCS, "eval_teaching_liveness.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(live_rows[0].keys()))
    w.writeheader(); w.writerows(live_rows)

# ------------------------------------------------------------------ 汇总
det_by_size = {}
for size in (640, 320):
    rows = [r for r in det_rows if r["det_size"] == size]
    total_ref = sum(r["ref_faces"] for r in rows)
    total_tp = sum(r["matched"] for r in rows)
    total_det = sum(r["det_faces"] for r in rows)
    det_by_size[str(size)] = dict(
        images=len(rows), face_instances=total_ref,
        recall=round(total_tp / total_ref, 4) if total_ref else 0,
        precision=round(total_tp / total_det, 4) if total_det else 0,
        mean_score=round(float(np.mean([r["mean_score"] for r in rows if r["det_faces"]])), 4),
    )

live_total = len(live_rows)
live_correct = sum(r["correct"] for r in live_rows)
live_live = [r for r in live_rows if r["label"] == "live"]
live_attack = [r for r in live_rows if r["label"] == "attack"]
live_acc = round(live_correct / live_total, 4)
live_recall = round(sum(r["correct"] for r in live_live) / len(live_live), 4)
attack_reject = round(sum(r["correct"] for r in live_attack) / len(live_attack), 4)

summary = dict(
    note="教学测试集（公开样例 + 固定光度增广），结论仅适用于教学数据集，不代表真实场景泛化性能",
    detection=dict(
        protocol="4 张基础图（t1 的 6 张脸 + T1/F1/F2 各 1 张），每张 5 个光度变体；参考框来自 det640/golden，IoU>=0.5",
        per_size=det_by_size,
    ),
    recognition=dict(
        protocol="t1.jpg 的 6 个身份，每个身份 8 个对齐后增广样本（光度 + 旋转/平移/缩放，模拟对齐误差）；余弦阈值扫描",
        same_pairs=len(same_scores), diff_pairs=len(diff_scores),
        same_similarity_mean=round(float(same_scores.mean()), 4),
        same_similarity_min=round(float(same_scores.min()), 4),
        diff_similarity_mean=round(float(diff_scores.mean()), 4),
        diff_similarity_max=round(float(diff_scores.max()), 4),
        eer_threshold=eer_t, eer_far=round(eer_far, 4), eer_frr=round(eer_frr, 4),
        far_le_1pct_min_threshold=far1[0], far_le_1pct_far=far1[1], far_le_1pct_frr=far1[2],
        far_zero_min_threshold=far0[0],
        at_040=dict(
            far=round(float((diff_scores >= 0.40).mean()), 4),
            frr=round(float((same_scores < 0.40).mean()), 4),
            far_pairs=int((diff_scores >= 0.40).sum()),
            frr_pairs=int((same_scores < 0.40).sum()),
        ),
    ),
    liveness=dict(
        protocol="t1(6 张真人脸)+T1(真人)+F1/F2(攻击)，每张 5 个光度变体；SCRFD 检测 + 2.7x crop + MiniFASNetV2 单帧",
        total=live_total, correct=live_correct, accuracy=live_acc,
        live_recall=live_recall, attack_reject_rate=attack_reject,
        live_real_prob_mean=round(float(np.mean([r["real_prob"] for r in live_live])), 4),
        attack_real_prob_mean=round(float(np.mean([r["real_prob"] for r in live_attack])), 4),
    ),
)
with open(os.path.join(DOCS, "eval_teaching_summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)

print(json.dumps(summary, indent=2, ensure_ascii=False))
