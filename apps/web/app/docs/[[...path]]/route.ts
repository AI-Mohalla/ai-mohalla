import { readFile } from "node:fs/promises";
import { resolve, sep, extname } from "node:path";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const root = resolve(process.cwd(), "public/docs");

export async function GET(_request: Request, context: { params: Promise<{ path?: string[] }> }) {
  const parts = (await context.params).path || [];
  if (parts.some(part => part === "." || part === ".." || /[\\/\0]/.test(part))) {
    return new Response("Not found", { status: 404 });
  }
  const relative = parts.join("/");
  const file = resolve(root, relative, "index.html");
  if (!file.startsWith(root + sep) || extname(relative)) return new Response("Not found", { status: 404 });
  try {
    return new Response(await readFile(file, "utf8"), { headers: { "Content-Type": "text/html; charset=utf-8" } });
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    try {
      return new Response(await readFile(resolve(root, "404.html"), "utf8"), { status: 404, headers: { "Content-Type": "text/html; charset=utf-8" } });
    } catch {
      return new Response("Documentation unavailable. Start or build the web app to prepare it.", { status: 404 });
    }
  }
}
