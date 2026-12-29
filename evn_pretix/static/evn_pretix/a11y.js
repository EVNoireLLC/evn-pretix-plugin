/*
 * Fills gaps in pretix's own staff and shop page markup that screen readers trip on (WCAG 2.1 AA). Nothing visual changes,
 * and pretix's code is untouched: brand.py (staff pages) and tickets.py (shop) load it through pretix's page hooks.
 * - the page language (pretix's staff pages leave <html lang> empty),
 * - a name for the logo picture, the sidebar's open/close arrows, icon-only edit links and the table sort arrows,
 *   which pretix leaves unnamed,
 * - on the shop's order page, link names that start with the words people see (WCAG 2.5.3).
 * The shop pages load it too (tickets.py).
 */
(function () {
  var root = document.documentElement, me = document.currentScript;
  var lang = (me && me.getAttribute("data-lang")) || "en";
  if (!root.lang) root.lang = lang;
  var es = /^es/.test(lang);
  var toggle = es ? "mostrar u ocultar" : "show or hide";
  function fix() {
    document.querySelectorAll("img:not([alt])").forEach(function (img) {
      var link = img.closest("a");
      // A logo inside a link that already has words is decoration; on its own, it names the site.
      img.alt = link && link.textContent.trim() ? "" : "ElectrifyingTheUS";
    });
    document.querySelectorAll(".sidebar-nav a.arrow:not([aria-label])").forEach(function (arrow) {
      var item = arrow.parentElement && arrow.parentElement.querySelector("a:not(.arrow)");
      arrow.setAttribute("aria-label", (item ? item.textContent.trim() + ": " : "") + toggle);
    });
  }
  function more() {
    document.querySelectorAll("a:not([aria-label])").forEach(function (a) {
      if (a.textContent.trim() || a.querySelector("img")) return;
      if (a.querySelector(".fa-edit, .fa-pencil")) a.setAttribute("aria-label", es ? "Editar" : "Edit");
      var th = a.closest("th"), up = a.querySelector(".fa-caret-up"), down = a.querySelector(".fa-caret-down");
      if (th && (up || down)) {
        var col = th.childNodes[0].textContent.trim();
        a.setAttribute("aria-label", (es ? "Ordenar por " : "Sort by ") + col + ", " + (up ? (es ? "ascendente" : "ascending") : (es ? "descendente" : "descending")));
      }
    });
    document.querySelectorAll("a[aria-label]").forEach(function (a) {
      var seen = a.textContent.trim(), name = a.getAttribute("aria-label");
      if (seen && name.toLowerCase().indexOf(seen.toLowerCase()) < 0) a.setAttribute("aria-label", seen + ": " + name);
    });
  }
  var run = function () { fix(); more(); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
