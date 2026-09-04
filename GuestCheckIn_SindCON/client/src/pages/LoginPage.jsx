import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LockKeyhole } from 'lucide-react';

import { api, saveToken } from '../services/api.js';

export default function LoginPage() {
  const navigate = useNavigate();
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  async function submit(event) {
    event.preventDefault();
    setError('');
    try {
      const response = await api.post('/api/auth/login', { password });
      saveToken(response.data.token);
      navigate('/');
    } catch {
      setError('Senha invalida.');
    }
  }

  return (
    <section className="mx-auto grid max-w-md gap-4 px-4 py-10">
      <form onSubmit={submit} className="grid gap-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <p className="text-xs font-black uppercase text-emerald-600">Acesso restrito</p>
          <h1 className="text-2xl font-black">Portaria</h1>
        </div>
        <label className="grid gap-1 text-sm font-bold text-slate-700">
          Senha
          <input className="min-h-11 rounded-md border border-slate-300 px-3 text-base" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
        </label>
        <button className="inline-flex min-h-12 items-center justify-center gap-2 rounded-md bg-slate-950 px-4 font-black text-white">
          <LockKeyhole size={18} />
          Entrar
        </button>
        {error && <p className="rounded-md bg-rose-50 p-3 text-sm font-bold text-rose-700">{error}</p>}
      </form>
    </section>
  );
}
