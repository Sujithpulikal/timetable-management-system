const toggle = document.querySelector(".menu-toggle");
if (toggle) {
  const menu = document.getElementById(toggle.getAttribute("aria-controls"));
  toggle.hidden = false;
  menu.classList.add("mobile-collapsed");
  toggle.addEventListener("click", () => {
    const collapsed = menu.classList.toggle("mobile-collapsed");
    toggle.setAttribute("aria-expanded", String(!collapsed));
  });
}

document.querySelectorAll("[data-print]").forEach((button) => {
  button.hidden = false;
  button.addEventListener("click", () => window.print());
});
