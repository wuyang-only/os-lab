import csv, sys, statistics

def pct(vals, p):
    if not vals:
        return 0
    s = sorted(vals)
    return s[int((len(s) - 1) * p / 100)]

def report(path, label):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                rows.append({k: int(v) for k, v in r.items()})
            except ValueError:
                pass
    if not rows:
        print(f"{label}: 无数据")
        return
    print(f"\n===== {label} =====")
    print(f"样本数: {len(rows)}")
    print(f"{'指标':<10}{'均值':>8}{'P50':>8}{'P95':>8}{'最小':>8}{'最大':>8}")
    for key, name in [("total_ms", "总延迟"), ("queue_ms", "排队"),
                      ("infer_ms", "推理"), ("ui_ms", "UI")]:
        v = [r[key] for r in rows]
        print(f"{name:<10}{statistics.mean(v):>8.1f}{pct(v,50):>8}{pct(v,95):>8}{min(v):>8}{max(v):>8}")
    # 有效 FPS：相邻两帧 req_id 差值 / 时间差
    if len(rows) > 1:
        ids = [r["req_id"] for r in rows]
        print(f"req_id 范围: {min(ids)} – {max(ids)}（含被丢弃帧的编号，故跨度大于样本数）")

if __name__ == "__main__":
    for i in range(1, len(sys.argv), 2):
        report(sys.argv[i], sys.argv[i + 1])
