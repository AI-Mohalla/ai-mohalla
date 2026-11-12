import { spawn } from 'node:child_process';
import { cp, mkdir, rename, rm, mkdtemp } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const webRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const docsRoot = resolve(webRoot, '../docs');
const pnpm = process.platform === 'win32' ? 'pnpm.cmd' : 'pnpm';
let child;
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => child?.kill(signal));
function run(command, args, cwd, env = process.env) {
  return new Promise((accept, reject) => {
    child = spawn(command, args, { cwd, env, stdio: 'inherit' });
    child.once('error', reject);
    child.once('exit', (code, signal) => code === 0 ? accept() : reject(new Error(`${command} exited ${signal || code}`)));
  });
}
try {
  console.log('Preparing documentation at /docs…');
  await run(pnpm, ['build'], docsRoot, { ...process.env, DOCS_BASE_PATH: '/docs/', PUBLIC_DOCS_URL: process.env.PUBLIC_DOCS_URL || 'http://localhost:3000' });
  const publicRoot = resolve(webRoot, 'public');
  await mkdir(publicRoot, { recursive: true });
  const staging = await mkdtemp(resolve(publicRoot, '.docs-stage-'));
  try {
    await cp(resolve(docsRoot, 'dist'), staging, { recursive: true });
    await rm(resolve(publicRoot, 'docs'), { recursive: true, force: true });
    await rename(staging, resolve(publicRoot, 'docs'));
  } finally {
    await rm(staging, { recursive: true, force: true });
  }
  const require = createRequire(resolve(webRoot, 'package.json'));
  await run(process.execPath, [require.resolve('next/dist/bin/next'), ...process.argv.slice(2)], webRoot);
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
