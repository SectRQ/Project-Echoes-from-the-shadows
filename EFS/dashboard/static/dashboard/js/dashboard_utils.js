// Shared helpers
export function getCookie(name) {
  const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return v ? v.pop() : '';
}

export function renderTable(entries) {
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