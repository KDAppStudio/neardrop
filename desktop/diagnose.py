#!/usr/bin/env python3
"""
NearDrop - Diagnostic Test Script
Run this on your laptop WHILE the server is running to verify everything works.
"""

import urllib.request
import urllib.error
import socket
import os
import sys
import json
import io
from pathlib import Path
from datetime import datetime

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8080
SAVE_DIR    = str(Path.home() / "Pictures" / "NearDrop")

SEP = "=" * 55

def ok(msg):   print("  [PASS] %s" % msg)
def fail(msg): print("  [FAIL] %s" % msg)
def info(msg): print("  [INFO] %s" % msg)
def head(msg): print("\n%s\n  %s\n%s" % (SEP, msg, SEP))


# ── TEST 1: Save directory exists and is writable ────────────────────────────
def test_save_dir():
    head("TEST 1: Save Directory")
    save_dir = Path(SAVE_DIR)

    if save_dir.exists():
        ok("Directory exists: %s" % save_dir)
    else:
        fail("Directory does NOT exist: %s" % save_dir)
        info("The server should create it automatically on start.")
        info("Try running START_SERVER.bat as Administrator.")
        return False

    # Write a small test file
    test_file = save_dir / "__test_write__.txt"
    try:
        test_file.write_text("write test")
        test_file.unlink()
        ok("Directory is writable")
        return True
    except PermissionError:
        fail("Cannot write to directory — permission denied")
        info("Right-click START_SERVER.bat and choose 'Run as administrator'")
        return False


# ── TEST 2: Server is reachable on localhost ─────────────────────────────────
def test_server_reachable():
    head("TEST 2: Server Reachability (localhost)")
    url = "http://%s:%d/" % (SERVER_HOST, SERVER_PORT)
    try:
        with urllib.request.urlopen(url, timeout=4) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            if "WiFi Transfer" in body or "Choose Images" in body:
                ok("Server is running and serving the correct page")
                return True
            else:
                fail("Server responded but page content looks wrong")
                info("First 200 chars: %s" % body[:200])
                return False
    except urllib.error.URLError as e:
        fail("Cannot reach server at %s" % url)
        info("Reason: %s" % e.reason)
        info("Make sure START_SERVER.bat is running before this test.")
        return False


# ── TEST 3: Simulate an image upload (multipart POST) ───────────────────────
def test_upload():
    head("TEST 3: Simulated Image Upload")

    # Create a minimal valid 1x1 red PNG in memory (no file needed)
    # This is a real PNG binary — 67 bytes
    png_bytes = bytes([
        0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,  # PNG signature
        0x00,0x00,0x00,0x0D,0x49,0x48,0x44,0x52,  # IHDR chunk
        0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,
        0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,
        0xDE,0x00,0x00,0x00,0x0C,0x49,0x44,0x41,  # IDAT chunk
        0x54,0x08,0xD7,0x63,0xF8,0xCF,0xC0,0x00,
        0x00,0x00,0x02,0x00,0x01,0xE2,0x21,0xBC,
        0x33,0x00,0x00,0x00,0x00,0x49,0x45,0x4E,  # IEND chunk
        0x44,0xAE,0x42,0x60,0x82
    ])

    filename   = "diagnostic_test_%s.png" % datetime.now().strftime("%H%M%S")
    boundary   = "----TestBoundary12345"
    body_parts = [
        ("--" + boundary).encode(),
        ('Content-Disposition: form-data; name="image"; filename="%s"' % filename).encode(),
        b"Content-Type: image/png",
        b"",
        png_bytes,
        ("--" + boundary + "--").encode(),
    ]
    body = b"\r\n".join(body_parts)

    url = "http://%s:%d/upload" % (SERVER_HOST, SERVER_PORT)
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=%s" % boundary,
                 "Content-Length": str(len(body))},
    )

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            try:
                data = json.loads(raw)
                if data.get("status") == "ok":
                    ok("Upload accepted by server")
                    saved_name = data.get("filename", filename)
                    saved_path = Path(SAVE_DIR) / saved_name
                    if saved_path.exists():
                        ok("File confirmed on disk: %s" % saved_path)
                        ok("File size: %d bytes" % saved_path.stat().st_size)
                        # Clean up test file
                        saved_path.unlink()
                        info("Test file cleaned up.")
                        return True
                    else:
                        fail("Server said OK but file not found at: %s" % saved_path)
                        return False
                else:
                    fail("Server returned unexpected response: %s" % raw)
                    return False
            except json.JSONDecodeError:
                fail("Server response was not valid JSON: %s" % raw)
                return False
    except urllib.error.HTTPError as e:
        fail("Upload failed with HTTP %d: %s" % (e.code, e.reason))
        body_err = e.read().decode("utf-8", errors="ignore")
        if body_err:
            info("Server error detail: %s" % body_err[:300])
        return False
    except urllib.error.URLError as e:
        fail("Could not connect for upload: %s" % e.reason)
        return False


# ── TEST 4: Check laptop's LAN IP ────────────────────────────────────────────
def test_lan_ip():
    head("TEST 4: LAN IP (what to type on your phone)")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        ok("Your laptop's WiFi IP is: %s" % ip)
        info("On your Android phone, open Chrome and go to:")
        info("")
        info("       http://%s:%d" % (ip, SERVER_PORT))
        info("")
        info("Make sure your phone is on the SAME WiFi network.")
        return True
    except Exception as e:
        fail("Could not detect LAN IP: %s" % e)
        return False


# ── TEST 5: Check firewall by binding to the port ────────────────────────────
def test_port_open():
    head("TEST 5: Port %d Availability" % SERVER_PORT)
    # Just try connecting — if server is up, this works
    try:
        s = socket.create_connection((SERVER_HOST, SERVER_PORT), timeout=3)
        s.close()
        ok("Port %d is open and accepting connections" % SERVER_PORT)
        return True
    except ConnectionRefusedError:
        fail("Port %d is REFUSED — server is not running" % SERVER_PORT)
        info("Start the server first using START_SERVER.bat, then run this test.")
        return False
    except Exception as e:
        fail("Port check failed: %s" % e)
        return False


# ── MAIN ─────────────────────────────────────────────────────────────────────
def main():
    print()
    print(SEP)
    print("  NearDrop — Diagnostic Tool")
    print("  %s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(SEP)
    print()
    print("  Testing server at http://%s:%d" % (SERVER_HOST, SERVER_PORT))
    print("  Expected save dir : %s" % SAVE_DIR)
    print()

    results = []
    results.append(("Save Directory",    test_save_dir()))
    results.append(("Port Open",         test_port_open()))
    results.append(("Server Reachable",  test_server_reachable()))
    results.append(("Upload Works",      test_upload()))
    results.append(("LAN IP",            test_lan_ip()))

    # Summary
    head("SUMMARY")
    all_pass = True
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_pass = False
        print("  [%s] %s" % (status, name))

    print()
    if all_pass:
        print("  All tests passed! The server is working correctly.")
        print("  If your phone still can't upload, the issue is likely:")
        print("    1. Phone and laptop on different WiFi networks")
        print("    2. Windows Firewall blocking port %d" % SERVER_PORT)
        print("       Fix: Search 'Windows Firewall' > 'Allow an app' > find Python")
        print("            and check both Private and Public boxes.")
    else:
        print("  Some tests FAILED. Fix the issues above and try again.")
    print()

if __name__ == "__main__":
    main()
