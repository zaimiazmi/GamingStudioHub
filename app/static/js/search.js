// Cmd+K global search & recall
let hits = [], sel = 0, timer;
function openSearch() { $("#searchInput").value = ""; $("#searchResults").innerHTML = ""; hits = []; openModal("searchModal"); $("#searchInput").focus(); }
$("#searchBtn").onclick = openSearch;
document.addEventListener("keydown", e => {
  if (!((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) return;
  e.preventDefault();
  if (document.body.dataset.mode === "toolbox") { $("#toolModal").open && $("#toolModal").close(); $("#tbxSearch").focus(); $("#tbxSearch").select(); } else openSearch();
});
function paint() { $$("#searchResults .hit").forEach((el, i) => el.classList.toggle("sel", i === sel)); }
$("#searchInput").oninput = e => {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    hits = await api("/api/search?q=" + encodeURIComponent(e.target.value)); sel = 0;
    $("#searchResults").innerHTML = hits.map((h, i) => `<div class="hit" data-i="${i}"><span class="k">${h.type}</span><b>${esc(h.title)}</b><div class="s">${esc(h.sub)} — ${esc(h.snip)}</div></div>`).join("") || (e.target.value.length > 1 ? '<div class="hit muted">No results</div>' : "");
    $$("#searchResults .hit[data-i]").forEach(el => el.onclick = () => go(hits[+el.dataset.i])); paint();
  }, 150);
};
$("#searchInput").onkeydown = e => {
  if (e.key === "ArrowDown") { sel = Math.min(sel + 1, hits.length - 1); paint(); e.preventDefault(); }
  if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); paint(); e.preventDefault(); }
  if (e.key === "Enter" && hits[sel]) go(hits[sel]);
};
function go(h) {
  $("#searchModal").close();
  if (h.type === "project") { showTab("pipeline"); state.filter = "all"; $("#wsFilter").value = "all"; renderBoard(); openDrawer(h.id); }
  else if (h.type === "script") { showTab("studio"); curKey = null; loadStudio(h.id); }
  else if (h.type === "note") { showTab("notebook"); nbTag = "All"; loadNotebook(); }
  else if (h.type === "prompt") { showTab("prompts"); pCat = "All"; loadPrompts(); }
}
