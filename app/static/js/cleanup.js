// 🧹 Storage & Cache: click the disk badge → Hub caches with sizes → move selected / everything to the macOS Trash
async function cleanupOpen() {
  const m = $("#cleanupModal"), body = $("#cleanupBody");
  body.innerHTML = `<p class="muted">Measuring…</p>`;
  if (!m.open) m.showModal();
  let s;
  try { s = await api("/api/cleanup"); } catch (e) { body.innerHTML = `<p>${esc(e.message)}</p>`; return; }
  body.innerHTML = `
    <h3>🧹 Storage & Cache <span class="muted small">${fmtBytes(s.total)} in Hub caches</span></h3>
    <p class="muted small">Everything goes to the macOS <b>Trash</b> (restore from there; empty the Trash to free the space). Videos, exports, CapCut drafts and your data are never touched. CapCut's own cache: CapCut → Settings → Cache.</p>
    ${s.groups.map(g => `
      <details ${g.items.length ? "open" : ""}><summary style="display:flex;gap:8px;align-items:center;cursor:pointer"><input type="checkbox" style="width:auto;margin:0" title="Select all in this group" onclick="event.stopPropagation()" data-grp="${g.id}" ${g.items.length ? "" : "disabled"}>
        <b>${esc(g.label)}</b> <span class="muted">${fmtBytes(g.size)} · ${g.items.length} item(s)</span></summary>
        <p class="muted small">${esc(g.note)}</p>
        ${g.items.map(i => `<div class="small" style="display:flex;gap:8px;align-items:center;padding:2px 0 2px 24px"><input type="checkbox" style="width:auto;margin:0" data-path="${esc(i.path)}" data-g="${g.id}"> <span style="flex:1">${esc(i.name)}</span><span class="muted">${fmtBytes(i.size)}</span></div>`).join("")}
      </details>`).join("")}
    <div class="row" style="margin-top:12px;justify-content:flex-end">
      <button class="btn" id="cleanClose">Close</button>
      <button class="btn" id="cleanSel">🗑 Move selected to Trash</button>
      <button class="btn primary" id="cleanAll" ${s.total ? "" : "disabled"}>🧹 Clear all (${fmtBytes(s.total)})</button>
    </div>`;
  body.querySelectorAll("[data-grp]").forEach(c => c.onchange = () => body.querySelectorAll(`[data-g="${c.dataset.grp}"]`).forEach(x => (x.checked = c.checked)));
  const go = async (payload, n) => {
    if (!confirm(`Move ${n} to the macOS Trash?`)) return;
    try { const r = await api("/api/cleanup/trash", "POST", payload); toast(`Moved ${r.moved} item(s) to Trash · ${fmtBytes(r.freed)} (empty the Trash to free it)`); loadStorage(); cleanupOpen(); }
    catch (e) { toast(e.message, "error"); }
  };
  $("#cleanClose").onclick = () => m.close();
  $("#cleanSel").onclick = () => { const p = [...body.querySelectorAll("[data-path]:checked")].map(x => x.dataset.path); p.length ? go({ paths: p }, p.length + " item(s)") : toast("Tick something first"); };
  $("#cleanAll").onclick = () => go({ all: true }, "ALL Hub caches (" + fmtBytes(s.total) + ")");
}
document.addEventListener("click", e => { if (e.target.closest("#storageBadge")) cleanupOpen(); });
