import { readdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { docsBase } from './docs-base.mjs';

// Authored guides stay portable: root-relative Markdown/MDX links are rebased
// only in the generated HTML. Astro handles its own assets and runtime base.
async function visit(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = resolve(directory, entry.name);
    if (entry.isDirectory()) await visit(path);
    else if (entry.name.endsWith('.html')) {
      const source = await readFile(path, 'utf8');
      const output = source.replace(/\b(href|src|action)="(\/(?!\/)[^"]*)"/g, (match, attribute, value) => {
        if (value === docsBase.slice(0, -1) || value.startsWith(docsBase)) return match;
        return `${attribute}="${docsBase}${value.slice(1)}"`;
      });
      if (source !== output) await writeFile(path, output);
    }
  }
}
if (docsBase !== '/') await visit(resolve(dirname(fileURLToPath(import.meta.url)), '../dist'));
