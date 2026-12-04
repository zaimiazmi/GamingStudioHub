// 📥 AIO Inbox: drop raw videos in one folder → the Hub builds a CapCut draft from "AIO Draft" for each new one
const AIO_ICON = { existing: "📦 already there", copying: "⏳ copying…", queued: "🕒 queued", working: "⚙️ building draft…", done: "✅ draft ready", error: "⚠️ error" };

async function aioLoad() {
  const box = $("#aioPanel");
  if (!box) return;
  let s;
  try { s = await api("/api/lab/aio"); } catch (e) { box.innerHTML = `<p class="muted small">${esc(e.message)}</p>`; return; }
  const tpl = s.templates.filter(n => n !== "AIO Draft").map(n => `<option ${n === s.template ? "selected" : ""}>${esc(n)}</option>`).join("");
  box.innerHTML = `
    <h4>📥 AIO Inbox <span class="muted small">${s.enabled ? "watching" : "off"}${s.active ? " · template: " + esc(s.active) : " · ⚠️ no AIO Draft found"}</span></h4>
    <div class="file-pick"><input id="aioFolder" value="${esc(s.folder)}" placeholder="Folder to watch (Desktop or external drive)"><button class="btn" id="aioBrowse">Browse…</button></div>
    <div class="row">
      <label class="check"><input id="aioOn" type="checkbox" ${s.enabled ? "checked" : ""}> Auto-build new videos</label>
      <label>Template<select id="aioTpl"><option value="AIO Draft">AIO Draft</option>${tpl}</select></label>
      <label>Target (min)<input id="aioTarget" type="number" min="0" max="60" value="${s.target_min}"></label>
      <label>Pauses &gt; (s)<input id="aioGap" type="number" min="0.5" max="4" step="0.1" value="${s.gap}"></label>
      <label>Voice (dB)<input id="aioMic" type="number" min="0" max="20" value="${s.mic_db}"></label>
      <button class="btn primary" id="aioSave">Save</button>
    </div>
    <p class="muted small">Videos already in the folder are left alone (🔨 to build one). New videos are built once they finish copying, one at a time, when the Lab is idle. Your videos are never touched.</p>
    <div class="aio-list">${s.items.map(it => `
      <div class="row small"><span>${AIO_ICON[it.status] || esc(it.status)}</span><b>${esc(it.name)}</b>
        ${it.draft ? `<span class="muted">→ ${esc([].concat(it.draft).join(", "))}</span>` : ""}
        ${it.error ? `<span class="muted">${esc(it.error)}</span>` : ""}
        ${["existing", "error", "done"].includes(it.status) ? `<button class="btn" data-aio="${esc(it.path)}">🔨 ${it.status === "existing" ? "Build now" : "Rebuild"}</button>` : ""}
      </div>`).join("") || `<p class="muted small">No videos yet.</p>`}</div>`;
  $("#aioTpl").value = s.template;
  $("#aioBrowse").onclick = () => api("/api/pick-file", "POST", { kind: "video" }).then(r => r.path && ($("#aioFolder").value = r.path.replace(/\/[^/]*$/, "")));
  $("#aioSave").onclick = () => api("/api/lab/aio", "POST", { folder: $("#aioFolder").value, enabled: $("#aioOn").checked, template: $("#aioTpl").value,
    target_min: +$("#aioTarget").value, gap: +$("#aioGap").value, mic_db: +$("#aioMic").value })
    .then(() => { toast("AIO Inbox saved"); aioLoad(); }).catch(e => toast(e.message, "error"));
  box.querySelectorAll("[data-aio]").forEach(b => b.onclick = () => api("/api/lab/aio/build", "POST", { path: b.dataset.aio }).then(() => { toast("Queued"); aioLoad(); }));
}
aioLoad();
setInterval(() => { if (!document.hidden && !$("#aioPanel :focus")) aioLoad(); }, 15000);
