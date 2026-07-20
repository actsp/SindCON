document.addEventListener("DOMContentLoaded", () => {
  const key = "sinduscon_maintenance_view";
  const table = document.getElementById("maintenanceTableView");
  const kanban = document.getElementById("maintenanceKanbanView");
  const buttons = document.querySelectorAll(".maintenance-view-btn");
  if (!table || !kanban || !buttons.length) return;

  const defaultView = table.dataset.defaultView || "table";
  const applyView = (view) => {
    const selected = view === "kanban" ? "kanban" : "table";
    table.hidden = selected !== "table";
    kanban.hidden = selected !== "kanban";
    buttons.forEach((button) => {
      button.classList.toggle("btn-secondary", button.dataset.view === selected);
      button.classList.toggle("btn-outline-secondary", button.dataset.view !== selected);
    });
  };

  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      localStorage.setItem(key, button.dataset.view);
      applyView(button.dataset.view);
    });
  });

  applyView(localStorage.getItem(key) || defaultView);
});
