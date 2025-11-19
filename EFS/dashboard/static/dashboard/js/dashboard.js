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
  const scanBtn = document.getElementById('scan-network'); // still works — new button lives outside main
  const scanOut = document.getElementById('scan-output');

  // NEW: saved hosts panel elements
  const savedList = document.getElementById('saved-list');

  let streaming = false;
  let selectedIp = null;

  // helper: send LED intensity to backend proxy
  async function sendLedIntensity(ip, value) {
    if (!ip) return;
    try {
      const res = await fetch(baseHost + '/camera-cmd/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify({ ip, intensity: Number(value) })
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || 'request failed');
      return data;
    } catch (err) {
      console.error('LED request failed', err);
      alert('Failed to set LED: ' + err);
    }
  }
  // LED slider change -> send to backend
  if (!ledSlider) return;
    ledSlider.addEventListener('input', async (ev) => {
      const value = Number(ev.target.value);
      try {
        const res = await fetch('https://DASHBOARD_ORIGIN/camera-cmd/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ ip: window.location.hostname, intensity: value })
        });
        const data = await res.json();
        if (!data.ok) console.error('Proxy failed:', data);
      } catch (err) {
        console.error('Proxy request error:', err);
      }
    });

  function getCookie(name) {
    const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }

  function renderTable(entries) {
    if (!entries || entries.length === 0) return '<div class="no-hosts">No hosts found.</div>';
    let html = '<table class="scan-table"><thead><tr><th>IP Address</th><th>MAC Address</th><th></th></tr></thead><tbody>';
    for (const e of entries) {
      const ip = e.ip;
      const mac = e.mac;
      const href = 'http://' + ip + '/';
      html += `<tr><td class="td-ip"><a class="ip-link" href="${href}" target="_blank" rel="noopener noreferrer">${ip}</a></td><td class="td-mac">${mac}</td><td class="td-action"><button class="button save-btn" data-ip="${ip}" data-mac="${mac}">Save</button></td></tr>`;
    }
    html += '</tbody></table>';
    return html;
  }

    // Persisted saved hosts (localStorage)
  function loadSaved() {
    try {
      const raw = localStorage.getItem('efs.savedHosts') || '[]';
      return JSON.parse(raw);
    } catch (e) {
      return [];
    }
  }
  function saveSaved(list) {
    localStorage.setItem('efs.savedHosts', JSON.stringify(list));
  }

  function renderSavedPanel() {
    const list = loadSaved();
    if (!savedList) return;
    if (!list.length) {
      savedList.innerHTML = '<div class="no-saved">No saved hosts.</div>';
      return;
    }
    let html = '<ul class="saved-list">';
    for (const h of list) {
      const href = 'http://' + h.ip + '/';
      // Added "Add Stream" button for stream pool
      html += `<li class="saved-item"><div class="saved-info"><a class="ip-link" href="${href}" target="_blank" rel="noopener noreferrer"><strong class="saved-ip">${h.ip}</strong></a><div class="saved-mac">${h.mac}</div></div><div class="saved-actions"><button class="button add-stream" data-ip="${h.ip}" data-mac="${h.mac}">Add Stream</button><button class="button remove-saved" data-ip="${h.ip}">Remove</button></div></li>`;
    }
    html += '</ul><div class="saved-controls"><button id="clear-saved" class="button clear-btn">Clear All</button></div>';
    savedList.innerHTML = html;
  }

// ----------------------------------------------------------------------------------
// POOL CREATION
// ----------------------------------------------------------------------------------

// Stream pool UI
  async function fetchStreams() {
    try {
      const res = await fetch(baseHost + '/streams/list/');
      return await res.json();
    } catch (e) {
      return { ok: false, streams: [] };
    }
  }

  async function addStreamToPool(ipOrUrl) {
    try {
      const res = await fetch(baseHost + '/streams/add/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify({ ip: ipOrUrl })
      });
      return await res.json();
    } catch (e) {
      return { ok: false, error: e.toString() };
    }
  }

 async function removeStreamFromPool(url) {
    try {
      const res = await fetch(baseHost + '/streams/remove/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify({ url })
      });
      return await res.json();
    } catch (e) {
      return { ok: false, error: e.toString() };
    }
  }

function renderStreamsGrid(streams) {
  const grid = document.getElementById('streams-grid');
  if (!grid) return;
  if (!streams || streams.length === 0) {
    grid.innerHTML = '<div class="no-hosts">No active streams. Add streams from Saved Hosts.</div>';
    return;
  }
  let html = '';
  for (const s of streams) {
    // s may be a full URL or an IP; extract the IPv4 address if present
    const m = String(s).match(/\d{1,3}(?:\.\d{1,3}){3}/);
    const ipOnly = m ? m[0] : s;
    const encoded = encodeURIComponent(ipOnly);
  html += `<div class="stream-tile" data-url="${ipOnly}" style="display:inline-block;margin:8px;border:1px solid #222;padding:6px;background:#080809;border-radius:6px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <small style="color:#cfcfcf">${ipOnly}</small>
              <div>
                <button class="button remove-stream" data-url="${ipOnly}">Remove</button>
              </div>
            </div>
            <img class="stream-view" src="${baseHost}/camera-proxy/?camera=${encoded}" style="width:320px;height:240px;object-fit:cover;background:#000" crossorigin="anonymous" />
          </div>`;
}
  grid.innerHTML = html;
}

  // refresh streams grid from server
  async function refreshStreamsGrid() {
    const resp = await fetchStreams();
    if (resp && resp.ok) {
      renderStreamsGrid(resp.streams || []);
    }
  }

  // Handle click delegation for saved panel (Add Stream)
  if (savedList) {
    savedList.addEventListener('click', async function (ev) {
      const btn = ev.target;
      if (btn.matches && btn.matches('.add-stream')) {
        const ip = btn.dataset.ip;
        if (!ip) return;
        const r = await addStreamToPool(ip);
        if (!r.ok) {
          alert('Failed to add stream: ' + (r.error || 'unknown'));
        } else {
          refreshStreamsGrid();
        }
      }
      // remove-saved handled earlier
    });
  }

  // Handle clicks inside streams grid (open/remove)
  document.addEventListener('click', function (ev) {
    const btn = ev.target;
    if (btn.matches && btn.matches('.remove-stream')) {
      const url = btn.dataset.url;
      if (!url) return;
      removeStreamFromPool(url).then(r => {
        if (!r.ok) alert('Failed to remove stream: ' + (r.error || 'unknown'));
        refreshStreamsGrid();
      });
    }
    const tile = ev.target.closest && ev.target.closest('.stream-tile');
    if (tile) {
      // ignore clicks on remove button inside tile
      if (ev.target.matches && ev.target.matches('.remove-stream')) return;
      const ip = tile.dataset.url || tile.dataset.ip;
      if (!ip) return;
      // mark selection
      document.querySelectorAll('.stream-tile').forEach(t => t.style.outline = '');
      tile.style.outline = '2px solid #2aa'; 
      selectedIp = ip;
      // show selected stream in main viewer via proxy (use IP only)
      const encoded = encodeURIComponent(ip);
      view.src = `${baseHost}/camera-proxy/?camera=${encoded}`;
      viewContainer.style.display = '';
      toggleBtn.textContent = 'Stop Stream';
      streaming = true;
      // enable LED control
      if (ledSlider) {
        ledSlider.disabled = false;
        ledSlider.value = 0;
      }
    }
  });

  // initialize saved panel and streams grid on load
  renderSavedPanel();
  refreshStreamsGrid();

  function addSavedHost(ip, mac) {
    const list = loadSaved();
    // avoid duplicates by ip+mac
    if (list.some(h => h.ip === ip && h.mac === mac)) return;
    list.push({ ip, mac });
    saveSaved(list);
    renderSavedPanel();
  }

  function removeSavedHost(ip) {
    let list = loadSaved();
    list = list.filter(h => h.ip !== ip);
    saveSaved(list);
    renderSavedPanel();
  }

    // Listen for clicks on Save buttons in scan output (event delegation)
  scanOut.addEventListener('click', function (ev) {
    const btn = ev.target;
    if (btn.matches && btn.matches('.save-btn')) {
      const ip = btn.dataset.ip;
      const mac = btn.dataset.mac;
      if (ip && mac) addSavedHost(ip, mac);
    } else if (btn.matches && btn.matches('.remove-saved')) {
      const ip = btn.dataset.ip;
      if (ip) removeSavedHost(ip);
    } else if (btn.id === 'clear-saved') {
      localStorage.removeItem('efs.savedHosts');
      renderSavedPanel();
    }
  });
  scanOut.addEventListener('click', function (ev) {
    const btn = ev.target;
    if (btn.matches && btn.matches('.save-btn')) {
      const ip = btn.dataset.ip;
      const mac = btn.dataset.mac;
      if (ip && mac) addSavedHost(ip, mac);
    }
  });

  // Handle clicks inside the saved hosts panel (remove / clear) via event delegation
  if (savedList) {
    savedList.addEventListener('click', function (ev) {
      const btn = ev.target;
      if (btn.matches && btn.matches('.remove-saved')) {
        const ip = btn.dataset.ip;
        if (ip) removeSavedHost(ip);
      } else if (btn && btn.id === 'clear-saved') {
        localStorage.removeItem('efs.savedHosts');
        renderSavedPanel();
      }
    });
  }

  // initialize saved panel on load
  renderSavedPanel();

  scanBtn.addEventListener('click', async function () {
    scanBtn.disabled = true;
    scanBtn.textContent = 'Scanning...';
    scanOut.style.display = '';
    scanOut.innerHTML = '<div>Starting scan (UAC may appear on the server host)...</div>';
    try {
      const res = await fetch(baseHost + '/scan-network/', {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
          'Accept': 'application/json'
        }
      });
      const data = await res.json();
      if (!res.ok) {
        scanOut.innerText = data.output || 'Scan failed';
        scanOut.style.color = 'crimson';
      } else {
        // Prefer parsed table if available, otherwise show raw output
        if (data.entries && data.entries.length) {
          scanOut.innerHTML = renderTable(data.entries);
        } else {
          // show raw output preserving line breaks
          scanOut.innerHTML = '<pre style="white-space:pre-wrap;margin:0;">' + (data.output || '') + '</pre>';
        }
        scanOut.style.color = 'inherit';
      }
    } catch (err) {
      scanOut.innerText += '\nRequest failed: ' + err;
      scanOut.style.color = 'crimson';
    } finally {
      scanBtn.disabled = false;
      scanBtn.textContent = 'Scan Network';
    }
  });

  // Start hidden and remove any direct src so we control loading via JS
  if (viewContainer) viewContainer.style.display = 'none';
  if (view) view.removeAttribute('src');

  function show(container) { container.style.display = ''; }
  function hide(container) { container.style.display = 'none'; }

  function startStream() {
    view.src = streamUrl;
    show(viewContainer);
    toggleBtn.textContent = 'Stop Stream';
    streaming = true;
  }

  function stopStream() {
    // Remove src to stop the browser from requesting the stream
    view.removeAttribute('src');
    hide(viewContainer);
    toggleBtn.textContent = 'Start Stream';
    streaming = false;
  }

  toggleBtn.addEventListener('click', function () {
    if (streaming) stopStream(); else startStream();
  });

  getStillBtn.addEventListener('click', function () {
    // If not streaming, briefly load the stream to get a frame
    const wasStreaming = streaming;
    if (!streaming) {
      view.src = streamUrl;
      // allow a short time for an initial frame; if your stream is fast you can reduce this
    }

    // Wait a tick to allow image to update
    setTimeout(() => {
      const width = view.naturalWidth || view.width || 640;
      const height = view.naturalHeight || view.height || 480;
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');

      try {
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
          // clean up after a while
          setTimeout(() => URL.revokeObjectURL(url), 15000);
        }, 'image/jpeg', 0.92);
      } catch (err) {
        alert('Unable to capture still image: ' + err);
      } finally {
        if (!wasStreaming) {
          // stop the temporary stream load
          view.removeAttribute('src');
        }
      }
    }, 300);
  });

  closeBtn.addEventListener('click', stopStream);
  if (closeBtn) {
  closeBtn.addEventListener('click', stopStream);
}
});