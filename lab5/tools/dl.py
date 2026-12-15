import os, ssl, sys, time, urllib.request

def download(url, dest, retries=5):
    ctx = ssl.create_default_context()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    for attempt in range(1, retries + 1):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        hdr = {"User-Agent": "Mozilla/5.0"}
        if have:
            hdr["Range"] = f"bytes={have}-"
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
                total = r.headers.get("Content-Length")
                total = int(total) + have if total else None
                mode = "ab" if have and r.status == 206 else "wb"
                if mode == "wb":
                    have = 0
                t0 = time.time()
                done = have
                with open(part, mode) as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if total and int(time.time() - t0) % 3 == 0:
                            pct = done / total * 100
                            print(f"  {pct:5.1f}%  {done/1e6:.0f}/{total/1e6:.0f} MB  {(done-have)/max(time.time()-t0,0.001)/1e6:.2f} MB/s", flush=True)
            sz = os.path.getsize(part)
            if total and sz != total:
                print(f"  incomplete {sz}/{total}, retry {attempt}", flush=True)
                continue
            os.replace(part, dest)
            print(f"OK {dest} {sz/1e6:.1f} MB", flush=True)
            return True
        except Exception as e:
            print(f"  attempt {attempt} error: {type(e).__name__} {str(e)[:100]}", flush=True)
            time.sleep(3)
    return False

if __name__ == "__main__":
    url, dest = sys.argv[1], sys.argv[2]
    ok = download(url, dest)
    sys.exit(0 if ok else 1)
