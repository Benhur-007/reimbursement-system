// Apply a saved appearance before first paint. CSS follows the device in Auto.
const themeKey = "reimburse-theme";
function applyTheme(value) {
  document.documentElement.style.colorScheme = ["light", "dark"].includes(value) ? value : "";
}
function restoreTheme() {
  try { applyTheme(localStorage.getItem(themeKey)); }
  catch { /* Storage may be disabled. The selector still works on this page. */ }
}
restoreTheme();

document.addEventListener("DOMContentLoaded", () => {
  const theme = document.getElementById("theme");
  function syncTheme() {
    restoreTheme();
    theme.value = document.documentElement.style.colorScheme || "auto";
  }
  syncTheme();
  theme.closest("label").hidden = false;
  theme.addEventListener("change", () => {
    applyTheme(theme.value);
    try {
      if (theme.value === "auto") localStorage.removeItem(themeKey);
      else localStorage.setItem(themeKey, theme.value);
    } catch { /* Keep the current page usable without storage. */ }
  });
  window.addEventListener("storage", syncTheme);
  window.addEventListener("pageshow", syncTheme);

  const problem = document.querySelector('[role="alert"][tabindex]');
  if (problem) problem.focus();

  const toggle = document.getElementById("menu");
  if (toggle) {
    const navigation = document.getElementById("navigation");
    const phone = matchMedia("(max-width: 880px)");
    function expand(open) {
      navigation.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
    }
    function resizeMenu() {
      toggle.hidden = !phone.matches;
      expand(!phone.matches);
    }
    toggle.addEventListener("click", () => expand(navigation.hidden));
    toggle.closest("aside").addEventListener("keydown", event => {
      if (event.key === "Escape" && phone.matches) {
        expand(false);
        toggle.focus();
      }
    });
    phone.addEventListener("change", resizeMenu);
    resizeMenu();
  }

  const picker = document.getElementById("images");
  if (picker) {
    const summary = document.getElementById("review-summary");
    const selection = document.getElementById("selection");
    function refresh() {
      const files = Array.from(picker.files);
      const count = files.length + document.querySelectorAll("[name=evidence]:checked").length;
      const total = files.reduce((sum, file) => sum + file.size, 0);
      const over = count > 5 || total > 15000000 || files.some(file => file.size > 5000000);
      const warning = over ? "Choose up to 5 images, 5 MB each and 15 MB combined." : "";
      picker.setCustomValidity(warning);
      selection.classList.toggle("invalid", over);
      selection.textContent = warning || (files.length > 1 ? files.map(f => f.name).join(", ") : "");
      if (summary) {
        const amount = document.getElementById("id_amount").value.trim();
        const event = document.getElementById("id_event");
        const valid = /^[0-9]{1,17}(?:\.[0-9]{1,2})?$/.test(amount);
        const [whole, fraction = ""] = amount.split(".");
        document.getElementById("review-amount").textContent =
          valid ? "$" + BigInt(whole).toLocaleString("en-CA") + "." + fraction.padEnd(2, "0") : "—";
        document.getElementById("review-event").textContent =
          event.value ? event.selectedOptions[0].textContent : "";
        document.getElementById("review-count").textContent =
          count + (count === 1 ? " image" : " images") + " selected";
        summary.hidden = false;
      }
    }
    function changeEvidence() {
      document.getElementById("upload-error")?.remove();
      picker.removeAttribute("aria-invalid");
      picker.setAttribute("aria-describedby", "limits");
      refresh();
    }
    picker.addEventListener("change", changeEvidence);
    if (summary) {
      document.querySelectorAll("[name=evidence]").forEach(box => box.addEventListener("change", changeEvidence));
      document.getElementById("id_amount").addEventListener("input", refresh);
      document.getElementById("id_event").addEventListener("change", refresh);
      window.addEventListener("pageshow", refresh);
    }
  }

  // Search only the owner's rendered rows. The total always covers all purchases.
  const filters = document.getElementById("filters");
  if (filters) {
    const all = document.getElementById("all");
    const returned = document.getElementById("returned");
    const find = document.getElementById("find");
    const rows = document.querySelectorAll(".purchases tbody");
    const empty = document.getElementById("no-match");
    function filter() {
      const term = find.value.trim().toLowerCase();
      let count = 0;
      rows.forEach(row => {
        row.hidden = (returned?.ariaPressed === "true" && !row.classList.contains("attention"))
          || !row.querySelector("th").textContent.toLowerCase().includes(term);
        if (!row.hidden) count++;
      });
      document.getElementById("matches").textContent = count + (count === 1 ? " result" : " results");
      empty.hidden = count !== 0;
    }
    function choose(active) {
      for (const tab of filters.querySelectorAll("button")) tab.ariaPressed = String(tab === active);
      filter();
    }
    all.addEventListener("click", () => choose(all));
    returned?.addEventListener("click", () => choose(returned));
    find.addEventListener("input", filter);
    empty.querySelector("button").addEventListener("click", () => {
      find.value = "";
      choose(all);
      find.focus();
    });
    filters.hidden = false;
    window.addEventListener("pageshow", filter);
  }

  // Preserve the submitter's name and value, including "add another".
  document.querySelectorAll("form").forEach(form => {
    form.addEventListener("submit", event => {
      if (form.ariaBusy === "true") return event.preventDefault();
      form.ariaBusy = "true";
      event.submitter?.classList.add("saving");
    });
    window.addEventListener("pageshow", () => {
      form.removeAttribute("aria-busy");
      form.querySelector(".saving")?.classList.remove("saving");
    });
  });
});
