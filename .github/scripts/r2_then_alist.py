#!/usr/bin/env python3
"""Stage artifacts in Cloudflare R2 (free-tier guarded), pull back, upload to AList, delete from R2 immediately.
Usage mirrors alist.py: r2_then_alist.py --remote-dir DIR file...
Env: R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT (bucket mumuxiezhu-artifacts).
No R2 env -> direct AList upload (legacy behaviour)."""
import argparse, hashlib, hmac, os, subprocess, sys, tempfile, urllib.parse, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path

BUCKET = "mumuxiezhu-artifacts"
MAX_FILE = 500_000_000
MAX_TOTAL = 1_000_000_000

def sign(method, key, body, ak, sk, endpoint):
    host = urllib.parse.urlparse(endpoint).netloc
    now = datetime.now(timezone.utc)
    amz = now.strftime("%Y%m%dT%H%M%SZ"); day = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(body).hexdigest()
    uri = "/" + BUCKET + "/" + urllib.parse.quote(key, safe="/")
    headers = {"host": host, "x-amz-content-sha256": payload_hash, "x-amz-date": amz}
    canon_headers = "".join(f"{k}:{v}\n" for k, v in sorted(headers.items()))
    signed = ";".join(sorted(headers))
    canon = f"{method}\n{uri}\n\n{canon_headers}\n{signed}\n{payload_hash}"
    scope = f"{day}/auto/s3/aws4_request"
    sts = f"AWS4-HMAC-SHA256\n{amz}\n{scope}\n{hashlib.sha256(canon.encode()).hexdigest()}"
    def h(k, m): return hmac.new(k, m.encode(), hashlib.sha256).digest()
    k = h(h(h(h(("AWS4" + sk).encode(), day), "auto"), "s3"), "aws4_request")
    sig = hmac.new(k, sts.encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(endpoint.rstrip("/") + uri, data=body if method == "PUT" else None, method=method)
    for kk, vv in headers.items(): req.add_header(kk, vv)
    req.add_header("Authorization", f"AWS4-HMAC-SHA256 Credential={ak}/{scope}, SignedHeaders={signed}, Signature={sig}")
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()

def main():
    p = argparse.ArgumentParser(); p.add_argument("--remote-dir", required=True); p.add_argument("files", nargs="+")
    a = p.parse_args()
    files = [Path(f) for f in a.files]
    total = sum(f.stat().st_size for f in files)
    assert all(f.stat().st_size < MAX_FILE for f in files), "file >=500MB, stop (free-tier guard)"
    assert total < MAX_TOTAL, "batch >=1GB, stop (free-tier guard)"
    ak = os.environ.get("R2_ACCESS_KEY_ID") or os.environ.get("AWS_ACCESS_KEY_ID")
    sk = os.environ.get("R2_SECRET_ACCESS_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY")
    ep = os.environ.get("R2_ENDPOINT")
    alist = [sys.executable, str(Path(__file__).with_name("alist.py")), "upload", "--remote-dir", a.remote_dir]
    if not (ak and sk and ep):
        print("::warning::R2 env missing, direct AList upload")
        return subprocess.run(alist + [str(f) for f in files]).returncode
    prefix = f"artifacts/{os.environ.get('GITHUB_RUN_ID','local')}-{uuid.uuid4().hex[:8]}"
    keys = []
    try:
        with tempfile.TemporaryDirectory() as td:
            pulled = []
            for f in files:
                key = f"{prefix}/{f.name}"; keys.append(key)
                data = f.read_bytes()
                sign("PUT", key, data, ak, sk, ep)
                back = sign("GET", key, b"", ak, sk, ep)
                assert hashlib.sha256(back).hexdigest() == hashlib.sha256(data).hexdigest(), f"sha mismatch {f.name}"
                out = Path(td) / f.name; out.write_bytes(back); pulled.append(str(out))
                print(f"R2 staged+verified {f.name} {len(data)} bytes")
            rc = subprocess.run(alist + pulled).returncode
            return rc
    finally:
        for key in keys:
            try:
                sign("DELETE", key, b"", ak, sk, ep); print(f"R2 deleted {key}")
            except Exception as e:
                print(f"::warning::R2 delete failed {key}: {e} (1-day lifecycle will clean)")

if __name__ == "__main__":
    raise SystemExit(main())
