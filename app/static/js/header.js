// Top command bar: filter, storage, sync, settings, new production
async function loadStorage() {
  try {
    const s = await api("/api/storage"), free = s.free / s.total;
    $("#storageText").textContent = `${fmtBytes(s.free)} free of ${fmtBytes(s.total)}`;
    const b = $("#storageBar");
    b.style.width = (100 - free * 100).toFixed(1) + "%";
    b.style.background = free < 0.1 ? "var(--bad)" : free < 0.2 ? "var(--warn)" : "var(--ok)";
  } catch {}
}
function initFilter() {
  const opts = [["all", "All"], ...state.presets.workspaces.map(w => [w.id, w.label + (w.status === "coming_soon" ? " (Coming Soon)" : "")])];
  $("#wsFilter").innerHTML = opts.map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("");
  $("#wsFilter").value = state.filter;
  $("#wsFilter").onchange = e => { state.filter = e.target.value; try { localStorage.setItem("wsFilter", state.filter); } catch {} renderBoard(); };
}
$("#syncBtn").onclick = async e => {
  const b = e.currentTarget; b.disabled = true; b.textContent = "Syncing…";
  try { toast((await api("/api/sync", "POST")).message, "ok"); } catch (x) { toast(x.message, "err"); }
  b.disabled = false; b.textContent = "⇪ Sync to GitHub";
};
// New Production
function fillNewForm() {
  const f = $("#newForm");
  f.workspace.innerHTML = state.presets.workspaces.map(w => `<option value="${w.id}">${esc(w.label)}${w.status === "coming_soon" ? " — Coming Soon" : ""}</option>`).join("");
  if (state.filter !== "all") f.workspace.value = state.filter;
  $("#subjLabel").textContent = ws(f.workspace.value).subject_label || "Subject";
}
$("#newForm").workspace.onchange = () => $("#subjLabel").textContent = ws($("#newForm").workspace.value).subject_label;
$("#newBtn").onclick = () => { $("#newForm").reset(); fillNewForm(); openModal("newModal"); };
$("#newForm").onsubmit = async e => {
  e.preventDefault();
  const f = e.target, w = ws(f.workspace.value);
  try {
    const p = await api("/api/projects", "POST", { workspace: f.workspace.value, title: f.title.value, subject: f.subject.value, date: f.date.value });
    if (f.makeScript.checked) {
      const name = f.title.value.trim().toLowerCase().replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "script";
      const key = `${w.script_folder}/${name}.md`;
      const body = (w.script_template || "# {title}").replace(/\{title\}/g, f.title.value).replace(/\{subject\}/g, f.subject.value);
      try { await api("/api/scripts/file", "PUT", { key, content: body, create: true }); await api("/api/projects/" + p.id, "PUT", { script: key }); } catch {}
    }
    $("#newModal").close(); toast("Created", "ok"); await loadProjects();
  } catch (x) { toast(x.message, "err"); }
};
// Settings
const SETTING_LABELS = { studio_name: "Studio name", capcut_path: "CapCut drafts path", github_remote: "GitHub remote URL", silence_threshold_db: "Silence threshold (dB)", silence_min_seconds: "Min silence (s)", silence_padding_seconds: "Cut padding (s)", shorts_max_seconds: "Shorts max length (s, ≤59)", shorts_crop_mode: "Shorts framing (blur / crop)", shorts_sfx_volume: "SFX volume (0–1)", whisper_model: "Whisper model (tiny / base / small)", video_crf: "Video quality CRF (lower = better)", youtube_loudnorm: "-14 LUFS YouTube loudnorm on Rough-Cut (1 = on, 0 = off)", lite_mode: "⚡ Lite Mode: GPU cap 9 GB, no 2nd AI model, low priority (1 = on, 0 = off)" };
$("#settingsBtn").onclick = async () => {
  const s = await api("/api/settings");
  $("#settingsFields").innerHTML = Object.keys(s).map(k => `<label>${SETTING_LABELS[k] || k}<input name="${k}" value="${esc(s[k])}"></label>`).join("");
  openModal("settingsModal");
};
$("#settingsForm").onsubmit = async e => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target));
  try { await api("/api/settings", "PUT", body); $("#settingsModal").close(); toast("Settings saved", "ok"); } catch (x) { toast(x.message, "err"); }
};
