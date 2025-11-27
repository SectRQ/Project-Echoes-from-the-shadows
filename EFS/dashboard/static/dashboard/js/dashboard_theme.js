export function initTheme() {
  const themeBtn = document.getElementById('theme-toggle');
  const themeLink = document.getElementById('theme-css');
  const dashboardLink = document.getElementById('theme-dashboard-css');
  if (!themeBtn || !themeLink) return;
  let theme = localStorage.getItem('efs.theme') || 'dark';
  setTheme(theme);
  themeBtn.addEventListener('click', function () {
    theme = (theme === 'dark') ? 'light' : 'dark';
    setTheme(theme);
    localStorage.setItem('efs.theme', theme);
  });
  function setTheme(mode) {
    updateContentForTheme(mode);
    if (mode === 'light') {
      themeLink.href = themeLink.href.replace('base.css', 'light_base.css');
      if (dashboardLink) dashboardLink.href = dashboardLink.href.replace('dashboard.css','light_dashboard.css');
      themeBtn.textContent = 'Switch to Dark Mode';
    } else {
      themeLink.href = themeLink.href.replace('light_base.css', 'base.css');
      if (dashboardLink) dashboardLink.href = dashboardLink.href.replace('light_dashboard.css','dashboard.css');
      themeBtn.textContent = 'Switch to Light Mode';
    }
  }

  function updateContentForTheme(mode) {
    const activity = document.getElementById('activity');
    const saveClip = document.getElementById('saveClip');
    const camSettings = document.getElementById('cameraSettings');
    const streamOutput = document.getElementById('streamOutput');

    if (mode === 'light') {
      activity.style.display = 'block';
      saveClip.style.display = 'none';
      camSettings.style.display = 'block';
      streamOutput.style.display = 'none';
    } else {
      activity.style.display = 'none';
      saveClip.style.display = 'block';
      camSettings.style.display = 'none';
      streamOutput.style.display = 'block';
    }
  }

  function setActiveLink() {
    const currentpage = "cameras";
    const navCams = document.getElementById('cameras');
    const navMics = document.getElementById('microphones');

    if (currentpage === "cameras") {
      navCams.classList.add('active');
      navMics.classList.remove('active');
    }
  }

  setActiveLink()
}