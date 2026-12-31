#!/usr/bin/env python3
"""Stage in R2 (free-tier guarded), AList offline-downloads presigned R2 URL, delete R2 immediately. Fallback: direct AList upload."""
import argparse, hashlib, hmac, json, os, subprocess, sys, time, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
BUCKET = "mumuxiezhu-artifacts"; MAX_FILE = 500_000_000; MAX_TOTAL = 1_000_000_000
def log(*a): print(*a, flush=True)
def _key(sk, day):
    def h(k, m): return hmac.new(k, m.encode(), hashlib.sha256).digest()
    return h(h(h(h(("AWS4" + sk).encode(), day), "auto"), "s3"), "aws4_request")
def sign(method, key, body, ak, sk, ep):
    host = urllib.parse.urlparse(ep).netloc; now = datetime.now(timezone.utc)
    amz = now.strftime("%Y%m%dT%H%M%SZ"); day = now.strftime("%Y%m%d")
    ph = hashlib.sha256(body).hexdigest(); uri = "/" + BUCKET + "/" + urllib.parse.quote(key, safe="/")
    hdrs = {"host": host, "x-amz-content-sha256": ph, "x-amz-date": amz}
    canon = f"{method}\n{uri}\n\n" + "".join(f"{k}:{v}\n" for k, v in sorted(hdrs.items())) + f"\n{';'.join(sorted(hdrs))}\n{ph}"
    scope = f"{day}/auto/s3/aws4_request"
    sts = f"AWS4-HMAC-SHA256\n{amz}\n{scope}\n{hashlib.sha256(canon.encode()).hexdigest()}"
    sig = hmac.new(_key(sk, day), sts.encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(ep.rstrip("/") + uri, data=body if method == "PUT" else None, method=method)
    for k, v in hdrs.items(): req.add_header(k, v)
    req.add_header("Authorization", f"AWS4-HMAC-SHA256 Credential={ak}/{scope}, SignedHeaders={';'.join(sorted(hdrs))}, Signature={sig}")
    with urllib.request.urlopen(req, timeout=600) as r: return r.read()
def presign(key, ak, sk, ep, expires=7200):
    host = urllib.parse.urlparse(ep).netloc; now = datetime.now(timezone.utc)
    amz = now.strftime("%Y%m%dT%H%M%SZ"); day = now.strftime("%Y%m%d"); scope = f"{day}/auto/s3/aws4_request"
    uri = "/" + BUCKET + "/" + urllib.parse.quote(key, safe="/")
    q = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{ak}/{scope}", "X-Amz-Date": amz, "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": "host"}
    qs = urllib.parse.urlencode(sorted(q.items()))
    canon = f"GET\n{uri}\n{qs}\nhost:{host}\n\nhost\nUNSIGNED-PAYLOAD"
    sts = f"AWS4-HMAC-SHA256\n{amz}\n{scope}\n{hashlib.sha256(canon.encode()).hexdigest()}"
    sig = hmac.new(_key(sk, day), sts.encode(), hashlib.sha256).hexdigest()
    return f"{ep.rstrip('/')}{uri}?{qs}&X-Amz-Signature={sig}"
def offline_pull(remote_dir, items, ak, sk, ep):
    import alist as A
    c = A.AListClient(); c.login()
    dest = A.join(c.root, remote_dir); c.mkdir(dest)
    for name, key, size in items:
        try: c.remove(dest, [name])
        except Exception: pass
        url = presign(key, ak, sk, ep)
        r = c._request("POST", "/api/fs/add_offline_download", {"path": dest, "urls": [url], "tool": "SimpleHttp", "delete_policy": "delete_on_upload_succeed"})
        log("offline download queued", name, r.get("message"))
        deadline = time.time() + 1500
        while time.time() < deadline:
            time.sleep(10)
            try:
                d = c.get(A.join(dest, name))
                if d and int(d.get("size") or 0) == size:
                    log("AList pulled from R2", name, size); break
            except Exception as e: log("poll", name, e)
        else: raise TimeoutError(f"AList offline pull timeout {name}")
def main():
    p = argparse.ArgumentParser(); p.add_argument("--remote-dir", required=True); p.add_argument("files", nargs="+"); a = p.parse_args()
    files = [Path(f) for f in a.files]; total = sum(f.stat().st_size for f in files)
    assert all(f.stat().st_size < MAX_FILE for f in files), "file >=500MB, stop (free-tier guard)"
    assert total < MAX_TOTAL, "batch >=1GB, stop (free-tier guard)"
    ak = os.environ.get("R2_ACCESS_KEY_ID") or os.environ.get("AWS_ACCESS_KEY_ID")
    sk = os.environ.get("R2_SECRET_ACCESS_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY"); ep = os.environ.get("R2_ENDPOINT")
    alist = [sys.executable, str(Path(__file__).with_name("alist.py")), "upload", "--remote-dir", a.remote_dir]
    if not (ak and sk and ep):
        log("::warning::R2 env missing, direct AList upload"); return subprocess.run(alist + [str(f) for f in files]).returncode
    prefix = f"artifacts/{os.environ.get('GITHUB_RUN_ID','local')}-{uuid.uuid4().hex[:8]}"; items = []
    try:
        for f in files:
            key = f"{prefix}/{f.name}"; data = f.read_bytes(); sign("PUT", key, data, ak, sk, ep)
            items.append((f.name, key, len(data))); log("R2 staged", f.name, len(data))
        try:
            offline_pull(a.remote_dir, items, ak, sk, ep); return 0
        except Exception as e:
            log("::warning::offline pull failed, fallback direct AList:", e)
            return subprocess.run(alist + [str(f) for f in files]).returncode
    finally:
        for _, key, _ in items:
            try: sign("DELETE", key, b"", ak, sk, ep); log("R2 deleted", key)
            except Exception as e: log("::warning::R2 delete failed", key, e, "(1-day lifecycle will clean)")
if __name__ == "__main__": raise SystemExit(main())
