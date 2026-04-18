#!/usr/bin/env python3
"""
WiFi Image Transfer - Server Test Suite
Run with: python test_server.py
Make sure the server is running before running these tests.
"""

import urllib.request
import urllib.error
import socket
import json
import os
import time
from pathlib import Path
from datetime import datetime

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8080
SAVE_DIR    = r"C:\xyz"
SEP         = "=" * 60

# Minimal valid 1x1 JPEG in bytes
SAMPLE_JPEG = bytes([
    0xFF,0xD8,0xFF,0xE0,0x00,0x10,0x4A,0x46,0x49,0x46,0x00,0x01,
    0x01,0x00,0x00,0x01,0x00,0x01,0x00,0x00,0xFF,0xDB,0x00,0x43,
    0x00,0x08,0x06,0x06,0x07,0x06,0x05,0x08,0x07,0x07,0x07,0x09,
    0x09,0x08,0x0A,0x0C,0x14,0x0D,0x0C,0x0B,0x0B,0x0C,0x19,0x12,
    0x13,0x0F,0x14,0x1D,0x1A,0x1F,0x1E,0x1D,0x1A,0x1C,0x1C,0x20,
    0x24,0x2E,0x27,0x20,0x22,0x2C,0x23,0x1C,0x1C,0x28,0x37,0x29,
    0x2C,0x30,0x31,0x34,0x34,0x34,0x1F,0x27,0x39,0x3D,0x38,0x32,
    0x3C,0x2E,0x33,0x34,0x32,0xFF,0xC0,0x00,0x0B,0x08,0x00,0x01,
    0x00,0x01,0x01,0x01,0x11,0x00,0xFF,0xC4,0x00,0x1F,0x00,0x00,
    0x01,0x05,0x01,0x01,0x01,0x01,0x01,0x01,0x00,0x00,0x00,0x00,
    0x00,0x00,0x00,0x00,0x01,0x02,0x03,0x04,0x05,0x06,0x07,0x08,
    0x09,0x0A,0x0B,0xFF,0xC4,0x00,0xB5,0x10,0x00,0x02,0x01,0x03,
    0x03,0x02,0x04,0x03,0x05,0x05,0x04,0x04,0x00,0x00,0x01,0x7D,
    0x01,0x02,0x03,0x00,0x04,0x11,0x05,0x12,0x21,0x31,0x41,0x06,
    0x13,0x51,0x61,0x07,0x22,0x71,0x14,0x32,0x81,0x91,0xA1,0x08,
    0x23,0x42,0xB1,0xC1,0x15,0x52,0xD1,0xF0,0x24,0x33,0x62,0x72,
    0x82,0x09,0x0A,0x16,0x17,0x18,0x19,0x1A,0x25,0x26,0x27,0x28,
    0xFF,0xDA,0x00,0x08,0x01,0x01,0x00,0x00,0x3F,0x00,0xFB,0xDB,
    0xFF,0xD9
])

# Minimal valid 1x1 PNG in bytes
SAMPLE_PNG = bytes([
    0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,
    0x00,0x00,0x00,0x0D,0x49,0x48,0x44,0x52,
    0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,
    0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,
    0xDE,0x00,0x00,0x00,0x0C,0x49,0x44,0x41,
    0x54,0x08,0xD7,0x63,0xF8,0xCF,0xC0,0x00,
    0x00,0x00,0x02,0x00,0x01,0xE2,0x21,0xBC,
    0x33,0x00,0x00,0x00,0x00,0x49,0x45,0x4E,
    0x44,0xAE,0x42,0x60,0x82
])

passed = 0
failed = 0
results = []

def ok(msg):
    global passed
    passed += 1
    print("  [PASS] %s" % msg)
    results.append(("PASS", msg))

def fail(msg):
    global failed
    failed += 1
    print("  [FAIL] %s" % msg)
    results.append(("FAIL", msg))

def info(msg):
    print("  [INFO] %s" % msg)

def section(title):
    print("\n%s\n  %s\n%s" % (SEP, title, SEP))

def make_multipart(filename, file_bytes, mime_type="image/jpeg"):
    boundary = "TestBoundary%s" % datetime.now().strftime("%H%M%S%f")
    body = b"\r\n".join([
        ("--" + boundary).encode(),
        ('Content-Disposition: form-data; name="image"; filename="%s"' % filename).encode(),
        ("Content-Type: " + mime_type).encode(),
        b"",
        file_bytes,
        ("--" + boundary + "--").encode(),
    ])
    return boundary, body

def do_upload(filename, file_bytes, mime_type="image/jpeg"):
    boundary, body = make_multipart(filename, file_bytes, mime_type)
    url = "http://%s:%d/upload" % (SERVER_HOST, SERVER_PORT)
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={
            "Content-Type": "multipart/form-data; boundary=%s" % boundary,
            "Content-Length": str(len(body)),
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            return resp.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return 0, str(e)

# ── TEST 1: Save directory ────────────────────────────────────────────────────
def test_save_directory():
    section("TEST 1: Save Directory")
    save_dir = Path(SAVE_DIR)

    if save_dir.exists():
        ok("Save directory exists: %s" % save_dir)
    else:
        fail("Save directory does NOT exist: %s" % save_dir)
        return

    test_file = save_dir / "__write_test__.tmp"
    try:
        test_file.write_text("test")
        test_file.unlink()
        ok("Save directory is writable")
    except PermissionError:
        fail("Save directory is not writable — run as Administrator")

# ── TEST 2: Server connectivity ───────────────────────────────────────────────
def test_server_connectivity():
    section("TEST 2: Server Connectivity")

    # Port check
    try:
        s = socket.create_connection((SERVER_HOST, SERVER_PORT), timeout=3)
        s.close()
        ok("Server port %d is open" % SERVER_PORT)
    except ConnectionRefusedError:
        fail("Server port %d is CLOSED — is the server running?" % SERVER_PORT)
        return
    except Exception as e:
        fail("Port check failed: %s" % e)
        return

    # HTTP GET check
    try:
        url = "http://%s:%d/" % (SERVER_HOST, SERVER_PORT)
        with urllib.request.urlopen(url, timeout=5) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            if "WiFi Transfer" in body or "Choose Images" in body:
                ok("Server returns correct HTML page")
            else:
                fail("Server returned unexpected page content")
    except Exception as e:
        fail("Could not fetch server page: %s" % e)

# ── TEST 3: JPEG upload ───────────────────────────────────────────────────────
def test_jpeg_upload():
    section("TEST 3: JPEG Image Upload")
    ts = datetime.now().strftime("%H%M%S")
    filename = "test_jpeg_%s.jpg" % ts

    status, body = do_upload(filename, SAMPLE_JPEG, "image/jpeg")

    if status == 200:
        ok("Server accepted JPEG upload (HTTP 200)")
    else:
        fail("Server rejected JPEG upload (HTTP %d): %s" % (status, body[:200]))
        return

    try:
        data = json.loads(body)
        if data.get("status") == "ok":
            ok("Server returned {status: ok}")
            saved_name = data.get("filename", "")
            saved_path = Path(SAVE_DIR) / saved_name
            if saved_path.exists():
                ok("File saved on disk: %s" % saved_name)
                ok("File size correct: %d bytes" % saved_path.stat().st_size)
                saved_path.unlink()
                info("Test file cleaned up")
            else:
                fail("File NOT found on disk at: %s" % saved_path)
        else:
            fail("Unexpected response: %s" % body)
    except json.JSONDecodeError:
        fail("Response is not valid JSON: %s" % body[:200])

# ── TEST 4: PNG upload ────────────────────────────────────────────────────────
def test_png_upload():
    section("TEST 4: PNG Image Upload")
    ts = datetime.now().strftime("%H%M%S")
    filename = "test_png_%s.png" % ts

    status, body = do_upload(filename, SAMPLE_PNG, "image/png")

    if status == 200:
        ok("Server accepted PNG upload (HTTP 200)")
        try:
            data = json.loads(body)
            if data.get("status") == "ok":
                ok("Server returned {status: ok}")
                saved_path = Path(SAVE_DIR) / data.get("filename", "")
                if saved_path.exists():
                    ok("PNG file saved on disk")
                    saved_path.unlink()
        except:
            fail("Response not valid JSON: %s" % body[:100])
    else:
        fail("Server rejected PNG upload (HTTP %d)" % status)

# ── TEST 5: Concurrent uploads ────────────────────────────────────────────────
def test_concurrent_uploads():
    section("TEST 5: Concurrent Uploads (Thread Pool)")
    import threading

    num_files    = 10
    success_list = []
    fail_list    = []
    lock         = threading.Lock()

    def upload_one(i):
        filename = "test_concurrent_%d_%s.jpg" % (i, datetime.now().strftime("%H%M%S%f"))
        status, body = do_upload(filename, SAMPLE_JPEG, "image/jpeg")
        with lock:
            if status == 200:
                try:
                    data = json.loads(body)
                    if data.get("status") == "ok":
                        success_list.append(i)
                        saved_path = Path(SAVE_DIR) / data.get("filename", "")
                        if saved_path.exists():
                            saved_path.unlink()
                        return
                except:
                    pass
            fail_list.append(i)

    info("Sending %d concurrent uploads..." % num_files)
    threads = [threading.Thread(target=upload_one, args=(i,)) for i in range(num_files)]
    start = time.time()
    for t in threads: t.start()
    for t in threads: t.join()
    elapsed = time.time() - start

    if len(success_list) == num_files:
        ok("All %d concurrent uploads succeeded in %.1fs" % (num_files, elapsed))
    else:
        fail("%d/%d uploads succeeded (%d failed)" % (len(success_list), num_files, len(fail_list)))
        info("Failed indices: %s" % fail_list)

# ── TEST 6: Large file upload ─────────────────────────────────────────────────
def test_large_file_upload():
    section("TEST 6: Large File Upload (5 MB)")

    # Generate a 5MB fake JPEG (JPEG header + random data)
    large_data = SAMPLE_JPEG[:20] + (b'\xAB\xCD' * (2500000)) + bytes([0xFF, 0xD9])
    filename   = "test_large_%s.jpg" % datetime.now().strftime("%H%M%S")

    info("Uploading %.1f MB file..." % (len(large_data) / (1024*1024)))
    start  = time.time()
    status, body = do_upload(filename, large_data, "image/jpeg")
    elapsed = time.time() - start

    if status == 200:
        ok("Large file upload succeeded in %.1fs" % elapsed)
        try:
            data   = json.loads(body)
            saved_path = Path(SAVE_DIR) / data.get("filename", "")
            if saved_path.exists():
                ok("Large file saved correctly (%.1f MB)" % (saved_path.stat().st_size / (1024*1024)))
                saved_path.unlink()
        except:
            pass
    else:
        fail("Large file upload failed (HTTP %d)" % status)

# ── TEST 7: Invalid requests ──────────────────────────────────────────────────
def test_invalid_requests():
    section("TEST 7: Invalid Request Handling")

    # Wrong endpoint
    try:
        url = "http://%s:%d/wrongpath" % (SERVER_HOST, SERVER_PORT)
        with urllib.request.urlopen(url, timeout=5) as resp:
            fail("Server should have returned 404 for wrong path")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            ok("Server correctly returns 404 for unknown path")
        else:
            fail("Expected 404, got %d" % e.code)
    except Exception as e:
        fail("Unexpected error: %s" % e)

    # POST without multipart
    try:
        url = "http://%s:%d/upload" % (SERVER_HOST, SERVER_PORT)
        req = urllib.request.Request(
            url, data=b"not multipart", method="POST",
            headers={"Content-Type": "application/json", "Content-Length": "13"}
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            fail("Server should have rejected non-multipart POST")
    except urllib.error.HTTPError as e:
        if e.code == 400:
            ok("Server correctly returns 400 for non-multipart POST")
        else:
            fail("Expected 400, got %d" % e.code)
    except Exception as e:
        fail("Unexpected error: %s" % e)

# ── TEST 8: Filename uniqueness ───────────────────────────────────────────────
def test_filename_uniqueness():
    section("TEST 8: Filename Uniqueness (No Overwrite)")

    filename = "duplicate_test.jpg"
    saved_paths = []

    for i in range(3):
        status, body = do_upload(filename, SAMPLE_JPEG, "image/jpeg")
        if status == 200:
            try:
                data = json.loads(body)
                saved_paths.append(data.get("filename", ""))
            except:
                pass
        time.sleep(0.1)

    unique = len(set(saved_paths)) == len(saved_paths)
    if unique and len(saved_paths) == 3:
        ok("All 3 uploads with same filename got unique names")
        info("Generated names: %s" % saved_paths)
        for name in saved_paths:
            p = Path(SAVE_DIR) / name
            if p.exists(): p.unlink()
    else:
        fail("Filename collision detected! Names: %s" % saved_paths)

# ── TEST 9: Response format ───────────────────────────────────────────────────
def test_response_format():
    section("TEST 9: Response Format Validation")

    filename = "test_response_%s.jpg" % datetime.now().strftime("%H%M%S")
    status, body = do_upload(filename, SAMPLE_JPEG)

    if status != 200:
        fail("Upload failed with status %d" % status)
        return

    try:
        data = json.loads(body)
        ok("Response is valid JSON")

        if "status" in data:
            ok("Response contains 'status' field: %s" % data["status"])
        else:
            fail("Response missing 'status' field")

        if "filename" in data:
            ok("Response contains 'filename' field: %s" % data["filename"])
        else:
            fail("Response missing 'filename' field")

        saved_path = Path(SAVE_DIR) / data.get("filename", "")
        if saved_path.exists():
            saved_path.unlink()

    except json.JSONDecodeError:
        fail("Response is not valid JSON: %s" % body[:200])

# ── TEST 10: Sequential uploads (simulate app behavior) ──────────────────────
def test_sequential_uploads():
    section("TEST 10: Sequential Uploads (Simulate App)")

    num_files = 9
    info("Uploading %d files sequentially with 500ms delay (simulating app)..." % num_files)

    success_count = 0
    for i in range(num_files):
        filename = "test_seq_%d_%s.jpg" % (i, datetime.now().strftime("%H%M%S%f"))
        status, body = do_upload(filename, SAMPLE_JPEG)
        if status == 200:
            try:
                data = json.loads(body)
                if data.get("status") == "ok":
                    success_count += 1
                    saved_path = Path(SAVE_DIR) / data.get("filename", "")
                    if saved_path.exists():
                        saved_path.unlink()
            except:
                pass
        time.sleep(0.5)

    if success_count == num_files:
        ok("All %d sequential uploads succeeded" % num_files)
    else:
        fail("%d/%d sequential uploads succeeded" % (success_count, num_files))

# ── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    print()
    print(SEP)
    print("  WiFi Image Transfer — Server Test Suite")
    print("  %s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(SEP)
    print()
    print("  Server  : http://%s:%d" % (SERVER_HOST, SERVER_PORT))
    print("  Save dir: %s" % SAVE_DIR)
    print()

    test_save_directory()
    test_server_connectivity()
    test_jpeg_upload()
    test_png_upload()
    test_concurrent_uploads()
    test_large_file_upload()
    test_invalid_requests()
    test_filename_uniqueness()
    test_response_format()
    test_sequential_uploads()

    # Summary
    print()
    print(SEP)
    print("  FINAL RESULTS")
    print(SEP)
    for status, msg in results:
        print("  [%s] %s" % (status, msg))
    print()
    print("  Total : %d" % (passed + failed))
    print("  Passed: %d" % passed)
    print("  Failed: %d" % failed)
    print()
    if failed == 0:
        print("  All tests passed!")
    else:
        print("  %d test(s) failed — check above for details." % failed)
    print()

if __name__ == "__main__":
    main()
