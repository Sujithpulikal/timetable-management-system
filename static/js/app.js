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

document.querySelectorAll("[data-schedule-agenda]").forEach((agenda) => {
  const select = agenda.querySelector("[data-agenda-select]");
  const days = agenda.querySelectorAll("[data-agenda-day]");
  if (days.length < 2) return;

  const updateDays = () => {
    days.forEach((day) => {
      day.hidden = Boolean(select.value) && day.dataset.agendaDay !== select.value;
    });
  };
  agenda.querySelector("[data-agenda-toolbar]").hidden = false;
  select.addEventListener("change", updateDays);
  window.addEventListener("pageshow", updateDays);
  updateDays();
});
