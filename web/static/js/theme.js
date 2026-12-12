// Applies the saved light/dark theme before first paint (kept out of inline script for CSP).
(function () {
  try {
    var t = localStorage.getItem('dd-theme');
    if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t;
  } catch (e) {}
})();
