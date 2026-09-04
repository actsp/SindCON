import { ShieldCheck, UserPlus } from 'lucide-react';
import { Outlet } from 'react-router-dom';

import { appMode, cadastroUrl, portariaUrl } from '../services/ports.js';

export default function AppLayout() {
  const mode = appMode();

  return (
    <main className="min-h-screen">
      <header className="border-b border-slate-200 bg-white/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <a href={mode === 'portaria' ? portariaUrl('/') : cadastroUrl('/')} className="text-lg font-black text-slate-950">
            Guest Check-in
          </a>
          <nav className="flex gap-2">
            <a className="inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm font-bold text-slate-700 hover:bg-slate-100" href={cadastroUrl('/')}>
              <UserPlus size={17} />
              Cadastro
            </a>
            <a className="inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm font-bold text-slate-700 hover:bg-slate-100" href={portariaUrl('/')}>
              <ShieldCheck size={17} />
              Portaria
            </a>
          </nav>
        </div>
      </header>
      <Outlet />
    </main>
  );
}
