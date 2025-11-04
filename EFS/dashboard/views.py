from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch
from pathlib import Path
import re, scan_scapy, subprocess, requests, ipaddress
from django.views.decorators.csrf import ensure_csrf_cookie
# Create your views here.
@ensure_csrf_cookie
def dashboard(request):
    return render(request, 'dashboard.html')

# def stream_proxy(request):
#     """Proxy the camera stream so the browser avoids CORS/mixed-content issues."""
#     camera_url = 'http://10.27.37.54:81/stream'  # full camera stream path
#     try:
#         resp = requests.get(camera_url, stream=True, timeout=15)
#     except requests.exceptions.RequestException as exc:
#         return HttpResponse(f'Unable to reach camera: {exc}', status=502)

#     return StreamingHttpResponse(
#         resp.iter_content(chunk_size=1024),
#         content_type=resp.headers.get('Content-Type', 'application/octet-stream')
#     )

def stream_proxy(request):
    ip = request.GET.get('ip')
    if not ip:
        return HttpResponse("Missing 'ip' parameter", status=400)
    
    try:
        address = ipaddress.ip_address(ip)
        if not address.is_private:
            return HttpResponse("IP must be a private/local address", status=400)
    except ValueError:
        return HttpResponse("Invalid IP address", status=400)
    
    # Construct the camera URL
    camera_url = f'http://{ip}:81/stream'

    try:
        responce = requests.get(camera_url, stream=True, timeout=15)
    except request.exceptions.RequestException as exc:
        return HttpResponse(f'Unable to reach Camera: {exc}', status=400)
    
    return StreamingHttpResponse(
        responce.iter_content(chunk_size=1024),
        content_type=responce.headers.get('Content-Type', 'application/octet-stream')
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