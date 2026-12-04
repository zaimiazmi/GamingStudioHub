// Tab 2 — Automation Lab
async function loadLab() {
  if (typeof loadArchive === "function") loadArchive();
  const t = await api("/api/lab/tools");
  const pill = (ok, label) => `<span class="pill ${ok ? "ok" : "no"}">${ok ? "✓" : "✗"} ${label}</span>`;
  $("#toolStatus").innerHTML = pill(t.ffmpeg, "FFmpeg") + pill(t.ffprobe, "FFprobe") + pill(t.libass, "Subtitles (libass)") + pill(t.whisper, "faster-whisper") + pill(t.sfx.length, `SFX files (${t.sfx.length})`);
  $("#shSfx").innerHTML = `<option value="auto">Auto (rotate all)</option>` + t.sfx.map(s => `<option>${esc(s)}</option>`).join("");
}
async function pollJob(jid, box) {
  const j = await api("/api/lab/job/" + jid);
  box.innerHTML = `<div class="progress"><div style="width:${Math.round((j.progress || 0) * 100)}%"></div></div>` + (j.log || []).map(esc).join("\n") +
    (j.status === "done" ? `\n<span class="done">✓ Done → ${(j.outputs || []).map(esc).join(", ")}</span>` : j.status === "error" ? `\n<span class="bad">✗ ${esc(j.error)}</span>` : "");
  box.scrollTop = box.scrollHeight;
  if (j.status === "running") setTimeout(() => pollJob(jid, box), 1500);
  else if (j.status === "done" && typeof loadGallery === "function") loadGallery();
}
async function runJob(url, body, box, btn) {
  btn.disabled = true;
  try { const r = await api(url, "POST", body); box.textContent = "Started…"; pollJob(r.job, box); }
  catch (x) { toast(x.message, "err"); }
  setTimeout(() => (btn.disabled = false), 2000);
}
$("#shRun").onclick = e => runJob("/api/lab/shorts", { source: $("#shSource").value, game: $("#shGame").value, clip_seconds: +$("#shLen").value, count: +$("#shCount").value, sfx: $("#shAudio").value === "orig" ? "none" : $("#shSfx").value, smart: $("#shSmart").checked, vibe: $("#shVibe").value, subtitles: $("#shSubs").value === "on", loudnorm: $("#shLufs").checked, context: $("#shContext").value, language: $("#shLang").value, whisper_model: $("#shModel").value, framing: $("#shFraming").value, camera: $("#shCamera").value, zoom: +$("#shZoom").value }, $("#shJob"), e.target);

// Long-Form Raw-to-CapCut Draft Builder
$("#lfBrowse").onclick = () => api("/api/pick-file", "POST", { kind: "video" }).then(r => r.path && ($("#lfFolder").value = r.path.replace(/\/[^/]*$/, "")));
$("#lfRun").onclick = e => runJob("/api/lab/longform", { folder: $("#lfFolder").value, mode: $("#lfMode").value, trim_intro: $("#lfTrim").checked, intro_seconds: +$("#lfIntro").value }, $("#lfJob"), e.target);
