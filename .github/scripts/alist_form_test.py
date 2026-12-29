#!/usr/bin/env python3
"""Diagnostic: multipart /api/fs/form upload vs stream /api/fs/put.

Prints each stage (login/mkdir/form/list/get/remove) so the exact failing
interface is visible. Credentials come from the environment, never printed.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from alist import AList, join, log  # noqa: E402


def main():
    client = AList()
    log("stage: POST /api/auth/login")
    client.login()
    log("login ok")
    remote_dir = join(client.root, ".ci-test-form")
    log(f"stage: POST /api/fs/mkdir {remote_dir}")
    client.mkdir(remote_dir)
    log("mkdir ok")
    name = "alist-form-test.txt"
    payload = b"alist-form-test\n" * 100
    boundary = "----alistformtestboundary"
    body = b"".join([
        f"--{boundary}\r\n".encode(),
        (f'Content-Disposition: form-data; name="file"; '
         f'filename="{name}"\r\n').encode(),
        b"Content-Type: text/plain\r\n\r\n",
        payload,
        f"\r\n--{boundary}--\r\n".encode(),
    ])
    remote = join(remote_dir, name)
    log(f"stage: PUT /api/fs/form File-Path={remote} bytes={len(payload)}")
    req = urllib.request.Request(
        client.base + "/api/fs/form", data=body, method="PUT",
        headers={
            "Authorization": client.token,
            "File-Path": urllib.parse.quote(remote),
            "As-Task": "false",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        })
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            raw = resp.read()
    except Exception as e:
        raw = e.read() if hasattr(e, "read") else b""
        log(f"form upload HTTP error: {e} body={raw[:500]!r}")
        raise
    obj = json.loads(raw.decode("utf-8", "replace"))
    log(f"form upload response code={obj.get('code')} "
        f"message={obj.get('message')}")
    if obj.get("code") != 200:
        sys.exit(1)
    log(f"stage: POST /api/fs/list {remote_dir}")
    items = client.list(remote_dir)
    log(f"list ok: {[(i['name'], i.get('size')) for i in items]}")
    log(f"stage: POST /api/fs/get {remote}")
    info = client.get(remote)
    log(f"get ok: size={info and info.get('size')}")
    if not info or int(info.get("size") or -1) != len(payload):
        log("size verification failed")
        sys.exit(1)
    log(f"stage: POST /api/fs/remove {remote_dir}")
    client.remove_path(remote_dir)
    log("AList form API test passed")


if __name__ == "__main__":
    main()
