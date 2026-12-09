import json, ssl, time, urllib.parse, urllib.request

CTX = ssl.create_default_context()
HDR = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/vnd.github+json",
}

QUERIES = [
    ("综合: 安卓人脸+活体", "android face recognition liveness"),
    ("SCRFD 安卓部署", "scrfd android"),
    ("MiniFASNet 安卓", "minifasnet android"),
    ("EdgeFace 安卓", "edgeface android"),
    ("ONNXRuntime 安卓人脸", "onnxruntime android face"),
    ("ncnn 安卓人脸识别", "ncnn android face recognition"),
    ("活体检测 Android PAD", "face anti-spoofing android"),
]

def search(q, per_page=6):
    url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode({
        "q": q, "sort": "stars", "order": "desc", "per_page": per_page,
    })
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=40, context=CTX) as r:
        return json.load(r)

for label, q in QUERIES:
    print(f"\n===== {label} :: {q} =====")
    try:
        data = search(q)
        print(f"(total {data.get('total_count')})")
        for it in data.get("items", []):
            lic = (it.get("license") or {}).get("spdx_id") or "-"
            print(f"{it['stargazers_count']:>6} ★ | {it['full_name']}")
            print(f"         {it['html_url']}")
            print(f"         lang={it.get('language')} pushed={it['pushed_at'][:10]} license={lic}")
            desc = (it.get("description") or "").replace("\n", " ")[:150]
            print(f"         {desc}")
    except Exception as e:
        print("FAIL", type(e).__name__, e)
    time.sleep(2.5)
