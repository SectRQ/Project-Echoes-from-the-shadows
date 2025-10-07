from django.shortcuts import render
from django.http import HttpResponse, StreamingHttpResponse
import requests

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