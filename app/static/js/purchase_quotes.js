document.addEventListener("DOMContentLoaded", () => {
  const renderRange = (cell, quote) => {
    if (!cell) return;
    if (quote.available) {
      cell.innerHTML = "";
      const span = document.createElement("span");
      span.title = `Mínimo: ${quote.minimum_price || "-"} | Máximo: ${quote.maximum_price || "-"}`;
      span.textContent = `${quote.signal} ${quote.status}`;
      cell.appendChild(span);
      return;
    }
    cell.innerHTML = `<span class="text-muted">— ${quote.status || "Sem cotação"}</span>`;
  };

  const renderLink = (cell, link) => {
    if (!cell) return;
    if (!link) {
      cell.innerHTML = '<span class="text-muted">-</span>';
      return;
    }
    cell.innerHTML = "";
    const anchor = document.createElement("a");
    anchor.className = "btn btn-sm btn-outline-primary";
    anchor.href = link;
    anchor.target = "_blank";
    anchor.rel = "noopener";
    anchor.innerHTML = '<i class="bi bi-box-arrow-up-right"></i> Abrir';
    cell.appendChild(anchor);
  };

  document.querySelectorAll(".purchase-value-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector(".purchase-save-btn");
      const row = form.closest("tr");
      const averageCell = row?.querySelector("[data-quote-average]");
      const rangeCell = row?.querySelector("[data-quote-range]");
      const linkCell = row?.querySelector("[data-quote-link]");

      if (button) button.disabled = true;
      if (rangeCell) rangeCell.innerHTML = '<span class="text-muted">Atualizando...</span>';

      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
          body: new FormData(form),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Não foi possível salvar.");
        if (averageCell) averageCell.textContent = data.quote.average_price_text || "Não disponível";
        renderRange(rangeCell, data.quote);
        renderLink(linkCell, data.quote.link);
        window.location.reload();
      } catch (error) {
        if (rangeCell) rangeCell.innerHTML = `<span class="text-danger">${error.message}</span>`;
      } finally {
        if (button) button.disabled = false;
      }
    });
  });

  document.querySelectorAll(".purchase-fund-form").forEach((form) => {
    const select = form.querySelector("select[name='selected_fund']");

    if (!select) return;

    select.addEventListener("change", async () => {
      const row = form.closest("tr");
      const balanceCell = row?.querySelector("[data-fund-balance]");

      select.disabled = true;
      if (balanceCell) balanceCell.textContent = "Atualizando...";

      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
          body: new FormData(form),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Nao foi possivel salvar o fundo.");
        if (balanceCell) balanceCell.textContent = data.Saldo_Fundo || "Saldo nao encontrado";
        window.location.reload();
      } catch (error) {
        if (balanceCell) balanceCell.innerHTML = `<span class="text-danger">${error.message}</span>`;
      } finally {
        select.disabled = false;
      }
    });
  });

  document.querySelectorAll(".purchase-check-form").forEach((form) => {
    const checkbox = form.querySelector(".purchase-check-input");

    if (!checkbox) return;

    checkbox.addEventListener("change", async () => {
      const row = form.closest("tr");
      const statusCell = row?.querySelector("[data-purchase-status]");
      const checkedInput = form.querySelector("input[name='checked']");
      const nextChecked = checkbox.checked;

      checkbox.disabled = true;
      if (statusCell) statusCell.textContent = "Atualizando...";
      if (checkedInput) checkedInput.value = nextChecked ? "1" : "0";

      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
          body: new FormData(form),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) {
          if (statusCell) statusCell.textContent = data.status_label || data.status || "-";
          checkbox.checked = Boolean(data.checked);
          if (checkedInput) checkedInput.value = data.checked ? "1" : "0";
          const requestError = new Error(data.error || "Nao foi possivel alterar o status.");
          requestError.statusLabel = data.status_label || data.status || "-";
          throw requestError;
        }
        if (statusCell) statusCell.textContent = data.status_label || data.status || "-";
        checkbox.checked = Boolean(data.checked);
        if (checkedInput) checkedInput.value = data.checked ? "1" : "0";
        checkbox.disabled = false;
        window.location.reload();
      } catch (error) {
        checkbox.checked = !nextChecked;
        if (checkedInput) checkedInput.value = checkbox.checked ? "1" : "0";
        checkbox.disabled = false;
        window.alert(error.message);
        if (statusCell) statusCell.textContent = error.statusLabel || statusCell.textContent || "-";
      }
    });
  });
});
