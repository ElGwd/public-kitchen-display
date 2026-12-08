// Light from 7am to 7pm, dark otherwise, unless the dashboard's Theme button fixed one.
// Loaded in <head> so the page never flashes the wrong theme.
const THEMES = ['auto', 'light', 'dark'];
let themeMode = 'auto';
try { if (THEMES.includes(localStorage.getItem('theme'))) themeMode = localStorage.getItem('theme'); } catch (e) {}

function applyTheme() {
  const h = new Date().getHours();
  document.documentElement.dataset.theme = themeMode === 'auto' ? (h >= 7 && h < 19 ? 'light' : 'dark') : themeMode;
  const btn = document.getElementById('theme-btn');
  if (btn) btn.textContent = 'Theme: ' + themeMode[0].toUpperCase() + themeMode.slice(1);
}

function cycleTheme() {
  themeMode = THEMES[(THEMES.indexOf(themeMode) + 1) % THEMES.length];
  try { localStorage.setItem('theme', themeMode); } catch (e) {}
  applyTheme();
}

applyTheme();
setInterval(applyTheme, 60000);
