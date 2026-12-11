import ssl, time, urllib.request, re, os

CTX = ssl.create_default_context()
HDR = {"User-Agent": "Mozilla/5.0"}

def get(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HDR)
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                return r.read()
        except Exception as e:
            last = e; time.sleep(2 + i * 2)
    raise last

base = "https://raw.githubusercontent.com/otroshi/edgeface/main"
out = r"D:\android_AI_facial_recognition\refs\edgeface"
os.makedirs(out, exist_ok=True)

for f in ["hubconf.py", "backbones/__init__.py", "backbones/timmfr.py", "README.md"]:
    data = get(f"{base}/{f}")
    open(os.path.join(out, f.replace("/", "__")), "wb").write(data)
    print(f"saved {f} ({len(data)}B)")

# checkpoint 是否 LFS
data = get(f"{base}/checkpoints/edgeface_xxs.pt")
open(os.path.join(out, "edgeface_xxs.pt"), "wb").write(data)
print(f"\ncheckpoint edgeface_xxs.pt -> {len(data)} bytes")
head = data[:120]
print("head:", head)
if len(data) < 10000:
    print("（疑似 LFS 指针，需用 media URL 下载）")
