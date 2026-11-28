document.addEventListener("DOMContentLoaded", () => {
  const storageKey = "maintenance_kanban_export_view";
  const table = document.getElementById("maintenanceTableView");
  const kanban = document.getElementById("maintenanceKanbanView");
  const buttons = document.querySelectorAll(".maintenance-view-btn");
  if (!table || !kanban || !buttons.length) return;

  const applyView = (view) => {
    const selected = view === "table" ? "table" : "kanban";
    table.hidden = selected !== "table";
    kanban.hidden = selected !== "kanban";
    buttons.forEach((button) => {
      button.classList.toggle("btn-secondary", button.dataset.view === selected);
      button.classList.toggle("btn-outline-secondary", button.dataset.view !== selected);
    });
  };

  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      localStorage.setItem(storageKey, button.dataset.view);
      applyView(button.dataset.view);
    });
  });

  applyView(localStorage.getItem(storageKey) || table.dataset.defaultView || "kanban");
});
