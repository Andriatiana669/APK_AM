// Dark mode support
(function() {
  const darkMode = window.matchMedia('(prefers-color-scheme: dark)');
  function updateTheme() {
    document.documentElement.setAttribute('data-bs-theme', darkMode.matches ? 'dark' : 'light');
  }
  updateTheme();
  darkMode.addEventListener('change', updateTheme);
})();