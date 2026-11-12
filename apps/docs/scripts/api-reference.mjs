import { existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const docsRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const apiRoot = resolve(docsRoot, '../api');
const python = process.env.MOHALLA_PYTHON || resolve(apiRoot, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
if (!existsSync(python)) {
  console.error('Backend Python not found. Run `uv sync --locked --group dev` in apps/api, or set MOHALLA_PYTHON to an absolute Python executable path.');
  process.exit(1);
}
const result = spawnSync(python, [resolve(docsRoot, 'scripts/generate_api_reference.py'), ...process.argv.slice(2)], {
  cwd: apiRoot,
  stdio: 'inherit',
  env: { ...process.env, DATABASE_URL: 'sqlite+pysqlite:///:memory:', OPENAI_API_KEY: '', APP_ENV: 'development', PROVIDER_MODE: 'mock' },
});
if (result.error) console.error(result.error.message);
process.exit(result.status ?? 1);
