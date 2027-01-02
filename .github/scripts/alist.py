#!/usr/bin/env python3
"""AList helper for CI artifact upload/download/prune.

Credentials come from the environment (ALIST_BASE_URL, ALIST_USERNAME,
ALIST_PASSWORD, ALIST_REMOTE_DIR) and are never printed. All remote paths
are relative to the CI user's AList base path (/自编译远程协助客户端), so the
artifact root is "/" here, with standard/ and sos/ below it.
"""
import argparse
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


def log(msg):
    print(msg, flush=True)


def die(msg):
    print(f"::error::{msg}", flush=True)
    sys.exit(1)


def norm(path):
    path = "/" + (path or "").strip("/")
    return path


def join(*parts):
    out = ""
    for part in parts:
        if part:
            p = str(part).replace(chr(92), "/").strip("/"); die(f"refusing-Windows-drive-path-{part!r}") if re.match(r"^[A-Za-z]:/", p) else None; out += "/" + p
    return out or "/"


class AList:
    def __init__(self):
        self.base = os.environ.get("ALIST_BASE_URL", "").rstrip("/")
        self.username = os.environ.get("ALIST_USERNAME", "")
        self.password = os.environ.get("ALIST_PASSWORD", "")
        self.root = norm(os.environ.get("ALIST_REMOTE_DIR", "/")); self.root = "/" if re.match(r"^/?[A-Za-z]:/Program Files/Git/?$", self.root) else self.root
        if not self.base or not self.username or not self.password:
            die("ALIST_BASE_URL / ALIST_USERNAME / ALIST_PASSWORD must be set")
        self.token = None

    def login(self):
        data = self._request(
            "POST", "/api/auth/login",
            {"username": self.username, "password": self.password},
            auth=False,
        )
        self.token = (data or {}).get("token")
        if not self.token:
            die("AList login did not return a token")
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::add-mask::{self.token}")

    def _request(self, method, path, payload=None, auth=True, timeout=180, attempt=1):
        body = None
        headers = {"Content-Type": "application/json"}
        if payload is not None:
            body = json.dumps(payload).encode()
        if auth:
            if not self.token:
                self.login()
            headers["Authorization"] = self.token
        req = urllib.request.Request(
            self.base + path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
        except Exception as e:  # network error; message has no credentials
            time.sleep(5 * attempt); return self._request(method, path, payload, auth, timeout, attempt + 1) if attempt < 5 else (_ for _ in ()).throw(RuntimeError(f"{method} {path} failed: {e}"))
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            raise RuntimeError(f"{method} {path}: non-JSON response")
        if obj.get("code") == 401 and auth and attempt < 10:
            self.token = None; time.sleep(60 + (os.getpid() % 120) + 30 * attempt); return self._request(method, path, payload, auth, timeout, attempt + 1)
        if obj.get("code") != 200:
            raise RuntimeError(
                f"{method} {path}: code={obj.get('code')} "
                f"message={obj.get('message')}")
        return obj.get("data")

    def mkdir(self, path):
        info = self.get(path); _ = None if (info and info.get("is_dir")) else self._request("POST", "/api/fs/mkdir", {"path": norm(path)})

    def list(self, path):
        data = self._request("POST", "/api/fs/list", {
            "path": norm(path), "password": "",
            "page": 1, "per_page": 1000, "refresh": True,
        })
        return (data or {}).get("content") or []

    def get(self, path):
        try:
            return self._request("POST", "/api/fs/get", {
                "path": norm(path), "password": "", "refresh": True,
            })
        except RuntimeError:
            return None

    def remove(self, directory, names):
        if names:
            self._request("POST", "/api/fs/remove",
                          {"dir": norm(directory), "names": list(names)})

    def remove_path(self, path):
        path = norm(path)
        info = self.get(path)
        if info is None:
            return
        if info.get("is_dir"):
            for item in self.list(path):
                self.remove_path(join(path, item["name"]))
        parent, _, name = path.rpartition("/")
        self.remove(parent or "/", [name])
        log(f"removed {path}")

    def upload_one(self, local, remote_dir):
        name = os.path.basename(local)
        remote = join(remote_dir, name)
        size = os.path.getsize(local)
        self.mkdir(remote_dir)
        last_err = None
        for attempt in range(1, 9):
            try:
                existing = self.get(remote)
                if existing is not None:
                    self.remove(remote_dir, [name])
                self._put(local, remote, size)
                for _ in range(200):
                    info = self.get(remote)
                    if info is not None and int(info.get("size") or -1) == size:
                        log(f"uploaded {name} ({size} bytes) -> {remote}")
                        return
                    time.sleep(3)
                raise RuntimeError("size verification failed after upload")
            except Exception as e:
                last_err = e
                log(f"upload attempt {attempt}/3 for {name} failed: {e}")
                time.sleep(10 * attempt)
        die(f"upload failed for {name}: {last_err}")

    def _put(self, local, remote, size):
        if not self.token:
            self.login()
        parsed = urllib.parse.urlparse(self.base)
        if parsed.scheme == "https":
            conn = http.client.HTTPSConnection(
                parsed.hostname, parsed.port or 443, timeout=3600)
        else:
            conn = http.client.HTTPConnection(
                parsed.hostname, parsed.port or 80, timeout=3600)
        prefix = parsed.path.rstrip("/")
        boundary = "----alistformboundary"
        crlf = chr(13) + chr(10)
        filename = remote.rsplit("/", 1)[-1]
        head = ("--" + boundary + crlf + "Content-Disposition: form-data; name=" + chr(34) + "file" + chr(34) + "; filename=" + chr(34) + filename + chr(34) + crlf + "Content-Type: application/octet-stream" + crlf + crlf).encode()
        tail = (crlf + "--" + boundary + "--" + crlf).encode()
        conn.putrequest("PUT", prefix + "/api/fs/form")
        conn.putheader("Authorization", self.token)
        conn.putheader("File-Path", urllib.parse.quote(remote))
        conn.putheader("Content-Length", str(size + len(head) + len(tail)))
        conn.putheader("Content-Type", "multipart/form-data; boundary=" + boundary)
        conn.putheader("As-Task", "true"); conn.putheader("Last-Modified", str(int(os.path.getmtime(local) * 1000)))
        conn.endheaders(); conn.send(head)
        with open(local, "rb") as f:
            while True:
                chunk = f.read(8 * 1024 * 1024)
                if not chunk:
                    break
                conn.send(chunk)
        conn.send(tail); resp = conn.getresponse()
        raw = resp.read()
        conn.close()
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            body = raw[:500].decode("utf-8", "replace"); info = self.get(remote); return None if (info and int(info.get("size") or -1) == size) else (_ for _ in ()).throw(RuntimeError(f"PUT /api/fs/put: HTTP {resp.status}, non-JSON body={body!r}"))
        if obj.get("code") == 401 and auth and attempt < 10:
            self.token = None; time.sleep(60 + (os.getpid() % 120) + 30 * attempt); return self._request(method, path, payload, auth, timeout, attempt + 1)
        if obj.get("code") != 200:
            raise RuntimeError(
                f"PUT /api/fs/put: code={obj.get('code')} "
                f"message={obj.get('message')}")

    def download_one(self, remote, local_dir):
        info = self.get(remote)
        if info is None:
            die(f"remote file not found: {remote}")
        raw_url = info.get("raw_url") or ""
        if not raw_url:
            die(f"no raw_url for {remote}")
        headers = {}
        if raw_url.startswith("/"):
            raw_url = self.base + raw_url
            if not self.token:
                self.login()
            headers["Authorization"] = self.token
        os.makedirs(local_dir, exist_ok=True)
        dest = os.path.join(local_dir, os.path.basename(remote.rstrip("/")))
        req = urllib.request.Request(raw_url, headers=headers)
        with urllib.request.urlopen(req, timeout=1800) as resp, \
                open(dest, "wb") as out:
            while True:
                chunk = resp.read(8 * 1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        expected = int(info.get("size") or -1)
        actual = os.path.getsize(dest)
        if expected >= 0 and actual != expected:
            die(f"download size mismatch for {remote}: {actual} != {expected}")
        log(f"downloaded {remote} ({actual} bytes) -> {dest}")

    def prune(self, edition, keep):
        base = join(self.root, edition)
        try:
            items = self.list(base)
        except RuntimeError as e:
            log(f"prune: cannot list {base} ({e}); nothing to do")
            return
        ver_re = re.compile(r"^\d+(\.\d+)+$")
        file_re = re.compile(r"^mumuxiezhu-(\d+(?:\.\d+)+)-")

        def key(v):
            return tuple(int(x) for x in v.split("."))

        dir_versions = sorted(
            (i["name"] for i in items
             if i.get("is_dir") and ver_re.match(i["name"])),
            key=key, reverse=True)
        kept = dir_versions[:keep]
        if len(kept) < keep:
            flat = sorted({m.group(1) for i in items if not i.get("is_dir")
                           for m in [file_re.match(i["name"])] if m},
                          key=key, reverse=True)
            for v in flat:
                if v not in kept and len(kept) < keep:
                    kept.append(v)
        log(f"prune {base}: keeping versions {kept}")
        for v in dir_versions[keep:]:
            self.remove_path(join(base, v))
        stale = [i["name"] for i in items if not i.get("is_dir")
                 and file_re.match(i["name"])
                 and file_re.match(i["name"]).group(1) not in kept]
        if stale:
            self.remove(base, stale)
            log(f"prune {base}: removed legacy flat files {stale}")

    def test(self):
        remote_dir = join(self.root, ".ci-test")
        local = "alist-ci-test.bin"
        payload = (b"alist-ci-test\n" * ((int(os.environ.get("ALIST_TEST_BYTES", "12345")) // 14) + 1))[:int(os.environ.get("ALIST_TEST_BYTES", "12345"))]
        with open(local, "wb") as f:
            f.write(payload)
        try:
            self.upload_one(local, remote_dir)
            self.download_one(join(remote_dir, local), ".ci-test-download")
            with open(os.path.join(".ci-test-download", local), "rb") as f:
                if f.read() != payload:
                    die("downloaded test file content mismatch")
            self.remove_path(remote_dir)
            if self.get(join(remote_dir, local)) is not None:
                die("test file still exists after remove")
            log("AList API test passed: login/upload/verify/download/remove")
        finally:
            for p in (local, os.path.join(".ci-test-download", local)):
                if os.path.exists(p):
                    os.remove(p)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("upload")
    p.add_argument("--remote-dir", required=True)
    p.add_argument("files", nargs="+")
    p = sub.add_parser("download")
    p.add_argument("--remote-dir", required=True)
    p.add_argument("--local-dir", required=True)
    p.add_argument("names", nargs="+")
    p = sub.add_parser("remove")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("prune")
    p.add_argument("--keep", type=int, default=2)
    p.add_argument("editions", nargs="+")
    sub.add_parser("test"); p = sub.add_parser("list"); p.add_argument("paths", nargs="+")
    args = parser.parse_args()
    client = AList()
    client.login()
    if args.cmd == "upload":
        remote_dir = join(client.root, args.remote_dir)
        for local in args.files:
            if not os.path.isfile(local):
                die(f"local file not found: {local}")
            client.upload_one(local, remote_dir)
    elif args.cmd == "download":
        for name in args.names:
            client.download_one(join(client.root, args.remote_dir, name),
                                args.local_dir)
    elif args.cmd == "remove":
        for path in args.paths:
            client.remove_path(join(client.root, path))
    elif args.cmd == "prune":
        for edition in args.editions:
            client.prune(edition, args.keep)
    elif args.cmd in ("list", "test"):
        [log(path + ": " + (", ".join(sorted(i["name"] for i in client.list(join(client.root, path)))) if client.get(join(client.root, path)) else "<missing>")) for path in getattr(args, "paths", [])]; client.test() if args.cmd == "test" else None


if __name__ == "__main__":
    main()
