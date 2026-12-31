// Chargé dans <head> pour éviter un flash clair avant le thème sombre.
(function () {
  var theme = null;
  try { theme = localStorage.getItem("theme"); } catch (e) { /* stockage bloqué */ }
  if (!theme) theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
})();
