const CADASTRO_PORT = '5000';
const PORTARIA_PORT = '5051';
const API_PORT = '4000';

export function appMode() {
  if (typeof window === 'undefined') return 'cadastro';
  return window.location.port === PORTARIA_PORT ? 'portaria' : 'cadastro';
}

export function moduleUrl(port, path = '/') {
  if (typeof window === 'undefined') return `http://127.0.0.1:${port}${path}`;
  return `${window.location.protocol}//${window.location.hostname}:${port}${path}`;
}

export function cadastroUrl(path = '/') {
  return moduleUrl(CADASTRO_PORT, path);
}

export function portariaUrl(path = '/') {
  if (typeof window === 'undefined') return `http://127.0.0.1:${PORTARIA_PORT}${path}`;
  const protocol = shouldPreferHttpsForPortaria() ? 'https:' : window.location.protocol;
  return `${protocol}//${window.location.hostname}:${PORTARIA_PORT}${path}`;
}

export function localPortariaUrl(path = '/') {
  if (typeof window === 'undefined') return `http://127.0.0.1:${PORTARIA_PORT}${path}`;
  return `${window.location.protocol}//127.0.0.1:${PORTARIA_PORT}${path}`;
}

export function apiUrl() {
  return moduleUrl(API_PORT, '');
}

function shouldPreferHttpsForPortaria() {
  if (typeof window === 'undefined') return false;
  const hostname = window.location.hostname;
  const isLocalhost = hostname === 'localhost' || hostname === '127.0.0.1';
  const isPrivateNetwork = /^192\.168\./.test(hostname) || /^10\./.test(hostname) || /^172\.(1[6-9]|2\d|3[0-1])\./.test(hostname);
  return !isLocalhost && isPrivateNetwork;
}
