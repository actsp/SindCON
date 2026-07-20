document.addEventListener("DOMContentLoaded", () => {
  let dragged = null;

  const updateCounts = () => {
    document.querySelectorAll(".kanban-column").forEach((col) => {
      const count = col.querySelector(".count");
      if (count) count.textContent = col.querySelectorAll(".kanban-card").length;
    });
  };

  const positionOf = (card) => {
    return Array.from(card.parentElement.querySelectorAll(".kanban-card")).indexOf(card);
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
    zone.addEventListener("dragover", (event) => event.preventDefault());
    zone.addEventListener("drop", async (event) => {
      event.preventDefault();
      if (!dragged) return;

      const oldParent = dragged.parentElement;
      const oldNext = dragged.nextElementSibling;
      zone.appendChild(dragged);
      updateCounts();

      const column = zone.closest(".kanban-column");
      const payload = {
        status: column.dataset.status,
        kanban_column_id: column.dataset.columnId,
        kanban_position: positionOf(dragged),
        version: Number(dragged.dataset.version),
      };

      try {
        const response = await fetch(`/api/v1/maintenances/${dragged.dataset.id}/move`, {
          method: "PATCH",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(payload),
        });
        if (!response.ok) throw new Error("Falha ao atualizar");
        const data = await response.json();
        dragged.dataset.version = data.version;
        const versionLabel = dragged.querySelector("small.text-muted:last-child");
        if (versionLabel) versionLabel.textContent = `v${data.version}`;
      } catch (err) {
        if (oldNext) oldParent.insertBefore(dragged, oldNext);
        else oldParent.appendChild(dragged);
        updateCounts();
        alert("Não foi possível atualizar o cartão.");
      }
    });
  });

  updateCounts();
});
