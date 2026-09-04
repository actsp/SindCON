import { useEffect, useRef, useState } from 'react';
import { Camera, CheckCircle2, RotateCcw, Send, Video } from 'lucide-react';

import { API_LABEL, api } from '../services/api.js';
import { captureFrame, imageFileToDataUrl, startCamera, stopStream } from '../utils/camera.js';

export default function CheckInPage() {
  const videoRef = useRef(null);
  const fileInputRef = useRef(null);
  const streamRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [photo, setPhoto] = useState('');
  const [form, setForm] = useState({ name: '', email: '', cpf: '' });
  const [status, setStatus] = useState('Pronto para cadastro');
  const [progress, setProgress] = useState({ active: false, percent: 0, label: '' });
  const [submitting, setSubmitting] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    startLiveCamera();

    return () => stopStream(streamRef.current);
  }, []);

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function startLiveCamera() {
    try {
      stopStream(streamRef.current);
      const mediaStream = await startCamera(videoRef.current);
      streamRef.current = mediaStream;
      setStream(mediaStream);
      setPhoto('');
      setStatus('Webcam ao vivo ativa. Clique em Capturar webcam.');
    } catch (error) {
      streamRef.current = null;
      setStream(null);
      setStatus(error.message || 'Webcam bloqueada. No smartphone, use Camera do celular.');
    }
  }

  function captureWebcamPhoto() {
    if (!stream || videoRef.current?.readyState < 2) {
      setStatus('Inicie ou permita a webcam antes de capturar.');
      return;
    }

    setPhoto(captureFrame(videoRef.current));
    setSaved(false);
    setStatus('Foto capturada pela webcam.');
  }

  function openNativeCamera() {
    fileInputRef.current?.click();
  }

  async function selectPhoto(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setStatus('Selecione uma imagem valida.');
      return;
    }

    try {
      setProgress({ active: true, percent: 20, label: 'Preparando foto...' });
      const compressedPhoto = await imageFileToDataUrl(file);
      setPhoto(compressedPhoto);
      setSaved(false);
      setStatus('Foto capturada pelo dispositivo.');
      setProgress({ active: false, percent: 0, label: '' });
    } catch (error) {
      setStatus(error.message || 'Nao foi possivel preparar a foto.');
      setProgress({ active: false, percent: 0, label: '' });
    } finally {
      event.target.value = '';
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (!photo) {
      setStatus('Tire uma foto antes de enviar.');
      return;
    }

    setSubmitting(true);
    setSaved(false);
    setStatus(`Conectando em ${API_LABEL}...`);
    setProgress({ active: true, percent: 8, label: 'Validando dados...' });

    try {
      setProgress({ active: true, percent: 18, label: 'Enviando cadastro...' });
      const response = await api.post(
        '/api/guests',
        { ...form, photo },
        {
          timeout: 30000,
          onUploadProgress: (event) => {
            if (!event.total) return;
            const uploadPercent = Math.round((event.loaded * 70) / event.total);
            setProgress({
              active: true,
              percent: Math.min(88, 18 + uploadPercent),
              label: 'Enviando foto e dados...',
            });
          },
        },
      );

      setProgress({ active: true, percent: 100, label: 'Cadastro salvo.' });
      setSaved(true);
      setStatus(`Cadastro salvo para ${response.data.guest.name}.`);
    } catch (error) {
      const message = error.response?.data?.error
        || (error.code === 'ECONNABORTED' ? 'Tempo esgotado ao salvar. Verifique a rede.' : error.message)
        || 'Falha ao salvar cadastro.';
      setStatus(`Erro: ${message}`);
      setProgress({ active: true, percent: 100, label: 'Falha no salvamento.' });
    } finally {
      setSubmitting(false);
      window.setTimeout(() => setProgress((current) => ({ ...current, active: false })), 1400);
    }
  }

  return (
    <section className="mx-auto grid max-w-6xl items-start gap-5 px-4 py-5 lg:grid-cols-[1fr_420px]">
      <div className="self-start overflow-hidden rounded-lg border border-slate-200 bg-slate-950">
        {photo ? (
          <img className="aspect-video w-full object-cover" src={photo} alt="Foto capturada" />
        ) : (
          <div className="relative">
            <video ref={videoRef} className="aspect-video w-full object-cover" playsInline muted />
            {!stream && (
              <div className="absolute inset-0 grid place-content-center bg-slate-950 px-6 text-center text-white">
                <strong>Camera ao vivo indisponivel</strong>
                <span className="mt-2 text-sm text-slate-300">Clique em Iniciar webcam no notebook ou use Camera do celular.</span>
              </div>
            )}
          </div>
        )}
      </div>

      <form onSubmit={submit} className="grid content-start gap-4 rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <p className="text-xs font-black uppercase text-emerald-600">Link publico</p>
          <h1 className="text-2xl font-black text-slate-950">Cadastro do convidado</h1>
        </div>

        <Field label="Nome" name="name" value={form.name} onChange={updateField} />
        <Field label="Email" name="email" type="email" value={form.email} onChange={updateField} />
        <Field label="CPF" name="cpf" value={form.cpf} onChange={updateField} placeholder="000.000.000-00" />

        <div className="grid gap-3 sm:grid-cols-2">
          <input
            ref={fileInputRef}
            className="hidden"
            type="file"
            accept="image/*"
            capture="user"
            onChange={selectPhoto}
          />
          <button type="button" onClick={startLiveCamera} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-slate-300 px-4 py-2 font-bold text-slate-800">
            <Video size={18} />
            Iniciar webcam
          </button>
          <button type="button" onClick={captureWebcamPhoto} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-slate-900 px-4 py-2 font-bold text-white">
            <Camera size={18} />
            Capturar webcam
          </button>
          <button type="button" onClick={openNativeCamera} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-slate-700 px-4 py-2 font-bold text-white">
            <Camera size={18} />
            Camera do celular
          </button>
          <button type="button" onClick={() => setPhoto('')} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-slate-300 px-4 py-2 font-bold text-slate-800">
            <RotateCcw size={18} />
            Refazer
          </button>
        </div>

        <button disabled={submitting} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-md bg-emerald-600 px-4 py-2 font-black text-white hover:bg-emerald-700 disabled:cursor-wait disabled:opacity-70">
          {saved ? <CheckCircle2 size={19} /> : <Send size={19} />}
          {submitting ? 'Salvando...' : 'Salvar check-in'}
        </button>

        {progress.active && (
          <div className="grid gap-2 rounded-md bg-slate-100 p-3">
            <div className="flex items-center justify-between text-sm font-bold text-slate-700">
              <span>{progress.label}</span>
              <span>{progress.percent}%</span>
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-slate-300">
              <div
                className={`h-full rounded-full transition-all duration-300 ${saved ? 'bg-emerald-600' : 'bg-slate-900'}`}
                style={{ width: `${progress.percent}%` }}
              />
            </div>
          </div>
        )}

        <p className="rounded-md bg-slate-100 p-3 text-sm font-semibold text-slate-700">{status}</p>
        <p className="text-xs font-semibold text-slate-500">API: {API_LABEL}</p>
      </form>
    </section>
  );
}

function Field({ label, ...props }) {
  return (
    <label className="grid gap-1 text-sm font-bold text-slate-700">
      {label}
      <input className="min-h-11 rounded-md border border-slate-300 px-3 text-base font-semibold outline-none focus:border-emerald-500" required {...props} />
    </label>
  );
}
