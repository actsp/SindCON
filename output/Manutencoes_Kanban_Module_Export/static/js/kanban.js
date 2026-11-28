document.addEventListener("DOMContentLoaded", () => {
  let dragged = null;

  const updateCounts = () => {
    document.querySelectorAll(".kanban-column").forEach((column) => {
      const count = column.querySelector(".count");
      if (count) count.textContent = column.querySelectorAll(".kanban-card").length;
    });
  };

  const cardPosition = (card) =>
    Array.from(card.parentElement.querySelectorAll(".kanban-card")).indexOf(card);

  const insertionPoint = (zone, pointerY) => {
    const cards = [...zone.querySelectorAll(".kanban-card:not(.dragging)")];
    return cards.reduce(
      (closest, card) => {
        const box = card.getBoundingClientRect();
        const offset = pointerY - box.top - box.height / 2;
        return offset < 0 && offset > closest.offset ? {offset, card} : closest;
      },
      {offset: Number.NEGATIVE_INFINITY, card: null},
    ).card;
  };

  document.querySelectorAll(".kanban-card").forEach((card) => {
    card.addEventListener("dragstart", () => {
      dragged = card;
      card.classList.add("dragging");
    });
    card.addEventListener("dragend", () => {
      card.classList.remove("dragging");
      dragged = null;
    });
  });

  document.querySelectorAll(".kanban-dropzone").forEach((zone) => {
    zone.addEventListener("dragover", (event) => {
      event.preventDefault();
      if (!dragged) return;
      const before = insertionPoint(zone, event.clientY);
      if (before) zone.insertBefore(dragged, before);
      else zone.appendChild(dragged);
    });

    zone.addEventListener("drop", async (event) => {
      event.preventDefault();
      if (!dragged) return;

      const card = dragged;
      const oldParent = card.dataset.oldParent
        ? document.querySelector(`[data-column-id="${card.dataset.oldParent}"] .kanban-dropzone`)
        : null;
      const oldPosition = Number(card.dataset.oldPosition || 0);
      const column = zone.closest(".kanban-column");
      updateCounts();

      const payload = {
        status: column.dataset.status,
        kanban_column_id: column.dataset.columnId,
        kanban_position: cardPosition(card),
        version: Number(card.dataset.version),
      };

      try {
        const response = await fetch(card.dataset.moveUrl, {
          method: "PATCH",
          headers: {"Content-Type": "application/json", "Accept": "application/json"},
          body: JSON.stringify(payload),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || "Falha ao atualizar o Kanban.");
        card.dataset.version = data.version;
        card.querySelector(".card-version").textContent = `v${data.version}`;
      } catch (error) {
        if (oldParent) {
          const cards = oldParent.querySelectorAll(".kanban-card");
          const reference = cards[oldPosition] || null;
          oldParent.insertBefore(card, reference);
        }
        updateCounts();
        window.alert(error.message);
      } finally {
        delete card.dataset.oldParent;
        delete card.dataset.oldPosition;
      }
    });
  });

  document.querySelectorAll(".kanban-card").forEach((card) => {
    card.addEventListener("dragstart", () => {
      const column = card.closest(".kanban-column");
      card.dataset.oldParent = column.dataset.columnId;
      card.dataset.oldPosition = cardPosition(card);
    });
  });

  updateCounts();
});
