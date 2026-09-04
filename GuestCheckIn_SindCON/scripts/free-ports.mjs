import { execFile } from 'node:child_process';
import os from 'node:os';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);
const ports = [4000, 5000, 5051];

async function main() {
  if (os.platform() === 'win32') {
    await freeWindowsPorts();
    return;
  }

  await freeUnixPorts();
}

async function freeWindowsPorts() {
  const killed = new Set();

  for (const port of ports) {
    const { stdout } = await execFileAsync('cmd.exe', ['/c', `netstat -ano | findstr :${port}`]).catch(() => ({ stdout: '' }));
    const pids = stdout
      .split(/\r?\n/)
      .map((line) => line.trim().split(/\s+/))
      .filter((parts) => parts.length >= 5 && parts[1]?.endsWith(`:${port}`) && parts[3] === 'LISTENING')
      .map((parts) => parts[4])
      .filter(Boolean);

    for (const pid of pids) {
      if (killed.has(pid)) continue;
      killed.add(pid);
      await execFileAsync('cmd.exe', ['/c', `taskkill /PID ${pid} /F /T`]).catch(() => undefined);
      console.log(`Porta ${port} liberada (PID ${pid}).`);
    }
  }
}

async function freeUnixPorts() {
  for (const port of ports) {
    const { stdout } = await execFileAsync('sh', ['-c', `lsof -ti tcp:${port}`]).catch(() => ({ stdout: '' }));
    const pids = stdout.split(/\s+/).filter(Boolean);
    for (const pid of pids) {
      await execFileAsync('kill', ['-9', pid]).catch(() => undefined);
      console.log(`Porta ${port} liberada (PID ${pid}).`);
    }
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
