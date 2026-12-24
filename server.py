"""Downy single-host server. Run behind a TLS proxy for remote access."""
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict, deque
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, abort, g, jsonify, request, send_file
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from media import PRESETS, valid_url

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("DOWNY_DATA", ROOT / "instance")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
ORIGIN = os.getenv("DOWNY_ORIGIN", "http://127.0.0.1:5055")
SECURE = ORIGIN.startswith("https://")
COOKIE = "__Host-downy" if SECURE else "downy"
HOSTS = {urlsplit(ORIGIN).netloc} if SECURE else {"localhost:5055", "127.0.0.1:5055"}
TTL = 7 * 86400
app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=8192, USE_X_SENDFILE=False)
lock = threading.RLock()
jobs = {}
rates = defaultdict(deque)


def database():
    db = sqlite3.connect(DATA / "accounts.sqlite", timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


with closing(database()) as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT,
      name TEXT, type TEXT, quality TEXT);
    CREATE TABLE IF NOT EXISTS sessions (
      token TEXT PRIMARY KEY, uid INTEGER REFERENCES users(id) ON DELETE CASCADE,
      expires INTEGER);
    """)


def limit(key, count, interval):
    now = time.time()
    with lock:
        q = rates[(key, request.remote_addr)]
        while q and q[0] < now - interval:
            q.popleft()
        if len(q) >= count:
            abort(429, "Too many attempts. Please try again later.")
        q.append(now)


def rotate(uid=None):
    raw = secrets.token_urlsafe(32)
    key = hashlib.sha256(raw.encode()).hexdigest()
    with closing(database()) as db, db:
        db.execute("DELETE FROM sessions WHERE token=? OR expires<?", (g.key, time.time()))
        db.execute("INSERT INTO sessions VALUES (?,?,?)", (key, uid, time.time()+TTL))
    g.cookie = raw
    g.key = key


@app.before_request
def guard():
    if request.host not in HOSTS:
        abort(403)
    if not request.path.startswith("/api/"):
        return
    if request.method == "POST":
        valid = ORIGIN if SECURE else "http://" + request.host
        if request.headers.get("Origin") != valid or request.mimetype != "application/json":
            abort(403)
        g.data = request.get_json()
        if not isinstance(g.data, dict) or any(not isinstance(v, str) for v in g.data.values()):
            abort(400)
    g.key = hashlib.sha256(request.cookies.get(COOKIE, "").encode()).hexdigest()
    with closing(database()) as db:
        session = db.execute("SELECT uid FROM sessions WHERE token=? AND expires>?",
                             (g.key, time.time())).fetchone()
        if not session:
            if request.path != "/api/me":
                abort(401, "Session expired. Refresh the page.")
            limit("sessions", 60, 60)
            rotate()
        g.user = db.execute("SELECT * FROM users WHERE id=?",
                            (session["uid"],)).fetchone() if session else None


@app.after_request
def headers(response):
    if hasattr(g, "cookie"):
        response.set_cookie(COOKIE, g.cookie, secure=SECURE, httponly=True,
                            samesite="Strict", max_age=TTL)
    response.headers.update({
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY", "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; "
                                   "frame-ancestors 'none'; form-action 'self'",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cache-Control": "no-store",
    })
    return response


@app.errorhandler(HTTPException)
def error(exc):
    return jsonify(error=exc.description), exc.code


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/api/me")
def me():
    return jsonify(user={k: g.user[k] for k in ("username", "name", "type", "quality")}
                   if g.user else None)


def preset():
    kind, quality = g.data.get("type"), g.data.get("quality")
    if quality not in PRESETS.get(kind, ()):
        abort(400, "Invalid format.")
    return kind, quality


def password():
    pwd = g.data.get("password", "")
    if not 12 <= len(pwd) <= 128:
        abort(400, "Use 12 to 128 characters for your password.")
    return pwd


auth_slots = threading.BoundedSemaphore(3)


@app.post("/api/<action>")
def auth(action):
    if action == "logout":
        rotate()
        return jsonify(user=None)
    if action not in {"register", "login", "delete", "profile"}:
        abort(404)
    limit("account", 12, 60)
    if not auth_slots.acquire(False):
        abort(429)
    try:
        with closing(database()) as db, db:
            if action in {"profile", "delete"}:
                if not g.user:
                    abort(401)
                if action == "delete":
                    if not check_password_hash(g.user["password"], password()):
                        abort(403, "Incorrect password.")
                    db.execute("DELETE FROM users WHERE id=?", (g.user["id"],))
                    db.commit()
                    rotate()
                    return jsonify(user=None)
                name = g.data.get("display", "").strip()
                if not 1 <= len(name) <= 30 or not name.isprintable():
                    abort(400, "Choose a display name of 1–30 characters.")
                db.execute("UPDATE users SET name=?, type=?, quality=? WHERE id=?",
                           (name, *preset(), g.user["id"]))
                username = g.user["username"]
            else:
                username = g.data.get("username", "").lower()
                if not re.fullmatch("[a-z0-9_]{3,32}", username):
                    abort(400, "Enter a valid username.")
                pwd = password()
                limit("name:" + username, 8, 300)
                if action == "register":
                    limit("signup", 5, 3600)
                    try:
                        db.execute("INSERT INTO users VALUES(NULL,?,?,?,?,?)",
                                   (username, generate_password_hash(pwd, method="scrypt:32768:8:3"),
                                    username, *preset()))
                    except sqlite3.IntegrityError:
                        abort(409, "That username is unavailable.")
            g.user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            if action == "login":
                if not g.user:
                    generate_password_hash(pwd, method="scrypt:32768:8:3")
                if not g.user or not check_password_hash(g.user["password"], pwd):
                    abort(401, "Invalid username or password.")
            db.commit()
            if action != "profile":
                rotate(g.user["id"])
            return me()
    finally:
        auth_slots.release()


def terminate(proc):
    if proc and proc.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           capture_output=True, timeout=10)
        else:
            import signal
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def run(job, payload):
    proc = timer = None
    message = "Download failed. Please try again."
    output = None
    try:
        proc = subprocess.Popen([sys.executable, "-I", str(ROOT / "media.py")],
                                cwd=job["dir"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")
        timer = threading.Timer(240, terminate, [proc])
        timer.start()
        with lock:
            job["proc"] = proc
            if job.get("cancel"):
                return
        proc.stdin.write(json.dumps(payload).encode())
        proc.stdin.close()
        for line in proc.stdout:
            data = json.loads(line)
            message = data["message"]
            with lock:
                job.update(message=message, progress=data["progress"])
            if data["file"] and re.fullmatch(r"downy\.(mp4|mp3|jpg|png|webp|avif|gif)", data["file"]):
                output = job["dir"] / data["file"]
        if proc.wait() != 0:
            output = None
            if message.startswith(("Downloading", "Preparing", "Finding")):
                message = "Processing stopped. Try a smaller file."
    except Exception:
        output = None
        message = "The download worker could not finish."
    finally:
        if timer:
            timer.cancel()
        if proc:
            terminate(proc)
            proc.wait()
            proc.stdout.close()
            proc.stdin.close()
        if job.get("cancel"):
            output, message = None, "Download cancelled."
        for item in job["dir"].iterdir():
            if item != output:
                item.unlink(missing_ok=True)
        with lock:
            job.update(state="done" if output else "error", message=message, file=output,
                       expires=time.time()+900, proc=None)


@app.post("/api/jobs")
def create():
    limit("downloads", 20, 600)
    url = g.data.get("url", "")
    if not valid_url(url):
        abort(400, "Paste a public HTTPS link.")
    kind, quality = preset()
    with lock:
        running = [j for j in jobs.values() if j["state"] == "running"]
        if len(jobs) >= 32 or len(running) >= 3 or any(j["owner"] == g.key for j in running):
            abort(429, "Download capacity reached. Please try again shortly.")
        key = secrets.token_urlsafe(24)
        job = jobs[key] = dict(owner=g.key, state="running", message="Starting…", progress=0,
                               dir=Path(tempfile.mkdtemp(prefix="job-", dir=DATA)))
        threading.Thread(target=run, args=(job, dict(url=url, type=kind, quality=quality)),
                         daemon=True).start()
    return jsonify(id=key), 202


def owned(key):
    job = jobs.get(key)
    if not job or job["owner"] != g.key or job.get("expires", float("inf")) < time.time():
        abort(404, "File unavailable or expired.")
    return job


@app.get("/api/jobs/<key>")
def status(key):
    with lock:
        job = owned(key)
        return jsonify({k: job[k] for k in ("state", "message", "progress")})


@app.post("/api/cancel/<key>")
def cancel(key):
    with lock:
        job = owned(key)
        job["cancel"] = True
        proc = job.get("proc")
    terminate(proc)
    return jsonify(ok=True)


@app.get("/api/file/<key>")
def file(key):
    with lock:
        job = owned(key)
        if job["state"] != "done":
            abort(404)
        return send_file(job["file"], as_attachment=True, mimetype="application/octet-stream")


def cleanup():
    while True:
        with lock:
            now = time.time()
            for key, job in list(jobs.items()):
                if job.get("expires", float("inf")) <= now:
                    shutil.rmtree(job["dir"], ignore_errors=True)
                    del jobs[key]
            for key, stamps in list(rates.items()):
                if stamps[-1] < now-3600:
                    del rates[key]
        time.sleep(30)


for path in DATA.glob("job-*"):
    if path.is_dir() and time.time() - path.stat().st_mtime > 900:
        shutil.rmtree(path, ignore_errors=True)
threading.Thread(target=cleanup, daemon=True).start()

if __name__ == "__main__":
    import webbrowser
    from werkzeug.serving import make_server

    with make_server("127.0.0.1", 5055, app, threaded=True) as httpd:
        print("Downy is running locally at http://127.0.0.1:5055. Press Ctrl+C to stop.")
        if "--open" in sys.argv and not SECURE:
            webbrowser.open("http://127.0.0.1:5055")
        httpd.serve_forever()

