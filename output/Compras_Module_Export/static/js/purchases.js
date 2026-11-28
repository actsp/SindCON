document.addEventListener("DOMContentLoaded", () => {
  initPurchaseValueForms();
  initFundForms();
  initBoughtCheckboxes();
  initPurchaseKanban();
});

function initPurchaseValueForms() {
  document.querySelectorAll(".purchase-value-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const row = form.closest("tr");
      const averageCell = row?.querySelector("[data-quote-average]");
      const rangeCell = row?.querySelector("[data-quote-range]");
      const linkCell = row?.querySelector("[data-quote-link]");
      try {
        const response = await fetch(form.action, {method: "POST", headers: {"Accept": "application/json"}, body: new FormData(form)});
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Nao foi possivel salvar.");
        if (averageCell) averageCell.textContent = data.quote.average_price_text || "Nao disponivel";
        if (rangeCell) rangeCell.textContent = `${data.quote.signal || "-"} ${data.quote.status || ""}`;
        if (linkCell) {
          linkCell.innerHTML = data.quote.link ? `<a class="btn btn-sm btn-outline-primary" href="${data.quote.link}" target="_blank" rel="noopener"><i class="bi bi-box-arrow-up-right"></i> Abrir</a>` : '<span class="text-muted">-</span>';
        }
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
      }
    });
  });
}

function initFundForms() {
  document.querySelectorAll(".purchase-fund-form select").forEach((select) => {
    select.addEventListener("change", async () => {
      const form = select.closest("form");
      const row = form.closest("tr");
      const balanceCell = row?.querySelector("[data-fund-balance]");
      try {
        const response = await fetch(form.action, {method: "POST", headers: {"Accept": "application/json"}, body: new FormData(form)});
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Nao foi possivel salvar o fundo.");
        if (balanceCell) balanceCell.textContent = data.Saldo_Fundo || "Saldo nao encontrado";
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
      }
    });
  });
}

function initBoughtCheckboxes() {
  document.querySelectorAll(".purchase-check-form").forEach((form) => {
    const checkbox = form.querySelector(".purchase-check-input");
    if (!checkbox) return;
    checkbox.addEventListener("change", async () => {
      const row = form.closest("tr");
      const statusCell = row?.querySelector("[data-purchase-status]");
      const checkedInput = form.querySelector("input[name='checked']");
      const nextChecked = checkbox.checked;
      if (checkedInput) checkedInput.value = nextChecked ? "1" : "0";
      try {
        const response = await fetch(form.action, {method: "POST", headers: {"Accept": "application/json"}, body: new FormData(form)});
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Nao foi possivel alterar status.");
        if (statusCell) statusCell.textContent = data.status_label || data.status || "-";
        window.location.reload();
      } catch (error) {
        checkbox.checked = !nextChecked;
        if (checkedInput) checkedInput.value = checkbox.checked ? "1" : "0";
        window.alert(error.message);
      }
    });
  });
}

function initPurchaseKanban() {
  let dragged = null;
  document.querySelectorAll(".purchase-kanban-card").forEach((card) => {
    card.addEventListener("dragstart", () => {
      dragged = card;
      card.classList.add("dragging");
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("dragging");
      dragged = null;
    });
  });
  document.querySelectorAll(".purchase-kanban-dropzone").forEach((zone) => {
    zone.addEventListener("dragover", (event) => event.preventDefault());
    zone.addEventListener("drop", async (event) => {
      event.preventDefault();
      if (!dragged) return;
      zone.appendChild(dragged);
      const column = zone.closest(".purchase-kanban-column");
      const status = column?.dataset.status;
      const position = Array.from(zone.querySelectorAll(".purchase-kanban-card")).indexOf(dragged);
      try {
        const response = await fetch(dragged.dataset.kanbanUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json", "Accept": "application/json"},
          body: JSON.stringify({status, kanban_position: position}),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Nao foi possivel mover o card.");
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
        window.location.reload();
      }
    });
  });
}
