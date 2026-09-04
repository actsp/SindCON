export async function startCamera(videoElement, constraints = {}) {
  if (!videoElement) {
    throw new Error('Elemento de video nao esta disponivel.');
  }

  if (!window.isSecureContext) {
    throw createCameraError(
      'INSECURE_CONTEXT',
      'O navegador nao considera esta pagina uma origem segura. Em smartphone, HTTPS com certificado local pode abrir a tela, mas ainda bloquear a camera se o certificado nao for confiavel.',
    );
  }

  if (!navigator.mediaDevices?.getUserMedia) {
    throw createCameraError('MEDIA_DEVICES_UNAVAILABLE', 'Navegador sem suporte a webcam ao vivo.');
  }

  const facingMode = constraints.facingMode || 'user';
  const videoConstraints = {
    facingMode: typeof facingMode === 'string' ? { ideal: facingMode } : facingMode,
    width: { ideal: 1280 },
    height: { ideal: 720 },
    ...constraints,
  };
  videoConstraints.facingMode = typeof videoConstraints.facingMode === 'string'
    ? { ideal: videoConstraints.facingMode }
    : videoConstraints.facingMode;

  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: videoConstraints,
      audio: false,
    });
  } catch (error) {
    if (constraints.facingMode?.exact) throw normalizeCameraError(error);

    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    } catch (fallbackError) {
      throw normalizeCameraError(fallbackError);
    }
  }

  videoElement.srcObject = stream;
  videoElement.muted = true;
  videoElement.playsInline = true;
  await videoElement.play();
  return stream;
}

export function getCameraDiagnostics() {
  if (typeof window === 'undefined') {
    return {
      secureContext: false,
      protocol: '',
      host: '',
      mediaDevices: false,
    };
  }

  return {
    secureContext: window.isSecureContext,
    protocol: window.location.protocol,
    host: window.location.host,
    mediaDevices: Boolean(navigator.mediaDevices?.getUserMedia),
  };
}

export async function listVideoDevices() {
  if (!navigator.mediaDevices?.enumerateDevices) return [];

  const devices = await navigator.mediaDevices.enumerateDevices();
  return devices
    .filter((device) => device.kind === 'videoinput')
    .map((device, index) => ({
      deviceId: device.deviceId,
      label: device.label || `Camera ${index + 1}`,
    }));
}

function normalizeCameraError(error) {
  if (error?.name === 'NotAllowedError' || error?.name === 'PermissionDeniedError') {
    return createCameraError(error.name, 'Permissao da camera negada. Libere a camera nas permissoes do navegador para este site.', error);
  }

  if (error?.name === 'NotFoundError' || error?.name === 'DevicesNotFoundError') {
    return createCameraError(error.name, 'Nenhuma camera foi encontrada pelo navegador.', error);
  }

  if (error?.name === 'NotReadableError' || error?.name === 'TrackStartError') {
    return createCameraError(error.name, 'A camera foi encontrada, mas nao pode ser aberta. Feche outros apps que possam estar usando a camera e tente novamente.', error);
  }

  if (error?.name === 'OverconstrainedError' || error?.name === 'ConstraintNotSatisfiedError') {
    return createCameraError(error.name, 'A camera solicitada nao esta disponivel neste dispositivo.', error);
  }

  if (error?.name === 'SecurityError') {
    return createCameraError(error.name, 'O navegador bloqueou a camera por seguranca. Use localhost ou HTTPS com certificado confiavel.', error);
  }

  return createCameraError(error?.name || 'UNKNOWN_CAMERA_ERROR', error?.message || 'Falha ao abrir camera.', error);
}

function createCameraError(code, message, originalError = null) {
  const error = new Error(message);
  error.code = code;
  error.originalMessage = originalError?.message || '';
  return error;
}

export function stopStream(stream) {
  stream?.getTracks().forEach((track) => track.stop());
}

export function captureFrame(videoElement, quality = 0.82, maxWidth = 960) {
  const canvas = document.createElement('canvas');
  const ratio = Math.min(1, maxWidth / Math.max(videoElement.videoWidth, 1));
  canvas.width = Math.round(videoElement.videoWidth * ratio);
  canvas.height = Math.round(videoElement.videoHeight * ratio);

  const context = canvas.getContext('2d');
  context.translate(canvas.width, 0);
  context.scale(-1, 1);
  context.drawImage(videoElement, 0, 0, canvas.width, canvas.height);

  return canvas.toDataURL('image/jpeg', quality);
}

export function imageFileToDataUrl(file, maxWidth = 960, quality = 0.82) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Nao foi possivel ler a foto.'));
    reader.onload = () => {
      const image = new Image();
      image.onerror = () => reject(new Error('Imagem invalida.'));
      image.onload = () => {
        const ratio = Math.min(1, maxWidth / Math.max(image.width, 1));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(image.width * ratio);
        canvas.height = Math.round(image.height * ratio);

        const context = canvas.getContext('2d');
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL('image/jpeg', quality));
      };
      image.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  });
}
