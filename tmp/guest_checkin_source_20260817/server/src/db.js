import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dbPath = path.resolve(__dirname, '..', 'data', 'db.json');

const emptyDb = { guests: [], accessLogs: [] };

export async function readDb() {
  try {
    const raw = await fs.readFile(dbPath, 'utf-8');
    return JSON.parse(raw);
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    await writeDb(emptyDb);
    return structuredClone(emptyDb);
  }
}

export async function writeDb(db) {
  await fs.mkdir(path.dirname(dbPath), { recursive: true });
  await fs.writeFile(dbPath, JSON.stringify(db, null, 2), 'utf-8');
}

export async function resetDb() {
  await writeDb(structuredClone(emptyDb));
}

export function getDbPath() {
  return dbPath;
}
