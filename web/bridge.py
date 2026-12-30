"""Демоверсія у браузері: той самий обробник, що й у server.py, але без мережі."""
import ctypes
import hashlib
import io
import shutil
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

if not hasattr(hashlib, "scrypt"):
    # у браузерному Python немає scrypt; тут лише вигадані дані й відомий усім пароль demo
    hashlib.scrypt = lambda pw, *, salt, **k: hashlib.sha256(salt + pw).digest()

import core
import extra
import seed
import server

ROOT = SRV = None
COOKIES = {}


class Bridge(server.Handler):
    def __init__(self, method, url, body):
        self.command, self.path, self.rfile = method, url, io.BytesIO(body)
        self.client_address, self.server = ("127.0.0.1", 0), SRV
        self.headers = {"Host": f"localhost:{server.PORT}", "X-CRM": "1", "Content-Length": str(len(body)), "Cookie": "; ".join(f"{k}={v}" for k, v in COOKIES.items())}
        self.out = None

    def reply(self, code, body, ctype="application/json", headers=()):
        if not isinstance(body, bytes):
            body = server.json.dumps(body, ensure_ascii=False).encode()
        name = ""
        for k, v in headers:
            if k == "Set-Cookie":
                n, _, val = v.split(";")[0].partition("=")
                COOKIES[n] = val
            elif k == "Content-Disposition":
                name = unquote(v.split("''")[-1])
        self.out = [code, ctype, name, body]


def handle(method, url, body):
    h = Bridge(method, url, (body or "").encode())
    h.handle_any()
    return h.out


def start(root, login):
    global ROOT, SRV
    ROOT = Path(root)
    db = ROOT / "crm.db"
    if not db.exists():
        seed.build(db, ROOT / "logins.txt")
        (ROOT / "logins.txt").unlink()
        con = core.connect(db)
        con.execute("UPDATE users SET pass=?", (core.hash_pass("demo"),))
        con.close()
    files = ROOT / "files"
    files.mkdir(exist_ok=True)
    SRV = SimpleNamespace(db=db, files=files, server_address=("", server.PORT))
    con = core.connect(db)
    core.init(con)
    con.close()
    handle("POST", "/api/login", server.json.dumps(dict(login=login, password="demo")))


def tick():
    con = core.connect(SRV.db)
    try:
        with core.tx(con):
            extra.tick(con)
    finally:
        con.close()


def wipe():
    for p in ROOT.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
