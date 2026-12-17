/* Open Voices: progressive enhancement only. The page is fully readable without JavaScript. */
(function () {
  "use strict";

  document.documentElement.classList.add("js");

  /* Mobile navigation toggle */
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  var mobileQuery = window.matchMedia("(max-width: 52rem)");

  if (toggle && nav) {
    toggle.hidden = false;

    var setOpen = function (open) {
      toggle.setAttribute("aria-expanded", String(open));
      nav.classList.toggle("is-open", open);
    };

    toggle.addEventListener("click", function () {
      setOpen(toggle.getAttribute("aria-expanded") !== "true");
    });

    nav.addEventListener("click", function (event) {
      if (event.target.closest("a") && mobileQuery.matches) {
        setOpen(false);
      }
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        toggle.focus();
      }
    });

    var onChange = function () { setOpen(false); };
    if (mobileQuery.addEventListener) {
      mobileQuery.addEventListener("change", onChange);
    } else if (mobileQuery.addListener) {
      mobileQuery.addListener(onChange);
    }
  }

  /* Pilot country tabs (WAI-ARIA tabs pattern with arrow-key navigation) */
  var explorer = document.querySelector("[data-pilot]");
  if (explorer) {
    var tablist = explorer.querySelector('[role="tablist"]');
    var tabs = Array.prototype.slice.call(explorer.querySelectorAll('[role="tab"]'));
    var panels = tabs.map(function (tab) {
      return document.getElementById(tab.getAttribute("aria-controls"));
    });

    if (tablist && tabs.length && panels.every(Boolean)) {
      explorer.classList.add("is-tabbed");
      tablist.hidden = false;

      var select = function (index, focus) {
        tabs.forEach(function (tab, i) {
          var active = i === index;
          tab.setAttribute("aria-selected", String(active));
          tab.tabIndex = active ? 0 : -1;
          panels[i].hidden = !active;
        });
        if (focus) tabs[index].focus();
      };

      tabs.forEach(function (tab, i) {
        tab.addEventListener("click", function () { select(i, false); });
        tab.addEventListener("keydown", function (event) {
          var next = null;
          if (event.key === "ArrowRight") next = (i + 1) % tabs.length;
          else if (event.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
          else if (event.key === "Home") next = 0;
          else if (event.key === "End") next = tabs.length - 1;
          if (next !== null) {
            event.preventDefault();
            select(next, true);
          }
        });
      });

      select(0, false);
    }
  }

  /* Copy-to-clipboard for the sample ID example */
  var copyButtons = document.querySelectorAll("[data-copy]");
  Array.prototype.forEach.call(copyButtons, function (button) {
    var target = document.getElementById(button.getAttribute("data-copy"));
    var status = button.closest(".schema-block") && button.closest(".schema-block").querySelector(".copy-status");
    if (!target || !navigator.clipboard || !navigator.clipboard.writeText) return;

    button.hidden = false;
    button.addEventListener("click", function () {
      var text = target.textContent.trim();
      navigator.clipboard.writeText(text).then(function () {
        if (status) status.textContent = "Copied " + text + " to the clipboard.";
      }).catch(function () {
        if (status) status.textContent = "Could not copy automatically. Select the example and copy it manually.";
      });
    });
  });
})();
