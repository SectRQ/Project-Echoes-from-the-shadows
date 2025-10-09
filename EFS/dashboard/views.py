from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
import requests
from django.views.decorators.http import require_POST
from django.conf import settings
import os, sys, tempfile, subprocess
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch
from pathlib import Path
import re
# Create your views here.

def dashboard(request):
    return render(request, 'dashboard.html')

def stream_proxy(request):
    """Proxy the camera stream so the browser avoids CORS/mixed-content issues."""
    camera_url = 'http://10.27.37.54:81/stream'  # full camera stream path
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
    script_path = str(settings.BASE_DIR / 'scan_scapy.py')
    # create a temporary output file path
    out_fd, out_path = tempfile.mkstemp(suffix='.txt')
    os.close(out_fd)

    # Detect python executable: prefer .venv (Windows and Unix layout), fallback to sys.executable
    venv_base = settings.BASE_DIR / '.venv'
    candidates = [
        venv_base / 'Scripts' / 'python.exe',  # Windows venv
        venv_base / 'bin' / 'python',          # Unix venv
        Path(sys.executable)                   # fallback: current interpreter
    ]
    python_path = None
    for p in candidates:
        try:
            if p and Path(p).exists():
                python_path = str(p)
                break
        except Exception:
            continue

    if not python_path:
        # nothing acceptable found
        return HttpResponse(
            "Could not find a Python executable in .venv; please ensure .venv is created "
            "or run the scan with a Python that has scapy installed.",
            status=500,
            content_type='text/plain'
        )

    # Escape double quotes for safe insertion
    python_escaped = python_path.replace('"', '\\"')
    script_escaped = script_path.replace('"', '\\"')
    out_escaped = out_path.replace('"', '\\"')

    # Build a PowerShell Start-Process command that runs python and redirects output
    # This runs an elevated PowerShell that in turn runs python and redirects stdout/stderr
    # Note: this will trigger UAC and requires a human to accept elevation on Windows.
    # Build an elevated Start-Process call that runs cmd.exe so shell redirection works.
    cmd_str = (
        "Start-Process -FilePath 'cmd.exe' "
        "-ArgumentList '/c \"{python}\" \"{script}\" > \"{out}\" 2>&1' "
        "-Verb RunAs -Wait"
    ).format(python=python_escaped, script=script_escaped, out=out_escaped)

    powershell_cmd = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-Command",
        cmd_str
    ]

    try:
        subprocess.run(powershell_cmd, check=True, shell=False)
    except subprocess.CalledProcessError as e:
        if os.path.exists(out_path):
            with open(out_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            os.unlink(out_path)
            return HttpResponse(f"Elevated process failed.\n\n{content}", status=500, content_type='text/plain')
        return HttpResponse(f"Scan failed to start: {e}", status=500, content_type='text/plain')

    # read output produced by elevated process
    try:
        with open(out_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
    finally:
        try:
            os.unlink(out_path)
        except Exception:
            pass

    # Try to parse the printed table (IP Address / MAC Address)
    entries = []
    try:
        lines = [ln.rstrip() for ln in content.splitlines()]
        # find header line "IP Address" and start after dashed separator
        start = None
        for i, ln in enumerate(lines):
            if re.search(r'IP\s+Address', ln, re.I):
                # next non-empty line (often the dashed separator) and then rows
                start = i + 2
                break
        if start is not None:
            for ln in lines[start:]:
                if not ln.strip():
                    continue
                # break if looks like summary text
                if re.search(r'No hosts found|Scan failed|Permission', ln, re.I):
                    break
                parts = ln.split()
                if len(parts) >= 2:
                    ip = parts[0]
                    mac = parts[1]
                    # basic ip/mac validation
                    if re.match(r'^\d+\.\d+\.\d+\.\d+$', ip) and re.match(r'^[0-9A-Fa-f:.-]{7,}$', mac):
                        entries.append({'ip': ip, 'mac': mac})
    except Exception:
        entries = []

    return JsonResponse({'ok': True, 'output': content, 'entries': entries})