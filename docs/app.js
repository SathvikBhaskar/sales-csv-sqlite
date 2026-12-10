"use strict";
const $ = (id) => document.getElementById(id);
const sample = $("sample"), reset = $("reset"), csv = $("csv"), status = $("status");
const maximumSize = 512 * 1024;
const root = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
let runtime, adapter, busy = false, hasRun = false;

async function load(url, bytes = false) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("Could not load " + url);
  return bytes ? new Uint8Array(await response.arrayBuffer()) : response.text();
}

async function start() {
  if (runtime && adapter) return;
  if (typeof loadPyodide !== "function") {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = root + "pyodide.js";
      script.onload = resolve;
      script.onerror = () => { script.remove(); reject(new Error("Could not download Python. Check your connection and retry.")); };
      document.head.append(script);
    });
  }
  const python = await loadPyodide({indexURL: root});
  await python.loadPackage("sqlite3");
  const [source, runner] = await Promise.all([load("sales_pipeline.py"), load("demo.py")]);
  python.FS.writeFile("/tmp/sales_pipeline.py", source);
  python.runPython("import sys; sys.path.insert(0, '/tmp')");
  adapter = runner;
  runtime = python;
}

function updateControls(active) {
  busy = active;
  sample.disabled = csv.disabled = active;
  reset.disabled = active || !hasRun;
}

function money(cents) {
  return Math.floor(cents / 100).toLocaleString("en-US") + "." + String(cents % 100).padStart(2, "0");
}

function table(id, rows) {
  const target = $(id);
  target.replaceChildren();
  for (const [label, value] of rows) {
    const row = target.insertRow();
    row.insertCell().textContent = label;
    row.insertCell().textContent = money(value);
  }
  if (!rows.length) {
    const cell = target.insertRow().insertCell();
    cell.colSpan = 2;
    cell.textContent = "No data yet.";
  }
}

function render(data) {
  ["inserted", "duplicates", "rejected"].forEach((id, i) => $(id).textContent = data ? data.counts[i] : "–");
  table("daily", data ? data.daily : []);
  table("products", data ? data.products : []);
  const errors = $("errors");
  errors.replaceChildren();
  const rejected = data ? data.rejected : [];
  for (const message of rejected.slice(0, 20)) {
    const li = document.createElement("li");
    li.textContent = message;
    errors.append(li);
  }
  if (rejected.length > 20) {
    const li = document.createElement("li");
    li.textContent = "Showing the first 20 rejected rows.";
    errors.append(li);
  }
  errors.hidden = !rejected.length;
}

async function run(file) {
  if (busy) return;
  if (file && file.size > maximumSize) {
    status.textContent = "That file exceeds the 512 KB demo limit.";
    return;
  }
  updateControls(true);
  status.textContent = runtime ? "Importing…" : "Loading Python and SQLite…";
  try {
    await start();
    const data = file ? new Uint8Array(await file.arrayBuffer()) : await load("sample_sales.csv", true);
    runtime.globals.set("input_bytes", data);
    const result = JSON.parse(runtime.runPython(adapter));
    hasRun = true;
    render(result);
    status.textContent = result.counts[0] === 0 && result.counts[1] > 0
      ? "No new orders. The existing totals did not change."
      : "Import finished. Reports show all sales currently in this tab.";
  } catch (error) {
    const lines = String(error.message).trim().split("\n");
    status.textContent = "Import unavailable: " + (lines.pop() || "please retry");
  } finally {
    csv.value = "";
    updateControls(false);
  }
}
sample.addEventListener("click", () => run());
csv.addEventListener("change", () => { if (csv.files[0]) run(csv.files[0]); });
reset.addEventListener("click", () => {
  if (!runtime || busy) return;
  const db = "/tmp/sales-demo.db";
  if (runtime.FS.analyzePath(db).exists) runtime.FS.unlink(db);
  hasRun = false;
  render(null);
  updateControls(false);
  status.textContent = "Database reset. Ready for a fresh import.";
});
