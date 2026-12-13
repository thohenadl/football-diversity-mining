// Lokaler Server fürs Dashboard: liest data/football.db nur lesend und liefert die Views als JSON.
// Startet den Browser und beendet sich selbst, sobald kein Tab mehr offen ist (SSE-Verbindung, 10 s Karenz).
//   node server.mjs [--no-open] [--port N]
import { createServer } from "node:http";
import { DatabaseSync } from "node:sqlite";
import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const DB = resolve(process.env.FDM_DB ?? join(HERE, "..", "data", "football.db"));
const DIST = join(HERE, "dist");
const args = process.argv.slice(2);
const OPEN = !args.includes("--no-open");
const PORT = args.includes("--port") ? Number(args[args.indexOf("--port") + 1]) : 0;
const GRACE_MS = 10_000;     // Karenz nach dem Schließen des letzten Tabs (überbrückt Neuladen)
const FIRST_TAB_MS = 120_000; // so lange wartet der Server beim Start auf den ersten Tab

function newestMtime(path) {
  const st = statSync(path);
  if (!st.isDirectory()) return st.mtimeMs;
  return Math.max(0, ...readdirSync(path).map((f) => newestMtime(join(path, f))));
}

// Bauen, wenn dist fehlt oder älter als die Quellen ist
const sources = [join(HERE, "src"), join(HERE, "index.html")];
if (!existsSync(join(DIST, "index.html")) || Math.max(...sources.map(newestMtime)) > newestMtime(DIST)) {
  console.log("Baue das Dashboard …");
  const r = spawnSync("npx", ["vite", "build", "--logLevel", "warn"], { cwd: HERE, stdio: "inherit" });
  if (r.status !== 0) process.exit(r.status ?? 1);
}
if (!existsSync(DB)) {
  console.error(`Datenbank nicht gefunden: ${DB}`);
  process.exit(1);
}

function query(sql) {
  // Je Anfrage frisch öffnen: so sieht das Dashboard nach load.py ohne Neustart die neuen Daten.
  const db = new DatabaseSync(DB, { readOnly: true });
  try {
    return db.prepare(sql).all();
  } finally {
    db.close();
  }
}

const API = {
  "/api/facts": "SELECT * FROM v_squad_diversity",
  "/api/table": "SELECT * FROM v_league_table ORDER BY season, league, league_rank",
};
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };

const tabs = new Set();
let exitTimer = setTimeout(() => shutdown("Kein Browser-Tab verbunden."), FIRST_TAB_MS);

function shutdown(reason) {
  console.log(`${reason} Dashboard beendet.`);
  process.exit(0);
}

const server = createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");
  try {
    if (url.pathname === "/api/alive") {
      res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
      res.write(": verbunden\n\n");
      tabs.add(res);
      clearTimeout(exitTimer);
      const ping = setInterval(() => res.write(": ping\n\n"), 25_000);
      req.on("close", () => {
        clearInterval(ping);
        tabs.delete(res);
        if (tabs.size === 0) exitTimer = setTimeout(() => shutdown("Letzter Tab geschlossen."), GRACE_MS);
      });
      return;
    }
    if (API[url.pathname]) {
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify(query(API[url.pathname])));
      return;
    }
    let file = normalize(join(DIST, url.pathname === "/" ? "index.html" : url.pathname));
    if (!file.startsWith(DIST) || !existsSync(file) || statSync(file).isDirectory()) file = join(DIST, "index.html");
    res.writeHead(200, { "Content-Type": TYPES[extname(file)] ?? "application/octet-stream" });
    res.end(readFileSync(file));
  } catch (err) {
    console.error(err);
    res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
    res.end(String(err));
  }
});

server.listen(PORT, "127.0.0.1", () => {
  const url = `http://127.0.0.1:${server.address().port}/`;
  console.log(`Dashboard läuft: ${url}  (beendet sich nach dem Schließen des Tabs, sonst Strg+C)`);
  if (OPEN) {
    const cmd = process.platform === "darwin" ? "open" : process.platform === "win32" ? "explorer" : "xdg-open";
    spawn(cmd, [url], { stdio: "ignore", detached: true }).unref();
  }
});
process.on("SIGINT", () => shutdown("Strg+C."));
