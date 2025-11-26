from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch
from pathlib import Path
import re, scan_scapy, subprocess, requests, ipaddress, json, logging, socket, time, threading, os
from urllib.parse import unquote, urlparse
from django.views.decorators.csrf import ensure_csrf_cookie
from . import recognition
# Create your views here.

# Install notes: this uses an in-memory pool (lost on server restart). 
# CSRF is used by the client (existing getCookie helper is reused). 
# The proxy only allows numeric IP-based URLs (basic validation).

logger = logging.getLogger(__name__)

def _tcp_connect_ok(host, port, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False

STREAM_POOL = []

# allow camera URLs that start with http(s) and contain numeric IPs only
_CAMERA_URL_RE = re.compile(r'^https?://\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?:/.*)?$')

@ensure_csrf_cookie
def dashboard(request):
    return render(request, 'dashboard.html')

def _build_camera_url_from_ip(ip_or_url: str) -> str:
    # Accept either a full URL or an IP (optionally with port/path)
    ip_or_url = ip_or_url.strip()
    if ip_or_url.startswith('http://') or ip_or_url.startswith('https://'):
        candidate = ip_or_url
    else:
        # If a path is included (e.g. "10.0.0.5/stream" or "10.0.0.5:81/stream"),
        # split host part from path and preserve any explicit port.
        if '/' in ip_or_url:
            host_part, path_part = ip_or_url.split('/', 1)
            path = '/' + path_part
        else:
            host_part = ip_or_url
            path = '/stream'

        # If host already contains a port use it; otherwise default to port 81.
        if ':' in host_part:
            candidate = f'http://{host_part}{path}'
        else:
            candidate = f'http://{host_part}:81{path}'

    # normalize / validate
    if _CAMERA_URL_RE.match(candidate):
        return candidate
    raise ValueError("Invalid camera URL/IP")

@require_POST
def add_stream(request):
    """
    POST JSON: { "ip": "10.0.0.5" } or { "url": "http://10.0.0.5:81/stream" }
    """
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
        ip = data.get('ip') or data.get('url') or ''
        url = _build_camera_url_from_ip(ip)
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)
    if url not in STREAM_POOL:
        STREAM_POOL.append(url)
    return JsonResponse({'ok': True, 'streams': STREAM_POOL})

@require_POST
def remove_stream(request):
    """
    POST JSON: { "url": "http://10.0.0.5:81/stream" }
    """
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
        url = data.get('url') or ''
        url = _build_camera_url_from_ip(url) if url else ''
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)
    if url in STREAM_POOL:
        STREAM_POOL.remove(url)
    return JsonResponse({'ok': True, 'streams': STREAM_POOL})


def list_streams(request):
    return JsonResponse({'ok': True, 'streams': STREAM_POOL})

# def stream_proxy(request):
#     """Proxy the camera stream so the browser avoids CORS/mixed-content issues.
#        Accepts optional ?camera=<encoded-url> and optional ?recognize=1 to run on-the-fly annotations.
#     """
#     camera_param = request.GET.get('camera', '').strip()
#     recognize = request.GET.get('recognize', '') == '1'
#     if camera_param:
#         try:
#             camera_url = unquote(camera_param)
#             camera_url = _build_camera_url_from_ip(camera_url)
#         except Exception as exc:
#             return HttpResponse(f'Invalid camera URL: {exc}', status=400)
#         # quick TCP connect check to fail fast when camera unreachable
#         p = urlparse(camera_url)
#         host = p.hostname
#         port = p.port or (80 if p.scheme == 'http' else 443)
#         if not _tcp_connect_ok(host, port, timeout=3):
#             logger.warning("TCP connect failed to %s:%s", host, port)
#             return HttpResponse(f'Unable to reach camera: TCP connect to {host}:{port} failed', status=502)

#         try:
#             # use (connect_timeout, read_timeout) tuple so connect failures are quick
#             resp = requests.get(camera_url, stream=True, timeout=(5, 30))
#             resp = requests.get(camera_url, stream=True, timeout=(5, None))
#         except requests.exceptions.RequestException as exc:
#             logger.exception("Camera proxy request failed for %s", camera_url)
#             return HttpResponse(f"Unable to reach camera: {exc}", status=502)

#     ctype = resp.headers.get('Content-Type', '')
#     # If recognize requested and the camera returns MJPEG multipart, process frames
#     if recognize and 'multipart' in ctype:
#         # parse boundary
#         m = re.search(r'boundary=(.*)', ctype)
#         boundary = m.group(1) if m else '--frame'
#         boundary = boundary.strip().strip('"')
#         # streaming generator that processes each JPEG part
#         def gen():
#             stream = resp.raw
#             # read until boundary/parts - simple reader
#             sep = ('--' + boundary).encode()
#             buf = b''
#             while True:
#                 chunk = stream.read(1024)
#                 if not chunk:
#                     break
#                 buf += chunk
#                 # look for JPEG start/end markers within buffer
#                 start = buf.find(b'\xff\xd8')
#                 end = buf.find(b'\xff\xd9')
#                 if start != -1 and end != -1 and end > start:
#                     jpg = buf[start:end+2]
#                     buf = buf[end+2:]
#                     try:
#                         annotated = recognition.annotate_frame(jpg)
#                         part = (b'--' + boundary.encode() + b'\r\n'
#                                 b'Content-Type: image/jpeg\r\n'
#                                 b'Content-Length: ' + str(len(annotated)).encode() + b'\r\n\r\n' +
#                                 annotated + b'\r\n')
#                         yield part
#                     except Exception:
#                         # on errors, forward original
#                         part = (b'--' + boundary.encode() + b'\r\n'
#                                 b'Content-Type: image/jpeg\r\n\r\n' + jpg + b'\r\n')
#                         yield part
#             # final boundary
#             yield (b'--' + boundary.encode() + b'--\r\n')
#         return StreamingHttpResponse(gen(), content_type=f'multipart/x-mixed-replace; boundary={boundary}')
#     else:
#         # fallback: return proxied response as-is
#         return StreamingHttpResponse(resp.iter_content(chunk_size=1024), content_type=resp.headers.get('Content-Type', 'application/octet-stream'))

def stream_proxy(request):
    """Proxy the camera stream so the browser avoids CORS/mixed-content issues.
       Run server-side recognition only when ?recognize=1 is supplied by client.
    """
    camera_param = request.GET.get('camera', '').strip()
    if not camera_param:
        return HttpResponse("Missing camera parameter", status=400)

    recognize = request.GET.get('recognize', '') == '1'
    snapshot = request.GET.get('snapshot', '') == '1'
    snapshot_interval = float(request.GET.get('snapshot_interval', '5.0'))

    try:
        camera_url = unquote(camera_param)
        camera_url = _build_camera_url_from_ip(camera_url)
    except Exception as exc:
        return HttpResponse(f'Invalid camera URL: {exc}', status=400)

    p = urlparse(camera_url)
    host = p.hostname
    port = p.port or (80 if p.scheme == 'http' else 443)
    if not _tcp_connect_ok(host, port, timeout=3):
        logger.warning("TCP connect failed to %s:%s", host, port)
        return HttpResponse(f'Unable to reach camera: TCP connect to {host}:{port} failed', status=502)

    try:
        # increase read timeout (connect timeout = 5s, read timeout = None => no read timeout)
        # or use a larger value like (5, 120) if you prefer a bounded read timeout.

        resp = requests.get(camera_url, stream=True, timeout=(5, None))
        # resp = requests.get(camera_url, stream=True, timeout=(5, None))
        # helper: open camera stream (connect timeout short, read timeout = None to avoid spurious ReadTimeouts)
        def _open_stream():
            return requests.get(camera_url, stream=True, timeout=(5, None))
        resp = _open_stream()
    except requests.exceptions.RequestException as exc:
        logger.exception("Camera proxy request failed for %s", camera_url)
        return HttpResponse(f"Unable to reach camera: {exc}", status=502)

    ctype = resp.headers.get('Content-Type', '')

    # fast path: client didn't request recognition and no snapshot => stream raw
    if not recognize and not snapshot:
        return StreamingHttpResponse(resp.iter_content(chunk_size=4096),
                                     content_type=resp.headers.get('Content-Type', 'application/octet-stream'))

    # prepare snapshot folder if needed
    pictures_root = Path(settings.BASE_DIR) / 'pictures'
    host_dir = pictures_root / f"{host}_{port}"
    if snapshot:
        host_dir.mkdir(parents=True, exist_ok=True)

    def schedule_processing(saved_path):
        # spawn background thread to run recognition on the saved file
        try:
            t = threading.Thread(target=recognition.process_saved_image,
                                 args=(saved_path, str(host_dir)),
                                 kwargs={'max_width': 320, 'quality': 60, 'skip_pants': True},
                                 daemon=True)
            t.start()
        except Exception:
            logger.exception("Failed to spawn background processing for %s", saved_path)

    # If MIME is multipart MJPEG, parse parts and optionally annotate + snapshot
    if 'multipart' in ctype:
        m = re.search(r'boundary=(.*)', ctype)
        boundary = m.group(1) if m else '--frame'
        boundary = boundary.strip().strip('"')

        def gen():
            stream_resp = resp
            buf = b''
            last_snap = 0.0
            retries = 0
            while True:
                try:
                    chunk = stream_resp.raw.read(4096)
                except requests.exceptions.ReadTimeout:
                    logger.warning("ReadTimeout from camera %s, attempt reconnect (%d)", camera_url, retries + 1)
                    retries += 1
                    if retries > 3:
                        logger.error("Exceeded reconnect retries for %s", camera_url)
                        break
                    # try to re-open stream and continue
                    try:
                        stream_resp = _open_stream()
                        buf = b''  # reset buffer on reconnect
                        continue
                    except Exception as e:
                        logger.exception("Reconnect failed to %s: %s", camera_url, e)
                        time.sleep(0.5)
                        continue
                except Exception as e:
                    logger.exception("Error reading stream from %s: %s", camera_url, e)
                    break
                if not chunk:
                    break
                buf += chunk
                start = buf.find(b'\xff\xd8')
                end = buf.find(b'\xff\xd9')
                if start != -1 and end != -1 and end > start:
                    jpg = buf[start:end+2]
                    buf = buf[end+2:]
                    # snapshot logic: save original jpg every snapshot_interval seconds
                    if snapshot:
                        now = time.time()
                        if now - last_snap >= snapshot_interval:
                            last_snap = now
                            ts = int(now)
                            fname = host_dir / f"{host}_{port}_{ts}.jpg"
                            try:
                                logger.info("Snapshot requested for %s:%s -> %s", host, port, fname)
                                with open(fname, 'wb') as f:
                                    f.write(jpg)
                                schedule_processing(str(fname))
                                logger.info("Saved snapshot %s", fname)
                            except Exception:
                                logger.exception("Failed to save snapshot %s", fname)
                    # recognition annotate or forward
                    if recognize:
                        try:
                            annotated = recognition.annotate_frame(jpg, max_width=320, quality=60, skip_pants=True)
                            part = (b'--' + boundary.encode() + b'\r\n'
                                    b'Content-Type: image/jpeg\r\n'
                                    b'Content-Length: ' + str(len(annotated)).encode() + b'\r\n\r\n' +
                                    annotated + b'\r\n')
                            yield part
                        except Exception:
                            part = (b'--' + boundary.encode() + b'\r\n'
                                    b'Content-Type: image/jpeg\r\n\r\n' + jpg + b'\r\n')
                            yield part
                    else:
                        # not recognizing, but snapshot may be active -> forward original
                        part = (b'--' + boundary.encode() + b'\r\n'
                                b'Content-Type: image/jpeg\r\n'
                                b'Content-Length: ' + str(len(jpg)).encode() + b'\r\n\r\n' +
                                jpg + b'\r\n')
                        yield part
            yield (b'--' + boundary.encode() + b'--\r\n')

        return StreamingHttpResponse(gen(), content_type=f'multipart/x-mixed-replace; boundary={boundary}')
    else:
        # Non-multipart: extract individual JPEGs if any and apply snapshot/recognize similarly
        def gen_single():
            stream = resp.raw
            buf = b''
            last_snap = 0.0
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    break
                buf += chunk
                start = buf.find(b'\xff\xd8')
                end = buf.find(b'\xff\xd9')
                if start != -1 and end != -1 and end > start:
                    jpg = buf[start:end+2]
                    buf = buf[end+2:]
                    if snapshot:
                        now = time.time()
                        if now - last_snap >= snapshot_interval:
                            last_snap = now
                            ts = int(now)
                            fname = host_dir / f"{host}_{port}_{ts}.jpg"
                            try:
                                with open(fname, 'wb') as f:
                                    f.write(jpg)
                                logger.info("Saved snapshot %s", fname)
                                schedule_processing(str(fname))
                            except Exception:
                                logger.exception("Failed to save snapshot %s", fname)
                    if recognize:
                        try:
                            out = recognition.annotate_frame(jpg, max_width=320, quality=60, skip_pants=True)
                            yield out
                        except Exception:
                            yield jpg
                    else:
                        yield jpg
            if buf:
                yield buf

        return StreamingHttpResponse(gen_single(), content_type=resp.headers.get('Content-Type', 'application/octet-stream'))

@require_POST
def scan_network(request):
    """
    Runs the repository's scan_scapy.py using an elevated PowerShell process.
    Output is written to a temporary file by the elevated process and returned.
    """
    try:
        try:
            net = scan_scapy.detect_local_network()
            entries = scan_scapy.arp_scan(net, timeout=2)
            entries_sorted = sorted(entries, key=lambda ip_mac: tuple(int(x) for x in ip_mac[0].split('.')))
            content = []
            parsed = []
            for ip, mac in entries_sorted:
                content.append(f"{ip:<18} {mac}")
                parsed.append({'ip': ip, 'mac': mac})
            return JsonResponse({'ok': True, 'output': '\n'.join(content), 'entries': parsed})
        except PermissionError:
            # scapy couldn't run due to permissions; fall through to arp -a parse
            pass
        except Exception as e:
            # Other scapy errors: still try arp -a fallback
            pass

        # Fallback: parse `arp -a` output (no active probing, uses ARP cache).
        try:
            proc = subprocess.run(['arp', '-a'], capture_output=True, text=True, check=False)
            out = proc.stdout or proc.stderr or ''
        except Exception as e:
            return JsonResponse({'ok': False, 'output': f"Failed to run arp: {e}", 'entries': []}, status=500)

        entries = []
        seen = set()
        # Unix style: ? (192.168.1.1) at 00:11:22:33:44:55 ...
        for m in re.finditer(r'\((?P<ip>\d+\.\d+\.\d+\.\d+)\)\s+at\s+(?P<mac>[0-9A-Fa-f:.-]{7,})', out):
            ip = m.group('ip')
            mac = m.group('mac').replace('.', ':').replace('-', ':').lower()
            if (ip, mac) not in seen:
                seen.add((ip, mac))
                entries.append({'ip': ip, 'mac': mac})

        # Windows style:  192.168.1.1           00-11-22-33-44-55     dynamic
        for m in re.finditer(r'(?P<ip>\d+\.\d+\.\d+\.\d+)\s+(?P<mac>[0-9A-Fa-f:-]{7,})\s+\w+', out):
            ip = m.group('ip')
            mac = m.group('mac').replace('-', ':').lower()
            if (ip, mac) not in seen:
                seen.add((ip, mac))
                entries.append({'ip': ip, 'mac': mac})

        # If nothing found, return raw output so user can inspect
        if not entries:
            return JsonResponse({'ok': True, 'output': out, 'entries': []})
        return JsonResponse({'ok': True, 'output': '\n'.join(f"{e['ip']} {e['mac']}" for e in entries), 'entries': entries})
    finally:
        # no temp files created here; original code had cleanup for elevated-run temporary file
        pass

@require_POST
def camera_command(request):
    """
    POST JSON: { "ip": "10.0.0.5", "intensity": 128 }
    Proxies a simple /led?intensity=... request to the camera host (uses numeric IP).
    """
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
        ip = data.get('ip') or ''
        intensity = int(data.get('intensity', 0))
        if not ip:
            raise ValueError("Missing ip")
        # build base URL for camera commands (no trailing /stream)
        if ip.startswith('http://') or ip.startswith('https://'):
            p = urlparse(ip)
            base = f"{p.scheme}://{p.netloc}"
        else:
            base = f"http://{ip}:81"
        # simple validation: only numeric IPs allowed by existing _CAMERA_URL_RE logic
        if not re.match(r'^\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?$', ip) and not ip.startswith('http'):
            raise ValueError("Invalid IP")
        # forward request to camera (GET)
        target = f"{base}/led?intensity={intensity}"
        try:
            resp = requests.get(target, timeout=8)
        except requests.exceptions.RequestException as exc:
            return JsonResponse({'ok': False, 'error': f'Camera request failed: {exc}'}, status=502)
        return JsonResponse({'ok': True, 'status_code': resp.status_code, 'text': resp.text})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)

@require_POST
def capture_snapshot(request):
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
        ip_or_url = (data.get('ip') or data.get('url') or '').strip()
        if not ip_or_url:
            raise ValueError("Missing ip/url")
        camera_url = _build_camera_url_from_ip(ip_or_url)

        p = urlparse(camera_url)
        host = p.hostname
        port = p.port or (80 if p.scheme == 'http' else 443)

        # Quick TCP check to fail fast if camera unreachable
        if not _tcp_connect_ok(host, port, timeout=3):
            raise RuntimeError(f"TCP connect to {host}:{port} failed")

        pictures_root = Path(settings.BASE_DIR) / 'pictures'
        host_dir = pictures_root / f"{host}_{port}"
        host_dir.mkdir(parents=True, exist_ok=True)

        def try_stream(read_timeout):
            resp = requests.get(camera_url, stream=True, timeout=(5, read_timeout))
            stream = resp.raw
            buf = b''
            for _ in range(200):
                chunk = stream.read(4096)
                if not chunk:
                    break
                buf += chunk
                start = buf.find(b'\xff\xd8')
                end = buf.find(b'\xff\xd9')
                if start != -1 and end != -1 and end > start:
                    return buf[start:end+2], resp
            return None, resp

        jpg = None
        resp = None
        try:
            jpg, resp = try_stream(8)
        except requests.exceptions.ReadTimeout:
            logger.info("ReadTimeout fetching %s, retrying with longer read timeout", camera_url)
            try:
                jpg, resp = try_stream(20)
            except Exception:
                logger.exception("Retry failed for %s", camera_url)
                jpg = None

        # fallback: try a non-stream GET which some cameras provide as a single JPEG
        if jpg is None:
            try:
                resp = requests.get(camera_url, timeout=10)
                content = resp.content or b''
                if content.startswith(b'\xff\xd8') and content.endswith(b'\xff\xd9'):
                    jpg = content
            except Exception as exc:
                logger.exception("Non-stream GET failed for %s: %s", camera_url, exc)
                # Keep going to error return below

        if jpg is None:
            raise RuntimeError("No JPEG frame found from camera")

        ts = int(time.time())
        fname = host_dir / f"{host}_{port}_{ts}.jpg"
        with open(fname, 'wb') as fo:
            fo.write(jpg)
        logger.info("Saved manual snapshot %s", fname)

        # schedule background processing (reuse helper)
        try:
            t = threading.Thread(target=recognition.process_saved_image,
                                 args=(str(fname), str(host_dir)),
                                 kwargs={'max_width': 320, 'quality': 60, 'skip_pants': True},
                                 daemon=True)
            t.start()
        except Exception:
            logger.exception("Failed to spawn processing for %s", fname)

        return JsonResponse({'ok': True, 'path': str(fname)})
    except Exception as e:
        logger.exception("capture_snapshot failed: %s", e)
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)