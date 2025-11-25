// LED control logic

import { getCookie } from './dashboard_utils.js';

export async function sendLedIntensity(ip, value) {
  if (!ip) return;
  try {
    const res = await fetch(window.location.origin + '/camera-cmd/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCookie('csrftoken'),
      },
      body: JSON.stringify({ ip, intensity: Number(value) })
    });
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
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || 'request failed');
    return data;
  } catch (err) {
    console.error('LED request failed', err);
    alert('Failed to set LED: ' + err);
    throw err;
  }
}