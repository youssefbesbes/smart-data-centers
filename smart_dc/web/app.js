"use strict";
const $ = (id) => document.getElementById(id);
const state = { view: "lab", scenario: "critical", result: null, id: null, csrf: "", live: null, config: {} };
const colors = { none: "#b87152", reactive: "#497fba", anticipatory: "#12765b", proportional: "#9b86b4" };
const labels = { none: "No cooling", reactive: "Reactive", anticipatory: "Anticipatory", proportional: "Proportional" };
const escape = (value) => String(value ?? "—").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const number = (value, digits = 1) => value == null ? "—" : Number(value).toFixed(digits);
const date = (value) => value == null ? "Awaiting first reading" : new Date(value * 1000).toLocaleString();
function message(text = "") { $("message").textContent = text; }
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-SmartDC-Token": state.csrf }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}
function table(id, headers, rows) {
  $(id).innerHTML = `<thead><tr>${headers.map(h => `<th>${escape(h)}</th>`).join("")}</tr></thead><tbody>${rows.length ? rows.map(row => `<tr>${row.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="${headers.length}">No records yet.</td></tr>`}</tbody>`;
}
function metric(label, value, detail) {
  return `<div class="metric"><div class="metric-label">${escape(label)}</div><strong>${escape(value)}</strong><small>${escape(detail)}</small></div>`;
}
function draw(canvas, series, options = {}) {
  const width = Math.max(280, canvas.clientWidth), height = canvas.clientHeight;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale; canvas.height = height * scale;
  const ctx = canvas.getContext("2d"); ctx.scale(scale, scale);
  const padding = { left: 42, right: 16, top: 16, bottom: 28 };
  const w = width - padding.left - padding.right, h = height - padding.top - padding.bottom;
  const points = series.flatMap(s => s.points).filter(p => Number.isFinite(p[1]));
  if (!points.length) {
    ctx.fillStyle = "#7e8d80"; ctx.font = "12px Segoe UI"; ctx.fillText("Waiting for telemetry…", 18, 40); return;
  }
  const xmin = options.xmin ?? Math.min(...points.map(p => p[0]));
  const xmax = options.xmax ?? Math.max(xmin + 1, ...points.map(p => p[0]));
  const ymin = Math.floor(Math.min(28, ...points.map(p => p[1])) / 5) * 5;
  const ymax = Math.ceil(Math.max(48, ...points.map(p => p[1])) / 5) * 5;
  const x = v => padding.left + (v - xmin) / (xmax - xmin) * w;
  const y = v => padding.top + (ymax - v) / (ymax - ymin) * h;
  ctx.fillStyle = "#fceee9";
  ctx.fillRect(padding.left, padding.top, w, Math.max(0, y(options.critical ?? 45) - padding.top));
  ctx.font = "10px Segoe UI";
  for (let i = 0; i <= 4; i++) {
    const value = ymin + (ymax - ymin) * i / 4;
    ctx.beginPath(); ctx.strokeStyle = "#e8eee6"; ctx.moveTo(padding.left, y(value)); ctx.lineTo(width - padding.right, y(value)); ctx.stroke();
    ctx.fillStyle = "#869084"; ctx.fillText(value.toFixed(0), 8, y(value) + 3);
  }
  for (let i = 0; i <= 4; i++) {
    const value = xmin + (xmax - xmin) * i / 4;
    const label = options.time ? new Date(value * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : `${Math.round(value)} min`;
    ctx.fillStyle = "#869084"; ctx.fillText(label, x(value) - (i === 4 ? 32 : 7), height - 7);
  }
  ctx.save(); ctx.beginPath(); ctx.rect(padding.left, padding.top, w, h); ctx.clip();
  ctx.setLineDash([4, 4]); ctx.strokeStyle = "#cb927d";
  ctx.beginPath(); ctx.moveTo(padding.left, y(options.critical ?? 45)); ctx.lineTo(width - padding.right, y(options.critical ?? 45)); ctx.stroke(); ctx.setLineDash([]);
  for (const seriesItem of series) {
    ctx.strokeStyle = seriesItem.color; ctx.lineWidth = 2;
    ctx.beginPath();
    let started = false;
    for (const point of seriesItem.points) {
      if (!Number.isFinite(point[1])) { started = false; continue; }
      if (!started) { ctx.moveTo(x(point[0]), y(point[1])); started = true; } else ctx.lineTo(x(point[0]), y(point[1]));
    }
    ctx.stroke();
  }
  ctx.restore();
  canvas.onmousemove = options.tooltip ? event => {
    const rect = canvas.getBoundingClientRect();
    const value = xmin + Math.max(0, Math.min(1, (event.clientX - rect.left - padding.left) / w)) * (xmax - xmin);
    $("chart-tip").textContent = `Minute ${Math.round(value)}\n` + series.map(s => {
      const nearest = s.points.reduce((best, p) => Math.abs(p[0] - value) < Math.abs(best[0] - value) ? p : best);
      return `${s.label}: ${number(nearest[1])} °C`;
    }).join("\n");
    $("chart-tip").hidden = false;
  } : null;
  canvas.onmouseleave = () => { $("chart-tip").hidden = true; };
}
function renderLab() {
  if (!state.result) return;
  $("empty-lab").hidden = true; $("lab-results").hidden = false;
  const summary = state.result.summary.filter(r => r.scenario === state.scenario);
  const baseline = summary.find(r => r.strategy === "none");
  const reactive = summary.find(r => r.strategy === "reactive");
  const best = summary.filter(r => r.strategy !== "none").sort((a, b) => a.metrics.critical_server_min.mean - b.metrics.critical_server_min.mean || a.metrics.energy_kwh.mean - b.metrics.energy_kwh.mean)[0];
  const reduction = baseline.metrics.critical_server_min.mean - reactive.metrics.critical_server_min.mean;
  $("metrics").innerHTML = metric("Reactive peak", `${number(reactive.metrics.max_temperature_c.mean)} °C`, `No cooling ${number(baseline.metrics.max_temperature_c.mean)} °C`) + metric("Critical exposure avoided", `${number(reduction, 0)} min`, "Server-minutes · reactive vs baseline") + metric("Reactive energy", `${number(reactive.metrics.energy_kwh.mean, 2)} kWh`, `${state.result.config.topology} cooling · estimated`);
  const server = Number($("server-select").value);
  const end = Number($("time-range").value);
  const seed = state.result.config.seed;
  const series = Object.keys(colors).map(strategy => {
    const run = state.result.results.find(r => r.scenario === state.scenario && r.strategy === strategy && r.seed === seed);
    return { color: colors[strategy], label: labels[strategy], points: run.trajectory.filter(p => p.server === server && p.minute <= end).map(p => [p.minute, p.temperature_c]) };
  });
  $("trajectory-caption").textContent = `Server ${server} · seed ${seed} · minute-resolution model`;
  $("range-output").textContent = end;
  draw($("temperature-chart"), series, { xmin: 0, xmax: end, critical: state.result.config.critical_c, tooltip: true });
  const formatted = (row, key, digits = 1) => `${number(row.metrics[key].mean, digits)} ± ${number(row.metrics[key].std, digits)}`;
  table("comparison-table", ["Strategy", "Critical · server-min", "Exposure · °C·min", "Energy · kWh", "Starts", "Thermal availability"], summary.map(r => [escape(labels[r.strategy]), formatted(r, "critical_server_min"), formatted(r, "critical_degree_min"), formatted(r, "energy_kwh", 2), formatted(r, "starts"), formatted(r, "thermal_availability_pct") + "%"]));
  $("experiment-meta").textContent = `${state.result.seed_count} paired seeds · config ${state.result.config_hash} · model ${state.result.model_version}. Energy assumes power scales linearly with cooling intensity. Thermal availability measures time below the threshold.`;
  $("export-json").href = `/api/export.json?id=${encodeURIComponent(state.id)}`;
  $("export-csv").href = `/api/export.csv?id=${encodeURIComponent(state.id)}`;
  $("insight").textContent = `${labels[best.strategy]} has the lowest average critical exposure among the controlled strategies in this experiment (energy breaks ties). Compare energy and switching before selecting a controller. Results come from a simplified thermal model.`;
}
async function refreshStatus() {
  const status = await api("/api/status");
  state.csrf = status.csrf; state.config = status.config;
  $("version").textContent = `Version ${status.version}`;
  $("connection").textContent = "Backend connected";
  $("history").innerHTML = '<option value="">Saved experiments</option>' + status.experiments.map(e => `<option value="${escape(e.id)}" ${e.id === state.id ? "selected" : ""}>${escape(date(e.created))}</option>`).join("");
  return status;
}
function badge(value) { return `<span class="badge ${escape(value)}">${escape(value)}</span>`; }
async function refreshLive() {
  state.live = await api(`/api/live?hours=${$("live-hours").value}&device=${encodeURIComponent($("live-device").value)}`);
  const data = state.live, now = Date.now() / 1000;
  const devices = data.devices;
  const selection = $("live-device").value;
  $("live-device").innerHTML = '<option value="">All devices</option>' + devices.map(d => `<option value="${escape(d.device_id)}" ${d.device_id === selection ? "selected" : ""}>${escape(d.device_id)}</option>`).join("");
  const offline = devices.filter(d => now - (d.last_sample ?? d.registered) > state.config.stale_seconds).length;
  const open = data.incidents.filter(i => !i.recovered);
  $("live-metrics").innerHTML = metric("Expected devices", devices.length, `${devices.length - offline} reporting on time`) + metric("Open incidents", open.length, `${open.filter(i => !i.acknowledged).length} awaiting acknowledgement`) + metric("Rejected readings", data.rejected_count, "Schema, timestamp or device validation");
  const currentRows = data.latest.filter(r => !selection || r.device_id === selection);
  table("live-table", ["Device", "Temperature", "CPU load", "Observed", "Source", "Status"], currentRows.map(r => [escape(r.device_id), `${number(r.temperature_c)} °C`, r.cpu_pct == null ? "—" : number(r.cpu_pct) + "%", escape(date(r.observed)), escape(r.source), badge(now - r.observed > state.config.stale_seconds ? "offline" : r.temperature_c >= state.config.critical_c ? "CRITICAL" : r.temperature_c >= state.config.warning_c ? "WARNING" : "NORMAL")]));
  const palette = ["#12765b", "#497fba", "#b87152", "#9b86b4"];
  const series = devices.filter(d => !selection || d.device_id === selection).map((device, index) => ({ label: device.device_id, color: palette[index % palette.length], points: data.readings.filter(r => r.device_id === device.device_id).map(r => [r.observed, r.temperature_c]) })).filter(s => s.points.length);
  if (state.view === "live") draw($("live-chart"), series, { time: true, critical: state.config.critical_c });
  $("live-caption").textContent = data.readings.length ? `${data.readings.length} readings shown (latest 10,000 maximum). Demo readings are labelled separately from device and agent readings.` : "Register a device and start a collector, or run python -m smart_dc demo in a second terminal.";
  table("device-table", ["Device", "Location", "Last sample", "Last received", "Connectivity"], devices.map(d => [escape(d.device_id), escape(d.location), escape(date(d.last_sample)), escape(date(d.last_received)), badge(now - (d.last_sample ?? d.registered) > state.config.stale_seconds ? "offline" : "online")]));
  table("incident-table", ["Device", "Kind", "Severity", "Opened", "State", "Acknowledgement"], data.incidents.map(i => [escape(i.device_id), escape(i.kind), badge(i.severity), escape(date(i.opened)), escape(i.recovered ? `Recovered ${date(i.recovered)}` : "Open"), i.acknowledged ? escape(i.acknowledged_by) : `<button data-ack="${escape(i.id)}">Acknowledge</button>`]));
  table("event-table", ["Time", "Event", "Details"], data.events.map(e => [escape(date(e.timestamp)), escape(e.event), escape(e.details)]));
}
function selectView(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach(e => e.hidden = e.id !== `view-${view}`);
  document.querySelectorAll(".nav").forEach(e => e.classList.toggle("active", e.dataset.view === view));
  const titles = { lab: ["Simulation lab", "Compare cooling strategies under the same thermal conditions."], live: ["Live monitoring", "Track temperatures, data freshness and device health."], incidents: ["Incidents", "Follow issues from detection through recovery."], devices: ["Devices", "Connect a measurement to a known physical location."] };
  $("page-title").textContent = titles[view][0]; $("page-description").textContent = titles[view][1];
  $("mode-label").textContent = view === "lab" ? "Simulated data" : "Live / demo telemetry";
  if (view === "lab") renderLab(); else refreshLive().catch(e => message(e.message));
}
document.querySelectorAll(".nav").forEach(e => e.onclick = () => selectView(e.dataset.view));
document.querySelectorAll("#scenarios button").forEach(e => e.onclick = () => { state.scenario = e.dataset.scenario; document.querySelectorAll("#scenarios button").forEach(b => b.classList.toggle("selected", b === e)); renderLab(); });
$("server-select").onchange = renderLab; $("time-range").oninput = renderLab;
$("live-hours").onchange = () => refreshLive().catch(e => message(e.message));
$("live-device").onchange = $("live-hours").onchange;
$("experiment-form").onsubmit = async event => {
  event.preventDefault(); message(); $("run-button").disabled = true; $("run-button").textContent = "Running experiment…";
  try {
    const fields = Object.fromEntries(new FormData(event.target));
    const config = Object.fromEntries(Object.entries(fields).filter(([key]) => key !== "seeds").map(([key, value]) => [key, key === "topology" ? value : Number(value)]));
    const result = await api("/api/experiment", { config, seeds: Number(fields.seeds) });
    state.result = result.experiment; state.id = result.id;
    $("time-range").max = state.result.config.duration_min - 1; $("time-range").value = state.result.config.duration_min - 1;
    renderLab(); await refreshStatus();
  } catch (e) { message(e.message); }
  finally { $("run-button").disabled = false; $("run-button").innerHTML = "Run paired experiment <span>↗</span>"; }
};
$("history").onchange = async event => {
  if (!event.target.value) return;
  try { state.id = event.target.value; state.result = await api(`/api/experiment?id=${state.id}`); $("time-range").max = state.result.config.duration_min - 1; $("time-range").value = state.result.config.duration_min - 1; renderLab(); } catch (e) { message(e.message); }
};
$("device-form").onsubmit = async event => {
  event.preventDefault();
  try { await api("/api/devices", Object.fromEntries(new FormData(event.target))); event.target.reset(); message("Device registered. Start publishing telemetry using the documented collector."); await refreshLive(); } catch (e) { message(e.message); }
};
$("incident-table").onclick = async event => {
  const button = event.target.closest("[data-ack]"); if (!button) return;
  try { await api("/api/acknowledge", { incident_id: button.dataset.ack, operator: $("operator").value }); message(); await refreshLive(); } catch (e) { message(e.message); }
};
window.addEventListener("resize", () => { if (state.view === "lab") renderLab(); else if (state.view === "live") refreshLive().catch(() => {}); });
(async () => {
  try {
    const status = await refreshStatus();
    if (status.experiments.length) { state.id = status.experiments[0].id; state.result = await api(`/api/experiment?id=${state.id}`); $("time-range").max = state.result.config.duration_min - 1; $("time-range").value = state.result.config.duration_min - 1; renderLab(); }
  } catch (e) { message(e.message); $("connection").textContent = "Backend unavailable"; }
})();
setInterval(() => { if (state.view !== "lab") refreshLive().catch(e => message(e.message)); }, 5000);
