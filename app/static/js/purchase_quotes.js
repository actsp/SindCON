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
      } catch (error) {
        if (rangeCell) rangeCell.innerHTML = `<span class="text-danger">${error.message}</span>`;
      } finally {
        if (button) button.disabled = false;
      }
    });
  });
});
