import { readdir, readFile, stat } from 'node:fs/promises';
import { dirname, resolve, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { docsBase } from './docs-base.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../dist');
async function walk(path) {
  const entries = await readdir(path, { withFileTypes: true });
  const files = await Promise.all(entries.map(entry => entry.isDirectory() ? walk(resolve(path, entry.name)) : [resolve(path, entry.name)]));
  return files.flat();
}
const decode = value => value.replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'");
const files = (await walk(root)).filter(path => extname(path) === '.html');
const html = new Map(await Promise.all(files.map(async path => [path, await readFile(path, 'utf8')])));
const errors = [];
for (const [file, content] of html) {
  const pathname = docsBase + file.slice(root.length + 1).replace(/index\.html$/, '');
  for (const [, raw] of content.matchAll(/\b(?:href|src)="([^"]+)"/g)) {
    const value = decode(raw);
    if (/^(?:https?:|mailto:|tel:|data:|javascript:|\/\/)/.test(value)) continue;
    const url = new URL(value, `https://docs.invalid${pathname}`);
    const pathnameInBuild = decodeURIComponent(url.pathname).slice(docsBase.length - 1);
    if (docsBase !== '/' && !url.pathname.startsWith(docsBase)) {
      errors.push(`${file.slice(root.length)} → ${value} (outside documentation base)`);
      continue;
    }
    let target = resolve(root, '.' + pathnameInBuild);
    try {
      if ((await stat(target)).isDirectory()) target = resolve(target, 'index.html');
      await stat(target);
      if (url.hash && extname(target) === '.html') {
        const id = decodeURIComponent(url.hash.slice(1));
        const destination = html.get(target) || await readFile(target, 'utf8');
        const ids = [...destination.matchAll(/\bid="([^"]+)"/g)].map(match => decode(match[1]));
        if (id && !ids.includes(id)) throw new Error(`missing anchor #${id}`);
      }
    } catch (error) {
      errors.push(`${file.slice(root.length)} → ${value} (${error.code || error.message})`);
    }
  }
}
if (errors.length) {
  console.error('Broken local links/assets:\n' + errors.slice(0, 30).join('\n'));
  process.exit(1);
}
console.log(`Checked local links, assets, and anchors across ${files.length} HTML pages.`);
