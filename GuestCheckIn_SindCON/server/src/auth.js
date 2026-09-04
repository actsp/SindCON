import { config } from './config.js';

export function requireAuth(req, res, next) {
  const header = req.get('authorization') || '';
  const token = header.replace(/^Bearer\s+/i, '');

  if (token !== config.authToken) {
    return res.status(401).json({ error: 'Acesso nao autorizado.' });
  }

  return next();
}
