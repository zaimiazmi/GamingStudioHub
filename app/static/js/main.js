// Boot + tab routing
const LOADERS = { pipeline: loadProjects, lab: () => { loadLab(); loadGallery(); }, studio: () => { loadStudio(); loadVocab(); }, notebook: loadNotebook, vault: loadVault, prompts: loadPrompts, brain: () => { loadBrain(); loadRecall(); } };
function showTab(name) {
  $$("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
  $$(".tab").forEach(s => s.classList.toggle("active", s.id === "tab-" + name));
  try { localStorage.setItem("tab", name); } catch {}
  LOADERS[name]?.();
}
$$("#tabs button").forEach(b => b.onclick = () => showTab(b.dataset.tab));
(async () => {
  state.presets = await api("/api/presets");
  try { state.filter = localStorage.getItem("wsFilter") || "all"; } catch {}
  initFilter(); loadStorage(); setInterval(loadStorage, 30000);
  let t = "pipeline"; try { t = localStorage.getItem("tab") || t; } catch {}
  showTab(LOADERS[t] ? t : "pipeline");
})();
