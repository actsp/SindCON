(function () {
  const form = document.getElementById("facial-register-form");
  const video = document.getElementById("register-video");
  const canvas = document.getElementById("register-canvas");
  const preview = document.getElementById("register-preview");
  const startButton = document.getElementById("register-start-camera");
  const captureButton = document.getElementById("register-capture-photo");
  const uploadButton = document.getElementById("register-upload-button");
  const fileInput = document.getElementById("register-photo-file");
  const submitButton = document.getElementById("register-submit");
  const statusElement = document.getElementById("register-status");
  const progressElement = document.getElementById("register-progress");
  const progressBar = document.getElementById("register-progress-bar");
  const progressLabel = document.getElementById("register-progress-label");
  let stream = null;
  let photoBase64 = "";

  function setStatus(message, kind) {
    statusElement.textContent = message;
    statusElement.dataset.kind = kind || "info";
  }

  function setProgress(value, message, kind) {
    const percent = Math.max(0, Math.min(100, Number(value) || 0));
    progressElement.setAttribute("aria-valuenow", String(percent));
    progressElement.dataset.kind = kind || "info";
    progressBar.style.width = `${percent}%`;
    progressLabel.textContent = `${percent}% - ${message}`;
  }

  function cameraUnavailableMessage() {
    if (!window.isSecureContext && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") {
      return "A camera ao vivo foi bloqueada pelo navegador do smartphone porque o certificado local nao e confiavel. Use o botao Tirar/Enviar foto, que abre a camera nativa do celular, ou acesse pela URL HTTPS real do Render/dominio.";
    }
    return "Este navegador nao disponibilizou camera ao vivo. Use Tirar/Enviar foto.";
  }

  function hasCameraAccessApi() {
    return Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
  }

  function showPreview(dataUrl) {
    photoBase64 = dataUrl;
    stream?.getTracks().forEach((track) => track.stop());
    stream = null;
    video.srcObject = null;
    preview.src = dataUrl;
    preview.hidden = false;
    video.hidden = true;
    setProgress(55, "foto pronta para salvar.", "info");
    setStatus("Foto capturada. Clique em Salvar foto facial.", "success");
  }

  async function startCamera() {
    try {
      if (!hasCameraAccessApi()) {
        throw new Error(cameraUnavailableMessage());
      }
      stream?.getTracks().forEach((track) => track.stop());
      setStatus("Abrindo camera...");
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
      video.srcObject = stream;
      video.hidden = false;
      preview.hidden = true;
      await video.play();
      captureButton.disabled = false;
      setProgress(30, "camera ativa.", "info");
      setStatus("Camera ativa. Centralize o rosto e capture a foto.", "success");
    } catch (error) {
      setProgress(0, "camera indisponivel.", "error");
      setStatus(error.message || "Nao foi possivel abrir a camera. Use Enviar foto.", "error");
    }
  }

  function capturePhoto() {
    if (!video || video.readyState < 2) {
      setStatus("Camera ainda nao esta pronta.", "error");
      return;
    }
    const sourceWidth = video.videoWidth || 720;
    const sourceHeight = video.videoHeight || 720;
    const side = Math.min(sourceWidth, sourceHeight);
    const sx = Math.max(0, Math.floor((sourceWidth - side) / 2));
    const sy = Math.max(0, Math.floor((sourceHeight - side) / 2));
    canvas.width = 720;
    canvas.height = 720;
    canvas.getContext("2d").drawImage(video, sx, sy, side, side, 0, 0, 720, 720);
    showPreview(canvas.toDataURL("image/jpeg", 0.86));
  }

  function fileToDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("Nao foi possivel ler a foto."));
      reader.readAsDataURL(file);
    });
  }

  async function selectPhoto() {
    const file = fileInput.files && fileInput.files[0];
    if (!file) return;
    try {
      setProgress(35, "preparando foto.", "info");
      showPreview(await fileToDataUrl(file));
    } catch (error) {
      setProgress(0, "foto nao carregada.", "error");
      setStatus(error.message || "Nao foi possivel carregar a foto.", "error");
    } finally {
      fileInput.value = "";
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (!photoBase64) {
      setStatus("Capture ou envie uma foto antes de salvar.", "error");
      return;
    }

    const formData = new FormData(form);
    const payload = {
      nome: String(formData.get("nome") || "").trim(),
      email: String(formData.get("email") || "").trim(),
      cpf: String(formData.get("cpf") || "").trim(),
      consent_accepted: Boolean(formData.get("consent_accepted")),
      foto_base64: photoBase64,
    };

    submitButton.disabled = true;
    setProgress(70, "salvando foto facial.", "info");
    setStatus("Salvando foto facial...");

    try {
      const response = await fetch(form.dataset.registerUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const contentType = response.headers.get("content-type") || "";
      const result = contentType.includes("application/json")
        ? await response.json()
        : { error: `O servidor retornou uma pagina HTML em vez de JSON (HTTP ${response.status}). Verifique a rota do CheckIn no Render.` };
      if (!response.ok || !result.ok) {
        throw new Error(result.error || "Nao foi possivel salvar a foto facial.");
      }
      setProgress(100, "foto facial salva.", "success");
      setStatus(`Foto facial salva para ${result.guest.name}.`, "success");
    } catch (error) {
      setProgress(100, "foto nao salva.", "error");
      setStatus(error.message || "Falha ao salvar foto facial.", "error");
    } finally {
      submitButton.disabled = false;
    }
  }

  startButton.addEventListener("click", startCamera);
  captureButton.addEventListener("click", capturePhoto);
  uploadButton.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", selectPhoto);
  form.addEventListener("submit", submit);
  setProgress(0, "aguardando foto.");
  if (!hasCameraAccessApi()) {
    startButton.disabled = true;
    startButton.hidden = true;
    captureButton.hidden = true;
    uploadButton.textContent = "Tirar foto";
    setProgress(0, "camera exige HTTPS.", "error");
    setStatus(cameraUnavailableMessage(), "error");
  }
})();
