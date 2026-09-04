(function () {
  const emailInput = document.getElementById("email");
  const cpfInput = document.getElementById("cpf");
  const fileInput = document.getElementById("qr-file");
  const photoInput = document.getElementById("qr-photo");
  const readerElement = document.getElementById("qr-reader");
  const statusElement = document.getElementById("qr-status");
  const progressElement = document.getElementById("qr-progress");
  const progressBarElement = document.getElementById("qr-progress-bar");
  const progressLabelElement = document.getElementById("qr-progress-label");
  const qrCardElement = document.querySelector(".qr-card");
  const lookupForm = document.querySelector(".lookup-form");

  function setStatus(message, kind) {
    if (!statusElement) return;
    statusElement.textContent = message;
    statusElement.dataset.kind = kind || "info";
  }

  function setProgress(value, message, kind) {
    const percent = Math.max(0, Math.min(100, Number(value) || 0));
    if (progressElement) {
      progressElement.setAttribute("aria-valuenow", String(percent));
      progressElement.dataset.kind = kind || "info";
    }
    if (progressBarElement) {
      progressBarElement.style.width = `${percent}%`;
    }
    if (progressLabelElement) {
      progressLabelElement.textContent = `${percent}% - ${message}`;
    }
  }

  function finishWithError(message) {
    setProgress(0, "leitura nao validada.", "error");
    setStatus(message, "error");
  }

  function parseVcard(rawValue) {
    const lines = String(rawValue || "").split(/\r?\n/);
    const data = {};
    lines.forEach((line) => {
      const separatorIndex = line.indexOf(":");
      if (separatorIndex < 0) return;
      const key = line.slice(0, separatorIndex).split(";")[0].trim().toUpperCase();
      const value = line.slice(separatorIndex + 1).trim();
      if (key === "EMAIL") data.email = value;
      if (key === "NOTE") data.cpf = value;
      if (key === "FN") data.name = value;
    });
    return data;
  }

  function applyQrText(rawValue) {
    const data = parseVcard(rawValue);
    if (!data.email || !data.cpf) {
      finishWithError("QR Code lido, mas sem e-mail e CPF do prestador.");
      return false;
    }
    emailInput.value = data.email;
    cpfInput.value = data.cpf;
    setProgress(100, "QR Code validado.", "success");
    setStatus(`QR Code reconhecido: ${data.name || data.email}. Consultando prestador...`, "success");
    window.setTimeout(() => lookupForm.requestSubmit(), 150);
    return true;
  }

  async function scanImageFile(file) {
    if (!file) return;
    if (!window.Html5Qrcode) {
      setStatus("Leitor de QR Code ainda nao carregado. Verifique a conexao e tente novamente.", "error");
      setProgress(0, "leitor indisponivel.", "error");
      return;
    }
    readerElement.hidden = false;
    const scanner = new Html5Qrcode("qr-reader");
    try {
      setProgress(25, "imagem recebida.", "info");
      setStatus("Lendo imagem do QR Code...", "info");
      setProgress(70, "identificando QR Code.", "info");
      const decodedText = await scanner.scanFile(file, true);
      applyQrText(decodedText);
    } catch (_error) {
      finishWithError("Nao foi possivel ler QR Code nesta imagem. Tente aproximar a camera e manter a imagem nitida.");
    } finally {
      try {
        await scanner.clear();
      } catch (_error) {
        // No active scanner to clear.
      }
      readerElement.hidden = true;
    }
  }

  if (fileInput) {
    fileInput.addEventListener("change", async () => {
      await scanImageFile(fileInput.files && fileInput.files[0]);
      fileInput.value = "";
    });
  }

  if (photoInput) {
    photoInput.addEventListener("change", () => {
      if (!photoInput.files || !photoInput.files[0]) return;
      setProgress(35, "foto capturada, enviando para validacao.", "info");
      setStatus("Enviando foto do QR Code para validacao...", "info");
    });
  }

  if (qrCardElement && qrCardElement.dataset.qrScanStatus === "success") {
    setProgress(100, "QR Code validado pelo servidor.", "success");
    setStatus("QR Code reconhecido e dados do prestador validados.", "success");
  }
})();
