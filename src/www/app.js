// app.js - dashboard logic. Polls the ESP32 API and updates the page.
const $ = (id) => document.getElementById(id);

async function getJSON(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json();
}

function showLed(state) {
  const el = $("led");
  el.textContent = state.toUpperCase();
  el.className = "badge " + state;
}

// ---- status: LED + touch counter, twice per second ----
let busy = false;                       // never start a request while one is running
async function pollStatus() {
  if (busy) return;
  busy = true;
  try {
    const t0 = performance.now();
    const s = await getJSON("/api/status");
    const ms = Math.round(performance.now() - t0);   // round-trip time
    showLed(s.led);
    $("touches").textContent = s.touches;
    $("conn").textContent = "Connected - round trip " + ms + " ms";
  } catch (e) {
    $("conn").textContent = "Connection lost, retrying...";
  }
  busy = false;
}

// ---- device list, every 2 seconds ----
async function pollClients() {
  try {
    const list = await getJSON("/api/clients");
    const body = $("clients");
    body.textContent = "";
    for (const c of list) {
      const tr = document.createElement("tr");
      for (const v of [c.mac, c.ip]) {
        const td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      }
      const st = document.createElement("td");
      st.textContent = c.allowed ? "Allowed" : "Denied";
      st.className = c.allowed ? "ok" : "no";
      tr.appendChild(st);
      body.appendChild(tr);
    }
  } catch (e) { /* next poll will retry */ }
}

// ---- LED buttons ----
async function setLed(state) {
  try {
    const r = await getJSON("/api/led", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ state: state })
    });
    showLed(r.led);
  } catch (e) {
    $("conn").textContent = "Could not change LED";
  }
}
$("btnOn").addEventListener("click", () => setLed("on"));
$("btnOff").addEventListener("click", () => setLed("off"));

pollStatus(); pollClients();
setInterval(pollStatus, 500);
setInterval(pollClients, 2000);
