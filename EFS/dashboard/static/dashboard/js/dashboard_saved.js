// Saved hosts panel logic

export function loadSaved() {
  try {
    const raw = localStorage.getItem('efs.savedHosts') || '[]';
    return JSON.parse(raw);
  } catch (e) {
    return [];
  }
}

export function saveSaved(list) {
  localStorage.setItem('efs.savedHosts', JSON.stringify(list));
}

export function addSavedHost(ip, mac) {
  const list = loadSaved();
  if (list.some(h => h.ip === ip && h.mac === mac)) return;
  list.push({ ip, mac });
  saveSaved(list);
}

export function removeSavedHost(ip) {
  let list = loadSaved();
  list = list.filter(h => h.ip !== ip);
  saveSaved(list);
}