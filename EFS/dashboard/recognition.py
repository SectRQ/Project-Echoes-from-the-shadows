import cv2, os, logging
import numpy as np

logger = logging.getLogger(__name__)
# Load a built-in Haar cascade for face detection
_face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

def _dominant_color(bgr_image, k=3):
    """Return dominant BGR color of the image using k-means (simple)."""
    img = cv2.resize(bgr_image, (64, 64), interpolation=cv2.INTER_AREA)
    data = img.reshape((-1, 3)).astype(np.float32)
    _, labels, centers = cv2.kmeans(data, k, None,
                                    (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0),
                                    3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten())
    dominant = centers[np.argmax(counts)].astype(int)
    return tuple(int(c) for c in dominant)  # B, G, R

# def annotate_frame(jpeg_bytes):
#     """
#     Input: jpeg_bytes
#     Output: jpeg bytes with simple annotations:
#       - face rectangles labeled "face"
#       - if a large non-background region is found in lower half, label "pants" and annotate color
#     """
#     arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
#     img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
#     if img is None:
#         return jpeg_bytes  # cannot decode

#     h, w = img.shape[:2]

#     # 1) Face detection
#     gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
#     faces = _face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

#     for (x, y, fw, fh) in faces:
#         cv2.rectangle(img, (x, y), (x+fw, y+fh), (0, 255, 0), 2)
#         cv2.putText(img, "face", (x, y-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)

#     # 2) Simple pants heuristic: analyze lower half for dominant non-background blob
#     lower = img[h//2:h, :, :]
#     # Convert to HSV and compute saturation mask to get "object" areas
#     hsv = cv2.cvtColor(lower, cv2.COLOR_BGR2HSV)
#     s = hsv[:,:,1]
#     # Threshold saturation to exclude flat background (tweakable)
#     _, mask = cv2.threshold(s, 30, 255, cv2.THRESH_BINARY)
#     # Morphology to clean
#     kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9,9))
#     mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
#     mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
#     # Find contours
#     cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#     if cnts:
#         # pick the largest contour
#         c = max(cnts, key=cv2.contourArea)
#         area = cv2.contourArea(c)
#         lh, lw = lower.shape[:2]
#         if area > (lh*lw)*0.05:  # only if contour is a meaningful fraction
#             x,y,wc,hc = cv2.boundingRect(c)
#             # translate to full-image coords
#             top = h//2 + y
#             cv2.rectangle(img, (x, top), (x+wc, top+hc), (255, 0, 0), 2)
#             # compute dominant color of the blob region
#             blob = lower[y:y+hc, x:x+wc]
#             dom_bgr = _dominant_color(blob, k=2)
#             # convert BGR to hex-like label for readability
#             color_label = f"#{dom_bgr[2]:02x}{dom_bgr[1]:02x}{dom_bgr[0]:02x}"
#             cv2.putText(img, f"pants {color_label}", (x, top-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,0,0), 2)

#     # Encode back to jpeg
#     ok, out = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
#     if not ok:
#         return jpeg_bytes
#     return out.tobytes()

def annotate_frame(jpeg_bytes, max_width: int | None = 320, quality: int = 60, skip_pants: bool = False):
    """
    annotate_frame(..., max_width, quality, skip_pants)
    - max_width: if set, run detection on a resized copy (faster). Boxes are scaled back.
    - quality: output JPEG quality (lower = smaller/cheaper to send).
    - skip_pants: skip the lower-half "pants" heuristic to speed up processing.
    """
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return jpeg_bytes  # cannot decode

    orig_h, orig_w = img.shape[:2]

    # optionally work on a smaller image for detection
    if max_width and orig_w > max_width:
        scale = max_width / orig_w
        small = cv2.resize(img, (int(orig_w * scale), int(orig_h * scale)), interpolation=cv2.INTER_AREA)
    else:
        scale = 1.0
        small = img.copy()

    sh, sw = small.shape[:2]

    # face detection on small image
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    faces = _face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))

    # draw on original image but scale coords up
    for (x, y, fw, fh) in faces:
        rx, ry, rw, rh = int(x / scale), int(y / scale), int(fw / scale), int(fh / scale)
        cv2.rectangle(img, (rx, ry), (rx+rw, ry+rh), (0, 255, 0), 2)
        cv2.putText(img, "face", (rx, ry-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)

    # optional pants heuristic (skip for speed)
    if not skip_pants:
        lower = img[orig_h//2:orig_h, :, :]
        hsv = cv2.cvtColor(lower, cv2.COLOR_BGR2HSV)
        s = hsv[:,:,1]
        _, mask = cv2.threshold(s, 30, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7,7))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            c = max(cnts, key=cv2.contourArea)
            area = cv2.contourArea(c)
            lh, lw = lower.shape[:2]
            if area > (lh*lw)*0.06:
                x,y,wc,hc = cv2.boundingRect(c)
                top = orig_h//2 + y
                cv2.rectangle(img, (x, top), (x+wc, top+hc), (255, 0, 0), 2)
                blob = lower[y:y+hc, x:x+wc]
                dom_bgr = _dominant_color(blob, k=2)
                color_label = f"#{dom_bgr[2]:02x}{dom_bgr[1]:02x}{dom_bgr[0]:02x}"
                cv2.putText(img, f"pants {color_label}", (x, top-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,0,0), 2)

    ok, out = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        return jpeg_bytes
    return out.tobytes()

def process_saved_image(path: str, out_dir: str | None = None,
                        max_width: int | None = 320, quality: int = 60, skip_pants: bool = False):
    """Load image at `path`, run annotate_frame on it and write annotated image next to it.
       If out_dir is provided, write annotated file into out_dir.
    """
    try:
        if not os.path.isfile(path):
            logger.warning("process_saved_image: input missing %s", path)
            return
        with open(path, 'rb') as f:
            data = f.read()
        out = annotate_frame(data, max_width=max_width, quality=quality, skip_pants=skip_pants)
        base = os.path.basename(path)
        name, ext = os.path.splitext(base)
        annotated_name = f"{name}_annotated.jpg"
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            target = os.path.join(out_dir, annotated_name)
        else:
            target = os.path.join(os.path.dirname(path), annotated_name)
        with open(target, 'wb') as fo:
            fo.write(out)
        logger.info("Annotated saved image: %s", target)
    except Exception as e:
        logger.exception("Failed to process saved image %s: %s", path, e)