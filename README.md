# Downy for Windows x64

Extract the entire folder to a writable location and double-click **Start-Downy.bat**. The server opens http://127.0.0.1:5055 in your browser. Keep the terminal open. Press Ctrl+C to stop it.

The portable build includes a private Python interpreter, standard library, Python dependencies, FFmpeg and FFprobe. No global installation is required. See runtime/versions.json for the exact versions. Keep the runtime directory with the application when moving it. The instance directory is created on first launch. Keep it private and back it up separately to preserve your accounts.

## Test the portable build

Run this in PowerShell from the extracted folder.

~~~powershell
.\runtime\python.exe -B -m unittest -v test_downy
~~~

## Rebuild from source

Only developers rebuilding the runtime need Python and FFmpeg installed. Use a clean source folder without runtime, a full Windows CPython installation (prefer 3.11 or later), and trusted static ffmpeg.exe and ffprobe.exe on PATH. The build script refuses to overwrite an existing runtime.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build_windows.py
.\Start-Downy.bat
~~~

Waitress is optional for deployment and is installed in the development environment, outside the portable launcher. The portable copy uses the local development server. Review third-party licensing and source distribution requirements before redistributing binaries.

## Supported inputs and limits

- Public HTTPS links with direct HTTPS video and audio tracks. MP4 output copies video and encodes AAC audio. Browser playback depends on the original video codec. MP3 extraction offers three bitrates. A resolution selection is an upper limit.
- Image mode accepts direct PNG, JPEG, WebP, GIF and AVIF files or the first Open Graph or Twitter preview image in public HTML. Some previews are thumbnails. Albums and authenticated posts are unsupported.
- Playlists, live streams, manifest-only formats, DRM, browser credentials and external JavaScript runtimes are excluded. YouTube and other sites can require a JS runtime or login and may return no compatible streams. Test representative links before advertising support.
- Three simultaneous jobs per process, one per browser session, 32 retained jobs, 240 seconds per job, 250 MiB per media job and 25 MiB per image. Jobs expire after 15 minutes. Reloading the same tab restores its last job while the session and server remain active.
- Accounts use usernames and passwords. Save your selected format and quality from the profile. Password recovery, email verification, advertising and payments are outside this build.

## Before public deployment

The launcher is for loopback development only. The layout adapts to phones, but another device cannot reach loopback. For remote testing use an HTTPS staging domain and a reverse proxy. Set DOWNY_ORIGIN to its exact origin without a trailing slash. Preserve the Host header, terminate TLS, enforce HTTPS and apply per-client request, connection and bandwidth limits at the edge. The app ignores forwarded client IP headers, so behind a proxy the in-process IP limits apply to the whole proxy. Configure trusted proxy handling before scaling.

Run a single Waitress process behind the proxy. For example, after setting DOWNY_ORIGIN and DOWNY_DATA in the server environment, run the following from the project folder.

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5055 server:app
```

Keep DOWNY_DATA on a private volume outside the web root. It defaults to instance and contains SQLite account data and temporary media. Back up account data separately. In-memory job ownership and rate limits reset on restart. Use a shared queue, storage and rate limiter before adding processes. Set up orphan-file cleanup after abrupt shutdowns and restrict disk usage.

**Do not expose this build directly to the internet.** Workers are subprocesses under the server account. Before public use, isolate them from the database, host files and credentials with a separate restricted environment. Enforce outbound network restrictions independently of the Python checks. Deny internal destinations, metadata endpoints, IPv6 and non-HTTPS traffic, allow only trusted DNS, and cap CPU, memory, wall time and storage. Verify redirects, resolver behavior, resource limits and abuse controls in staging. Review dependency versions, privacy and takedown policies, platform permissions and commercial rights before monetizing.

## Tests

Run `python -m unittest -v` from this folder. Tests use temporary data, simulated remote responses, real yt-dlp generic extraction and real FFmpeg conversions. They do not contact social networks.
