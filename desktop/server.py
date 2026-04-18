#!/usr/bin/env python3
"""
NearDrop — WiFi Transfer Server
No third-party dependencies. No cgi module. Works on all Python 3.x versions.
"""

import http.server
import socketserver
import socket
import re
import argparse
import sys
import json
import threading
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

DEFAULT_SAVE_DIR = str(Path.home() / "Pictures" / "NearDrop")
DEFAULT_PORT     = 8080

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0"/>
<title>Send Images to Laptop</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Space+Mono:wght@700&display=swap');
  :root {
    --bg:#0d0d0d; --surface:#161616; --border:#2a2a2a;
    --accent:#7fff6e; --accent2:#00c2ff; --text:#f0f0f0;
    --muted:#666; --radius:16px;
  }
  * { box-sizing:border-box; margin:0; padding:0; }
  body {
    background:var(--bg); color:var(--text);
    font-family:'DM Sans',sans-serif;
    min-height:100vh; display:flex; flex-direction:column;
    align-items:center; padding:32px 20px 60px;
  }
  .logo {
    font-family:'Space Mono',monospace; font-size:13px;
    letter-spacing:3px; color:var(--accent);
    text-transform:uppercase; margin-bottom:10px; opacity:0.8;
  }
  h1 { font-size:clamp(22px,6vw,32px); font-weight:600; text-align:center; line-height:1.25; margin-bottom:6px; }
  .subtitle { color:var(--muted); font-size:13px; text-align:center; margin-bottom:40px; }
  .card {
    background:var(--surface); border:1px solid var(--border);
    border-radius:var(--radius); padding:28px 24px;
    width:100%; max-width:440px;
  }
  #fileInput { display:none; }
  .drop-zone {
    border:2px dashed var(--border); border-radius:12px;
    padding:32px 20px; text-align:center; margin-bottom:20px;
    transition:border-color 0.2s,background 0.2s;
  }
  .drop-zone.active { border-color:var(--accent); background:rgba(127,255,110,0.04); }
  .drop-icon { font-size:44px; margin-bottom:12px; display:block; }
  .drop-label { font-size:15px; font-weight:500; margin-bottom:4px; }
  .drop-hint { font-size:12px; color:var(--muted); margin-bottom:16px; }
  .choose-btn {
    display:inline-block; margin-top:8px; padding:13px 32px;
    background:transparent; color:var(--accent);
    border:1.5px solid var(--accent); border-radius:10px;
    font-family:'DM Sans',sans-serif; font-size:15px; font-weight:600;
    cursor:pointer; -webkit-tap-highlight-color:transparent;
  }
  .choose-btn:active { background:var(--accent); color:#0d0d0d; }
  #preview-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:20px; }
  #preview-grid img { width:100%; aspect-ratio:1; object-fit:cover; border-radius:8px; border:1px solid var(--border); }
  .file-count { font-size:13px; color:var(--accent2); margin-bottom:16px; font-weight:500; }
  .send-btn {
    width:100%; padding:16px; background:var(--accent); color:#0d0d0d;
    border:none; border-radius:12px; font-family:'DM Sans',sans-serif;
    font-size:15px; font-weight:600; cursor:pointer;
    display:flex; align-items:center; justify-content:center; gap:8px;
    -webkit-tap-highlight-color:transparent;
  }
  .send-btn:active { opacity:0.85; }
  .send-btn:disabled { opacity:0.35; cursor:not-allowed; }
  .progress-wrap { margin-top:20px; display:none; }
  .progress-bar-bg { background:var(--border); border-radius:99px; height:6px; overflow:hidden; margin-bottom:8px; }
  .progress-bar-fill {
    height:100%; background:linear-gradient(90deg,var(--accent),var(--accent2));
    border-radius:99px; width:0%; transition:width 0.3s ease;
  }
  .progress-text { font-size:12px; color:var(--muted); text-align:center; }
  .result-msg { margin-top:20px; padding:14px 16px; border-radius:10px; font-size:13px; font-weight:500; text-align:center; display:none; }
  .result-msg.success { background:rgba(127,255,110,0.08); border:1px solid rgba(127,255,110,0.25); color:var(--accent); }
  .result-msg.error   { background:rgba(255,80,80,0.08);  border:1px solid rgba(255,80,80,0.25);  color:#ff6b6b; }
  .save-path { margin-top:28px; font-size:11px; color:var(--muted); text-align:center; font-family:'Space Mono',monospace; word-break:break-all; }
  .save-path span { color:var(--accent2); }
</style>
</head>
<body>
<div class="logo">WiFi Transfer</div>
<h1>Send Images<br>to Laptop</h1>
<p class="subtitle">Same WiFi &middot; No cables &middot; No apps</p>

<div class="card">
  <input type="file" id="fileInput" accept="image/*,video/*" multiple/>
  <div class="drop-zone" id="dropZone">
    <span class="drop-icon">&#128247;</span>
    <div class="drop-label">Choose images or videos</div>
    <div class="drop-hint">JPG, PNG, HEIC, MP4, MOV &amp; more</div>
    <button class="choose-btn" type="button" id="chooseBtn">+ Choose Files</button>
  </div>

  <div id="preview-grid"></div>
  <div class="file-count" id="fileCount" style="display:none"></div>

  <button class="send-btn" id="sendBtn" disabled onclick="uploadFiles()">
    &#8679; Send Files to Laptop
  </button>

  <div class="progress-wrap" id="progressWrap">
    <div class="progress-bar-bg"><div class="progress-bar-fill" id="progressFill"></div></div>
    <div class="progress-text" id="progressText">Uploading...</div>
  </div>
  <div class="result-msg" id="resultMsg"></div>
</div>

<div class="save-path">Saving to: <span>SAVE_DIR_PLACEHOLDER</span></div>

<script>
var fileInput    = document.getElementById('fileInput');
var chooseBtn    = document.getElementById('chooseBtn');
var sendBtn      = document.getElementById('sendBtn');
var previewGrid  = document.getElementById('preview-grid');
var fileCount    = document.getElementById('fileCount');
var progressWrap = document.getElementById('progressWrap');
var progressFill = document.getElementById('progressFill');
var progressText = document.getElementById('progressText');
var resultMsg    = document.getElementById('resultMsg');
var selectedFiles = [];

chooseBtn.addEventListener('click', function(e) {
  e.preventDefault();
  e.stopPropagation();
  fileInput.value = '';
  fileInput.click();
});

fileInput.addEventListener('change', function() {
  selectedFiles = Array.from(fileInput.files);
  previewGrid.innerHTML = '';
  resultMsg.style.display = 'none';
  if (!selectedFiles.length) { sendBtn.disabled = true; fileCount.style.display = 'none'; return; }
  fileCount.style.display = 'block';
  fileCount.textContent = selectedFiles.length + ' image' + (selectedFiles.length > 1 ? 's' : '') + ' selected';
  sendBtn.disabled = false;
  chooseBtn.textContent = 'Change Selection';
  selectedFiles.slice(0, 9).forEach(function(f) {
    var r = new FileReader();
    r.onload = function(ev) { var img = document.createElement('img'); img.src = ev.target.result; previewGrid.appendChild(img); };
    r.readAsDataURL(f);
  });
});

async function uploadFiles() {
  if (!selectedFiles.length) return;
  sendBtn.disabled = true;
  progressWrap.style.display = 'block';
  resultMsg.style.display = 'none';
  var uploaded = 0, failed = 0;
  for (var i = 0; i < selectedFiles.length; i++) {
    var file = selectedFiles[i];
    progressText.textContent = 'Uploading ' + (i+1) + ' / ' + selectedFiles.length + ' — ' + file.name;
    progressFill.style.width = ((i / selectedFiles.length) * 100) + '%';
    var fd = new FormData();
    fd.append('image', file);
    try {
      var res = await fetch('/upload', { method: 'POST', body: fd });
      if (res.ok) uploaded++; else failed++;
    } catch(err) { failed++; }
  }
  progressFill.style.width = '100%';
  progressText.textContent = 'Done!';
  resultMsg.style.display = 'block';
  if (failed === 0) {
    resultMsg.className = 'result-msg success';
    resultMsg.textContent = 'Done! ' + uploaded + ' image' + (uploaded > 1 ? 's' : '') + ' saved to your laptop!';
  } else {
    resultMsg.className = 'result-msg error';
    resultMsg.textContent = uploaded + ' saved, ' + failed + ' failed.';
  }
  sendBtn.disabled = false; selectedFiles = []; fileInput.value = '';
  previewGrid.innerHTML = ''; fileCount.style.display = 'none';
  chooseBtn.textContent = '+ Choose Images';
}
</script>
</body>
</html>
"""


def parse_multipart(data, boundary):
    """
    Robust multipart parser — handles React Native, Android Chrome, and browser uploads.
    Returns list of (filename, file_bytes) tuples.
    """
    if isinstance(boundary, str):
        boundary = boundary.encode()

    # Strip quotes if present
    boundary = boundary.strip(b'"').strip(b"'")
    delimiter = b"--" + boundary
    parts = data.split(delimiter)
    results = []

    for part in parts:
        if part in (b"", b"--", b"--\r\n", b"--\n", b"\r\n", b"\n"):
            continue
        if part.startswith(b"--"):
            continue

        # Split headers from body — handle both \r\n\r\n and \n\n
        if b"\r\n\r\n" in part:
            headers_raw, body = part.split(b"\r\n\r\n", 1)
        elif b"\n\n" in part:
            headers_raw, body = part.split(b"\n\n", 1)
        else:
            continue

        # Strip trailing CRLF added by multipart spec
        if body.endswith(b"\r\n"):
            body = body[:-2]
        elif body.endswith(b"\n"):
            body = body[:-1]

        headers_text = headers_raw.decode("utf-8", errors="ignore")

        # Extract filename — handles both quoted and unquoted, and filename*= variants
        fname_match = re.search(
            r'filename\*?=["\']?(?:UTF-8\'\')?([^"\'\r\n;]+)["\']?',
            headers_text, re.IGNORECASE
        )
        if not fname_match:
            continue

        filename = fname_match.group(1).strip().strip('"').strip("'")
        if filename and len(body) > 0:
            results.append((filename, body))

    return results


def make_handler(save_dir, on_file_received=None):
    class Handler(http.server.BaseHTTPRequestHandler):

        def log_message(self, fmt, *args):
            print("  [%s] %s" % (datetime.now().strftime('%H:%M:%S'), fmt % args))

        def log_error(self, fmt, *args):
            pass  # suppress noise

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                page = HTML_PAGE.replace("SAVE_DIR_PLACEHOLDER", str(save_dir))
                self._send_html(page)
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/upload":
                self.send_error(404)
                return

            content_type = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in content_type:
                self.send_error(400, "Expected multipart/form-data")
                return

            # Extract boundary — handle quoted and unquoted variants
            boundary_match = re.search(r'boundary=["\'"]?([^"\'"\s;]+)["\'"]?', content_type)
            if not boundary_match:
                self.send_error(400, "No boundary found in Content-Type")
                return
            boundary = boundary_match.group(1)

            # Read full body
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                self.send_error(400, "Empty request body")
                return
            body = self.rfile.read(length)

            # Parse multipart
            files = parse_multipart(body, boundary)

            if not files:
                self.send_error(400, "No image found in request")
                return

            filename, file_bytes = files[0]
            original_name = Path(filename).name
            stem   = Path(original_name).stem
            suffix = Path(original_name).suffix or ".jpg"
            ts     = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:20]
            dest   = save_dir / ("%s_%s%s" % (stem, ts, suffix))

            try:
                dest.write_bytes(file_bytes)
                print("  Saved: %s  (%.1f KB)" % (dest.name, len(file_bytes) / 1024))
                if on_file_received:
                    on_file_received(str(dest), len(file_bytes))
                self._send_json({"status": "ok", "filename": dest.name})
            except Exception as e:
                print("  Error saving file: %s" % e)
                self.send_error(500, str(e))

        def _send_html(self, html):
            enc = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", len(enc))
            self.end_headers()
            self.wfile.write(enc)

        def _send_json(self, data):
            body = json.dumps(data).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", len(body))
            self.end_headers()
            self.wfile.write(body)

    return Handler


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, *args, max_workers=10, **kwargs):
        self._pool = ThreadPoolExecutor(max_workers=max_workers)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        # Submit each request to the thread pool instead of spawning a new thread
        self._pool.submit(self._process_request_thread, request, client_address)

    def _process_request_thread(self, request, client_address):
        try:
            self.finish_request(request, client_address)
        except Exception:
            self.handle_error(request, client_address)
        finally:
            self.shutdown_request(request)

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, ConnectionResetError):
            return
        socketserver.TCPServer.handle_error(self, request, client_address)

    def server_close(self):
        self._pool.shutdown(wait=False)
        super().server_close()


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class ServerThread(threading.Thread):
    """Run the HTTP server in a background daemon thread."""

    def __init__(self, save_dir, port=DEFAULT_PORT, on_file_received=None):
        super().__init__(daemon=True)
        self.save_dir = Path(save_dir)
        self.port = port
        self.on_file_received = on_file_received
        self._httpd = None
        self._stopped = threading.Event()

    def run(self):
        self.save_dir.mkdir(parents=True, exist_ok=True)
        handler = make_handler(self.save_dir, self.on_file_received)
        try:
            with ReusableTCPServer(("", self.port), handler) as httpd:
                self._httpd = httpd
                httpd.serve_forever()
        except OSError as e:
            print("Server error: %s" % e)
        finally:
            self._stopped.set()

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
        self._stopped.wait(timeout=3.0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-dir", default=DEFAULT_SAVE_DIR)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    save_dir = Path(args.save_dir)
    try:
        save_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        print("Cannot create directory: %s" % save_dir)
        sys.exit(1)

    ip, port = get_local_ip(), args.port
    handler  = make_handler(save_dir)

    try:
        with ReusableTCPServer(("", port), handler) as httpd:
            print()
            print("=" * 52)
            print("  WiFi Image Transfer - Server Running")
            print("=" * 52)
            print("  Saving to : %s" % save_dir)
            print("  Open on your Android phone:")
            print()
            print("       http://%s:%d" % (ip, port))
            print()
            print("  Press Ctrl+C to stop")
            print("=" * 52)
            print()
            httpd.serve_forever()
    except OSError as e:
        print("Could not start on port %d: %s" % (port, e))
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n  Server stopped.\n")


if __name__ == "__main__":
    main()
