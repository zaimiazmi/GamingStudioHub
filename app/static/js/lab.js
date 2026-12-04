// Tab 2 — Automation Lab
async function loadLab() {
  if (typeof loadArchive === "function") loadArchive();
  const t = await api("/api/lab/tools");
  const pill = (ok, label) => `<span class="pill ${ok ? "ok" : "no"}">${ok ? "✓" : "✗"} ${label}</span>`;
  $("#toolStatus").innerHTML = pill(t.ffmpeg, "FFmpeg") + pill(t.ffprobe, "FFprobe") + pill(t.libass, "Subtitles (libass)") + pill(t.whisper, "faster-whisper") + pill(t.sfx.length, `SFX files (${t.sfx.length})`);
  $("#shSfx").innerHTML = `<option value="auto">Auto (rotate all)</option>` + t.sfx.map(s => `<option>${esc(s)}</option>`).join("");
}
const fmtClock = t => { t = Math.max(0, Math.floor(t)); return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0"); };
async function stopAndFree(btn) {
  if (btn) btn.disabled = true;
  try {
    const r = await api("/api/lab/stop", "POST", {});
    toast(`🛑 Stopped ${r.jobs} job(s), killed ${r.ffmpeg} ffmpeg, unloaded ${r.models} model(s) · RAM ${r.before_mb} → ${r.after_mb} MB (freed ${r.freed_mb} MB)`);
  } catch (x) { toast(x.message, "err"); }
  if (btn) btn.disabled = false;
}
document.addEventListener("click", e => { const b = e.target.closest(".stop-ram"); if (b) stopAndFree(b); });
const jobTicks = new WeakMap();
async function pollJob(jid, box) {
  const j = await api("/api/lab/job/" + jid);
  const running = j.status === "running", base = j.elapsed || 0, t0 = performance.now();
  clearInterval(jobTicks.get(box));
  const badge = `<div class="job-status"><span class="pill ${running ? "" : j.status === "done" ? "ok" : "no"}">${running ? "⏳ running" : j.status === "done" ? "✓ done" : j.status === "cancelled" ? "🛑 stopped" : "✗ error"}</span> <span class="job-clock">${fmtClock(base)}</span>${running ? ` <button class="btn danger stop-ram" title="Cancel jobs, kill ffmpeg, unload models">🛑 Stop &amp; Free RAM</button>` : ""}</div>`;
  box.innerHTML = badge + `<div class="progress"><div style="width:${Math.round((j.progress || 0) * 100)}%"></div></div>` + (j.log || []).map(esc).join("\n") +
    (j.status === "done" ? `\n<span class="done">✓ Done → ${(j.outputs || []).map(esc).join(", ")}</span>` : j.status === "error" || j.status === "cancelled" ? `\n<span class="bad">${j.status === "cancelled" ? "🛑" : "✗"} ${esc(j.error)}</span>` : "");
  box.scrollTop = box.scrollHeight;
  if (running) jobTicks.set(box, setInterval(() => { const c = box.querySelector(".job-clock"); if (c) c.textContent = fmtClock(base + (performance.now() - t0) / 1000); }, 1000));
  if (running) setTimeout(() => pollJob(jid, box), 1500);
  else if (j.status === "done" && typeof loadGallery === "function") loadGallery();
}
async function runJob(url, body, box, btn) {
  btn.disabled = true;
  try { const r = await api(url, "POST", body); box.textContent = "Started…"; pollJob(r.job, box); }
  catch (x) { toast(x.message, "err"); }
  setTimeout(() => (btn.disabled = false), 2000);
}
$("#shRun").onclick = e => runJob("/api/lab/shorts", { source: $("#shSource").value, game: $("#shGame").value, count: +$("#shCount").value, sfx: $("#shAudio").value === "orig" ? "none" : $("#shSfx").value, smart: $("#shSmart").checked, vibe: $("#shVibe").value, subtitles: $("#shSubs").value === "on", loudnorm: $("#shLufs").checked, context: $("#shContext").value, language: $("#shLang").value, whisper_model: $("#shModel").value, titler_model: $("#shTitler").value, framing: $("#shFraming").value, camera: $("#shCamera").value, zoom: +$("#shZoom").value }, $("#shJob"), e.target);

// Long-Form Raw-to-CapCut Draft Builder
$("#lfBrowse").onclick = () => api("/api/pick-file", "POST", { kind: "video" }).then(r => r.path && ($("#lfFolder").value = $("#lfTemplate").value ? r.path : r.path.replace(/\/[^/]*$/, "")));  // template mode: one video
$("#lfRun").onclick = e => runJob("/api/lab/longform", { folder: $("#lfFolder").value, mode: $("#lfMode").value, trim_intro: $("#lfTrim").checked, intro_seconds: +$("#lfIntro").value, template: $("#lfTemplate").value, target_min: +$("#lfTarget").value, gap: +$("#lfGap").value, mic_db: +$("#lfMicDb").value }, $("#lfJob"), e.target);
fetch("/api/lab/templates").then(r => r.json()).then(j => (j.templates || []).forEach(n => $("#lfTemplate").add(new Option(n, n)))).catch(() => {});
