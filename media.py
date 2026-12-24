"""Run one media job per process. Never accept CLI options from clients."""
import ipaddress
import json
import os
import socket
import subprocess
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

BIN = Path(__file__).resolve().parent / "runtime" / "bin"


def tool(name):
    if os.name == "nt" and BIN.parent.is_dir():
        return str(BIN / (name + ".exe"))
    return name


MIB = 1024 * 1024
LIMIT = 250 * MIB
PRESETS = {
    "video": ["Best quality", "2160p", "1080p", "720p", "480p", "360p"],
    "audio": ["MP3 320k", "MP3 192k", "MP3 128k"],
    "image": ["Original"],
}


class Unavailable(Exception):
    pass


def public_ip(address):
    ip = ipaddress.ip_address(address)
    # Restrict workers to public IPv4. Exclude cloud infrastructure endpoints.
    return (ip.version == 4 and ip.is_global and not ip.is_multicast
            and not ip.is_reserved and address != "168.63.129.16"
            and not ip in ipaddress.ip_network("192.0.0.0/24"))


def valid_url(value):
    try:
        u = urlsplit(value)
        return (len(value) <= 2048 and value.startswith("https://")
                and u.port in (None, 443) and u.hostname and "." in u.hostname
                and not u.hostname.endswith((".local", ".localhost", ".internal"))
                and u.username is None and "\\" not in value
                and all(32 < ord(ch) != 127 for ch in value))
    except ValueError:
        return False


def restrict_network():
    original = socket.getaddrinfo

    def resolve(host, port, family=0, type=0, proto=0, flags=0):
        results = original(host, port, socket.AF_INET, type, proto, flags)
        if not results or any(not public_ip(r[4][0]) for r in results):
            raise OSError("Destination blocked")
        return results

    def audit(event, args):
        if event == "socket.connect":
            sock, address = args
            if sock.family != socket.AF_INET or address[1] != 443 or not public_ip(address[0]):
                raise OSError("Destination blocked")

    socket.getaddrinfo = resolve
    sys.addaudithook(audit)


def update(message, progress=0, file=None):
    print(json.dumps(dict(message=message, progress=progress, file=file)), flush=True)


class Preview(HTMLParser):
    url = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and (attrs.get("property") or attrs.get("name")) in (
                "og:image", "og:image:secure_url", "twitter:image", "twitter:image:src"):
            self.url = self.url or attrs.get("content")


def transfer(response, path, limit, start=0, span=98):
    total = int(response.headers.get("Content-Length") or 0)
    if total > limit:
        raise Unavailable("This file exceeds the download size limit.")
    size = last = 0
    with path.open("wb") as output:
        while chunk := response.read(128 * 1024):
            size += len(chunk)
            if size > limit:
                raise Unavailable("This file exceeds the download size limit.")
            output.write(chunk)
            if time.monotonic() - last > .3:
                pct = int(start + span * size / total) if total else 0
                update(f"Downloading · {size / MIB:.1f} MiB", pct)
                last = time.monotonic()
    if not size or total and size != total:
        raise Unavailable("Incomplete file. Try again.")
    return size


def image(url):
    import requests
    from PIL import Image
    session = requests.Session()
    session.trust_env = False
    session.max_redirects = 5
    for attempt in range(2):
        with session.get(url, timeout=12, stream=True, headers={"Accept-Encoding": "identity"}) as r:
            r.raise_for_status()
            if not attempt and "text/html" in r.headers.get("Content-Type", ""):
                preview = Preview()
                preview.feed(r.raw.read(1024 * 1024, decode_content=True).decode("utf8", "ignore"))
                if not preview.url:
                    raise Unavailable("No public preview found. Try a direct image link.")
                url = urljoin(r.url, preview.url)
                if not valid_url(url):
                    raise Unavailable("Try a direct HTTPS image link.")
                continue
            temp = Path("image.part")
            transfer(r.raw, temp, 25 * MIB)
            formats = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "AVIF": "avif"}
            Image.MAX_IMAGE_PIXELS = 40_000_000
            with Image.open(temp, formats=list(formats)) as img:
                ext = formats[img.format]
                img.verify()
            return temp.rename("downy." + ext)


def media(url, kind, quality):
    from yt_dlp import YoutubeDL
    from yt_dlp.networking import Request

    # Limit format selection to direct HTTPS streams.
    cap = "" if quality == "Best quality" else f"[height<={quality[:-1]}]"
    video = "bv*[protocol=https]" + cap
    audio = "ba[protocol=https]"
    fmt = (audio + "/b[protocol=https]" if kind == "audio" else
           video + "+" + audio + "/b[protocol=https]" + cap)
    options = dict(format=fmt, ffmpeg_location=str(BIN) if BIN.is_dir() else None, quiet=True, no_warnings=True, noplaylist=True, playlistend=1,
                   proxy="", socket_timeout=12, retries=1, cachedir=False, js_runtimes={},
                   enable_file_urls=False, skip_download=True, extractor_retries=1)
    command = [tool("ffmpeg"), "-nostdin", "-loglevel", "error", "-n"]
    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
        if not info or info.get("is_live") or info.get("entries") is not None:
            raise Unavailable("Use a single public video or audio link.")
        tracks = info.get("requested_formats") or [info]
        remaining = LIMIT
        for i, track in enumerate(tracks):
            if track.get("protocol") != "https" or i > 1:
                raise Unavailable("No compatible stream found.")
            temp = Path(f"track{i}")
            with ydl.urlopen(Request(track["url"], headers=track.get("http_headers", {}))) as r:
                remaining -= transfer(r, temp, remaining, i * 94 / len(tracks), 94 / len(tracks))
            command += ["-protocol_whitelist", "file", "-format_whitelist",
                        "mov,matroska,webm,mp3,aac,ogg,wav,flac,mpegts", "-i", str(temp)]
    update("Preparing your file…", 96)
    if kind == "audio":
        result = Path("downy.mp3")
        command += ["-map", "0:a:0", "-c:a", "libmp3lame", "-b:a", quality.split()[1]]
    else:
        result = Path("downy.mp4")
        command += ["-map", "0:v:0", "-map", "1:a:0" if len(tracks) == 2 else "0:a:0?",
                    "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart"]
    subprocess.run(command + ["-map_metadata", "-1", "-fs", str(LIMIT), str(result)],
                   timeout=120, check=True, stderr=subprocess.DEVNULL)
    if not 0 < result.stat().st_size < LIMIT:
        raise Unavailable("Try a smaller file or lower quality.")
    return result


if __name__ == "__main__":
    restrict_network()
    job = json.load(sys.stdin)
    try:
        update("Finding public media…")
        result = image(job["url"]) if job["type"] == "image" else media(
            job["url"], job["type"], job["quality"])
        update("Ready", 100, result.name)
    except Unavailable as exc:
        update(str(exc))
        sys.exit(1)
    except Exception:
        update("Could not retrieve this media. Check the public link or try another format.")
        sys.exit(1)

