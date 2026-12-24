import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

tmp = tempfile.TemporaryDirectory()
os.environ["DOWNY_DATA"] = tmp.name
os.environ["DOWNY_ORIGIN"] = "http://127.0.0.1:5055"
import server
import media


class Response(io.BytesIO):
    def __init__(self, data, mime="video/mp4"):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data)), "Content-Type": mime}
        self.url = "https://example.org/page"
        self.raw = self

    def raise_for_status(self):
        pass

    def read(self, n=-1, **kwargs):
        return super().read(n)


class Downy(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()
        self.origin = server.ORIGIN
        self.options = dict(base_url=self.origin, headers={"Origin": self.origin})
        self.client.get("/api/me", **self.options)
        self.data = dict(username="testuser", password="test_password_123",
                         type="video", quality="Best quality")

    def post(self, action, **values):
        return self.client.post("/api/"+action, json=values, **self.options)

    def test_account(self):
        self.assertEqual(self.post("register", **self.data).json["user"]["username"], "testuser")
        self.assertEqual(self.post("register", **self.data).status_code, 409)
        self.assertEqual(self.post("profile", display="Reader", type="audio",
                                   quality="MP3 192k").json["user"]["name"], "Reader")
        self.assertIsNone(self.post("logout").json["user"])
        self.assertEqual(self.post("profile").status_code, 401)
        self.assertEqual(self.post("login", **dict(self.data, password="wrong_password")).status_code, 401)
        self.assertEqual(self.post("login", **self.data).json["user"]["quality"], "MP3 192k")
        self.assertIsNone(self.post("delete", **self.data).json["user"])
        self.assertEqual(self.post("login", **self.data).status_code, 401)

    def test_security(self):
        for url in ("file:///abc", "http://example.org", "https://user@example.org",
                    "https://example.org:123", "https://localhost", "https://bad.test\\path"):
            self.assertFalse(media.valid_url(url))
        for ip in ("127.0.0.1", "169.254.169.254", "10.0.0.5", "::1", "100.64.0.1",
                   "192.168.3.4", "224.0.0.2", "168.63.129.16"):
            self.assertFalse(media.public_ip(ip))
        self.assertTrue(media.public_ip("8.8.8.8"))
        self.assertEqual(self.client.post("/api/jobs", base_url=self.origin, json={},
                         headers={"Origin": "https://evil.test"}).status_code, 403)
        self.assertEqual(self.post("jobs", url="https://example.org", type="audio",
                                   quality="--config-location").status_code, 400)
        with self.assertRaises(media.Unavailable):
            media.transfer(Response(b"test"), Path(tmp.name)/"temp", 3)

    def test_worker_and_isolation(self):
        response = self.post("jobs", url="https://127.0.0.1/a.png", type="image", quality="Original")
        key = response.json["id"]
        stranger = server.app.test_client()
        stranger.get("/api/me", **self.options)
        for path in ("jobs", "file"):
            self.assertEqual(stranger.get(f"/api/{path}/{key}", **self.options).status_code, 404)
        for _ in range(100):
            state = self.client.get("/api/jobs/"+key, **self.options).json["state"]
            if state != "running":
                break
            time.sleep(.1)
        self.assertEqual(state, "error")
        job = server.jobs[key]
        output = job["dir"]/"downy.png"
        output.write_bytes(b"test")
        job.update(state="done", file=output)
        with self.client.get("/api/file/"+key, **self.options) as result:
            self.assertEqual(result.data, b"test")
        self.assertEqual(stranger.get("/api/file/"+key, **self.options).status_code, 404)
        job["expires"] = 1
        self.assertEqual(self.client.get("/api/file/"+key, **self.options).status_code, 404)

    def test_image(self):
        from PIL import Image
        data = io.BytesIO()
        Image.new("RGB", (3, 3)).save(data, "PNG")
        page = b'<meta property="og:image" content="/media/photo.png">'
        with patch("requests.Session.get", side_effect=[Response(page, "text/html"),
                   Response(data.getvalue(), "image/png")]) as fetch:
            result = media.image("https://example.org/page")
            self.assertEqual(result.read_bytes(), data.getvalue())
            self.assertEqual(fetch.call_args.args[0], "https://example.org/media/photo.png")

    def test_conversion(self):
        subprocess.run([media.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "color=size=128x128",
                        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "1", "sample.mp4"], check=True)
        from yt_dlp.networking import Response as YtResponse
        url = "https://example.org/video.mp4"
        def serve(request):
            data = Path("sample.mp4").read_bytes()
            return YtResponse(io.BytesIO(data), url, {"Content-Type": "video/mp4",
                                                      "Content-Length": str(len(data))})
        with patch("yt_dlp.YoutubeDL.urlopen", side_effect=serve):
            for kind, q in [("video", "Best quality"), ("audio", "MP3 192k")]:
                result = media.media(url, kind, q)
                self.assertGreater(result.stat().st_size, 100)
                subprocess.run([media.tool("ffprobe"), "-v", "error", str(result)], check=True)

    def tearDown(self):
        os.chdir(server.ROOT)

    def run(self, result=None):
        with tempfile.TemporaryDirectory() as work:
            os.chdir(work)
            return super().run(result)

