import { scanNetwork } from './dashboard_network.js';
// import for local use, then re-export so other modules can still import from this entrypoint
import { loadSaved, saveSaved, addSavedHost, removeSavedHost } from './dashboard_saved.js';
export { loadSaved, saveSaved, addSavedHost, removeSavedHost };
import { fetchStreams, addStreamToPool, removeStreamFromPool, refreshStreamsGrid, renderStreamsGrid } from './dashboard_streams.js';
import { sendLedIntensity } from './dashboard_led.js';
import { getCookie, renderTable } from './dashboard_utils.js';
export { getCookie, renderTable };
import { initTheme } from './dashboard_theme.js';

document.addEventListener('DOMContentLoaded', function () {
  const baseHost = document.location.origin;
  const streamUrl = baseHost + '/camera-proxy';
  const ledSlider = document.getElementById('led_intensity');

  const view = document.getElementById('stream');
  const viewContainer = document.getElementById('stream-container');
  const canvas = document.getElementById('capture-canvas');
  const saveLink = document.getElementById('save-still');
  const getStillBtn = document.getElementById('get-still');
  const toggleBtn = document.getElementById('toggle-stream');
  const closeBtn = document.getElementById('close-stream');
  const scanBtn = document.getElementById('scan-network');
  const scanOut = document.getElementById('scan-output');
  const savedList = document.getElementById('saved-list');
  const saveSnapshotBtn = document.getElementById('save-snapshot');

  let streaming = false;
  let selectedIp = null;
  let streamUrlForViewer = streamUrl;

  function show(el) { if (el) el.style.display = ''; }
  function hide(el) { if (el) el.style.display = 'none'; }

  // Saved panel rendering
  function renderSavedPanel() {
    if (!savedList) return;
    const list = loadSaved();
    if (!list.length) {
      savedList.innerHTML = '<div class="no-saved">No saved hosts.</div>';
      return;
    }
    let html = '<ul class="saved-list">';
    for (const h of list) {
      const href = 'http://' + h.ip + '/';
      html += `<li class="saved-item"><div class="saved-info"><a class="ip-link" href="${href}" target="_blank" rel="noopener noreferrer"><strong class="saved-ip">${h.ip}</strong></a><div class="saved-mac">${h.mac}</div></div><div class="saved-actions"><button class="button add-stream" data-ip="${h.ip}" data-mac="${h.mac}">Add Stream</button><button class="button remove-saved" data-ip="${h.ip}">Remove</button></div></li>`;
    }
    html += '</ul><div class="saved-controls"><button id="clear-saved" class="button clear-btn">Clear All</button></div>';
    savedList.innerHTML = html;
  }

 // Hide thumbnails inside stream tiles to avoid showing the same stream twice
 function hideTileThumbnails() {
   document.querySelectorAll('.stream-view').forEach(img => { img.style.display = 'none'; });
 }
 function showTileThumbnails() {
   document.querySelectorAll('.stream-view').forEach(img => { img.style.display = ''; });
 }

  // Scan button
  if (scanBtn) {
    scanBtn.addEventListener('click', async () => {
      scanBtn.disabled = true;
      scanBtn.textContent = 'Scanning...';
      scanOut.style.display = '';
      scanOut.innerHTML = '<div>Starting scan (UAC may appear on the server host)...</div>';
      try {
        await scanNetwork(scanBtn, scanOut, renderTable);
      } finally {
        scanBtn.disabled = false;
        scanBtn.textContent = 'Scan Network';
      }
    });
  }

  // Click delegation: save / remove from scan output
  if (scanOut) {
    scanOut.addEventListener('click', function (ev) {
      const btn = ev.target;
      if (!btn) return;
      if (btn.matches && btn.matches('.save-btn')) {
        const ip = btn.dataset.ip;
        const mac = btn.dataset.mac;
        if (ip && mac) {
          addSavedHost(ip, mac);
          renderSavedPanel();
        }
      } else if (btn.matches && btn.matches('.remove-saved')) {
        const ip = btn.dataset.ip;
        if (ip) {
          removeSavedHost(ip);
          renderSavedPanel();
        }
      } else if (btn && btn.id === 'clear-saved') {
        localStorage.removeItem('efs.savedHosts');
        renderSavedPanel();
      }
    });
  }

  // Saved list interactions (Add Stream / Remove saved)
  if (savedList) {
    savedList.addEventListener('click', async function (ev) {
      const btn = ev.target;
      if (!btn) return;
      if (btn.matches && btn.matches('.add-stream')) {
        const ip = btn.dataset.ip;
        if (!ip) return;
        const r = await addStreamToPool(ip);
        if (!r.ok) {
          alert('Failed to add stream: ' + (r.error || 'unknown'));
        } else {
          refreshStreamsGrid();
        }
      } else if (btn.matches && btn.matches('.remove-saved')) {
        const ip = btn.dataset.ip;
        if (ip) {
          removeSavedHost(ip);
          renderSavedPanel();
        }
      } else if (btn && btn.id === 'clear-saved') {
        localStorage.removeItem('efs.savedHosts');
        renderSavedPanel();
      }
    });
  }

    // Capture the current viewer image and upload it to the server (no server-side fetch)
    saveSnapshotBtn.addEventListener('click', function () {
      if (!view) {
        alert('No stream viewer available to capture from');
        return;
      }
      // draw current view into canvas and upload blob
      try {
        const width = view.naturalWidth || view.width || 640;
        const height = view.naturalHeight || view.height || 480;
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(view, 0, 0, width, height);
        saveSnapshotBtn.disabled = true;
        canvas.toBlob(async (blob) => {
          if (!blob) {
            alert('Could not capture image (empty blob).');
            saveSnapshotBtn.disabled = false;
            return;
          }
          const fd = new FormData();
          fd.append('image', blob, 'capture.jpg');
          if (selectedIp) fd.append('ip', selectedIp);
          try {
            const res = await fetch(window.location.origin + '/streams/upload/', {
              method: 'POST',
              headers: { 'X-CSRFToken': getCookie('csrftoken') },
              body: fd
            });
            const data = await res.json();
            if (!res.ok || !data.ok) {
              alert('Failed to save snapshot: ' + (data && data.error ? data.error : 'unknown'));
            } else {
              alert('Snapshot saved: ' + data.path);
            }
          } catch (err) {
            alert('Upload failed: ' + err);
          } finally {
            saveSnapshotBtn.disabled = false;
          }
        }, 'image/jpeg', 0.92);
      } catch (err) {
        alert('Capture failed: ' + err);
      }
    });

  // Streams grid: remove/open stream
  document.addEventListener('click', function (ev) {
    const el = ev.target;
    if (!el) return;
    if (el.matches && el.matches('.remove-stream')) {
      const url = el.dataset.url;
      if (!url) return;
      removeStreamFromPool(url).then(r => {
        if (!r.ok) alert('Failed to remove stream: ' + (r.error || 'unknown'));
        refreshStreamsGrid();
      });
    }
  });

  const recognizeToggle = document.getElementById('recognize-toggle');
  const snapshotToggle = document.getElementById('snapshot-toggle');
  const snapshotIntervalEl = document.getElementById('snapshot-interval');

  function recognizeParam() {
    return (recognizeToggle && recognizeToggle.checked) ? '&recognize=1' : '';
  }
  function snapshotInterval() {
    if (!snapshotIntervalEl) return 5;
    const v = Number(snapshotIntervalEl.value);
    return (isFinite(v) && v > 0) ? v : 5;
  }
  function snapshotParam() {
    return (snapshotToggle && snapshotToggle.checked)
      ? ('&snapshot=1&snapshot_interval=' + encodeURIComponent(String(snapshotInterval())))
      : '';
  }

  // ensure tiles refresh when user toggles recognition/snapshot
  if (recognizeToggle) {
    recognizeToggle.addEventListener('change', function () { try { refreshStreamsGrid(); } catch (e) {} });
  }
  if (snapshotToggle) {
    snapshotToggle.addEventListener('change', function () { try { refreshStreamsGrid(); } catch (e) {} });
  }

  // Stream tile click/open viewer (delegated)
  document.addEventListener('click', function (ev) {
    const tile = ev.target.closest && ev.target.closest('.stream-tile');
    if (!tile) return;
    if (ev.target.matches && ev.target.matches('.remove-stream')) return;
    const ip = tile.dataset.url || tile.dataset.ip;
    if (!ip) return;
    document.querySelectorAll('.stream-tile').forEach(t => t.style.outline = '');
    tile.style.outline = '2px solid #2aa';
    selectedIp = ip;
    
    const encoded = encodeURIComponent(ip);
    // Request server-side recognition annotations via proxy
    streamUrlForViewer = `${baseHost}/camera-proxy/?camera=${encoded}${recognizeParam()}${snapshotParam()}`;
    if (view) {
      view.src = streamUrlForViewer;
      if (viewContainer) show(viewContainer);
      // hide thumbnails so only the main viewer shows this stream
      hideTileThumbnails();
    } else {
      console.warn('Stream viewer not present in DOM; saved stream URL for later:', streamUrlForViewer);
    }
    if (toggleBtn) toggleBtn.textContent = 'Stop Stream';
    streaming = true;
    if (ledSlider) {
      ledSlider.disabled = false;
      ledSlider.value = 0;
    }
  });

  // Stream controls
  if (viewContainer) viewContainer.style.display = 'none';
  if (view) view.removeAttribute('src');

  function startStream() {
    if (!view || !viewContainer) {
      console.warn('Missing stream elements (#stream or #stream-container). Cannot start stream.');
      alert('Stream viewer not available on this page.');
      return;
    }
    view.src = streamUrlForViewer;
    show(viewContainer);
    if (toggleBtn) toggleBtn.textContent = 'Stop Stream';
    streaming = true;
  }

  function stopStream() {
    if (view) view.removeAttribute('src');
    if (viewContainer) hide(viewContainer);
    if (toggleBtn) toggleBtn.textContent = 'Start Stream';
    streaming = false;
    // restore thumbnails when main viewer is closed
    showTileThumbnails();
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', function () {
      if (streaming) stopStream(); else startStream();
    });
  }

  if (closeBtn) closeBtn.addEventListener('click', stopStream);

  // Capture still
  if (getStillBtn) {
    getStillBtn.addEventListener('click', function () {
      const wasStreaming = streaming;
      if (!streaming) {
        view.src = streamUrlForViewer;
      }
      setTimeout(() => {
        try {
          const width = view.naturalWidth || view.width || 640;
          const height = view.naturalHeight || view.height || 480;
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(view, 0, 0, width, height);
          canvas.toBlob((blob) => {
            if (!blob) {
              alert('Could not capture image (empty blob).');
              return;
            }
            const url = URL.createObjectURL(blob);
            saveLink.href = url;
            saveLink.download = 'capture.jpg';
            saveLink.click();
            setTimeout(() => URL.revokeObjectURL(url), 15000);
          }, 'image/jpeg', 0.92);
        } catch (err) {
          alert('Unable to capture still image: ' + err);
        } finally {
          if (!wasStreaming) view.removeAttribute('src');
        }
      }, 300);
    });
  }

  // LED slider -> use sendLedIntensity
  if (ledSlider) {
    ledSlider.disabled = true;
    ledSlider.addEventListener('input', async (ev) => {
      const value = Number(ev.target.value);
      if (!selectedIp) {
        alert('Select a stream first to control LED');
        return;
      }
      try {
        await sendLedIntensity(selectedIp, value);
      } catch (e) {
        console.error('LED send failed', e);
      }
    });
  }

  // Initial render / refresh
  renderSavedPanel();
  refreshStreamsGrid();
  initTheme();
});