import { getCookie } from './dashboard_utils.js';

// Use local baseHost so this module doesn't depend on globals from dashboard_main.js
const baseHost = window.location.origin;

// Stream pool management and grid rendering
export async function fetchStreams() {
  try {
    const res = await fetch(window.location.origin + '/streams/list/');
    return await res.json();
  } catch (e) {
    return { ok: false, streams: [] };
  }
}

export async function addStreamToPool(ipOrUrl) {
  try {
    const res = await fetch(window.location.origin + '/streams/add/', {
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

export async function removeStreamFromPool(url) {
  try {
    const res = await fetch(window.location.origin + '/streams/remove/', {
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

// refresh streams grid from server
export async function refreshStreamsGrid() {
    const resp = await fetchStreams();
    if (resp && resp.ok) {
      renderStreamsGrid(resp.streams || []);
    }
  }

export function renderStreamsGrid(streams) {
  const grid = document.getElementById('streams-grid');
  if (!grid) return;
  if (!streams || streams.length === 0) {
    grid.innerHTML = '<div class="no-hosts">No active streams. Add streams from Saved Hosts.</div>';
    return;
  }
  let html = '';
  for (const s of streams) {
    const m = String(s).match(/\d{1,3}(?:\.\d{1,3}){3}/);
    const ipOnly = m ? m[0] : s;
    const encoded = encodeURIComponent(ipOnly);
    html += `<div class="stream-tile" data-url="${ipOnly}" style="display:inline-block;margin:8px;border:1px solid #222;padding:6px;background:#080809;border-radius:6px;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <div>
                  <strong style="color:#cfcfcf">${ipOnly}</strong><br><small style="color:#cfcfcf">${ipOnly}</small>
                </div>
                <div>
                  <button class="button remove-stream" data-url="${ipOnly}">Remove</button>
                </div>
              </div>
              <img class="stream-view" src="${baseHost || window.location.origin}/camera-proxy/?camera=${encoded}" style="width:320px;height:240px;object-fit:cover;background:#000" crossorigin="anonymous" />
              <div style="margin-top:6px; display:flex; gap:8px; justify-content:flex-end;">
                <button class="button get-still btn-primary" data-ip="${ipOnly}">Capture</button>
              </div>
            </div>`;
  }
  grid.innerHTML = html;
}