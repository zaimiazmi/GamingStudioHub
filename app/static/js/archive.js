// Card 3 — Archive Batch Queue (status tracker only)
const AR = { filter: "all", items: [] };
const AR_LABEL = { pending: "Pending", rough_cut: "Rough-Cut Done", shorts: "Shorts Done" };
function renderArchive() {
  const c = k => AR.items.filter(i => i.status === k).length;
  $("#arCounts").textContent = `${c("pending")} pending · ${c("rough_cut")} rough-cut · ${c("shorts")} shorts`;
  $("#arFilter").innerHTML = ["all", "pending", "rough_cut", "shorts"].map(k => `<button data-f="${k}" class="${AR.filter === k ? "active" : ""}">${k === "all" ? "All" : AR_LABEL[k]}</button>`).join("");
  const rows = AR.items.filter(i => AR.filter === "all" || i.status === AR.filter);
  $("#arList").innerHTML = rows.map(i => `<div class="ar-row" data-path="${esc(i.path)}"><span class="ar-name" title="${esc(i.path)}">${esc(i.name)}</span>
    <select class="ar-status">${Object.entries(AR_LABEL).map(([k, l]) => `<option value="${k}" ${k === i.status ? "selected" : ""}>${l}</option>`).join("")}</select>
    <button class="btn" data-act="cut">Rough-Cut</button><button class="btn" data-act="short">→ Shorts</button><button class="btn" data-act="rm" title="Remove from queue">✕</button></div>`).join("") || `<p class="muted small">Queue empty — scan an archive folder.</p>`;
}
async function loadArchive() { try { AR.items = await api("/api/lab/archive"); renderArchive(); } catch {} }
$("#arBrowse").onclick = () => api("/api/pick-file", "POST", { kind: "video" }).then(r => r.path && ($("#arFolder").value = r.path.replace(/\/[^/]*$/, "")));
$("#arScan").onclick = async () => { try { AR.items = await api("/api/lab/archive/scan", "POST", { folder: $("#arFolder").value }); renderArchive(); } catch (x) { toast(x.message, "err"); } };
$("#arFilter").onclick = e => { const b = e.target.closest("[data-f]"); if (b) { AR.filter = b.dataset.f; renderArchive(); } };
$("#arList").onchange = async e => {
  const row = e.target.closest(".ar-row"); if (!row) return;
  AR.items = await api("/api/lab/archive/status", "POST", { path: row.dataset.path, status: e.target.value }); renderArchive();
};
$("#arList").onclick = async e => {
  const b = e.target.closest("[data-act]"), row = e.target.closest(".ar-row"); if (!b) return;
  const path = row.dataset.path;
  if (b.dataset.act === "short") { $("#shSource").value = path; toast("Loaded into Smart Shorts Slicer", "ok"); }
  else if (b.dataset.act === "rm") { AR.items = await api("/api/lab/archive/status", "POST", { path, remove: true }); renderArchive(); }
  else { // rough-cut; status flips to Rough-Cut Done server-side when the job finishes
    await runJob("/api/lab/rough-cut", { source: path }, $("#arJob"), b);
    const t = setInterval(async () => { await loadArchive(); if (!$("#arJob").querySelector(".progress") || /Done|✗/.test($("#arJob").textContent)) clearInterval(t); }, 4000);
  }
};
