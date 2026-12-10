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

document.querySelectorAll("[data-password-toggle]").forEach((button) => {
  const input = document.getElementById(button.dataset.passwordToggle);
  if (!input) return;
  button.hidden = false;
  button.addEventListener("click", () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide password" : "Show password";
  });
});
