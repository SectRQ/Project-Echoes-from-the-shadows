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
