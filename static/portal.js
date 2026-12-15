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
  function refresh() {
    const files = Array.from(picker.files);
    if (files.length || summary) {
      document.getElementById("upload-error")?.remove();
      picker.removeAttribute("aria-invalid");
      picker.setAttribute("aria-describedby", "limits");
    }
    const total = files.reduce((sum, file) => sum + file.size, 0);
    const count = files.length + document.querySelectorAll("[name=evidence]:checked").length;
    const over = count > 5 || total > 15000000 || files.some(file => file.size > 5000000);
    const warning = over ? "Choose up to 5 images, 5 MB each and 15 MB combined." : "";
    picker.setCustomValidity(warning);
    document.getElementById("selection").textContent = warning || files.map(f => f.name).join(", ");
    if (summary) {
      const amount = document.getElementById("id_amount").value.trim();
      summary.hidden = !amount && !count;
      const cad = /^[0-9]{1,17}(?:\.[0-9]{1,2})?$/.test(amount) ? "$" + amount : "—";
      document.getElementById("review-amount").textContent = cad;
      document.getElementById("review-count").textContent = count + (count === 1 ? " image" : " images") + " selected";
    }
  }
  picker.addEventListener("change", refresh);
  if (summary) {
    if (!document.getElementById("upload-error")) refresh();
    document.querySelectorAll("[name=evidence]").forEach(box => box.addEventListener("change", refresh));
    document.getElementById("id_amount").addEventListener("input", () => {
      if (!document.getElementById("upload-error")) refresh();
    });
  }
}
