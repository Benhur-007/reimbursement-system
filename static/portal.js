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
  const reportFilters = document.querySelector("[data-default-filters]");
  if (reportFilters && matchMedia("(max-width: 44rem)").matches) reportFilters.open = false;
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
    const account = navigation.querySelector(".preferences");
    account.addEventListener("toggle", () => {
      if (account.open) account.scrollIntoView({block: "nearest"});
    });
    for (const event of ["click", "focusin"]) {
      document.addEventListener(event, e => {
        if (!account.contains(e.target)) account.open = false;
      });
    }
    function expand(open) {
      if (!open) account.open = false;
      navigation.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
    }
    function resizeMenu() {
      toggle.hidden = !phone.matches;
      expand(!phone.matches);
    }
    toggle.addEventListener("click", () => expand(navigation.hidden));
    toggle.closest("aside").addEventListener("keydown", event => {
      if (event.key !== "Escape") return;
      if (account.open) {
        account.open = false;
        account.querySelector("summary").focus();
      } else if (phone.matches) {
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
      picker.closest(".upload").classList.toggle("chosen", files.length > 0 && !over);
      if (summary) {
        summary.querySelectorAll("i").forEach((slot, i) => slot.classList.toggle("filled", i < count));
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
    const choices = [...document.querySelectorAll(".legend button")];
    const ring = document.querySelector(".ring");
    const segments = [...ring.querySelectorAll("circle")];
    // Floating point is for arc lengths only. All displayed amounts come from Django.
    const total = segments.reduce((sum, item) => sum + Number(item.dataset.cents), 0);
    let offset = 0;
    segments.forEach(segment => {
      const length = Number(segment.dataset.cents) * 100 / total;
      segment.setAttribute("stroke-dasharray", length + " 100");
      segment.setAttribute("stroke-dashoffset", -offset);
      offset += length;
    });
    if (choices.length > 1) ring.removeAttribute("hidden");
    let selected;
    const find = document.getElementById("find");
    const rows = document.querySelectorAll(".purchases tbody");
    const empty = document.getElementById("no-match");
    const normalize = value => value.replace(/\s+/g, " ").trim().toLowerCase();
    function filter() {
      const term = normalize(find.value);
      let count = 0;
      rows.forEach(row => {
        row.hidden = (selected && selected.dataset.status !== row.dataset.status)
          || !normalize(row.querySelector("th").textContent).includes(term);
        if (!row.hidden) count++;
      });
      const matches = document.getElementById("matches");
      matches.textContent = selected || term ? count + " of " + rows.length + " shown" : "";
      all.textContent = selected ? selected.dataset.status + " ×" : "";
      empty.hidden = count !== 0;
    }
    function choose(active) {
      selected = selected === active ? null : active;
      choices.forEach((button, i) => {
        button.ariaPressed = String(button === selected);
        segments[i].classList.toggle("muted", Boolean(selected && selected !== button));
      });
      all.hidden = !selected;
      filter();
    }
    if (choices.length > 1) {
      choices.forEach(button => {
        button.disabled = false;
        button.addEventListener("click", () => choose(button));
      });
    }
    all.addEventListener("click", () => {
      selected?.focus();
      choose(null);
    });
    find.addEventListener("input", filter);
    empty.querySelector("button").addEventListener("click", () => {
      find.value = "";
      choose(null);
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

// Load the selected image through the audited, private attachment endpoint.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-inspect]").forEach(inspectReceipt);
});

function inspectReceipt(section) {
  const button = section.querySelector("button");
  const link = section.querySelector("a");
  const display = section.querySelector("[aria-live]");
  const label = button.textContent;
  button.hidden = false;
  button.setAttribute("aria-expanded", "false");
  button.addEventListener("click", async () => {
    if (display.querySelector("img")) {
      display.replaceChildren();
      button.textContent = label;
      button.setAttribute("aria-expanded", "false");
      return;
    }
    if (button.ariaBusy === "true") return;
    button.ariaBusy = "true";
    display.textContent = "Loading receipt…";
    let url;
    try {
      const response = await fetch(link.href, {cache: "no-store", redirect: "error"});
      if (!response.ok || !["image/png", "image/jpeg"].includes(response.headers.get("Content-Type"))) {
        throw new Error();
      }
      const image = new Image();
      image.alt = label.replace("View", "Receipt");
      url = URL.createObjectURL(await response.blob());
      image.src = url;
      await image.decode();
      if (button.disabled) return;
      display.replaceChildren(image);
      button.textContent = label.replace("View", "Hide");
      button.setAttribute("aria-expanded", "true");
    } catch {
      display.textContent = "Can’t open this receipt. Check your access or ask for a replacement.";
    } finally {
      if (url) URL.revokeObjectURL(url);
      button.removeAttribute("aria-busy");
    }
  });
}

// Keep the projection exact beyond Number.MAX_SAFE_INTEGER. PostgreSQL rechecks both balances.
document.addEventListener("DOMContentLoaded", () => {
  const balances = document.getElementById("balances");
  if (!balances) return;
  const limits = JSON.parse(balances.textContent);
  const amount = document.getElementById("id_amount");
  const fund = document.getElementById("id_fund");
  const output = document.getElementById("after-approval");
  const money = value => {
    const digits = (value < 0n ? -value : value).toString().padStart(3, "0");
    return (value < 0n ? "-$" : "$") + digits.slice(0, -2) + "." + digits.slice(-2);
  };
  function project() {
    const parts = /^(\d{1,17})(?:\.(\d{1,2}))?$/.exec(amount.value.trim());
    output.hidden = !parts || !fund.value;
    if (output.hidden) return;
    const cents = BigInt(parts[1] + (parts[2] || "").padEnd(2, "0"));
    const eventLeft = BigInt(limits.event) - cents;
    const fundLeft = BigInt(limits[fund.value]) - cents;
    const over = eventLeft < 0n || fundLeft < 0n;
    output.classList.toggle("over", over);
    output.textContent = "After approval · Event " + money(eventLeft) + " · Fund " + money(fundLeft)
      + (over ? " · Justification required" : "");
  }
  [amount, fund].forEach(field => field.addEventListener("input", () => {
    document.getElementById("id_checked").checked = false;
    project();
  }));
  project();
});

document.addEventListener("DOMContentLoaded", () => {
  const output = document.querySelector("[data-split]");
  if (!output) return;
  const form = output.closest("form");
  const fields = form.querySelectorAll("[name^='close-paid']");
  function cents(input) {
    const parts = /^(\d{1,17})(?:\.(\d{1,2}))?$/.exec(input.value.trim());
    return parts ? BigInt(parts[1] + (parts[2] || "").padEnd(2, "0")) : null;
  }
  function reconcile() {
    const total = cents(form.elements["close-total"]);
    const amounts = Array.from(fields, cents);
    output.hidden = total === null || amounts.includes(null);
    if (output.hidden) return;
    const delta = total - amounts.reduce((sum, value) => sum + value, 0n);
    const digits = (delta < 0n ? -delta : delta).toString().padStart(3, "0");
    output.classList.toggle("over", delta !== 0n);
    output.textContent = delta === 0n ? "Allocations match the external total."
      : "$" + digits.slice(0,-2) + "." + digits.slice(-2) + (delta > 0n ? " left to allocate" : " over the total");
  }
  form.addEventListener("input", event => {
    if (event.target.name !== "close-confirmed") form.elements["close-confirmed"].checked = false;
    reconcile();
  });
  reconcile();
});

// A draft is disposable. Only the existing signed Finance form can save a review.
document.addEventListener("DOMContentLoaded", () => {
  const logout = document.querySelector(".preferences form");
  if (logout && "BroadcastChannel" in window) {
    logout.addEventListener("submit", () => {
      const channel = new BroadcastChannel("receipt-review");
      channel.postMessage("logout");
      channel.close();
    });
  }
  if ("BroadcastChannel" in window && document.querySelector("[data-inspect]")) {
    const previews = new BroadcastChannel("receipt-review");
    previews.onmessage = event => {
      if (event.data !== "logout") return;
      document.querySelectorAll("[data-inspect]").forEach(section => {
        section.querySelector("button").disabled = true;
        section.replaceChildren("Signed out. Sign in again to view receipts.");
      });
      previews.close();
    };
  }
  const panel = document.querySelector("#assistance");
  if (!panel) return;
  const form = document.querySelector("[value=forward]").form;
  const run = panel.querySelector("#analyze");
  const apply = panel.querySelector("#apply-draft");
  const message = panel.querySelector("#ai-message");
  const fields = ["merchant", "date", "subtotal", "tax", "total", "category"];
  let draft = {};
  panel.hidden = false;

  function update() {
    apply.hidden = !fields.some(key => draft[key] && !form.elements[key].value);
  }
  function clearDraft() {
    draft = {};
    update();
    for (const key of fields) {
      const input = form.elements[key];
      const id = "suggestion-" + key;
      document.getElementById(id)?.remove();
      const refs = (input.getAttribute("aria-describedby") || "").split(/\s+/)
        .filter(ref => ref && ref !== id);
      if (refs.length) input.setAttribute("aria-describedby", refs.join(" "));
      else input.removeAttribute("aria-describedby");
    }
  }

  if ("BroadcastChannel" in window) {
    const channel = new BroadcastChannel("receipt-review");
    channel.onmessage = event => {
      if (event.data !== "logout") return;
      clearDraft();
      panel.hidden = true;
      run.disabled = true;
      channel.close();
    };
  }
  form.addEventListener("input", event => {
    if (fields.includes(event.target.name)) {
      form.elements.checked.checked = false;
      update();
    }
  });
  apply.addEventListener("click", () => {
    for (const key of fields) {
      const input = form.elements[key];
      if (draft[key] && !input.value) input.value = draft[key];
    }
    form.elements.checked.checked = false;
    update();
    form.elements.merchant.focus();
  });

  run.addEventListener("click", async () => {
    if (run.ariaBusy === "true") return;
    run.ariaBusy = "true";
    clearDraft();
    message.classList.remove("note");
    message.textContent = "Reading this revision… You can keep typing.";
    document.querySelectorAll('[data-inspect] button[aria-expanded="false"]').forEach(b => b.click());
    try {
      const body = new URLSearchParams();
      for (const key of ["ticket", "csrfmiddlewaretoken"]) body.set(key, form.elements[key].value);
      const response = await fetch(panel.dataset.url, {
        method: "POST", body, redirect: "error", signal: AbortSignal.timeout(20000)
      });
      if (!response.ok) throw new Error();
      const result = await response.json();
      if (run.disabled) return;
      if (result.error) {
        message.textContent = result.error;
        message.classList.add("note");
        return;
      }
      draft = result.fields;
      let missing = 0;
      for (const key of fields) {
        const input = form.elements[key];
        const hint = document.createElement("small");
        hint.className = "suggestion";
        hint.id = "suggestion-" + key;
        let value = draft[key];
        if (key === "category" && value) {
          value = Array.from(input.options).find(o => o.value === value)?.text;
          if (!value) delete draft[key];
        }
        if (!value) {
          missing++;
          hint.classList.add("missing");
        }
        hint.textContent = value ? "AI · " + value : "AI · Missing — enter manually";
        const refs = input.getAttribute("aria-describedby");
        input.setAttribute("aria-describedby", refs ? refs + " " + hint.id : hint.id);
        input.after(hint);
      }
      const notes = result.warnings;
      if (missing) notes.push("Some fields are missing. Check each image.");
      message.classList.toggle("note", notes.length > 0);
      message.textContent = notes.join(" ") || "Compare all six suggestions with the receipt. Your entries stay in place.";
      update();
    } catch {
      clearDraft();
      message.classList.add("note");
      message.textContent = "Suggestions unavailable. Continue manually or reload to check access and revision.";
    } finally {
      run.removeAttribute("aria-busy");
      run.textContent = "Read again";
    }
  });
});
