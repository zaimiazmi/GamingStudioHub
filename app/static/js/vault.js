// Tab 5 — CapCut & Time-Machine
async function loadVault() {
  const d = await api("/api/capcut/drafts"), b = await api("/api/capcut/backups");
  $("#capPath").textContent = d.path;
  $("#draftList").innerHTML = !d.exists ? '<div class="empty">CapCut drafts folder not found.</div>' : !d.drafts.length ? '<div class="empty">No drafts found.</div>' :
    d.drafts.map(x => `<div class="draft"><div class="name">🎬 ${esc(x.name)}</div><div class="info">Modified ${fmtTime(x.mtime)} · ${fmtBytes(x.size)}</div>
      <div class="r"><span class="badge ${x.backups ? "ok" : "no"}">${x.backups ? x.backups + " backup(s)" : "No backup"}</span><div class="spacer"></div>
      <button class="btn primary" data-bk="${esc(x.name)}">Backup Draft</button></div></div>`).join("");
  $$("[data-bk]").forEach(btn => btn.onclick = async () => {
    btn.disabled = true; btn.textContent = "Backing up…";
    try { const r = await api("/api/capcut/backup", "POST", { name: btn.dataset.bk }); toast("Backed up → " + r.backup, "ok"); loadVault(); } catch (x) { toast(x.message, "err"); btn.disabled = false; btn.textContent = "Backup Draft"; }
  });
  $("#backupList").innerHTML = b.length ? b.map(x => `<div class="backup"><strong>${esc(x.draft)}</strong><span class="muted">${fmtStamp(x.stamp)}</span><div class="spacer"></div><button class="btn" data-rs="${esc(x.id)}">Restore</button></div>`).join("") : '<div class="empty">No backups yet.</div>';
  $$("[data-rs]").forEach(btn => btn.onclick = async () => {
    if (!confirm("Restore this backup? The current draft is backed up first.")) return;
    try { const r = await api("/api/capcut/restore", "POST", { id: btn.dataset.rs }); toast(`Restored ${r.restored}` + (r.safety_backup ? " (safety backup made)" : ""), "ok"); loadVault(); } catch (x) { toast(x.message, "err"); }
  });
}
$("#rescan").onclick = loadVault;
