from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch
from pathlib import Path
import re, scan_scapy, subprocess, requests, ipaddress, json, re
from urllib.parse import unquote, urlparse
from django.views.decorators.csrf import ensure_csrf_cookie
# Create your views here.

# Install notes: this uses an in-memory pool (lost on server restart). 
# CSRF is used by the client (existing getCookie helper is reused). 
# The proxy only allows numeric IP-based URLs (basic validation).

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
        # default to port 81 and path /stream (matches prior hard-coded stream)
        candidate = f'http://{ip_or_url}:81/stream'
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

def stream_proxy(request):
    """Proxy the camera stream so the browser avoids CORS/mixed-content issues.
       Accepts optional ?camera=<encoded-url> query parameter. If omitted,
       falls back to the previous hard-coded camera.
    """
    camera_param = request.GET.get('camera', '').strip()
    if camera_param:
        try:
            camera_url = unquote(camera_param)
            camera_url = _build_camera_url_from_ip(camera_url)
        except Exception as exc:
            return HttpResponse(f'Invalid camera URL: {exc}', status=400)
    else:
        camera_url = 'http://10.27.37.54:81/stream'  # legacy default

    try:
        resp = requests.get(camera_url, stream=True, timeout=15)
    except requests.exceptions.RequestException as exc:
        return HttpResponse(f'Unable to reach camera: {exc}', status=502)

    return StreamingHttpResponse(
        resp.iter_content(chunk_size=1024),
        content_type=resp.headers.get('Content-Type', 'application/octet-stream')
    )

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
    
def audio_page(request):
    return render(request, 'audio.html')


@require_POST
def save_capture(request):
    """Accept an image upload (multipart/form-data 'file' or raw body) and save
    it under MEDIA_ROOT / captures / <YYYY-MM-DD> / <YYYY-MM-DD>_capture.jpg
    """
    try:
        # get image bytes
        if request.FILES and 'file' in request.FILES:
            f = request.FILES['file']
            data = f.read()
        else:
            data = request.body or b''

        if not data:
            return JsonResponse({'ok': False, 'error': 'Empty upload'}, status=400)

        from datetime import date
        d = date.today().isoformat()
        base = Path(getattr(settings, 'BASE_DIR', Path('.')))
        media_root = base / 'media'
        outdir = media_root / 'captures' / d
        outdir.mkdir(parents=True, exist_ok=True)
        filename = f"{d}_capture.jpg"
        outpath = outdir / filename

        with open(outpath, 'wb') as fh:
            fh.write(data)

        rel = outpath.relative_to(base)
        return JsonResponse({'ok': True, 'path': str(rel)})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)
