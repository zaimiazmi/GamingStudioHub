// Zaimi Vocab & Title Bank panel (Script & Bible Studio) — /api/vocab
let vcBank = null, vcCat = "all";
async function loadVocab() { vcBank = await api("/api/vocab"); renderVocab(); }
function renderVocab() {
  const cats = vcBank.categories, q = $("#vcSearch").value.trim().toLowerCase();
  const total = Object.values(cats).reduce((n, c) => n + c.words.length, 0);
  $("#vcCount").textContent = `${total} words · ${vcBank.templates.length} title templates`;
  $("#vcCats").innerHTML = [["all", "All"], ...Object.entries(cats).map(([k, c]) => [k, `${c.name} (${c.words.length})`])]
    .map(([k, n]) => `<button data-c="${k}" class="${k === vcCat ? "active" : ""}">${esc(n)}</button>`).join("");
  $$("#vcCats button").forEach(b => b.onclick = () => { vcCat = b.dataset.c; renderVocab(); });
  const rows = Object.entries(cats).filter(([k]) => vcCat === "all" || k === vcCat)
    .flatMap(([k, c]) => c.words.filter(w => !q || w.toLowerCase().includes(q)).map(w => [k, w]));
  $("#vcWords").innerHTML = rows.map(([k, w]) => `<span class="vc-chip" data-w="${esc(w)}" title="Click to insert into the title box">${esc(w)}<i data-k="${k}" data-w="${esc(w)}" title="Remove">×</i></span>`).join("") || '<span class="muted small">No matches</span>';
  $$("#vcWords .vc-chip").forEach(c => c.onclick = e => {
    if (e.target.tagName === "I") return vcDel(e.target.dataset.k, e.target.dataset.w);
    const t = $("#vcTitle"); t.value = (t.value + " " + c.dataset.w.toUpperCase()).trim();
  });
  $("#vcTplCount").textContent = `Title templates (${vcBank.templates.length})`;
  $("#vcTemplates").innerHTML = vcBank.templates.map(t => `<div class="t">${esc(t)}</div>`).join("");
}
async function vcDel(category, word) { vcBank = await api("/api/vocab/word", "DELETE", { category, word }); renderVocab(); }
document.addEventListener("input", e => { if (e.target.id === "vcSearch" && vcBank) renderVocab(); });
document.addEventListener("click", async e => {
  const id = e.target.id;
  try {
    if (id === "vcGen") $("#vcTitle").value = (await api("/api/vocab/generate")).title;
    else if (id === "vcAdd") {
      const cat = vcCat === "all" ? "exclamations" : vcCat, w = $("#vcNew").value.trim();
      if (!w) return;
      vcBank = await api("/api/vocab/word", "POST", { category: cat, word: w }); $("#vcNew").value = ""; renderVocab();
      toast(`Added “${w}” to ${vcBank.categories[cat].name}`);
    } else if (id === "vcTplAdd") {
      vcBank = await api("/api/vocab/template", "POST", { template: $("#vcTplNew").value }); $("#vcTplNew").value = ""; renderVocab();
    } else if (id === "vcKanban") {
      const title = $("#vcTitle").value.trim();
      if (!title) return toast("Generate or type a title first", "err");
      await api("/api/projects", "POST", { workspace: "yt-shorts", title });
      toast("➕ Sent to Kanban Idea (YouTube: Shorts)");
      if (typeof loadProjects === "function") loadProjects();
    }
  } catch (x) { toast(x.message, "err"); }
});
