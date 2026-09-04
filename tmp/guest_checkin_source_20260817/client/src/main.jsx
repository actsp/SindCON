import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import AppLayout from './components/AppLayout.jsx';
import CheckInPage from './pages/CheckInPage.jsx';
import GatePage from './pages/GatePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import { appMode } from './services/ports.js';
import './index.css';

const mode = appMode();
const routes = mode === 'portaria'
  ? (
      <>
        <Route index element={<GatePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/portaria/login" element={<Navigate to="/login" replace />} />
        <Route path="/portaria" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </>
    )
  : (
      <>
        <Route index element={<CheckInPage />} />
        <Route path="/portaria/login" element={<Navigate to="/" replace />} />
        <Route path="/portaria" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </>
    );

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          {routes}
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
