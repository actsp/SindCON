import dotenv from 'dotenv';

dotenv.config();

export const config = {
  port: Number(process.env.PORT || 4000),
  corsOrigins: (process.env.CORS_ORIGIN || 'http://127.0.0.1:5173,http://localhost:5173')
    .split(',')
    .map((origin) => origin.trim()),
  adminPassword: process.env.ADMIN_PASSWORD || 'admin123',
  authToken: process.env.AUTH_TOKEN || 'local-dev-token',
  maxPhotoChars: Number(process.env.MAX_PHOTO_CHARS || 3_000_000),
};
