// Standalone host for the badger/home "Badge Simulator canvas" page, for editors
// other than the GitHub Copilot app. Serves badge/apps/<app> with live reload.
//
//   node tools/badge_simulator/serve.mjs [app] [--port 8765]
//   then open http://127.0.0.1:8765/ in Chromium.
//
// The page (web/) and the MicroPython WASM runtime are fetched from upstream at
// pinned revisions and cached in ~/.cache/badge-simulator. Both are MIT licensed
// (badger/home, badger/badger.github.io). Protocol mirrors upstream
// .github/extensions/badge-simulator/extension.mjs.
//
// Control endpoints (loopback only), for scripted checks:
//   POST /ctl/press      {"button":"select","ms":120}   up/down/left/right/select/back/menu/home
//   POST /ctl/rotate     {"upside_down":true}   omit to toggle
//   POST /ctl/reload
//   GET  /ctl/screenshot -> image/png of the badge screen
//   GET  /ctl/log        -> recent simulator output (print() and tracebacks)
//   GET  /ctl/deploy     -> status of the last Deploy; POST starts one
//
// The page's Deploy button copies the app to a USB-connected badge: disk mode
// (automatic with serial access, otherwise open the Mass Storage app), copy with
// backup, verify with diff, unmount, then reset (or ask for RESET once).
import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, watch, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const HOME_REV = "c095061d3483a2504a67a1f37ed4d7ee71edad5a";   // badger/home
const RUNTIME_REV = "2da92a8a89afd551261e7ae7eff8397f7237e093"; // badger/badger.github.io
const pageBase = `https://raw.githubusercontent.com/badger/home/${HOME_REV}/.github/extensions/badge-simulator/web/`;
const runtimeBase = `https://raw.githubusercontent.com/badger/badger.github.io/${RUNTIME_REV}/public/simulator/`;
const cacheRoot = join(process.env.XDG_CACHE_HOME || join(homedir(), ".cache"), "badge-simulator");

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const appsDir = join(repoRoot, "badge", "apps");
const args = process.argv.slice(2);
const portFlag = args.indexOf("--port");
const port = portFlag >= 0 ? Number(args[portFlag + 1]) : 8765;
let app = args.find((a, i) => !a.startsWith("--") && args[i - 1] !== "--port") || null;

const mime = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".wasm": "application/wasm",
    ".glb": "model/gltf-binary", ".png": "image/png", ".txt": "text/plain; charset=utf-8",
};
const buttonBits = { down: 1, up: 2, select: 4, right: 8, left: 16, home: 32, back: 8192, menu: 16384 };
const ignored = (n) => n === ".DS_Store" || n === "__pycache__" || n.endsWith(".pyc") || n.startsWith(".#");

const clients = new Set();
const screenshots = new Map();
let revision = 0;
let log = [];

const listApps = () => readdirSync(appsDir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && existsSync(join(appsDir, d.name, "__init__.py")))
    .map((d) => d.name).sort();
function appFiles(dir, base = dir, out = []) {
    for (const e of readdirSync(dir, { withFileTypes: true })) {
        if (ignored(e.name)) continue;
        const full = join(dir, e.name);
        if (e.isDirectory()) appFiles(full, base, out);
        else if (e.isFile()) out.push({ path: relative(base, full).split(sep).join("/"), data: readFileSync(full).toString("base64") });
    }
    return out;
}
const broadcast = (event) => { const d = `data: ${JSON.stringify(event)}\n\n`; for (const c of clients) c.write(d); };
const json = (res, status, body) => { res.writeHead(status, { "Content-Type": mime[".json"], "Cache-Control": "no-store" }); res.end(JSON.stringify(body)); };
const readBody = (req) => new Promise((ok, fail) => {
    const chunks = []; req.on("data", (c) => chunks.push(c));
    req.on("end", () => { try { ok(chunks.length ? JSON.parse(Buffer.concat(chunks).toString("utf8")) : {}); } catch (e) { fail(e); } });
    req.on("error", fail);
});

const inflight = new Map();
async function cached(kind, base, rel) {
    const dir = join(cacheRoot, kind);
    const file = resolve(dir, rel);
    if (!file.startsWith(dir + sep)) throw Object.assign(new Error("Bad path"), { status: 400 });
    if (existsSync(file)) return readFileSync(file);
    const key = kind + "/" + rel;
    if (!inflight.has(key)) inflight.set(key, (async () => {
        const r = await fetch(base + rel.split("/").map(encodeURIComponent).join("/"));
        if (!r.ok) throw Object.assign(new Error(`${r.status} fetching ${rel}`), { status: r.status });
        const bytes = Buffer.from(await r.arrayBuffer());
        mkdirSync(dirname(file), { recursive: true });
        writeFileSync(file + ".tmp", bytes); renameSync(file + ".tmp", file);
        return bytes;
    })().finally(() => inflight.delete(key)));
    return inflight.get(key);
}

let watcher = null, timer = null;
function selectApp(name) {
    if (name && !listApps().includes(name)) throw Object.assign(new Error(`Unknown app "${name}"`), { status: 400 });
    app = name || null; revision++; log = [];
    watcher?.close(); watcher = null;
    if (app) {
        watcher = watch(join(appsDir, app), { recursive: true }, (_t, n) => {
            if (n && String(n).split(/[\\/]/).some(ignored)) return;
            clearTimeout(timer);
            timer = setTimeout(() => { revision++; console.log(`[serve] ${app} changed, reloading`); broadcast({ type: "reload", app, revision }); }, 300);
        });
    }
    broadcast({ type: "reload", app, revision });
}

// ---- Deploy button: copy the app to the badge over USB mass storage ----------
// Same steps as upstream's Copilot deploy prompt and hardware/USB_SERIAL.md:
// disk mode -> copy (with backup) -> verify -> unmount -> hard reset.
const skillScripts = join(repoRoot, ".kiro", "skills", "hyb26-skill", "scripts");
const SERIAL = "/dev/ttyACM0";
let deploying = false;
let deployStatus = { state: "idle", steps: [] };
const sh = (cmd, args, timeout = 120000) => new Promise((ok) =>
    execFile(cmd, args, { cwd: repoRoot, timeout }, (error, stdout, stderr) =>
        ok({ code: error ? (error.code ?? 1) : 0, out: `${stdout}${stderr}`.trim() })));
// The serial port is root:dialout. If this process predates the user joining
// dialout (e.g. before re-login), run serial commands through `sg dialout`.
let useSg = false;
const serialWritable = async () => {
    if ((await sh("test", ["-w", SERIAL])).code === 0) { useSg = false; return true; }
    useSg = (await sh("sg", ["dialout", "-c", `test -w ${SERIAL}`])).code === 0;
    return useSg;
};
const badgerMount = async () => (await sh("findmnt", ["-rn", "-o", "TARGET", "-S", "LABEL=BADGER"])).out.split("\n")[0] || "";
const sleepMs = (ms) => new Promise((r) => setTimeout(r, ms));
const quote = (s) => `'${String(s).replace(/'/g, "'\\''")}'`;
const mpremote = (args, timeout) => {
    const cmd = ["nix", "shell", "nixpkgs#mpremote", "-c", "mpremote", "connect", SERIAL, ...args];
    return useSg ? sh("sg", ["dialout", "-c", cmd.map(quote).join(" ")], timeout) : sh(cmd[0], cmd.slice(1), timeout);
};
function step(message, state = "running") {
    deployStatus.state = state;
    deployStatus.steps.push(message);
    console.log(`[deploy] ${message}`);
}
async function deploy(target) {
    deploying = true;
    deployStatus = { state: "running", app: target, steps: [] };
    // The USB-C publish bridge service (tools/nixos_lifelog/install_bridge_service.sh)
    // holds the serial port; pause it for the deploy and resume afterwards.
    const bridgeWasOn = (await sh("systemctl", ["--user", "is-active", "--quiet", "lifelog-bridge.path"])).code === 0;
    if (bridgeWasOn) {
        await sh("systemctl", ["--user", "stop", "lifelog-bridge.path", "lifelog-bridge.service"], 30000);
        step("Paused the USB-C publish bridge");
    }
    try {
        let mount = await badgerMount();
        if (!mount) {
            if (await serialWritable()) {
                step("Switching the badge to USB Disk Mode");
                await mpremote(["exec", "import powman; powman.reset_into_msc()"], 30000); // drops the port: expected
            } else {
                step("Waiting for USB Disk Mode (open the Mass Storage app on the badge)");
            }
            for (let i = 0; i < 60 && !mount; i++) {
                await sleepMs(1000);
                mount = await badgerMount();
                if (!mount && existsSync("/dev/disk/by-label/BADGER")) {
                    await sh("udisksctl", ["mount", "-b", "/dev/disk/by-label/BADGER"], 20000);
                    mount = await badgerMount();
                }
            }
            if (!mount) throw new Error("Badge not in USB Disk Mode. Open the Mass Storage app on the badge, then press Deploy again.");
        }
        step(`Copying ${target} to ${mount}`);
        const copy = await sh("nix", ["shell", "nixpkgs#python3", "-c", "python3", "-B", join(skillScripts, "deploy_app.py"),
            `badge/apps/${target}`, "--replace", "--write", "--mount", mount], 180000);
        if (copy.code !== 0) throw new Error(`Copy failed: ${copy.out.slice(-300)}`);
        const backup = (copy.out.match(/Backed up existing app to (.+)/) || [])[1];
        if (backup) step(`Previous copy kept at ${backup}`);
        await sh("sync", []);
        const diff = await sh("diff", ["-rq", "-x", "__pycache__", join(appsDir, target), join(mount, "apps", target)]);
        if (diff.code !== 0) throw new Error(`Badge copy differs from the repo: ${diff.out.slice(0, 300)}`);
        step("Verified: badge copy matches the repo");
        const unmount = await sh("udisksctl", ["unmount", "-b", "/dev/disk/by-label/BADGER"], 30000);
        if (unmount.code !== 0) throw new Error(`Unmount failed: ${unmount.out}`);
        // Disk mode re-enumerates the badge; give the serial port a moment to appear.
        for (let i = 0; i < 10 && !existsSync(SERIAL); i++) await sleepMs(500);
        if (await serialWritable()) {
            await mpremote(["reset"], 30000);
            step(`Deployed ${target}; badge restarted to the menu`, "done");
        } else {
            step(`Deployed ${target}. Press RESET once on the badge to leave disk mode (no serial access to reset it).`, "done");
        }
    } catch (error) {
        step(`Deploy failed: ${error.message}`, "error");
    } finally {
        if (bridgeWasOn) {
            await sleepMs(3000); // let the reset finish before the bridge reopens the port
            await sh("systemctl", ["--user", "start", "lifelog-bridge.path"], 30000);
            console.log("[deploy] Resumed the USB-C publish bridge");
        }
        deploying = false;
    }
}

const origin = `127.0.0.1:${port}`;
const server = createServer(async (req, res) => {
    const url = new URL(req.url, "http://localhost");
    const path = decodeURIComponent(url.pathname);
    try {
        if (req.headers.host !== origin) return json(res, 403, { error: "Forbidden" });
        if (req.headers.origin && req.headers.origin !== `http://${origin}`) return json(res, 403, { error: "Forbidden" });
        if (path.startsWith("/ctl/")) {
            if (req.headers.origin) return json(res, 403, { error: "Forbidden" });
            if (!clients.size) return json(res, 409, { error: "No browser connected. Open http://" + origin + "/" });
            if (path === "/ctl/press") {
                const body = await readBody(req);
                const bit = String(body.button ?? "").split("+").reduce((m, b) => m | (buttonBits[b.toLowerCase()] ?? NaN), 0);
                if (!bit) return json(res, 400, { error: "Unknown button. Use: " + Object.keys(buttonBits).join(", ") });
                broadcast({ type: "press", bit, ms: Math.max(30, Math.min(10000, Number(body.ms ?? 120))) });
                return json(res, 200, { ok: true });
            }
            if (path === "/ctl/rotate") {
                const body = await readBody(req);
                broadcast({ type: "rotate", value: typeof body.upside_down === "boolean" ? body.upside_down : undefined });
                return json(res, 200, { ok: true });
            }
            if (path === "/ctl/reload") { revision++; log = []; broadcast({ type: "reload", app, revision }); return json(res, 200, { ok: true }); }
            if (path === "/ctl/log") return json(res, 200, { app, lines: log.slice(-200) });
            if (path === "/ctl/deploy") {
                if (req.method === "POST") {
                    if (deploying) return json(res, 409, { error: "A deploy is already running" });
                    deploy(app);
                }
                return json(res, 200, deployStatus);
            }
            if (path === "/ctl/screenshot") {
                const id = Math.random().toString(36).slice(2);
                const dataUrl = await new Promise((ok, fail) => {
                    const t = setTimeout(() => { screenshots.delete(id); fail(new Error("Timed out (is the tab visible?)")); }, 5000);
                    screenshots.set(id, (v) => { clearTimeout(t); ok(v); });
                    broadcast({ type: "screenshot", id });
                });
                res.writeHead(200, { "Content-Type": "image/png", "Cache-Control": "no-store" });
                return res.end(Buffer.from(String(dataUrl).replace(/^data:image\/png;base64,/, ""), "base64"));
            }
            return json(res, 404, { error: "Not found" });
        }
        if (req.method === "POST" && req.headers["x-badge-simulator"] !== "1") return json(res, 403, { error: "Forbidden" });
        if (path === "/events") {
            res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-store", Connection: "keep-alive" });
            res.write(": connected\n\n"); clients.add(res);
            const ping = setInterval(() => res.write(": ping\n\n"), 25000);
            req.on("close", () => { clearInterval(ping); clients.delete(res); });
            return;
        }
        if (path === "/api/state") return json(res, 200, { apps: listApps(), app });
        if (path === "/api/app") {
            if (!app) { res.writeHead(204); return res.end(); }
            return json(res, 200, { app, revision, files: appFiles(join(appsDir, app)) });
        }
        if (req.method === "POST") {
            if (path === "/api/record-frame") { req.resume(); return json(res, 200, { ok: true }); }
            const body = await readBody(req);
            if (path === "/api/log") {
                for (const line of body.lines ?? []) { log.push(String(line)); console.log("[badge] " + line); }
                if (log.length > 2000) log = log.slice(-2000);
                return json(res, 200, { ok: true });
            }
            if (path === "/api/select") { selectApp(body.app); return json(res, 200, { ok: true }); }
            if (path === "/api/screenshot") { screenshots.get(body.id)?.(body.screen); screenshots.delete(body.id); return json(res, 200, { ok: true }); }
            if (path === "/api/deploy") {
                const target = body.app || app;
                if (!target || !listApps().includes(target)) return json(res, 400, { error: "No app selected" });
                if (deploying) return json(res, 409, { error: "A deploy is already running" });
                deploy(target);  // runs in the background; progress goes to the server log and /ctl/deploy
                return json(res, 200, { ok: true });
            }
            return json(res, 200, { ok: true }); // status, stats, record-done
        }
        if (path.startsWith("/simulator/")) {
            const rel = path.slice("/simulator/".length);
            const bytes = await cached("runtime-" + RUNTIME_REV, runtimeBase, rel);
            res.writeHead(200, { "Content-Type": mime[extname(rel)] ?? "application/octet-stream", "Cache-Control": "max-age=86400" });
            return res.end(bytes);
        }
        const rel = path === "/" ? "index.html" : path.slice(1);
        if (!["index.html", "simulator.js", "simulator.css"].includes(rel)) return json(res, 404, { error: "Not found" });
        const bytes = await cached("page-" + HOME_REV, pageBase, rel);
        res.writeHead(200, { "Content-Type": mime[extname(rel)], "Cache-Control": "no-store" });
        res.end(bytes);
    } catch (error) {
        if (!res.headersSent) json(res, error.status ?? 500, { error: error.message }); else res.end();
    }
});

if (app && !listApps().includes(app)) { console.error(`Unknown app "${app}". Apps: ${listApps().join(", ")}`); process.exit(1); }
selectApp(app);
server.listen(port, "127.0.0.1", () => console.log(`[serve] Badge simulator for ${app ?? "(choose an app)"} at http://${origin}/`));
