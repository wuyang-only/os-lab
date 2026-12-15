import json, cv2, numpy as np, onnxruntime as ort
from skimage import transform as trans

# 1) 读 golden 检测结果（t1.jpg 的 6 张人脸）
golden = json.load(open(r"D:\android_AI_facial_recognition\docs\golden_t1.json", encoding="utf-8"))
img = cv2.imread(golden["image"])
det = golden["detections"][0]  # 第 0 张人脸
lmk = np.array(det["kps"], dtype=np.float32)  # 5x2
print("landmarks:", np.round(lmk, 1).tolist())

# 2) ArcFace 参考点（与 insightface face_align.py 一致）
arcface_dst = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
     [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32)

# 3) skimage 基准相似变换
tform = trans.SimilarityTransform()
tform.estimate(lmk, arcface_dst)
M_sk = tform.params[0:2, :].astype(np.float32)
print("\nM_skimage:\n", M_sk)

# 4) 我的 Kotlin 最小二乘相似（复刻 estimateSimilarity，用 numpy 实现）
def estimate_similarity(src, dst):
    A = np.zeros((4, 4), dtype=np.float64)
    b = np.zeros(4, dtype=np.float64)
    for sx, sy, (dx, dy) in zip(src[:, 0], src[:, 1], dst):
        for (c0, c1, c2, c3, rhs) in [
            (sx, -sy, 1.0, 0.0, dx),
            (sy, sx, 0.0, 1.0, dy),
        ]:
            r = np.array([c0, c1, c2, c3])
            A += np.outer(r, r)
            b += r * rhs
    x = np.linalg.solve(A, b)  # [a, b, tx, ty]
    a, bb, tx, ty = x
    return np.array([[a, -bb, tx], [bb, a, ty]], dtype=np.float32)

M_mine = estimate_similarity(lmk, arcface_dst)
print("M_mine:\n", M_mine)
print("max abs diff:", np.abs(M_sk - M_mine).max())

# 5) 用 skimage M 对齐，跑 EdgeFace ONNX，产出 golden embedding
aligned = cv2.warpAffine(img, M_sk, (112, 112), borderValue=0.0)
cv2.imwrite(r"D:\android_AI_facial_recognition\refs\aligned_face0.png", aligned)

rgb = cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB)
inp = (rgb.astype(np.float32) / 127.5 - 1.0).transpose(2, 0, 1)[None]  # 与 EdgeFace ToTensor+Normalize 一致

sess = ort.InferenceSession(r"D:\android_AI_facial_recognition\app\src\main\assets\models\edgeface_xxs.onnx",
                            providers=["CPUExecutionProvider"])
iname = sess.get_inputs()[0].name
emb = sess.run(None, {iname: inp})[0][0]
emb = emb / (np.linalg.norm(emb) + 1e-12)
print("\nembedding shape:", emb.shape, "L2 norm:", np.linalg.norm(emb))

out = {
    "image": golden["image"],
    "face_index": 0,
    "model": "edgeface_xxs.onnx",
    "preprocess": "RGB, x/127.5 - 1, 112x112, norm_crop(5pt)",
    "embedding": emb.astype(np.float32).tolist(),
}
json.dump(out, open(r"D:\android_AI_facial_recognition\docs\golden_edgeface_face0.json", "w"), indent=2)
print("\ngolden embedding saved -> docs/golden_edgeface_face0.json")
