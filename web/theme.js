// avant l'affichage : pas d'éclair blanc au chargement
(function () {
  var t = null; try { t = localStorage.getItem("elobot-theme"); } catch (e) {}
  document.documentElement.dataset.theme = t || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
})();
