# -*- coding: utf-8 -*-
"""根据新采集的数据生成图表（识别分布、阈值曲线、线程池 CPU/卡顿、活体分数）。"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = r"D:\android_AI_facial_recognition"
DOCS = os.path.join(ROOT, "docs")
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# -------- recognition
pairs = list(csv.DictReader(open(os.path.join(DOCS, "eval_teaching_recognition_pairs.csv"), encoding="utf-8-sig")))
same = [float(r["similarity"]) for r in pairs if r["pair_type"] == "same"]
diff = [float(r["similarity"]) for r in pairs if r["pair_type"] == "diff"]
plt.figure(figsize=(7.2, 4.2), dpi=160)
bins = np.linspace(0, 1, 41)
plt.hist(diff, bins=bins, weights=np.ones(len(diff)) / len(diff), alpha=0.75, label=f"异人 pairs (n={len(diff)})", color="#7f8c8d")
plt.hist(same, bins=bins, weights=np.ones(len(same)) / len(same), alpha=0.75, label=f"同人 pairs (n={len(same)})", color="#1fa192")
plt.axvline(0.40, color="#c0392b", linestyle="--", linewidth=1.4, label="配置阈值 0.40")
plt.axvline(0.31, color="#e67e22", linestyle=":", linewidth=1.4, label="0 误识最低阈值 0.31")
plt.xlabel("余弦相似度")
plt.ylabel("占比")
plt.title("识别相似度分布（教学数据集）")
plt.legend(fontsize=8)
plt.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "eval_recognition_hist.png"))
plt.close()

curve = list(csv.DictReader(open(os.path.join(DOCS, "eval_teaching_threshold_curve.csv"), encoding="utf-8-sig")))
t = [float(r["threshold"]) for r in curve]
far = [float(r["far"]) for r in curve]
frr = [float(r["frr"]) for r in curve]
plt.figure(figsize=(7.2, 4.2), dpi=160)
plt.plot(t, far, label="FAR（异人误接受）", color="#c0392b", linewidth=1.6)
plt.plot(t, frr, label="FRR（同人误拒绝）", color="#2980b9", linewidth=1.6)
plt.axvline(0.40, color="black", linestyle="--", linewidth=1.1, label="当前阈值 0.40")
plt.xlabel("余弦阈值")
plt.ylabel("错误率")
plt.title("识别阈值—FAR/FRR 曲线（教学数据集）")
plt.xlim(0.05, 0.95)
plt.ylim(-0.02, 1.02)
plt.legend(fontsize=8)
plt.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "eval_threshold_curve.png"))
plt.close()

# -------- liveness
live = list(csv.DictReader(open(os.path.join(DOCS, "eval_teaching_liveness.csv"), encoding="utf-8-sig")))
groups = {}
for r in live:
    groups.setdefault(r["image"], []).append(float(r["real_prob"]))
labels = list(groups.keys())
means = [float(np.mean(groups[k])) for k in labels]
mins = [float(np.min(groups[k])) for k in labels]
maxs = [float(np.max(groups[k])) for k in labels]
name_map = {
    "live_T1": "T1 真人",
    "attack_F1": "F1 攻击",
    "attack_F2": "F2 攻击",
    "live_t1": "t1 六张真人",
}
colors = ["#c0392b" if l.startswith("attack") else "#1fa192" for l in labels]
x = np.arange(len(labels))
plt.figure(figsize=(6.8, 3.8), dpi=160)
plt.bar(x, means, color=colors, width=0.55)
plt.errorbar(x, means, yerr=[np.array(means) - np.array(mins), np.array(maxs) - np.array(means)],
             fmt="none", ecolor="black", capsize=4)
plt.axhline(0.5, color="black", linestyle="--", linewidth=1.1, label="真人阈值 0.5")
plt.xticks(x, [name_map.get(l, l) for l in labels])
plt.ylim(-0.05, 1.05)
plt.ylabel("MiniFASNet 真人概率")
plt.title("活体分类分数（单帧，教学数据集）")
plt.legend(fontsize=8)
plt.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "eval_liveness_scores.png"))
plt.close()

# -------- thread pool
summ = list(csv.DictReader(open(os.path.join(DOCS, "thread_pool_metrics_summary.csv"), encoding="utf-8-sig")))
pools = [int(r["pool"]) for r in summ]
fig, axs = plt.subplots(2, 2, figsize=(10.4, 7.2), dpi=160)
axs = axs.ravel()
axs[0].bar([str(p) for p in pools], [float(r["total_p50_ms"]) for r in summ], color="#1f3a52")
axs[0].set_title("端到端延迟 P50（ms）")
axs[0].grid(axis="y", alpha=0.25)
axs[1].bar([str(p) for p in pools], [float(r["system_cpu_pct_mean"]) for r in summ], color="#1fa192")
axs[1].set_title("应用 CPU（占 8 核总算力 %）")
axs[1].grid(axis="y", alpha=0.25)
axs[2].bar([str(p) for p in pools], [float(r["jank_pct_mean"]) for r in summ], color="#c0392b")
axs[2].set_title("UI Janky 帧占比（%）")
axs[2].grid(axis="y", alpha=0.25)
axs[3].bar([str(p) for p in pools], [float(r["fps_mean"]) for r in summ], color="#e67e22")
axs[3].set_title("有效分析 FPS")
axs[3].grid(axis="y", alpha=0.25)
for ax in axs:
    ax.set_xlabel("推理线程池大小")
fig.suptitle("线程池 1/2/4 对照（双进程 + 共享内存 + det320 + 有界，3 次 × 15s）")
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "thread_pool_metrics.png"))
plt.close()
print("charts saved")
