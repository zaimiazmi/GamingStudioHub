// Tab 3 — Script & Bible Studio with version recall
let curKey = null, saved = "";
const mdInput = $("#mdInput");
async function loadStudio(openKey) {
  const f = await api("/api/scripts");
  const list = (title, items, area) => `<div class="label">${title}${area ? `<button data-new="${area}">+ New</button>` : ""}</div>` +
    (items.length ? items.map(i => `<div class="file ${i.key === curKey ? "active" : ""}" data-key="${esc(i.key)}">${area ? "📝" : "📖"} ${esc(i.name.replace(/\.md$/, ""))}</div>`).join("") : '<div class="muted small" style="padding:4px 8px">empty</div>');
  $("#fileList").innerHTML = list("Bibles", f.bible) + list("YouTube scripts", f.youtube, "youtube") + list("PRISM+ scripts", f.prism, "prism");
  $$("#fileList .file").forEach(el => el.onclick = () => openFile(el.dataset.key));
  $$("#fileList [data-new]").forEach(b => b.onclick = () => newScript(b.dataset.new));
  if (openKey) openFile(openKey, true); else if (!curKey) openFile("bible/youtube_bible.md", true);
}
async function openFile(key, force) {
  if (!force && curKey && mdInput.value !== saved && !confirm("Discard unsaved changes?")) return;
  try {
    const d = await api("/api/scripts/file?key=" + encodeURIComponent(key));
    curKey = key; saved = mdInput.value = d.content; mdInput.disabled = false;
    $("#curFile").textContent = key; $("#delFileBtn").style.display = key.startsWith("bible/") ? "none" : "";
    $$("#fileList .file").forEach(el => el.classList.toggle("active", el.dataset.key === key));
    renderMd(); loadVersions();
  } catch (x) { toast(x.message, "err"); }
}
function renderMd() { $("#mdPreview").innerHTML = md(mdInput.value); $("#dirty").textContent = mdInput.value !== saved ? "● unsaved" : ""; }
mdInput.oninput = renderMd;
mdInput.onkeydown = e => { if (e.key === "Tab") { e.preventDefault(); mdInput.setRangeText("  ", mdInput.selectionStart, mdInput.selectionEnd, "end"); renderMd(); } };
async function loadVersions() {
  const v = await api("/api/scripts/versions?key=" + encodeURIComponent(curKey));
  $("#versions").innerHTML = `<option value="">⟲ Version history (${v.length})</option>` + v.map(x => `<option value="${esc(x.id)}">${fmtStamp(x.stamp)} · ${x.size}B</option>`).join("");
}
$("#versions").onchange = async e => {
  if (!e.target.value) return;
  const d = await api("/api/scripts/version?id=" + encodeURIComponent(e.target.value));
  if (confirm("Load this version into the editor? (Save to keep it; current text stays in history once saved.)")) { mdInput.value = d.content; renderMd(); }
  e.target.value = "";
};
async function saveFile() {
  if (!curKey) return;
  try { await api("/api/scripts/file", "PUT", { key: curKey, content: mdInput.value }); saved = mdInput.value; renderMd(); loadVersions(); toast("Saved + snapshot", "ok"); } catch (x) { toast(x.message, "err"); }
}
$("#saveFileBtn").onclick = saveFile;
document.addEventListener("keydown", e => { if ((e.metaKey || e.ctrlKey) && e.key === "s" && $("#tab-studio").classList.contains("active")) { e.preventDefault(); saveFile(); } });
async function newScript(area) {
  let n = prompt("Script name:"); if (!n) return;
  n = n.trim().replace(/\s+/g, "-").replace(/\.md$/, "");
  try { await api("/api/scripts/file", "PUT", { key: `${area}/${n}.md`, content: `# ${n}\n\n`, create: true }); curKey = null; await loadStudio(`${area}/${n}.md`); } catch (x) { toast(x.message, "err"); }
}
$("#delFileBtn").onclick = async () => {
  if (!curKey || !confirm(`Delete ${curKey}? (a snapshot stays in /backups/scripts)`)) return;
  await api("/api/scripts/file?key=" + encodeURIComponent(curKey), "DELETE"); curKey = null; mdInput.value = saved = ""; mdInput.disabled = true; loadStudio();
};
$$("#viewMode button").forEach(b => b.onclick = () => { $$("#viewMode button").forEach(x => x.classList.toggle("active", x === b)); $("#panes").className = "panes " + b.dataset.mode; });
window.addEventListener("beforeunload", e => { if (curKey && mdInput.value !== saved) e.preventDefault(); });
