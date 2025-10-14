document.addEventListener('DOMContentLoaded', function () {
  const baseHost = document.location.origin;
  const streamUrl = baseHost + '/camera-proxy';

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

  function getCookie(name) {
    const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }

  function renderTable(entries) {
    if (!entries || entries.length === 0) return '<div>No hosts found.</div>';
    let html = '<table style="border-collapse:collapse;width:100%"><thead><tr><th style="text-align:left;padding:6px;border-bottom:1px solid #ddd">IP Address</th><th style="text-align:left;padding:6px;border-bottom:1px solid #ddd">MAC Address</th><th style="text-align:left;padding:6px;border-bottom:1px solid #ddd"></th></tr></thead><tbody>';
    for (const e of entries) {
      const ip = e.ip;
      const mac = e.mac;
      const href = 'http://' + ip + '/';
      // Add a "Save" button with data attributes
      html += `<tr><td style="padding:6px;border-bottom:1px solid #eee"><a href="${href}" target="_blank" rel="noopener noreferrer">${ip}</a></td><td style="padding:6px;border-bottom:1px solid #eee">${mac}</td><td style="padding:6px;border-bottom:1px solid #eee"><button class="button save-btn" data-ip="${ip}" data-mac="${mac}">Save</button></td></tr>`;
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
      savedList.innerHTML = '<div style="color:#666">No saved hosts.</div>';
      return;
    }
    let html = '<ul style="list-style:none;padding:0;margin:0">';
    for (const h of list) {
      html += `<li style="padding:6px;border-bottom:1px solid #eee;display:flex;justify-content:space-between;align-items:center"><div><strong>${h.ip}</strong><div style="font-family:monospace;color:#666;font-size:0.9rem">${h.mac}</div></div><div><button class="button remove-saved" data-ip="${h.ip}" style="background:#ff4d4f">Remove</button></div></li>`;
    }
    html += '</ul><div style="margin-top:8px"><button id="clear-saved" class="button" style="background:#999">Clear All</button></div>';
    savedList.innerHTML = html;
  }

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
  viewContainer.style.display = 'none';
  view.removeAttribute('src');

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
});