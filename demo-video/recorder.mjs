// Local voiceover recorder: `node demo-video/recorder.mjs`, then open http://localhost:8790
// Takes are saved to demo-video/.voiceover/<line id>.webm with their lengths in takes.json.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const dir = path.dirname(fileURLToPath(import.meta.url));
const out = path.join(dir, ".voiceover");
const takesFile = path.join(out, "takes.json");
fs.mkdirSync(out, { recursive: true });

const lines = () => JSON.parse(fs.readFileSync(path.join(dir, "lines.json"), "utf8"));
const takes = () => (fs.existsSync(takesFile) ? JSON.parse(fs.readFileSync(takesFile, "utf8")) : {});

http.createServer((req, res) => {
  const send = (code, body, type = "application/json") => { res.writeHead(code, { "content-type": type }); res.end(body); };
  const url = new URL(req.url, "http://localhost");
  const id = url.pathname.split("/")[2];
  const known = id && lines().some((l) => l.id === id);  // only ids from lines.json become file names

  if (req.method === "GET" && url.pathname === "/") return send(200, fs.readFileSync(path.join(dir, "recorder.html")), "text/html; charset=utf-8");
  if (req.method === "GET" && url.pathname === "/state") return send(200, JSON.stringify({ lines: lines(), takes: takes() }));
  if (req.method === "GET" && url.pathname.startsWith("/audio/") && known && fs.existsSync(path.join(out, `${id}.webm`)))
    return send(200, fs.readFileSync(path.join(out, `${id}.webm`)), "audio/webm");
  if (req.method === "PUT" && url.pathname.startsWith("/take/") && known) {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      fs.writeFileSync(path.join(out, `${id}.webm`), Buffer.concat(chunks));
      const all = takes();
      all[id] = { file: `${id}.webm`, ms: Number(url.searchParams.get("ms")) || 0, at: new Date().toISOString() };
      fs.writeFileSync(takesFile, JSON.stringify(all, null, 2));
      send(200, "{}");
    });
    return;
  }
  send(404, '{"error":"not found"}');
}).listen(8790, "127.0.0.1", () => console.log("Voiceover recorder: http://localhost:8790  (Ctrl+C to stop)"));
