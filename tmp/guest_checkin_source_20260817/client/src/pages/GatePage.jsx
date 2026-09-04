import { useEffect, useMemo, useRef, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { Camera, DoorOpen, ExternalLink, Loader2, RefreshCw, RotateCcw, ShieldAlert, ShieldCheck, Trash2 } from 'lucide-react';

import { API_LABEL, api, getToken } from '../services/api.js';
import { evaluateBestGuest, imageToDescriptor, loadFaceModels, videoToDescriptor } from '../services/faceService.js';
import { localPortariaUrl } from '../services/ports.js';
import { getCameraDiagnostics, imageFileToDataUrl, listVideoDevices, startCamera, stopStream } from '../utils/camera.js';

const DEFAULT_MATCH_THRESHOLD = 0.62;

export default function GatePage() {
  const videoRef = useRef(null);
  const userFileInputRef = useRef(null);
  const environmentFileInputRef = useRef(null);
  const streamRef = useRef(null);
  const guestSignatureRef = useRef('');
  const [stream, setStream] = useState(null);
  const [guests, setGuests] = useState([]);
  const [descriptors, setDescriptors] = useState([]);
  const [match, setMatch] = useState(null);
  const [candidate, setCandidate] = useState(null);
  const [threshold, setThreshold] = useState(DEFAULT_MATCH_THRESHOLD);
  const [status, setStatus] = useState('Carregando modelos...');
  const [resetStatus, setResetStatus] = useState('');
  const [resetting, setResetting] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [cameraErrorCode, setCameraErrorCode] = useState('');
  const [cameraOriginalError, setCameraOriginalError] = useState('');
  const [syncStatus, setSyncStatus] = useState('Aguardando sincronizacao.');
  const [baseError, setBaseError] = useState('');
  const [dbStatus, setDbStatus] = useState(null);
  const [ready, setReady] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [cameraMode, setCameraMode] = useState('user');
  const [cameraDiagnostics, setCameraDiagnostics] = useState(getCameraDiagnostics());
  const [probePhoto, setProbePhoto] = useState('');
  const [cameraDevices, setCameraDevices] = useState([]);
  const [cameraPickerOpen, setCameraPickerOpen] = useState(false);

  const token = getToken();
  const allowed = Boolean(match);
  const matchedGuest = match?.guest;
  const securePortariaUrl = buildSecureCurrentUrl();

  useEffect(() => {
    if (!token) return undefined;

    let cancelled = false;

    async function boot() {
      await loadFaceModels();

      const syncResult = await syncGuestBase({ force: true, onCancelled: () => cancelled });
      if (cancelled) return;

      await openGateCamera(syncResult, 'user', 'frontal');
    }

    boot().catch((error) => setStatus(error.message || 'Falha ao iniciar portaria.'));
    return () => {
      cancelled = true;
      stopStream(streamRef.current);
    };
  }, [token]);

  useEffect(() => {
    if (!token || !ready) return undefined;

    const timer = setInterval(() => {
      syncGuestBase({ force: false }).catch((error) => {
        setBaseError(error.response?.data?.error || error.message || 'Falha ao sincronizar base.');
        setSyncStatus(error.message || 'Falha ao sincronizar base.');
      });
    }, 5000);

    return () => clearInterval(timer);
  }, [token, ready]);

  useEffect(() => {
    if (!ready || !stream || descriptors.length === 0) return undefined;

    const timer = setInterval(async () => {
      const detection = await videoToDescriptor(videoRef.current);
      const result = evaluateBestGuest(detection, descriptors, threshold);
      setMatch(result.match);
      setCandidate(result.candidate);
      if (result.match) {
        setStatus(`Liberado: ${result.match.guest.name}`);
      } else if (result.candidate) {
        setStatus(`Nao Encontrado. Mais proximo: ${result.candidate.guest.name} (${formatDistance(result.candidate.distance)})`);
      } else {
        setStatus('Nenhum rosto detectado na camera.');
      }
    }, 850);

    return () => clearInterval(timer);
  }, [ready, stream, descriptors, threshold]);

  const cards = useMemo(() => guests.slice(0, 8), [guests]);

  async function syncGuestBase({ force = false, onCancelled = () => false } = {}) {
    try {
      setSyncing(true);
      setSyncStatus('Sincronizando base...');
      setBaseError('');
      const statusResponse = await api.get('/api/status', { headers: { 'Cache-Control': 'no-cache' } });
      if (onCancelled()) return;
      setDbStatus(statusResponse.data.database);

      const response = await api.get('/api/guests', { headers: { 'Cache-Control': 'no-cache' } });
      if (onCancelled()) return;

      const remoteGuests = response.data.guests || [];
      const nextSignature = guestBaseSignature(remoteGuests);
      if (!force && nextSignature === guestSignatureRef.current) {
        setSyncStatus(`Base atualizada: ${remoteGuests.length} convidado(s).`);
        return { faceCount: descriptors.length, guestCount: remoteGuests.length, changed: false };
      }

      const loaded = [];
      for (const guest of remoteGuests) {
        const descriptor = await imageToDescriptor(guest.photo);
        if (descriptor) loaded.push({ guest, descriptor });
      }
      if (onCancelled()) return;

      guestSignatureRef.current = nextSignature;
      setGuests(remoteGuests);
      setDescriptors(loaded);
      setMatch(null);
      setCandidate(null);
      setReady(true);
      setStatus(baseStatusText(remoteGuests.length, loaded.length));
      setSyncStatus(`Base atualizada: ${remoteGuests.length} convidado(s).`);
      return { faceCount: loaded.length, guestCount: remoteGuests.length, changed: true };
    } catch (error) {
      const message = error.response?.data?.error || error.message || 'Falha ao carregar base local.';
      setBaseError(message);
      setReady(false);
      setStatus('Base local nao carregada.');
      setSyncStatus(`Erro na base/API: ${message}`);
      throw error;
    } finally {
      setSyncing(false);
    }
  }

  async function refreshCameraDevices() {
    try {
      setCameraDevices(await listVideoDevices());
    } catch {
      setCameraDevices([]);
    }
  }

  async function openGateCamera(
    syncResult = { faceCount: descriptors.length, guestCount: guests.length },
    cameraRequest = 'user',
    label = null,
  ) {
    try {
      setCameraDiagnostics(getCameraDiagnostics());
      setStatus('Abrindo camera...');
      const constraints = typeof cameraRequest === 'string'
        ? { facingMode: cameraRequest }
        : cameraRequest;
      const activeStream = await startCamera(videoRef.current, constraints);
      stopStream(streamRef.current);
      streamRef.current = activeStream;
      setStream(activeStream);
      const trackLabel = activeStream.getVideoTracks()?.[0]?.label;
      setCameraMode(label || trackLabel || cameraLabel(cameraRequest));
      setProbePhoto('');
      setCameraError('');
      setCameraErrorCode('');
      setCameraOriginalError('');
      setCameraPickerOpen(false);
      await refreshCameraDevices();
      setStatus(baseStatusText(syncResult.guestCount, syncResult.faceCount));
      return activeStream;
    } catch (error) {
      setCameraDiagnostics(getCameraDiagnostics());
      setStream(null);
      streamRef.current = null;
      setCameraError(error.message || 'Falha ao abrir camera.');
      setCameraErrorCode(error.code || error.name || 'UNKNOWN_CAMERA_ERROR');
      setCameraOriginalError(error.originalMessage || '');
      setStatus(`${syncResult.guestCount} convidado(s) na base. Camera da portaria nao abriu.`);
      return null;
    }
  }

  async function retryCamera() {
    stopStream(streamRef.current);
    streamRef.current = null;
    setProbePhoto('');
    await openGateCamera({ faceCount: descriptors.length, guestCount: guests.length }, 'user', 'frontal');
  }

  async function switchCamera(cameraRequest, label = null) {
    stopStream(streamRef.current);
    streamRef.current = null;
    setStream(null);
    setProbePhoto('');
    setCameraMode(label || cameraLabel(cameraRequest));
    await openGateCamera({ faceCount: descriptors.length, guestCount: guests.length }, cameraRequest, label);
  }

  async function refreshGuestBaseNow() {
    const result = await syncGuestBase({ force: true });
    if (result) setStatus(baseStatusText(result.guestCount, result.faceCount));
  }

  function openNativeCamera(mode) {
    setCameraMode(mode === 'environment' ? 'foto traseira' : 'foto frontal');
    if (mode === 'environment') environmentFileInputRef.current?.click();
    else userFileInputRef.current?.click();
  }

  async function toggleCameraPicker() {
    const nextOpen = !cameraPickerOpen;
    setCameraPickerOpen(nextOpen);
    if (nextOpen) await refreshCameraDevices();
  }

  async function selectProbePhoto(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    try {
      setCameraError('');
      setCameraErrorCode('');
      setCameraOriginalError('');
      setStatus('Analisando foto capturada pela camera do celular...');
      stopStream(streamRef.current);
      streamRef.current = null;
      setStream(null);

      const photo = await imageFileToDataUrl(file);
      setProbePhoto(photo);

      const descriptor = await imageToDescriptor(photo);
      if (!descriptor) {
        setMatch(null);
        setCandidate(null);
        setStatus('Nenhum rosto valido foi detectado na foto capturada.');
        return;
      }

      const result = evaluateBestGuest({ descriptor }, descriptors, threshold);
      setMatch(result.match);
      setCandidate(result.candidate);
      if (result.match) {
        setStatus(`Liberado: ${result.match.guest.name}`);
      } else if (result.candidate) {
        setStatus(`Nao Encontrado. Mais proximo: ${result.candidate.guest.name} (${formatDistance(result.candidate.distance)})`);
      } else {
        setStatus('Nao Encontrado. A base nao possui rostos validos para comparacao.');
      }
    } catch (error) {
      setStatus(error.message || 'Nao foi possivel analisar a foto da portaria.');
      setCameraError(error.message || 'Falha ao capturar foto pela camera do celular.');
    } finally {
      event.target.value = '';
    }
  }

  async function resetAllData() {
    const confirmation = window.prompt('Digite RESETAR para apagar todos os convidados, fotos e logs locais.');
    if (confirmation !== 'RESETAR') {
      setResetStatus('Reset cancelado.');
      return;
    }

    setResetting(true);
    setResetStatus('Resetando bases locais...');
    try {
      await api.post('/api/admin/reset');
      guestSignatureRef.current = guestBaseSignature([]);
      setGuests([]);
      setDescriptors([]);
      setMatch(null);
      setCandidate(null);
      setReady(true);
      setStatus('Base local vazia. Cadastre novos convidados.');
      setResetStatus('Bases e dados resetados com sucesso.');
    } catch (error) {
      setResetStatus(error.response?.data?.error || error.message || 'Falha ao resetar dados.');
    } finally {
      setResetting(false);
    }
  }

  if (!token) return <Navigate to="/login" replace />;

  return (
    <section className="mx-auto grid max-w-6xl gap-5 px-4 py-5 lg:grid-cols-[1fr_360px]">
      <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-slate-950">
        <input
          ref={userFileInputRef}
          className="hidden"
          type="file"
          accept="image/*"
          capture="user"
          onChange={selectProbePhoto}
        />
        <input
          ref={environmentFileInputRef}
          className="hidden"
          type="file"
          accept="image/*"
          capture="environment"
          onChange={selectProbePhoto}
        />
        <video ref={videoRef} className="aspect-video h-full w-full object-cover" playsInline muted autoPlay />
        {probePhoto && !stream && (
          <img className="absolute inset-0 h-full w-full object-cover" src={probePhoto} alt="Foto capturada na portaria" />
        )}
        {!stream && !cameraError && !probePhoto && (
          <div className="absolute inset-0 grid place-content-center gap-3 bg-slate-950/95 px-6 text-center text-white">
            <strong className="text-xl">Abrindo camera frontal</strong>
            <span className="max-w-md text-sm text-slate-300">
              A Portaria tenta iniciar pela camera frontal. Use Alterar camera caso deseje trocar a origem.
            </span>
            <CameraOptions
              cameraDevices={cameraDevices}
              onLiveCamera={switchCamera}
              onNativeCamera={openNativeCamera}
            />
          </div>
        )}
        {cameraError && (
          <div className="absolute inset-0 grid place-content-center gap-3 bg-slate-950/95 px-6 text-center text-white">
            <strong className="text-xl">Camera bloqueada nesta origem</strong>
            <span className="max-w-md text-sm text-slate-300">
              {cameraError}
            </span>
            {cameraErrorCode && (
              <span className="max-w-md rounded-md bg-white/10 px-3 py-2 text-xs font-bold text-slate-200">
                Erro tecnico: {cameraErrorCode}
                {cameraOriginalError ? ` | ${cameraOriginalError}` : ''}
              </span>
            )}
            {cameraErrorCode === 'INSECURE_CONTEXT' && securePortariaUrl && (
              <a
                href={securePortariaUrl}
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-emerald-600 px-4 py-2 font-black text-white hover:bg-emerald-700"
              >
                <ExternalLink size={18} />
                Abrir em HTTPS
              </a>
            )}
            {cameraErrorCode !== 'INSECURE_CONTEXT' && (
              <button
                type="button"
                onClick={retryCamera}
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-white px-4 py-2 font-black text-slate-950 hover:bg-slate-100"
              >
                <RotateCcw size={18} />
                Tentar novamente
              </button>
            )}
            <CameraOptions
              cameraDevices={cameraDevices}
              onLiveCamera={switchCamera}
              onNativeCamera={openNativeCamera}
            />
            <a
              href={localPortariaUrl('/')}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-emerald-600 px-4 py-2 font-black text-white hover:bg-emerald-700"
            >
              <ExternalLink size={18} />
              Abrir Portaria em localhost
            </a>
          </div>
        )}
        <div className={`absolute inset-x-4 top-4 rounded-md px-4 py-3 text-center text-xl font-black text-white shadow-lg ${allowed ? 'bg-emerald-600' : 'bg-rose-600'}`}>
          {allowed ? 'Liberado' : 'Nao Encontrado'}
        </div>
      </div>

      <aside className="grid content-start gap-4">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-black uppercase text-emerald-600">Portaria em tempo real</p>
          <h1 className="text-2xl font-black text-slate-950">Reconhecimento facial</h1>
          <div className={`mt-4 flex items-center gap-3 rounded-md p-4 ${allowed ? 'bg-emerald-50 text-emerald-800' : 'bg-rose-50 text-rose-800'}`}>
            {allowed ? <ShieldCheck size={28} /> : <ShieldAlert size={28} />}
            <div>
              <strong className="block">{allowed ? matchedGuest.name : 'Visitante nao identificado'}</strong>
              <span className="text-sm font-semibold">{allowed ? `${Math.round(match.confidence * 100)}% de similaridade` : status}</span>
            </div>
          </div>

          {allowed && (
            <div className="mt-4 grid gap-3 rounded-md border border-emerald-200 bg-white p-4 text-sm">
              <InfoRow label="Nome" value={matchedGuest.name} />
              <InfoRow label="Email" value={matchedGuest.email} />
              <InfoRow label="CPF" value={formatCpf(matchedGuest.cpf)} />
            </div>
          )}

          {!allowed && candidate && (
            <div className="mt-4 grid gap-2 rounded-md border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <strong>Candidato mais proximo</strong>
              <span>{candidate.guest.name}</span>
              <span className="font-bold">
                Distancia: {formatDistance(candidate.distance)} | Limite atual: {threshold.toFixed(2)}
              </span>
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-black">
            {ready ? <DoorOpen size={18} /> : <Loader2 className="animate-spin" size={18} />}
            Base local
          </div>
          <button
            type="button"
            onClick={refreshGuestBaseNow}
            disabled={syncing}
            className="mb-4 inline-flex min-h-10 w-full items-center justify-center gap-2 rounded-md border border-slate-300 px-3 py-2 text-sm font-black text-slate-800 hover:bg-slate-100 disabled:cursor-wait disabled:opacity-70"
          >
            {syncing ? <Loader2 className="animate-spin" size={16} /> : <RefreshCw size={16} />}
            {syncing ? 'Recarregando base...' : 'Recarregar base agora'}
          </button>
          <div className="mb-4 grid grid-cols-2 gap-2 text-center text-xs font-black">
            <div className="rounded-md bg-slate-100 p-3">
              <span className="block text-slate-500">Convidados</span>
              <strong className="text-lg text-slate-950">{guests.length}</strong>
            </div>
            <div className="rounded-md bg-slate-100 p-3">
              <span className="block text-slate-500">Rostos validos</span>
              <strong className="text-lg text-slate-950">{descriptors.length}</strong>
            </div>
          </div>
          <p className="mb-4 text-sm font-semibold text-slate-600">{status}</p>
          <p className="mb-4 rounded-md bg-slate-100 p-2 text-xs font-bold text-slate-600">
            {syncStatus}
          </p>
          <p className="mb-4 rounded-md bg-slate-50 p-2 text-xs font-bold text-slate-500">
            API: {API_LABEL}
          </p>
          {dbStatus && (
            <p className="mb-4 rounded-md bg-emerald-50 p-2 text-xs font-bold text-emerald-700">
              Banco: {dbStatus.type} | Registros no servidor: {dbStatus.guestCount}
            </p>
          )}
          <label className="mb-4 grid gap-2 rounded-md bg-slate-50 p-3 text-sm font-bold text-slate-700">
            Sensibilidade do reconhecimento
            <input
              type="range"
              min="0.45"
              max="0.8"
              step="0.01"
              value={threshold}
              onChange={(event) => setThreshold(Number(event.target.value))}
              className="w-full"
            />
            <span className="text-xs text-slate-500">
              Limite atual: {threshold.toFixed(2)}. Aumente se o rosto cadastrado estiver correto mas continuar como `Nao Encontrado`.
            </span>
          </label>
          {baseError && (
            <p className="mb-4 rounded-md bg-rose-50 p-3 text-sm font-bold text-rose-800">
              A base local nao foi carregada: {baseError}
            </p>
          )}
          {ready && guests.length > 0 && descriptors.length === 0 && !baseError && (
            <p className="mb-4 rounded-md bg-rose-50 p-3 text-sm font-bold text-rose-800">
              A base possui convidados, mas nenhuma foto gerou rosto valido. Refaca o cadastro com o rosto frontal, iluminado e ocupando boa parte da imagem.
            </p>
          )}
          {cameraError && (
            <p className="mb-4 rounded-md bg-amber-50 p-3 text-sm font-bold text-amber-800">
              A base local foi consultada. A camera ao vivo precisa de localhost ou HTTPS aceito pelo navegador.
            </p>
          )}
          <div className="mb-4 grid gap-2 rounded-md bg-slate-50 p-3 text-xs font-bold text-slate-600">
            <span>Camera atual: {cameraMode}</span>
            <span>Origem segura: {cameraDiagnostics.secureContext ? 'sim' : 'nao'}</span>
            <span>Pagina: {cameraDiagnostics.protocol}//{cameraDiagnostics.host}</span>
            <span>getUserMedia: {cameraDiagnostics.mediaDevices ? 'disponivel' : 'indisponivel'}</span>
            {cameraErrorCode && <span>Erro tecnico: {cameraErrorCode}</span>}
            {cameraOriginalError && <span>Detalhe: {cameraOriginalError}</span>}
            {cameraErrorCode === 'INSECURE_CONTEXT' && securePortariaUrl && (
              <a
                href={securePortariaUrl}
                className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-emerald-600 px-3 py-2 font-black text-white hover:bg-emerald-700"
              >
                <ExternalLink size={16} />
                Abrir Portaria em HTTPS
              </a>
            )}
            <button
              type="button"
              onClick={toggleCameraPicker}
              className="mt-1 inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-slate-900 px-3 py-2 font-black text-white hover:bg-slate-800"
            >
              <Camera size={16} />
              Alterar camera
            </button>
            {cameraPickerOpen && (
              <CameraOptions
                cameraDevices={cameraDevices}
                onLiveCamera={switchCamera}
                onNativeCamera={openNativeCamera}
                compact
              />
            )}
          </div>
          {ready && guests.length === 0 && !baseError && (
            <p className="mb-4 rounded-md bg-sky-50 p-3 text-sm font-bold text-sky-800">
              A API respondeu, mas nao ha convidados cadastrados na base local.
            </p>
          )}
          <div className="grid gap-2">
            {cards.map((guest) => (
              <div key={guest.id} className="flex items-center gap-3 rounded-md bg-slate-100 p-2">
                <img className="h-10 w-10 rounded object-cover" src={guest.photo} alt={guest.name} />
                <div className="min-w-0">
                  <strong className="block truncate text-sm">{guest.name}</strong>
                  <span className="block truncate text-xs font-semibold text-slate-500">{guest.email}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-rose-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-black text-rose-700">
            <Trash2 size={18} />
            Manutencao
          </div>
          <p className="mb-4 text-sm font-semibold text-slate-600">
            Apaga convidados, fotos Base64 e logs do banco local.
          </p>
          <button
            type="button"
            onClick={resetAllData}
            disabled={resetting}
            className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-md bg-rose-600 px-4 py-2 font-black text-white hover:bg-rose-700 disabled:cursor-wait disabled:opacity-70"
          >
            <Trash2 size={18} />
            {resetting ? 'Resetando...' : 'Resetar todas as bases'}
          </button>
          {resetStatus && <p className="mt-3 rounded-md bg-rose-50 p-3 text-sm font-bold text-rose-700">{resetStatus}</p>}
        </div>
      </aside>
    </section>
  );
}

function CameraOptions({ cameraDevices, onLiveCamera, onNativeCamera, compact = false }) {
  const buttonClass = compact
    ? 'inline-flex min-h-10 items-center justify-center gap-2 rounded-md border border-slate-300 px-3 py-2 font-black text-slate-800 hover:bg-slate-100'
    : 'inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-white/30 px-4 py-2 font-black text-white hover:bg-white/10';
  const primaryClass = compact
    ? 'inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-emerald-600 px-3 py-2 font-black text-white hover:bg-emerald-700'
    : 'inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-white px-4 py-2 font-black text-slate-950 hover:bg-slate-100';

  return (
    <div className="grid gap-2">
      <div className="grid gap-2 sm:grid-cols-2">
        <button type="button" onClick={() => onLiveCamera('user', 'frontal')} className={primaryClass}>
          <Camera size={compact ? 16 : 18} />
          Camera frontal
        </button>
        <button type="button" onClick={() => onLiveCamera('environment', 'traseira')} className={buttonClass}>
          <Camera size={compact ? 16 : 18} />
          Camera traseira
        </button>
      </div>

      {cameraDevices.length > 0 && (
        <div className="grid gap-2">
          {cameraDevices.map((device) => (
            <button
              key={device.deviceId || device.label}
              type="button"
              onClick={() => onLiveCamera({ deviceId: { exact: device.deviceId } }, device.label)}
              className={buttonClass}
            >
              <Camera size={compact ? 16 : 18} />
              {device.label}
            </button>
          ))}
        </div>
      )}

      <div className="grid gap-2 sm:grid-cols-2">
        <button
          type="button"
          onClick={() => onNativeCamera('user')}
          className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-emerald-600 px-3 py-2 font-black text-white hover:bg-emerald-700"
        >
          <Camera size={compact ? 16 : 18} />
          Foto frontal
        </button>
        <button
          type="button"
          onClick={() => onNativeCamera('environment')}
          className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-emerald-700 px-3 py-2 font-black text-white hover:bg-emerald-800"
        >
          <Camera size={compact ? 16 : 18} />
          Foto traseira
        </button>
      </div>
    </div>
  );
}

function InfoRow({ label, value }) {
  return (
    <div>
      <span className="block text-xs font-black uppercase text-slate-500">{label}</span>
      <strong className="block overflow-wrap-anywhere text-base text-slate-950">{value}</strong>
    </div>
  );
}

function formatCpf(cpf) {
  const digits = String(cpf || '').replace(/\D/g, '');
  if (digits.length !== 11) return cpf || '';
  return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
}

function formatDistance(distance) {
  return Number(distance || 0).toFixed(3);
}

function cameraLabel(cameraRequest) {
  if (cameraRequest === 'environment') return 'traseira';
  if (cameraRequest === 'user') return 'frontal';
  return 'webcam';
}

function buildSecureCurrentUrl() {
  if (typeof window === 'undefined') return '';
  if (window.location.protocol === 'https:') return '';
  return `https://${window.location.host}${window.location.pathname}${window.location.search}`;
}

function baseStatusText(guestCount, faceCount) {
  if (guestCount === 0) return 'Base local vazia. Cadastre novos convidados.';
  if (faceCount === 0) return `${guestCount} convidado(s) na base, mas nenhum rosto valido foi extraido das fotos.`;
  return `${guestCount} convidado(s) na base. ${faceCount} rosto(s) valido(s) prontos para comparacao.`;
}

function guestBaseSignature(guestList) {
  return guestList
    .map((guest) => `${guest.id}:${guest.updatedAt || ''}:${guest.cpf || ''}`)
    .sort()
    .join('|');
}
