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
  const turnOffBtn = document.getElementById('turn-system-off');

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
      html += `<li class="saved-item"><div class="saved-info"><a class="ip-link" href="${href}" target="_blank" rel="noopener noreferrer"><strong class="saved-ip">${h.ip}</strong></a><div class="saved-mac">${h.mac}</div></div><div class="saved-actions"><button class="button add-stream btn-primary" data-ip="${h.ip}" data-mac="${h.mac}">Add Stream</button><button class="button remove-saved btn-red" data-ip="${h.ip}">Remove</button></div></li>`;
    }
    html += '</ul><div class="saved-controls"><button id="clear-saved" class="button clear-btn">Clear All</button></div>';
    savedList.innerHTML = html;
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

  // Turn system off -> disable all buttons (and disable form controls)
  if (turnOffBtn) {
    turnOffBtn.addEventListener('click', function () {
      try {
        // Disable every button on the page
        document.querySelectorAll('button').forEach(b => {
          b.disabled = true;
          if (b.classList) b.classList.add('disabled');
        });
        // Also disable common form controls to prevent interactions
        document.querySelectorAll('input, select, textarea').forEach(el => el.disabled = true);
        // Update the Turn Off button text to instruct user how to re-enable
        try {
          turnOffBtn.textContent = 'Refresh the page to enable system again';
          turnOffBtn.title = 'Reload the page to re-enable controls';
        } catch (e) {
          // ignore if text update fails for any reason
        }
      } catch (err) {
        console.error('Failed to disable controls', err);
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
      return;
    }

    // Tile-level capture: delegated handler for per-tile "Capture" button
    if (el.matches && el.matches('.get-still')) {
      ev.stopPropagation();
      const btn = el;
      const tile = btn.closest && btn.closest('.stream-tile');
      if (!tile) return;
      const img = tile.querySelector && tile.querySelector('.stream-view');
      if (!img) {
        alert('Stream image not found');
        return;
      }
      try {
        const width = img.naturalWidth || img.width || 320;
        const height = img.naturalHeight || img.height || 240;
        if (!canvas || !saveLink) {
          alert('Capture elements not available on this page.');
          return;
        }
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, width, height);
        canvas.toBlob(async (blob) => {
          if (!blob) {
            alert('Could not capture image (empty blob).');
            return;
          }
          // filename with current date
          const date = new Date().toISOString().slice(0,10);
          const filename = `${date}_capture.jpg`;
          saveLink.download = filename;

          // Try uploading to server to save under media/captures/<date>/
          try {
            const form = new FormData();
            form.append('file', blob, filename);
            const resp = await fetch('/save-capture/', {
              method: 'POST',
              body: form,
              headers: {
                'X-CSRFToken': getCookie('csrftoken') || ''
              }
            });
            const j = await resp.json();
            if (!j.ok) throw new Error(j.error || 'server save failed');
            // also trigger client download for convenience
            const url = URL.createObjectURL(blob);
            saveLink.href = url;
            saveLink.click();
            setTimeout(() => URL.revokeObjectURL(url), 15000);
          } catch (err) {
            // fallback: just trigger client download
            console.error('Upload failed, falling back to client download:', err);
            const url = URL.createObjectURL(blob);
            saveLink.href = url;
            saveLink.click();
            setTimeout(() => URL.revokeObjectURL(url), 15000);
          }
        }, 'image/jpeg', 0.92);
      } catch (err) {
        alert('Unable to capture still image: ' + err);
      }
      return;
    }
  });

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
    streamUrlForViewer = `${baseHost}/camera-proxy/?camera=${encoded}`;
    view.src = streamUrlForViewer;
    show(viewContainer);
    toggleBtn.textContent = 'Stop Stream';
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