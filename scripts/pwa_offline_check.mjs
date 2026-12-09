/**
 * Verify service worker + offline fallback with Chrome DevTools Protocol.
 * Usage: node scripts/pwa_offline_check.mjs http://127.0.0.1:8767/
 */
import { spawn } from "node:child_process";
import { createConnection } from "node:net";
import { setTimeout as sleep } from "node:timers/promises";

const BASE = process.argv[2] || "http://127.0.0.1:8767/";
const CHROME =
  process.env.CHROME_PATH ||
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

function waitPort(port, ms = 15000) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const tryOnce = () => {
      const sock = createConnection({ host: "127.0.0.1", port }, () => {
        sock.end();
        resolve();
      });
      sock.on("error", () => {
        if (Date.now() - start > ms) reject(new Error("CDP port timeout"));
        else setTimeout(tryOnce, 200);
      });
    };
    tryOnce();
  });
}

async function cdp(wsUrl, method, params = {}) {
  const { default: WebSocket } = await import("ws");
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    const id = 1;
    ws.on("open", () => ws.send(JSON.stringify({ id, method, params })));
    ws.on("message", (raw) => {
      const msg = JSON.parse(String(raw));
      if (msg.id === id) {
        ws.close();
        if (msg.error) reject(new Error(JSON.stringify(msg.error)));
        else resolve(msg.result);
      }
    });
    ws.on("error", reject);
  });
}

async function main() {
  const port = 9229;
  const chrome = spawn(
    CHROME,
    [
      `--remote-debugging-port=${port}`,
      "--headless=new",
      "--no-sandbox",
      "--disable-gpu",
      "--user-data-dir=" + process.env.TEMP + "\\benq-lh-chrome",
      "about:blank",
    ],
    { stdio: "ignore" }
  );
  try {
    await waitPort(port);
    const ver = await fetch(`http://127.0.0.1:${port}/json/version`).then((r) => r.json());
    const browserWs = ver.webSocketDebuggerUrl;
    // Use puppeteer-less approach via /json/new
    const page = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(BASE)}`).then((r) =>
      r.json()
    );
    await sleep(2500);
    // Re-list pages
    const pages = await fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json());
    const target = pages.find((p) => p.url && p.url.startsWith(BASE)) || pages[0];
    if (!target?.webSocketDebuggerUrl) throw new Error("No page target");

    const { default: WebSocket } = await import("ws");
    const ws = new WebSocket(target.webSocketDebuggerUrl);
    let nextId = 1;
    const send = (method, params = {}) =>
      new Promise((resolve, reject) => {
        const id = nextId++;
        const onMsg = (raw) => {
          const msg = JSON.parse(String(raw));
          if (msg.id === id) {
            ws.off("message", onMsg);
            if (msg.error) reject(new Error(JSON.stringify(msg.error)));
            else resolve(msg.result);
          }
        };
        ws.on("message", onMsg);
        ws.send(JSON.stringify({ id, method, params }));
      });

    await new Promise((resolve, reject) => {
      ws.once("open", resolve);
      ws.once("error", reject);
    });

    await send("Page.enable");
    await send("Network.enable");
    await send("Runtime.enable");
    await send("Page.navigate", { url: BASE });
    await sleep(3000);

    const sw = await send("Runtime.evaluate", {
      awaitPromise: true,
      returnByValue: true,
      expression: `(async () => {
        const regs = await navigator.serviceWorker.getRegistrations();
        return {
          count: regs.length,
          scope: regs[0]?.scope || null,
          active: !!regs[0]?.active,
          scriptURL: regs[0]?.active?.scriptURL || regs[0]?.installing?.scriptURL || null
        };
      })()`,
    });

    // Wait until controlled
    await send("Runtime.evaluate", {
      awaitPromise: true,
      returnByValue: true,
      expression: `(async () => {
        if (navigator.serviceWorker.controller) return true;
        await new Promise((r) => navigator.serviceWorker.addEventListener('controllerchange', r, { once: true }));
        return !!navigator.serviceWorker.controller;
      })()`,
    }).catch(() => null);
    await sleep(1000);

    // Go offline and request offline page + home
    await send("Network.emulateNetworkConditions", {
      offline: true,
      latency: 0,
      downloadThroughput: 0,
      uploadThroughput: 0,
    });
    await sleep(300);
    const offlineNav = await send("Runtime.evaluate", {
      awaitPromise: true,
      returnByValue: true,
      expression: `(async () => {
        const r = await fetch('/offline/', { credentials: 'same-origin' });
        const t = await r.text();
        return { status: r.status, ok: r.ok, hasTitle: t.includes('آفلاین') || t.includes('offline') || t.includes('اتصال') };
      })()`,
    });
    const homeNav = await send("Runtime.evaluate", {
      awaitPromise: true,
      returnByValue: true,
      expression: `(async () => {
        try {
          const r = await fetch('/', { credentials: 'same-origin' });
          const t = await r.text();
          return { status: r.status, ok: r.ok, isOfflineFallback: t.includes('اتصال اینترنت قطع') || t.includes('آفلاین') };
        } catch (e) {
          return { error: String(e) };
        }
      })()`,
    });

    console.log(JSON.stringify({ serviceWorker: sw.result.value, offlinePage: offlineNav.result.value, homeWhileOffline: homeNav.result.value }, null, 2));
    ws.close();
  } finally {
    chrome.kill();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
