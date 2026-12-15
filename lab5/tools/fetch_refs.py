import json, ssl, time, urllib.request, os

CTX = ssl.create_default_context()
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/vnd.github+json"}

def get(url, timeout=45, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(2 + i * 2)
    raise last

# 1) insightface releases
try:
    raw = get("https://api.github.com/repos/deepinsight/insightface/releases?per_page=10")
    rels = json.loads(raw)
    print("=== insightface releases ===")
    for r in rels:
        print(f"  {r['tag_name']:12s} assets={len(r['assets'])}")
        for a in r["assets"]:
            name = a["name"]
            if any(k in name.lower() for k in ("buffalo", "det_500m", "scrfd", "antelope")):
                print(f"        {name:40s} {a['size']/1e6:8.1f}MB")
except Exception as e:
    print("releases FAIL:", e)

# 2) 探测独立 det_500m 是否存在
print("\n=== 探测模型下载地址 ===")
for u in [
    "https://github.com/deepinsight/insightface/releases/download/v0.7/det_500m.onnx",
    "https://insightface.ai/files/models/det_500m.onnx",
    "https://insightface.ai/files/models/buffalo_l.zip",
    "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip",
]:
    try:
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
            print(f"  {r.status} {r.headers.get('Content-Length')}  {u}")
    except Exception as e:
        print(f"  FAIL {u}  {type(e).__name__}")

# 3) SFAS 参考文件
print("\n=== 拉取 Silent-Face-Anti-Spoofing 参考文件 ===")
base = "https://raw.githubusercontent.com/minivision-ai/Silent-Face-Anti-Spoofing/master"
outdir = r"D:\android_AI_facial_recognition\refs\sfas"
os.makedirs(outdir, exist_ok=True)
for f in ["src/anti_spoof_predict.py", "src/data_io/transform.py", "src/data_io/functional.py", "test.py"]:
    try:
        data = get(f"{base}/{f}")
        dst = os.path.join(outdir, f.replace("/", "__"))
        open(dst, "wb").write(data)
        print(f"  saved {f} ({len(data)} bytes)")
    except Exception as e:
        print(f"  FAIL {f}: {e}")
