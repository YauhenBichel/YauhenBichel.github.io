// Optional tag filter. Without JavaScript every project stays visible.
(function () {
  "use strict";
  var box = document.getElementById("filter");
  var select = document.getElementById("tag-filter");
  var status = document.getElementById("filter-status");
  if (!box || !select) return;
  box.hidden = false;

  function apply() {
    var tag = select.value;
    var shown = {};
    document.querySelectorAll(".card").forEach(function (card) {
      var tags = (card.getAttribute("data-tags") || "").split(" ");
      var match = !tag || tags.indexOf(tag) !== -1;
      card.hidden = !match;
      if (match) shown[card.querySelector(".card-title").textContent] = true;
    });
    document.querySelectorAll("section").forEach(function (section) {
      var visible = section.querySelector(".card:not([hidden])");
      section.hidden = !visible;
    });
    var n = Object.keys(shown).length;
    status.textContent = tag ? n + (n === 1 ? " project" : " projects") + " tagged " + tag : "";
  }

  select.addEventListener("change", apply);
})();
