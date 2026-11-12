const raw = process.env.DOCS_BASE_PATH || '/';
if (!/^\/(?:[a-zA-Z0-9_-]+\/?)*$/.test(raw)) {
  throw new Error('DOCS_BASE_PATH must be an absolute URL path, such as /docs/.');
}
export const docsBase = raw === '/' ? '/' : `/${raw.split('/').filter(Boolean).join('/')}/`;
