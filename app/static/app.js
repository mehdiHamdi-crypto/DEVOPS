// Aucun script en ligne : la politique CSP "default-src 'self'" les bloque.
(function () {
  "use strict";
  var jetonCsrf = document.querySelector('meta[name="csrf-token"]');

  function toast(message, erreur) {
    var zone = document.createElement("div");
    zone.className = "toast" + (erreur ? " erreur" : "");
    zone.setAttribute("role", "status");
    zone.textContent = message;
    document.body.appendChild(zone);
    setTimeout(function () { zone.remove(); }, 2600);
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-theme-toggle]")) {
      var theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = theme;
      try { localStorage.setItem("theme", theme); } catch (err) { /* stockage bloqué */ }
    }
  });

  document.addEventListener("submit", function (e) {
    var message = e.target.dataset.confirmer;
    if (message && !window.confirm(message)) e.preventDefault();
  });

  document.addEventListener("change", function (e) {
    if (e.target.matches("[data-envoi-auto]")) e.target.form.requestSubmit();
  });

  // Kanban : glisser-déposer
  var tableau = document.querySelector("[data-kanban]");
  if (!tableau) return;
  var carte = null;

  function compter() {
    tableau.querySelectorAll(".colonne").forEach(function (colonne) {
      colonne.querySelector(".compteur").textContent =
        colonne.querySelectorAll(".carte-tache").length;
    });
  }

  tableau.addEventListener("dragstart", function (e) {
    carte = e.target.closest(".carte-tache");
    if (!carte) return;
    carte.classList.add("en-deplacement");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", carte.dataset.id);
  });

  tableau.addEventListener("dragover", function (e) {
    var colonne = e.target.closest(".colonne");
    if (!colonne || !carte) return;
    e.preventDefault();
    var pile = colonne.querySelector(".pile");
    var suivante = Array.prototype.find.call(
      pile.querySelectorAll(".carte-tache:not(.en-deplacement)"),
      function (autre) {
        var boite = autre.getBoundingClientRect();
        return e.clientY < boite.top + boite.height / 2;
      });
    pile.insertBefore(carte, suivante || null);
  });

  tableau.addEventListener("dragend", function () {
    if (!carte) return;
    var deplacee = carte;
    carte = null;
    deplacee.classList.remove("en-deplacement");
    var colonne = deplacee.closest(".colonne");
    var ordre = Array.prototype.map.call(
      colonne.querySelectorAll(".carte-tache"),
      function (c) { return Number(c.dataset.id); });
    compter();
    fetch("/taches/" + deplacee.dataset.id + "/deplacer", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": jetonCsrf.content },
      body: JSON.stringify({ statut: colonne.dataset.statut, ordre: ordre })
    }).then(function (reponse) {
      if (!reponse.ok) throw new Error(reponse.status);
      return reponse.json();
    }).then(function (donnees) {
      var barre = document.querySelector("[data-avancement]");
      if (barre) barre.style.width = donnees.avancement + "%";
      var texte = document.querySelector("[data-avancement-texte]");
      if (texte) texte.textContent = donnees.avancement + " %";
      toast("Tâche déplacée");
    }).catch(function () {
      toast("Déplacement refusé, rechargement…", true);
      setTimeout(function () { location.reload(); }, 1200);
    });
  });
})();
