(function () {
  const card = document.querySelector(".guest-card");
  const form = document.getElementById("guest-registration-form");
  const video = document.getElementById("guest-video");
  const canvas = document.getElementById("guest-canvas");
  const preview = document.getElementById("guest-preview");
  const startCameraButton = document.getElementById("guest-start-camera");
  const capturePhotoButton = document.getElementById("guest-capture-photo");
  const uploadButton = document.getElementById("guest-upload-button");
  const fileInput = document.getElementById("guest-photo-file");
  const submitButton = document.getElementById("guest-submit");
  const statusElement = document.getElementById("guest-status");
  const progressElement = document.getElementById("guest-progress");
  const progressBar = document.getElementById("guest-progress-bar");
  const progressLabel = document.getElementById("guest-progress-label");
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
      return "A camera ao vivo exige HTTPS no smartphone. Use Tirar/Enviar foto para abrir a camera nativa do celular, ou acesse por uma URL HTTPS real.";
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
    setProgress(45, "foto pronta para envio.", "info");
    setStatus("Foto salva localmente. Agora clique em Salvar cadastro facial.", "success");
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
      capturePhotoButton.disabled = false;
      setProgress(25, "camera ativa.", "info");
      setStatus("Camera ativa. Centralize o rosto e capture a foto.", "success");
    } catch (error) {
      setProgress(0, "camera indisponivel.", "error");
      setStatus(error.message || "Nao foi possivel abrir a camera. Use Tirar/Enviar foto.", "error");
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
    if (!file.type.startsWith("image/")) {
      setStatus("Selecione uma imagem valida.", "error");
      return;
    }
    try {
      setProgress(25, "preparando foto.", "info");
      showPreview(await fileToDataUrl(file));
    } catch (error) {
      setProgress(0, "foto nao carregada.", "error");
      setStatus(error.message || "Nao foi possivel carregar a foto.", "error");
    } finally {
      fileInput.value = "";
    }
  }

  async function submitRegistration(event) {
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
    setProgress(65, "enviando cadastro.", "info");
    setStatus("Salvando cadastro facial...");

    try {
      const response = await fetch(card.dataset.registerUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok || !result.ok) {
        throw new Error(result.error || "Nao foi possivel salvar o cadastro.");
      }
      setProgress(100, "cadastro facial salvo.", "success");
      setStatus(`Cadastro facial salvo para ${result.guest.name}.`, "success");
      form.reset();
      photoBase64 = "";
      capturePhotoButton.disabled = true;
    } catch (error) {
      setProgress(100, "cadastro nao salvo.", "error");
      setStatus(error.message || "Falha ao salvar cadastro facial.", "error");
    } finally {
      submitButton.disabled = false;
    }
  }

  startCameraButton.addEventListener("click", startCamera);
  capturePhotoButton.addEventListener("click", capturePhoto);
  uploadButton.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", selectPhoto);
  form.addEventListener("submit", submitRegistration);
  setProgress(0, "aguardando cadastro.");
  if (!hasCameraAccessApi()) {
    startCameraButton.disabled = true;
    startCameraButton.hidden = true;
    capturePhotoButton.hidden = true;
    uploadButton.textContent = "Tirar/Enviar foto";
    setProgress(0, "camera exige HTTPS.", "error");
    setStatus(cameraUnavailableMessage(), "error");
  }
})();
