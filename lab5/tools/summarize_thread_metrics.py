# -*- coding: utf-8 -*-
"""合并线程池对照的原始 CSV，并计算每配置的 P50/P95 与 CPU/jank 均值。"""
import csv
import math
import os

import numpy as np

ROOT = r"D:\android_AI_facial_recognition"
OUT = os.path.join(ROOT, "docs", "thread_pool_runs")


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pct(values, p):
    if len(values) == 0:
        return 0
    s = sorted(values)
    return s[int((len(s) - 1) * p / 100)]


combined = []
summary = []
for pool in (1, 2, 4):
    run_summary = read_csv(os.path.join(ROOT, "docs", f"thread_pool_metrics_p{pool}.csv"))
    combined.extend(run_summary)
    stats = []
    for r in run_summary:
        run = int(r["run"])
        path = os.path.join(OUT, f"p{pool}_r{run}_frame.csv")
        rows = read_csv(path)
        n = int(r["frames"])
        use = rows[-n:] if n > 0 and len(rows) >= n else rows
        lat = dict(
            total=[int(x["total_ms"]) for x in use],
            queue=[int(x["queue_ms"]) for x in use],
            infer=[int(x["infer_ms"]) for x in use],
            ui=[int(x["ui_ms"]) for x in use],
            det=[int(x["det_ms"]) for x in use],
            live=[int(x["live_ms"]) for x in use],
            rec=[int(x["rec_ms"]) for x in use],
        )
        s = dict(
            fps=float(r["fps"]),
            ai_cpu=float(r["ai_cpu_pct"]),
            main_cpu=float(r["main_cpu_pct"]),
            app_cpu=float(r["app_cpu_pct"]),
            jank=float(r["gfx_janky_pct"]),
            gfx_p95=float(r["gfx_p95_ms"]),
            total_p50=pct(lat["total"], 50),
            total_p95=pct(lat["total"], 95),
            queue_p50=pct(lat["queue"], 50),
            queue_p95=pct(lat["queue"], 95),
            infer_p50=pct(lat["infer"], 50),
            infer_p95=pct(lat["infer"], 95),
            ui_p50=pct(lat["ui"], 50),
            ui_p95=pct(lat["ui"], 95),
            det_mean=float(np.mean(lat["det"])),
            live_mean=float(np.mean(lat["live"])),
            rec_mean=float(np.mean(lat["rec"])),
            faces=float(np.mean([int(x["face_count"]) for x in use])) if use else 0,
        )
        stats.append(s)
    def mean(key):
        return float(np.mean([s[key] for s in stats]))
    def std(key):
        return float(np.std([s[key] for s in stats], ddof=0))
    summary.append(dict(
        pool=pool,
        runs=len(run_summary),
        frames_total=sum(int(r["frames"]) for r in run_summary),
        elapsed_s_total=round(sum(float(r["elapsed_s"]) for r in run_summary), 2),
        fps_mean=round(mean("fps"), 2), fps_sd=round(std("fps"), 2),
        ai_cpu_pct_mean=round(mean("ai_cpu"), 1),
        main_cpu_pct_mean=round(mean("main_cpu"), 1),
        app_cpu_pct_mean=round(mean("app_cpu"), 1),
        app_cpu_pct_sd=round(std("app_cpu"), 1),
        system_cpu_pct_mean=round(mean("app_cpu") / 8.0, 1),  # 顶部 800%cpu = 8 核
        jank_pct_mean=round(mean("jank"), 2), jank_pct_sd=round(std("jank"), 2),
        gfx_p95_ms_mean=round(mean("gfx_p95"), 1),
        total_p50_ms=round(mean("total_p50"), 1), total_p95_ms=round(mean("total_p95"), 1),
        queue_p50_ms=round(mean("queue_p50"), 1), queue_p95_ms=round(mean("queue_p95"), 1),
        infer_p50_ms=round(mean("infer_p50"), 1), infer_p95_ms=round(mean("infer_p95"), 1),
        ui_p50_ms=round(mean("ui_p50"), 1), ui_p95_ms=round(mean("ui_p95"), 1),
        det_ms_mean=round(mean("det_mean"), 1), live_ms_mean=round(mean("live_mean"), 1),
        rec_ms_mean=round(mean("rec_mean"), 1), face_count_mean=round(mean("faces"), 2),
    ))

with open(os.path.join(ROOT, "docs", "thread_pool_metrics.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(combined[0].keys()))
    w.writeheader()
    w.writerows(combined)

with open(os.path.join(ROOT, "docs", "thread_pool_metrics_summary.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
    w.writeheader()
    w.writerows(summary)

for row in summary:
    print(row)
