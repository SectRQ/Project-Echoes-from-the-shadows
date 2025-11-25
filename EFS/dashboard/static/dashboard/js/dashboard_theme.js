export function initTheme() {
  const themeBtn = document.getElementById('theme-toggle');
  const themeLink = document.getElementById('theme-css');
  if (!themeBtn || !themeLink) return;
  let theme = localStorage.getItem('efs.theme') || 'dark';
  setTheme(theme);
  themeBtn.addEventListener('click', function () {
    theme = (theme === 'dark') ? 'light' : 'dark';
    setTheme(theme);
    localStorage.setItem('efs.theme', theme);
  });
  function setTheme(mode) {
    if (mode === 'light') {
      themeLink.href = themeLink.href.replace('base.css', 'light_base.css');
      themeBtn.textContent = 'Switch to Dark Mode';
    } else {
      themeLink.href = themeLink.href.replace('light_base.css', 'base.css');
      themeBtn.textContent = 'Switch to Light Mode';
    }
  }
}