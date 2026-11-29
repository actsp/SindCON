const MODEL_URL = "https://cdn.jsdelivr.net/npm/@vladmandic/face-api/model";
const FACE_API_URL = "https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.15/dist/face-api.esm.js";
const MATCH_THRESHOLD = 0.62;

let faceapi;
let modelPromise;
let stream;
let guestDescriptors = [];
let recognizing = false;

const videoElement = document.getElementById("facial-video");
const canvasElement = document.getElementById("facial-canvas");
const fileInput = document.getElementById("facial-photo");
const statusElement = document.getElementById("facial-status");
const progressElement = document.getElementById("facial-progress");
const progressBarElement = document.getElementById("facial-progress-bar");
const progressLabelElement = document.getElementById("facial-progress-label");
const startButton = document.getElementById("facial-start");
const captureButton = document.getElementById("facial-capture");
const fileButton = document.getElementById("facial-file-button");
const refreshButton = document.getElementById("facial-refresh");

function setFacialStatus(message, kind = "info") {
  if (!statusElement) return;
  statusElement.textContent = message;
  statusElement.dataset.kind = kind;
}

function setFacialProgress(value, message, kind = "info") {
  const percent = Math.max(0, Math.min(100, Number(value) || 0));
  if (progressElement) {
    progressElement.setAttribute("aria-valuenow", String(percent));
    progressElement.dataset.kind = kind;
  }
  if (progressBarElement) {
    progressBarElement.style.width = `${percent}%`;
  }
  if (progressLabelElement) {
    progressLabelElement.textContent = `${percent}% - ${message}`;
  }
}

function cameraUnavailableMessage() {
  if (!window.isSecureContext && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") {
    return "A camera ao vivo foi bloqueada pelo navegador do smartphone porque o certificado local nao e confiavel. Use o botao Tirar/Enviar foto facial, que abre a camera nativa do celular, ou acesse pela URL HTTPS real do Render/dominio.";
  }
  return "Este navegador nao disponibilizou camera ao vivo. Use Tirar/Enviar foto facial.";
}

function hasCameraAccessApi() {
  return Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
}

async function loadFaceApi() {
  if (!faceapi) {
    faceapi = await import(FACE_API_URL);
  }
  return faceapi;
}

async function loadModels() {
  if (!modelPromise) {
    modelPromise = loadFaceApi().then((api) => Promise.all([
      api.nets.tinyFaceDetector.loadFromUri(MODEL_URL),
      api.nets.faceLandmark68Net.loadFromUri(MODEL_URL),
      api.nets.faceRecognitionNet.loadFromUri(MODEL_URL),
    ]));
  }
  await modelPromise;
  return faceapi;
}

async function imageToDescriptor(imageSource) {
  const api = await loadModels();
  const image = typeof imageSource === "string" ? await api.fetchImage(imageSource) : imageSource;
  const detection = await api
    .detectSingleFace(image, new api.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.45 }))
    .withFaceLandmarks()
    .withFaceDescriptor();
  return detection?.descriptor ? Array.from(detection.descriptor) : null;
}

async function loadGuestBase() {
  setFacialProgress(10, "carregando base facial.", "info");
  setFacialStatus("Carregando fotos cadastradas para reconhecimento facial...");
  const response = await fetch("facial-guests", { headers: { "Cache-Control": "no-cache" } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `Nao foi possivel carregar a base facial (HTTP ${response.status}).`);
  }
  const guests = payload.guests || [];
  const photoError = guests.find((guest) => guest.photoError)?.photoError;
  if (photoError) throw new Error(photoError);
  const loaded = [];
  await loadModels();

  for (const guest of guests) {
    if (!guest.photo) continue;
    const descriptor = await imageToDescriptor(guest.photo);
    if (descriptor) loaded.push({ guest, descriptor });
  }

  guestDescriptors = loaded;
  if (loaded.length === 0) {
    setFacialProgress(0, "base facial sem rostos validos.", "error");
    setFacialStatus("A base facial nao possui rostos validos. Cadastre fotos frontais dos prestadores.", "error");
    return;
  }
  setFacialProgress(35, `${loaded.length} rosto(s) prontos.`, "info");
  setFacialStatus(`${loaded.length} rosto(s) carregado(s). Pronto para leitura facial.`, "success");
}

async function startCamera() {
  try {
    if (!hasCameraAccessApi()) {
      throw new Error(cameraUnavailableMessage());
    }
    await loadGuestBase();
    setFacialStatus("Abrindo camera facial...");
    stream?.getTracks().forEach((track) => track.stop());
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
    videoElement.srcObject = stream;
    await videoElement.play();
    captureButton.disabled = false;
    setFacialProgress(45, "camera ativa.", "info");
    setFacialStatus("Camera facial ativa. Posicione o rosto e clique em Reconhecer rosto.", "success");
  } catch (error) {
    setFacialProgress(0, "camera indisponivel.", "error");
    setFacialStatus(error.message || "Nao foi possivel acessar a camera. Use HTTPS/localhost ou envie uma foto.", "error");
  }
}

function captureVideoFrame() {
  if (!videoElement || videoElement.readyState < 2) return null;
  const width = videoElement.videoWidth || 640;
  const height = videoElement.videoHeight || 480;
  canvasElement.width = width;
  canvasElement.height = height;
  const context = canvasElement.getContext("2d");
  context.drawImage(videoElement, 0, 0, width, height);
  return canvasElement;
}

async function recognizeFromImage(imageSource) {
  if (recognizing) return;
  recognizing = true;
  if (captureButton) captureButton.disabled = true;
  if (guestDescriptors.length === 0) {
    await loadGuestBase();
  }
  setFacialProgress(60, "extraindo rosto capturado.", "info");
  const descriptor = await imageToDescriptor(imageSource);
  if (!descriptor) {
    setFacialProgress(0, "rosto nao detectado.", "error");
    setFacialStatus("Nenhum rosto valido foi detectado. Use boa luz e rosto frontal.", "error");
    return;
  }

  setFacialProgress(78, "comparando com ACT_rec.py.", "info");
  const matchResponse = await fetch("facial-match", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      descriptor,
      registeredDescriptors: guestDescriptors,
      threshold: MATCH_THRESHOLD,
    }),
  });
  const matchPayload = await matchResponse.json();
  if (!matchResponse.ok) throw new Error(matchPayload.error || "Falha na comparacao facial.");
  if (!matchPayload.match) {
    setFacialProgress(100, "rosto nao liberado.", "error");
    setFacialStatus("Rosto nao reconhecido na base facial.", "error");
    return;
  }

  const guest = matchPayload.match.guest;
  const confidence = Number(matchPayload.match.confidence || 0);
  setFacialProgress(90, `rosto reconhecido: ${guest.name}.`, "success");
  setFacialStatus(`Rosto reconhecido: ${guest.name}. Atualizando registro...`, "success");

  const checkinResponse = await fetch("facial-check-in", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ guest_id: guest.id, confidence }),
  });
  const checkinPayload = await checkinResponse.json();
  if (!checkinResponse.ok) throw new Error(checkinPayload.error || "Falha ao registrar Check-In facial.");

  const actionLabel = {
    check_in: "Check-In facial validado.",
    check_out: "Check-Out facial validado.",
    already_open: "Check-In aberto.",
  }[checkinPayload.action] || "Reconhecimento facial processado.";
  const progressKind = checkinPayload.ok ? "success" : "info";
  setFacialProgress(100, actionLabel, progressKind);
  setFacialStatus(checkinPayload.message || actionLabel, progressKind);
  window.setTimeout(() => {
    setFacialProgress(35, `${guestDescriptors.length} rosto(s) prontos.`, "info");
    setFacialStatus("Pronto para reconhecer o proximo prestador.", "info");
  }, 2200);
}

async function recognizeFromCamera() {
  try {
    const frame = captureVideoFrame();
    if (!frame) {
      setFacialStatus("Camera ainda nao esta pronta para captura.", "error");
      return;
    }
    await recognizeFromImage(frame);
  } catch (error) {
    setFacialProgress(100, "falha no reconhecimento.", "error");
    setFacialStatus(error.message || "Nao foi possivel concluir o check-in facial.", "error");
  } finally {
    recognizing = false;
    if (captureButton && stream) captureButton.disabled = false;
  }
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("Nao foi possivel ler a foto."));
    reader.readAsDataURL(file);
  });
}

async function recognizeFromFile() {
  const file = fileInput.files?.[0];
  if (!file) return;
  try {
    setFacialProgress(30, "foto recebida.", "info");
    setFacialStatus("Analisando foto facial...");
    const photo = await readFileAsDataUrl(file);
    await recognizeFromImage(photo);
  } catch (error) {
    setFacialProgress(100, "falha no reconhecimento.", "error");
    setFacialStatus(error.message || "Nao foi possivel reconhecer a foto facial.", "error");
  } finally {
    recognizing = false;
    if (captureButton && stream) captureButton.disabled = false;
    fileInput.value = "";
  }
}

if (startButton) startButton.addEventListener("click", startCamera);
if (captureButton) captureButton.addEventListener("click", recognizeFromCamera);
if (fileButton) fileButton.addEventListener("click", () => fileInput?.click());
if (fileInput) fileInput.addEventListener("change", recognizeFromFile);
if (refreshButton) refreshButton.addEventListener("click", () => loadGuestBase().catch((error) => {
  setFacialProgress(0, "base nao carregada.", "error");
  setFacialStatus(error.message || "Nao foi possivel atualizar a base facial.", "error");
}));

setFacialProgress(0, "aguardando leitura facial.");
if (startButton && !hasCameraAccessApi()) {
  startButton.disabled = true;
  startButton.hidden = true;
  if (captureButton) captureButton.hidden = true;
  if (fileButton) fileButton.textContent = "Tirar foto facial";
  setFacialProgress(0, "camera exige HTTPS.", "error");
  setFacialStatus(cameraUnavailableMessage(), "error");
}
