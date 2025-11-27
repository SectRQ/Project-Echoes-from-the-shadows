// Network scan and scan output rendering
import { getCookie } from './dashboard_utils.js';

export async function scanNetwork(scanBtn, scanOut, renderTable) {
  scanBtn.textContent = 'Scanning...';
  scanOut.style.display = '';
  scanOut.innerHTML = '<div>Starting scan (UAC may appear on the server host)...</div>';
  try {
    const res = await fetch(window.location.origin + '/scan-network/', {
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
      if (data.entries && data.entries.length) {
        scanOut.innerHTML = renderTable(data.entries);
      } else {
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
}