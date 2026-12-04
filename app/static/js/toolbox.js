// Dual-Mode Workspace (Creator Studio / Daily Toolbox) + Toolbox hub: dropzone, search, tool runner, usage-based Quick Actions
const TB = { tools: [], byId: {}, prefs: { pinned: [], recent: [], counts: {}, last_params: {}, by_type: {}, last_used: {}, hours: {}, modes: {} }, cat: "all", q: "", cur: null };
const TB_CATS = [["images", "🖼", "Images & iPhone"], ["pdf", "📄", "PDF Studio"], ["media", "🎧", "Media & Audio"], ["social", "📣", "Social & YouTube Kit"], ["text", "🧾", "Text, Data & Dev"], ["utils", "🧮", "Utilities & Creator Business"]];
const tbIcon = cat => (TB_CATS.find(c => c[0] === cat) || [, "🔧"])[1];
const STUDIO_ACTIONS = {
  "studio:slice": ["📱", "Slice Shorts", () => goStudio("lab", "#shSource")],
  "studio:longform": ["🎞", "Long-Form → CapCut", () => goStudio("lab", "#lfFolder")],
  "studio:gallery": ["🎬", "Export Gallery", () => goStudio("lab", "#gaGrid")],
  "studio:archive": ["🗂", "Archive Queue", () => goStudio("lab", "#arFolder")],
  "studio:new": ["＋", "New Production", () => { setMode("studio"); $("#newBtn").click(); }, true],
  "studio:checkin": ["📝", "Daily Check-In", () => goStudio("brain", "#brDaily")],
  "studio:recall": ["💬", "Recall / Resume Chat", () => goStudio("brain", "#recallPanel")],
  "tab:pipeline": ["📋", "Pipeline", () => goStudio("pipeline")], "tab:studio": ["✍️", "Script Studio", () => goStudio("studio")],
  "tab:notebook": ["🎨", "Moodboard", () => goStudio("notebook")], "tab:vault": ["💾", "CapCut Vault", () => goStudio("vault")],
  "tab:prompts": ["🤖", "Prompt Vault", () => goStudio("prompts")], "tab:lab": ["⚙️", "Automation Lab", () => goStudio("lab")], "tab:brain": ["🧠", "Second Brain", () => goStudio("brain")],
};
const QA_DEFAULTS = ["studio:slice", "studio:longform", "studio:gallery", "img-convert", "pdf-compress", "yt-title-check"];

// ---------- mode ----------
const tbMode = () => document.body.dataset.mode || "studio";
function setMode(m, save = true) {
  document.body.dataset.mode = m;
  $$("#modeSwitch button").forEach(b => b.classList.toggle("active", b.dataset.mode === m));
  if (save) try { localStorage.setItem("mode", m); } catch {}
  if (m === "toolbox") { renderToolbox(); }
  renderQuick();
}
function goStudio(tab, sel) {
  setMode("studio"); showTab(tab);
  if (sel) setTimeout(() => { const el = $(sel); if (!el) return; el.scrollIntoView({ behavior: "smooth", block: "center" }); if (el.matches("input,textarea")) el.focus({ preventScroll: true }); }, 120);
}
$("#modeSwitch").onclick = e => { const b = e.target.closest("[data-mode]"); if (b) setMode(b.dataset.mode); };

// ---------- personalization ----------
async function tbUse(tool, extra = {}) {
  try { TB.prefs = await api("/api/toolbox/usage", "POST", { tool, mode: tbMode(), ...extra }); renderQuick(); if (tbMode() === "toolbox") renderToolbox(); } catch {}
}
function tbScore(id) {
  const P = TB.prefs, c = P.counts[id] || 0, pinned = P.pinned.includes(id), why = [];
  let s = pinned ? 25 : 0;
  if (pinned) why.push("pinned");
  if (c) { s += Math.log2(1 + c) * 10; why.push(`used ${c}×`); }
  const last = P.last_used[id] ? (Date.now() - Date.parse(P.last_used[id])) / 864e5 : null;
  if (last !== null && !isNaN(last)) { s += 20 * Math.exp(-last / 7); if (last < 1) why.push("used today"); }
  const H = P.hours[id] || {}, now = new Date().getHours();
  const near = [-1, 0, 1].reduce((a, d) => a + (H[(now + d + 24) % 24] || 0), 0);
  if (c && near) { s += 15 * near / c; if (near / c >= 0.4) why.push(`you use this around ${now % 12 || 12}${now < 12 ? "am" : "pm"}`); }
  const studio = id.startsWith("studio:") || id.startsWith("tab:");
  if ((tbMode() === "studio") === studio) s += 5;
  return { s, why };
}
function qaItem(id) {
  if (STUDIO_ACTIONS[id]) { const [ic, name] = STUDIO_ACTIONS[id]; return { id, ic, name }; }
  const t = TB.byId[id]; return t && { id, ic: tbIcon(t.cat), name: t.name };
}
function renderQuick() {
  const P = TB.prefs, ids = new Set([...Object.keys(P.counts), ...P.pinned].filter(id => STUDIO_ACTIONS[id] || TB.byId[id]));
  let list = [...ids].map(id => ({ id, ...tbScore(id) })).sort((a, b) => b.s - a.s).slice(0, 6);
  QA_DEFAULTS.forEach(id => list.length < 6 && !list.some(x => x.id === id) && list.push({ id, s: 0, why: ["suggested"] }));
  $("#quickBar").innerHTML = `<span class="qa-label" title="Ranked by how often, how recently and what time of day you use things">⚡ Quick</span>` +
    list.map(x => qaItem(x.id)).filter(Boolean).map((q, i) => `<button class="qa" data-qa="${q.id}" title="${esc(list[i].why.join(" · "))}">${q.ic} ${esc(q.name)}</button>`).join("");
}
$("#quickBar").onclick = e => {
  const b = e.target.closest("[data-qa]"); if (!b) return;
  const id = b.dataset.qa, a = STUDIO_ACTIONS[id];
  if (a) { a[2](); if (!a[3]) tbUse(id); } else { setMode("toolbox"); openTool(id); }
};
// studio usage → personalization (capture phase so existing handlers stay untouched)
const TB_TRACK = [["#lfRun", "studio:longform"], ["#shRun", "studio:slice"], ["#arScan", "studio:archive"], ["#newBtn", "studio:new"], ["#gaGrid [data-copy]", "studio:gallery"], ["#gaGrid [data-act]", "studio:gallery"]];
document.addEventListener("click", e => {
  for (const [s, id] of TB_TRACK) if (e.target.closest(s)) return tbUse(id);
  const tab = e.target.closest("#tabs [data-tab]");
  if (tab) { const k = "tbTab:" + tab.dataset.tab, last = +localStorage.getItem(k) || 0;
    if (Date.now() - last > 30 * 60000) { localStorage.setItem(k, Date.now()); tbUse("tab:" + tab.dataset.tab); } }
}, true);
$("#brDaily").addEventListener("submit", () => tbUse("studio:checkin"));

// ---------- hub ----------
function tbCard(t) {
  const pin = TB.prefs.pinned.includes(t.id), n = TB.prefs.counts[t.id];
  return `<div class="tb-card" data-tool="${t.id}" tabindex="0"><span class="tb-ic">${tbIcon(t.cat)}</span><div class="tb-txt"><b>${esc(t.name)}</b><span class="muted small">${esc(t.desc)}</span></div>
    <span class="tb-pin ${pin ? "on" : ""}" data-pin="${t.id}" title="${pin ? "Unpin" : "Pin"}">★</span>${n ? `<span class="tb-uses">${n}×</span>` : ""}${t.server ? "" : `<span class="tb-live" title="Runs instantly in your browser">⚡</span>`}</div>`;
}
function tbMatch(t, q) {
  const hay = (t.name + " " + t.desc + " " + t.id + " " + (TB_CATS.find(c => c[0] === t.cat) || [, , ""])[2]).toLowerCase();
  return q.split(/\s+/).every(w => hay.includes(w));
}
function renderToolbox() {
  if (!TB.tools.length) return;
  const h = new Date().getHours(), runs = Object.entries(TB.prefs.counts).filter(([k]) => TB.byId[k]).reduce((a, [, v]) => a + v, 0);
  const top = Object.entries(TB.prefs.counts).filter(([k]) => TB.byId[k]).sort((a, b) => b[1] - a[1])[0];
  $("#tbxHello").textContent = `${h < 12 ? "Selamat pagi" : h < 19 ? "Selamat petang" : "Selamat malam"}, Zaimi 👋`;
  $("#tbxSub").textContent = `${TB.tools.length} offline tools · ${runs} runs so far${top ? ` · your go-to: ${TB.byId[top[0]].name}` : ""}`;
  $("#tbxCats").innerHTML = [["all", "", "All"]].concat(TB_CATS).map(([k, ic, l]) => `<button data-cat="${k}" class="${TB.cat === k ? "active" : ""}">${ic} ${l}</button>`).join("");
  const q = TB.q.trim().toLowerCase();
  let html = "";
  if (q || TB.cat !== "all") {
    let list = TB.tools.filter(t => (TB.cat === "all" || t.cat === TB.cat) && (!q || tbMatch(t, q)));
    if (q) list.sort((a, b) => (b.name.toLowerCase().startsWith(q) - a.name.toLowerCase().startsWith(q)) || tbScore(b.id).s - tbScore(a.id).s);
    html = list.length ? `<div class="tb-grid">${list.map(tbCard).join("")}</div>` : `<div class="empty">No tool matches “${esc(TB.q)}”.</div>`;
  } else {
    const pins = TB.prefs.pinned.map(id => TB.byId[id]).filter(Boolean), rec = TB.prefs.recent.map(id => TB.byId[id]).filter(Boolean).slice(0, 8);
    if (pins.length) html += `<h3 class="tb-sec">⭐ Pinned</h3><div class="tb-grid">${pins.map(tbCard).join("")}</div>`;
    if (rec.length) html += `<h3 class="tb-sec">🕘 Recent</h3><div class="tb-grid">${rec.map(tbCard).join("")}</div>`;
    TB_CATS.forEach(([k, ic, l]) => { const ts = TB.tools.filter(t => t.cat === k);
      html += `<h3 class="tb-sec">${ic} ${l} <span class="muted small">${ts.length}</span></h3><div class="tb-grid">${ts.map(tbCard).join("")}</div>`; });
  }
  $("#tbxBody").innerHTML = html;
}
$("#tbxCats").onclick = e => { const b = e.target.closest("[data-cat]"); if (b) { TB.cat = b.dataset.cat; renderToolbox(); } };
$("#tbxSearch").oninput = e => { TB.q = e.target.value; renderToolbox(); };
$("#tbxSearch").onkeydown = e => {
  if (e.key === "Escape") { e.target.value = TB.q = ""; renderToolbox(); }
  if (e.key === "Enter") { const c = $("#tbxBody .tb-card"); if (c) openTool(c.dataset.tool); }
};
async function tbPin(id) { try { TB.prefs = await api("/api/toolbox/pin/" + id, "PUT"); renderToolbox(); renderQuick(); if (TB.cur?.t.id === id) $("#toolBody [data-pin]")?.classList.toggle("on", TB.prefs.pinned.includes(id)); } catch (x) { toast(x.message, "err"); } }
$("#tbxBody").onclick = e => {
  const p = e.target.closest("[data-pin]"); if (p) return tbPin(p.dataset.pin);
  const c = e.target.closest("[data-tool]"); if (c) openTool(c.dataset.tool);
};
$("#tbxBody").onkeydown = e => { const c = e.target.closest("[data-tool]"); if (c && e.key === "Enter") openTool(c.dataset.tool); };

// ---------- dropzone & paste ----------
const TB_EXT = { heic: ["heic", "heif"], image: ["jpg", "jpeg", "png", "webp", "gif", "bmp", "tif", "tiff"], pdf: ["pdf"], mov: ["mov", "mkv", "webm", "avi", "m4v"], mp4: ["mp4"],
  audio: ["wav", "mp3", "m4a", "aac", "ogg", "flac", "opus"], csv: ["csv", "tsv"], json: ["json"], srt: ["srt", "vtt"], text: ["txt", "md", "log", "markdown"] };
const TB_KIND = { heic: "image", image: "image", pdf: "pdf", mov: "video", mp4: "video", audio: "audio", csv: "text", json: "text", srt: "text", text: "text" };
const DROP_DEFAULT = { heic: "img-convert", image: "img-compress", "image+": "img-compress", "heic+": "img-convert", pdf: "pdf-compress", "pdf+": "pdf-merge", mov: "vid-convert", mp4: "vid-compress",
  audio: "audio-convert", csv: "csv-viewer", json: "json-format", srt: "srt-text", text: "word-count", mixed: "img-zip", other: "img-zip" };
const ftypeOf = f => { const e = (f.name.split(".").pop() || "").toLowerCase(); return Object.keys(TB_EXT).find(k => TB_EXT[k].includes(e)) || "other"; };
function dropKey(files) {
  const ts = [...new Set(files.map(ftypeOf))];
  if (ts.length > 1) return ts.every(t => TB_KIND[t] === "image") ? "image+" : "mixed";
  return files.length > 1 && ["image", "heic", "pdf"].includes(ts[0]) ? ts[0] + "+" : ts[0];
}
const accepts = (t, kind) => kind === "text" ? (t.accept || []).includes("text") : (t.accept || []).includes(kind);
function toolsFor(files) {
  const kinds = [...new Set(files.map(f => TB_KIND[ftypeOf(f)] || "other"))];
  return TB.tools.filter(t => kinds.every(k => accepts(t, k)) && (files.length < 2 || t.multi || !t.server));
}
async function handleFiles(files) {
  if (!files.length) return;
  const key = dropKey(files), learned = Object.entries(TB.prefs.by_type[key] || {}).sort((a, b) => b[1] - a[1]).map(x => x[0]).find(id => TB.byId[id]);
  const id = learned || DROP_DEFAULT[key] || "img-zip";
  setMode("toolbox");
  const t = TB.byId[id];
  if (!t.server) return openTool(id, [], await files[0].text(), key, files);
  openTool(id, files, null, key);
}
function handleText(text) {
  const s = text.trim();
  const id = /^[[{]/.test(s) ? "json-format" : /-->/.test(s) ? "srt-text" : /^https?:\/\/\S+$/.test(s) ? "qr" : /^[^\n]*,[^\n]*\n[^\n]*,/.test(s) ? "csv-viewer" : /^ey[\w-]+\.[\w-]+\./.test(s) ? "jwt-decode" : "word-count";
  setMode("toolbox"); openTool(id, [], text, "paste");
}
const tbView = $("#toolboxView");
tbView.addEventListener("dragover", e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); $("#tbxDrop").classList.add("over"); } });
tbView.addEventListener("dragleave", e => { if (!tbView.contains(e.relatedTarget)) $("#tbxDrop").classList.remove("over"); });
tbView.addEventListener("drop", e => { e.preventDefault(); $("#tbxDrop").classList.remove("over"); handleFiles([...e.dataTransfer.files]); });
$("#tbxPick").onclick = () => $("#tbxFile").click();
$("#tbxFile").onchange = e => { handleFiles([...e.target.files]); e.target.value = ""; };
window.addEventListener("paste", e => {
  if (tbMode() !== "toolbox" || $("#toolModal").open || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
  const files = [...(e.clipboardData?.files || [])], text = e.clipboardData?.getData("text/plain");
  if (files.length) { e.preventDefault(); e.stopImmediatePropagation(); handleFiles(files); }
  else if (text) { e.preventDefault(); e.stopImmediatePropagation(); handleText(text); }
}, true);

// ---------- tool runner ----------
function tbField(p, v) {
  const id = "tbp_" + p.name, val = v ?? p.default ?? "";
  const help = p.help ? `<span class="muted small">${esc(p.help)}</span>` : "";
  if (p.type === "checkbox") return `<label class="check"><input type="checkbox" name="${p.name}" ${val === true || val === "true" ? "checked" : ""}> ${esc(p.label)}</label>`;
  if (p.type === "select") return `<label>${esc(p.label)}<select name="${p.name}">${p.options.map(o => `<option ${String(o) === String(val) ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>${help}</label>`;
  if (p.type === "textarea") return `<label class="wide">${esc(p.label)}<textarea name="${p.name}" id="${id}" rows="${p.name === "input" || p.name === "a" || p.name === "b" ? 7 : 3}" spellcheck="false">${esc(val)}</textarea>${help}</label>`;
  return `<label>${esc(p.label)}<input name="${p.name}" type="${["number", "color", "date"].includes(p.type) ? p.type : "text"}" ${p.type === "number" ? 'step="any"' : ""} value="${esc(val)}">${help}</label>`;
}
function tbCollect() {
  const p = {};
  $$("#tbForm [name]").forEach(el => { p[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? (el.value === "" ? "" : +el.value) : el.value; });
  return p;
}
function tbFilesHtml() {
  const c = TB.cur, t = c.t;
  return c.files.map((f, i) => `<span class="chip">${esc(f.name)} · ${fmtBytes(f.size)} <b data-rm="${i}" title="Remove">✕</b></span>`).join("") ||
    `<span class="muted small">Drop ${t.accept.filter(a => a !== "other").join(" / ") || "any"} file${t.multi ? "s" : ""} here, or</span>`;
}
function openTool(id, files = [], text = null, ftype = null, srcFiles = null) {
  const t = TB.byId[id]; if (!t) return;
  if (TB.cur) { tbFinish(TB.cur); if ($("#toolModal").open) $("#toolModal").close(); }
  TB.cur = { t, files: [...files].slice(0, t.multi ? 999 : 1), dirty: false, ftype: ftype || (files[0] ? dropKey(files) : null), url: null };
  const last = TB.prefs.last_params[id] || {}, pin = TB.prefs.pinned.includes(id);
  const others = (srcFiles || files).length ? toolsFor(srcFiles || files).filter(x => x.id !== id) : [];
  const vals = Object.fromEntries(t.params.map(p => [p.name, p.name === "input" && text != null ? text : last[p.name]]));
  const needsFiles = t.server && (t.min_files > 0 || t.accept.length);
  $("#toolBody").innerHTML = `<div class="tb-mhead"><span class="tb-ic">${tbIcon(t.cat)}</span><div class="tb-mtitle"><h3>${esc(t.name)}</h3><p class="muted small">${esc(t.desc)}</p></div>
      <span class="tb-pin ${pin ? "on" : ""}" data-pin="${t.id}" title="Pin to Quick Actions">★</span><button class="btn icon" data-close title="Close (Esc)">✕</button></div>
    ${others.length ? `<div class="tb-others"><span class="muted small">Also for this file:</span> ${others.slice(0, 8).map(o => `<button class="chip" data-switch="${o.id}">${esc(o.name)}</button>`).join("")}</div>` : ""}
    ${needsFiles ? `<div class="tb-files" id="tbFiles"><span id="tbFileList">${tbFilesHtml()}</span> <button class="btn" id="tbAdd">Choose…</button><input type="file" id="tbFileIn" ${t.multi ? "multiple" : ""} hidden></div>` : ""}
    ${!t.server && (t.accept || []).includes("text") ? `<div class="tb-files small"><button class="btn" id="tbLoadText">📂 Load text file…</button><input type="file" id="tbTextIn" accept=".txt,.md,.csv,.tsv,.json,.srt,.vtt,.log" hidden></div>` : ""}
    <form id="tbForm" class="tb-form" onsubmit="return false">${t.params.map(p => tbField(p, vals[p.name])).join("")}</form>
    ${t.server ? `<div class="actions"><span class="muted small">Runs offline on this Mac</span><div class="spacer"></div><button class="btn primary" id="tbRun">Run ▶</button></div>` : ""}
    <div id="tbOut" class="tb-out"></div>`;
  $("#toolModal").showModal();
  TB.cur.srcFiles = srcFiles || files;
  if (!t.server) { tbRunClient(); $("#tbForm").oninput = () => { TB.cur.dirty = true; clearTimeout(TB.cur.h); TB.cur.h = setTimeout(tbRunClient, 180); }; if (text != null) TB.cur.dirty = true; }
  else { $("#tbRun").onclick = tbRunServer; $("#tbAdd").onclick = () => $("#tbFileIn").click(); $("#tbFileIn").onchange = e => { tbAddFiles([...e.target.files]); e.target.value = ""; }; }
  const lt = $("#tbLoadText"); if (lt) { lt.onclick = () => $("#tbTextIn").click(); $("#tbTextIn").onchange = async e => { const f = e.target.files[0]; if (f) { $("#tbForm [name=input]").value = await f.text(); TB.cur.dirty = true; tbRunClient(); } }; }
  setTimeout(() => (($("#tbForm [name=input]") || $("#tbForm [name]"))?.focus()), 30);
}
function tbAddFiles(fs) {
  const c = TB.cur; c.files = c.t.multi ? c.files.concat(fs) : fs.slice(0, 1);
  c.ftype = c.files.length ? dropKey(c.files) : null; $("#tbFileList").innerHTML = tbFilesHtml();
}
async function tbRunClient() {
  const c = TB.cur, out = $("#tbOut"); let r;
  try { r = await c.t.run(tbCollect()); } catch (e) { r = "❌ " + e.message; }
  if (TB.cur !== c) return;
  if (typeof r === "string") r = { text: r };
  c.result = r;
  out.innerHTML = (r.html || (r.text ? `<textarea class="tb-result" readonly rows="${Math.min(16, Math.max(3, r.text.split("\n").length + 1))}">${esc(r.text)}</textarea>` : "")) +
    (r.text ? `<div class="actions"><div class="spacer"></div><button class="btn" data-dl>⬇ .txt</button><button class="btn primary" data-cp>Copy</button></div>` : "");
  r.mount?.(out);
}
async function tbRunServer() {
  const c = TB.cur, t = c.t, btn = $("#tbRun"), out = $("#tbOut");
  if (c.files.length < t.min_files) return toast("Add a file first", "err");
  const params = tbCollect(), fd = new FormData();
  c.files.forEach(f => fd.append("files", f, f.name)); fd.append("params", JSON.stringify(params));
  btn.disabled = true; btn.textContent = "Working…";
  out.innerHTML = `<div class="tb-busy"><div></div></div><p class="muted small">Processing ${c.files.length ? fmtBytes(c.files.reduce((a, f) => a + f.size, 0)) : ""} offline… ${t.cat === "media" ? "video jobs can take a minute." : ""}${t.id === "img-remove-bg" ? " First run downloads the AI model once (~170 MB)." : ""}</p>`;
  try {
    const r = await fetch("/api/toolbox/run/" + t.id, { method: "POST", body: fd });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
    if ((r.headers.get("Content-Type") || "").includes("application/json")) {
      const d = await r.json(), j = d.json, flat = j && typeof j === "object" && !Array.isArray(j) && Object.values(j).every(v => v === null || typeof v !== "object");
      c.result = { text: JSON.stringify(j, null, 2) };
      out.innerHTML = (flat ? tbKV(j) : `<pre class="tb-pre">${esc(c.result.text)}</pre>`) + `<div class="actions"><span class="muted small">${d.seconds}s</span><div class="spacer"></div><button class="btn primary" data-cp>Copy JSON</button></div>`;
    } else {
      const blob = await r.blob(), info = JSON.parse(r.headers.get("X-Tool-Info") || "{}"), cd = r.headers.get("Content-Disposition") || "";
      const star = cd.match(/filename\*=UTF-8''([^;]+)/i), name = star ? decodeURIComponent(star[1]) : (cd.match(/filename="?([^";]+)"?/i) || [, "output"])[1];
      if (c.url) URL.revokeObjectURL(c.url); c.url = URL.createObjectURL(blob);
      const pv = info.kind === "image" ? `<img src="${c.url}" class="tb-prev">` : info.kind === "video" ? `<video src="${c.url}" class="tb-prev" controls></video>` : info.kind === "audio" ? `<audio src="${c.url}" controls></audio>`
        : info.kind === "pdf" ? `<iframe src="${c.url}" class="tb-prev pdf"></iframe>` : "";
      const pct = info.in_bytes ? Math.round((1 - info.out_bytes / info.in_bytes) * 100) : null;
      out.innerHTML = pv + `<div class="actions"><span class="muted small">✓ ${esc(name)} · ${fmtBytes(blob.size)}${info.in_bytes ? ` (from ${fmtBytes(info.in_bytes)}${pct > 0 ? `, −${pct}%` : ""})` : ""} · ${info.seconds}s${info.files > 1 ? ` · ${info.files} files zipped` : ""}</span>
        <div class="spacer"></div><a class="btn primary" href="${c.url}" download="${esc(name)}">⬇ Download</a></div>`;
    }
    tbUse(t.id, { params, ftype: c.ftype });
  } catch (x) { out.innerHTML = `<p class="bad">✗ ${esc(x.message)}</p>`; }
  btn.disabled = false; btn.textContent = "Run ▶";
}
$("#toolModal").addEventListener("click", async e => {
  const c = TB.cur; if (!c) return;
  if (e.target.closest("[data-pin]")) return tbPin(c.t.id);
  const sw = e.target.closest("[data-switch]"); if (sw) { const src = c.srcFiles || c.files; const nt = TB.byId[sw.dataset.switch];
    return nt.server ? openTool(nt.id, src, null, c.ftype, src) : openTool(nt.id, [], src[0] ? await src[0].text() : null, c.ftype, src); }
  const rm = e.target.closest("[data-rm]"); if (rm) { c.files.splice(+rm.dataset.rm, 1); c.ftype = c.files.length ? dropKey(c.files) : null; return ($("#tbFileList").innerHTML = tbFilesHtml()); }
  if (e.target.closest("[data-cp]")) { c.dirty = true; await copy(c.result?.text || "", e.target.closest("[data-cp]")); return toast("Copied ✓", "ok"); }
  if (e.target.closest("[data-dl]")) { c.dirty = true; const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([c.result.text], { type: "text/plain" })), download: c.t.id + ".txt" }); a.click(); }
  const sc = e.target.closest("[data-copy-text]"); if (sc) { c.dirty = true; copy(sc.dataset.copyText); toast(sc.dataset.copyText + " copied", "ok"); }
});
$("#toolModal").addEventListener("dragover", e => { if (TB.cur?.t.server && e.dataTransfer.types.includes("Files")) { e.preventDefault(); $("#tbFiles")?.classList.add("over"); } });
$("#toolModal").addEventListener("drop", e => { if (!TB.cur?.t.server) return; e.preventDefault(); $("#tbFiles")?.classList.remove("over"); tbAddFiles([...e.dataTransfer.files]); });
function tbFinish(c) {
  if (c.finished) return;
  c.finished = true;
  if (!c.t.server && c.dirty) {
    const textareas = c.t.params.filter(p => p.type === "textarea").map(p => p.name);
    tbUse(c.t.id, { params: Object.fromEntries(Object.entries(tbCollect()).filter(([k]) => !textareas.includes(k))), ftype: c.ftype });
  }
}
$("#toolModal").addEventListener("close", () => {
  if ($("#toolModal").open || !TB.cur) return; // already reopened for another tool
  tbFinish(TB.cur); TB.cur = null;
});

// ---------- boot ----------
(async () => {
  let m = "studio"; try { m = localStorage.getItem("mode") || m; } catch {}
  document.body.dataset.mode = m;
  $$("#modeSwitch button").forEach(b => b.classList.toggle("active", b.dataset.mode === m));
  try {
    const [srv, prefs] = await Promise.all([api("/api/toolbox/tools"), api("/api/toolbox/prefs")]);
    TB.tools = srv.concat(CLIENT_TOOLS.map(t => ({ server: false, accept: [], multi: false, min_files: 0, ...t })));
    TB.byId = Object.fromEntries(TB.tools.map(t => [t.id, t])); TB.prefs = prefs;
  } catch (x) { toast("Toolbox: " + x.message, "err"); }
  setMode(m, false);
})();
