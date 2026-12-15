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
  picker.addEventListener("change", () => {
    const files = Array.from(picker.files);
    if (files.length) {
      document.getElementById("upload-error")?.remove();
      picker.removeAttribute("aria-invalid");
      picker.setAttribute("aria-describedby", "limits");
    }
    const total = files.reduce((sum, file) => sum + file.size, 0);
    const over = files.length > 5 || total > 15000000 || files.some(file => file.size > 5000000);
    const warning = over ? "Choose up to 5 images, 5 MB each and 15 MB combined." : "";
    picker.setCustomValidity(warning);
    document.getElementById("selection").textContent = warning || files.map(f => f.name).join(", ");
  });
}
