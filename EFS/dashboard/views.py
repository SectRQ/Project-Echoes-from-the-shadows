from django.shortcuts import render
from django.http import HttpResponse, StreamingHttpResponse
import requests
from django.views.decorators.http import require_POST
from django.conf import settings
import subprocess
import tempfile
import os
from django.views.decorators.csrf import csrf_exempt  # keep if you prefer to exempt; sample uses CSRF-safe fetch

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

    # Build a PowerShell Start-Process command that runs python and redirects output
    # This runs an elevated PowerShell that in turn runs python and redirects stdout/stderr
    # Note: this will trigger UAC and requires a human to accept elevation on Windows.
    powershell_cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-Command",
        (
            "Start-Process -FilePath 'powershell' -ArgumentList "
            "\"-NoProfile -ExecutionPolicy Bypass -Command \\\"python '{script}' > '{out}' 2>&1\\\"\" "
            "-Verb RunAs -Wait"
        ).format(script=script_path.replace("'", "''"), out=out_path.replace("'", "''"))
    ]

    try:
        subprocess.run(powershell_cmd, check=True, shell=False)
    except subprocess.CalledProcessError as e:
        # e.returncode may indicate user cancelled UAC or failure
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

    return HttpResponse(content, content_type='text/plain')