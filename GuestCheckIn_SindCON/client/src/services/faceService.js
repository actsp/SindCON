const MODEL_URL = 'https://cdn.jsdelivr.net/npm/@vladmandic/face-api/model';

let faceapiModule;
let modelPromise;

async function getFaceApi() {
  faceapiModule ??= await import('@vladmandic/face-api');
  return faceapiModule;
}

export function loadFaceModels() {
  modelPromise ??= getFaceApi().then((faceapi) => Promise.all([
    faceapi.nets.tinyFaceDetector.loadFromUri(MODEL_URL),
    faceapi.nets.faceLandmark68Net.loadFromUri(MODEL_URL),
    faceapi.nets.faceRecognitionNet.loadFromUri(MODEL_URL),
  ]));
  return modelPromise;
}

export async function imageToDescriptor(imageSource) {
  await loadFaceModels();
  const faceapi = await getFaceApi();
  const image = await faceapi.fetchImage(imageSource);
  const detection = await faceapi
    .detectSingleFace(image, new faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.45 }))
    .withFaceLandmarks()
    .withFaceDescriptor();

  return detection?.descriptor || null;
}

export async function videoToDescriptor(video) {
  await loadFaceModels();
  const faceapi = await getFaceApi();
  const detection = await faceapi
    .detectSingleFace(video, new faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.45 }))
    .withFaceLandmarks()
    .withFaceDescriptor();

  return detection || null;
}

export function findBestGuest(detection, guestDescriptors, threshold = 0.48) {
  return evaluateBestGuest(detection, guestDescriptors, threshold).match;
}

export function evaluateBestGuest(detection, guestDescriptors, threshold = 0.6) {
  if (!detection || guestDescriptors.length === 0) {
    return { match: null, candidate: null };
  }

  let best = null;
  for (const item of guestDescriptors) {
    const distance = euclideanDistance(detection.descriptor, item.descriptor);
    if (!best || distance < best.distance) {
      best = { ...item, distance, confidence: Math.max(0, 1 - distance) };
    }
  }

  return {
    match: best && best.distance <= threshold ? best : null,
    candidate: best,
  };
}

function euclideanDistance(first, second) {
  let sum = 0;
  for (let index = 0; index < first.length; index += 1) {
    const delta = first[index] - second[index];
    sum += delta * delta;
  }
  return Math.sqrt(sum);
}
