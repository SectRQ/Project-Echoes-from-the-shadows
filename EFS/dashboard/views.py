from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch
from pathlib import Path
import re, scan_scapy, subprocess, requests, ipaddress, json, re
from urllib.parse import unquote, urlparse
from django.views.decorators.csrf import ensure_csrf_cookie
import base64, io, os, urllib.request
import numpy as np
import cv2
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
    
@require_POST
def analyze_frame(request):
    """
    Accepts a single frame (multipart form 'frame' blob or JSON with base64 'image').
    Returns JSON: { ok: True, faces: [...], persons: [{bbox:{x,y,w,h}, pants_color:'#rrggbb'}] }
    """
    if cv2 is None or np is None:
        return JsonResponse({'ok': False, 'error': 'OpenCV/numpy not installed'}, status=500)
    try:
        # get bytes from multipart file or base64 JSON
        img_bytes = None
        if request.FILES.get('frame'):
            img_bytes = request.FILES['frame'].read()
        else:
            import json
            j = json.loads(request.body.decode('utf-8') or '{}')
            b64 = j.get('image') or ''
            if b64.startswith('data:image'):
                b64 = b64.split(',', 1)[1]
            img_bytes = base64.b64decode(b64)

        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Could not decode image")

        h_img, w_img = img.shape[:2]

        # Face detection (Haar cascade)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4)
        faces_list = [{'x':int(x),'y':int(y),'w':int(w),'h':int(h)} for (x,y,w,h) in faces]

        # Prefer local MobileNet-SSD files under repo/MobileNet-SSD
        repo_root = Path(__file__).resolve().parents[2]  # repo root (EFS/)
        mobilenet_dir = repo_root / 'MobileNet-SSD'
        proto_candidates = ['deploy.prototxt', 'MobileNetSSD_deploy.prototxt']
        model_candidates = ['mobilenet_iter_73000.caffemodel', 'MobileNetSSD_deploy.caffemodel']

        proto_path = None
        model_path = None
        if mobilenet_dir.exists():
            proto_path = next((str(mobilenet_dir / p) for p in proto_candidates if (mobilenet_dir / p).exists()), None)
            model_path = next((str(mobilenet_dir / m) for m in model_candidates if (mobilenet_dir / m).exists()), None)

        # Fallback: download to /tmp only if local files not found
        if not (proto_path and model_path):
            proto_path = '/tmp/MobileNetSSD_deploy.prototxt'
            model_path = '/tmp/MobileNetSSD_deploy.caffemodel'
            if not (os.path.exists(proto_path) and os.path.exists(model_path)):
                try:
                    urllib.request.urlretrieve(
                        'https://raw.githubusercontent.com/chuanqi305/MobileNet-SSD/master/MobileNetSSD_deploy.prototxt',
                        proto_path
                    )
                    urllib.request.urlretrieve(
                        'https://github.com/chuanqi305/MobileNet-SSD/raw/master/MobileNetSSD_deploy.caffemodel',
                        model_path
                    )
                except Exception:
                    # download failed: proceed without person detection
                    proto_path = None
                    model_path = None
                    
        persons = []
        if proto_path and model_path and os.path.exists(proto_path) and os.path.exists(model_path):
             net = cv2.dnn.readNetFromCaffe(proto_path, model_path)
             blob = cv2.dnn.blobFromImage(cv2.resize(img, (300, 300)), 0.007843, (300, 300), 127.5)
             net.setInput(blob)
             detections = net.forward()
             for i in range(detections.shape[2]):
                 conf = float(detections[0,0,i,2])
                 cls = int(detections[0,0,i,1])
                 # MobileNetSSD class 15 == 'person'
                 if cls == 15 and conf > 0.5:
                     box = detections[0,0,i,3:7] * np.array([w_img, h_img, w_img, h_img])
                     (x1,y1,x2,y2) = box.astype('int')
                     x = max(0, x1); y = max(0, y1); w = min(w_img - x, x2 - x1); h = min(h_img - y, y2 - y1)
                     # compute pants color from lower half of bbox
                     lower_y = y + h//2
                     if lower_y < y + 4: lower_y = y
                     crop = img[lower_y:y+h, x:x+w]
                     pants_color = None
                     if crop is not None and crop.size:
                         # average color in BGR -> convert to hex
                         avg = crop.reshape(-1,3).mean(axis=0).astype(int)
                         b,g,r = int(avg[0]), int(avg[1]), int(avg[2])
                         pants_color = '#%02x%02x%02x' % (r,g,b)
                     persons.append({'bbox': {'x':int(x),'y':int(y),'w':int(w),'h':int(h)}, 'pants_color': pants_color, 'confidence': conf})
        # on success return faces and persons
        return JsonResponse({'ok': True, 'faces': faces_list, 'persons': persons})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)
