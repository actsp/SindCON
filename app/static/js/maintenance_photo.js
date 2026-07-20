document.addEventListener("DOMContentLoaded", () => {
  const input = document.querySelector("[data-photo-input='maintenance']");
  const preview = document.querySelector("[data-photo-preview]");
  const image = document.querySelector("[data-photo-preview-img]");
  if (!input || !preview || !image) return;

  let currentUrl = null;
  input.addEventListener("change", () => {
    const file = input.files?.[0];
    if (!file) return;
    if (currentUrl) URL.revokeObjectURL(currentUrl);
    currentUrl = URL.createObjectURL(file);
    image.src = currentUrl;
    image.alt = `Previa de ${file.name}`;
    preview.hidden = false;
  });
});
