import cors from 'cors';
import express from 'express';
import helmet from 'helmet';
import morgan from 'morgan';
import { v4 as uuid } from 'uuid';

import { requireAuth } from './auth.js';
import { config } from './config.js';
import { getDbPath, readDb, resetDb, writeDb } from './db.js';
import { guestSchema, normalizeCpf } from './validators.js';

export function createApp() {
  const app = express();

  app.use(helmet({ crossOriginResourcePolicy: false }));
  app.use(cors({ origin: isAllowedOrigin }));
  app.use(express.json({ limit: '6mb' }));
  app.use(morgan('dev'));

  app.get('/api/health', (_req, res) => {
    res.json({ ok: true });
  });

  app.get('/api/status', async (_req, res, next) => {
    try {
      const db = await readDb();
      res.json({
        ok: true,
        database: {
          type: 'local-json',
          path: getDbPath(),
          guestCount: db.guests.length,
          accessLogCount: db.accessLogs.length,
        },
      });
    } catch (error) {
      next(error);
    }
  });

  app.post('/api/auth/login', (req, res) => {
    if (req.body?.password !== config.adminPassword) {
      return res.status(401).json({ error: 'Senha invalida.' });
    }

    return res.json({ token: config.authToken });
  });

  app.post('/api/guests', async (req, res, next) => {
    try {
      const payload = guestSchema.parse(req.body);
      if (payload.photo.length > config.maxPhotoChars) {
        return res.status(413).json({ error: 'Foto muito grande.' });
      }

      const db = await readDb();
      const cpf = normalizeCpf(payload.cpf);
      const existingIndex = db.guests.findIndex((guest) => guest.cpf === cpf);
      const now = new Date().toISOString();
      const guest = {
        id: existingIndex >= 0 ? db.guests[existingIndex].id : uuid(),
        name: payload.name,
        email: payload.email,
        cpf,
        photo: payload.photo,
        updatedAt: now,
        createdAt: existingIndex >= 0 ? db.guests[existingIndex].createdAt : now,
      };

      if (existingIndex >= 0) db.guests[existingIndex] = guest;
      else db.guests.push(guest);

      await writeDb(db);
      return res.status(existingIndex >= 0 ? 200 : 201).json({ guest: publicGuest(guest) });
    } catch (error) {
      return next(error);
    }
  });

  app.get('/api/guests', requireAuth, async (_req, res, next) => {
    try {
      const db = await readDb();
      res.json({ guests: db.guests.map(publicGuest) });
    } catch (error) {
      next(error);
    }
  });

  app.post('/api/access-logs', requireAuth, async (req, res, next) => {
    try {
      const db = await readDb();
      const log = {
        id: uuid(),
        guestId: req.body?.guestId || null,
        status: req.body?.status === 'allowed' ? 'allowed' : 'not_found',
        confidence: Number(req.body?.confidence || 0),
        createdAt: new Date().toISOString(),
      };
      db.accessLogs.unshift(log);
      db.accessLogs = db.accessLogs.slice(0, 200);
      await writeDb(db);
      res.status(201).json({ log });
    } catch (error) {
      next(error);
    }
  });

  app.post('/api/admin/reset', requireAuth, async (_req, res, next) => {
    try {
      await resetDb();
      return res.json({
        ok: true,
        message: 'Todas as bases locais foram resetadas.',
        resetAt: new Date().toISOString(),
      });
    } catch (error) {
      return next(error);
    }
  });

  app.use((error, _req, res, _next) => {
    if (error?.issues) {
      return res.status(400).json({ error: 'Dados invalidos.', details: error.issues });
    }
    console.error(error);
    return res.status(500).json({ error: 'Erro interno.' });
  });

  return app;
}

function isAllowedOrigin(origin, callback) {
  if (!origin) return callback(null, true);
  if (config.corsOrigins.includes(origin)) return callback(null, true);

  try {
    const { hostname } = new URL(origin);
    if (hostname === 'localhost' || hostname === '127.0.0.1' || /^192\.168\./.test(hostname)) {
      return callback(null, true);
    }
  } catch {
    return callback(null, false);
  }

  return callback(null, false);
}

function publicGuest(guest) {
  return {
    id: guest.id,
    name: guest.name,
    email: guest.email,
    cpf: guest.cpf,
    photo: guest.photo,
    createdAt: guest.createdAt,
    updatedAt: guest.updatedAt,
  };
}
