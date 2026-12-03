// Tab 1 — Pipeline board
async function loadProjects() { state.projects = await api("/api/projects"); renderBoard(); }
function renderBoard() {
  const today = new Date().toISOString().slice(0, 10), last = state.presets.stages.at(-1);
  const list = state.projects.filter(p => state.filter === "all" || p.workspace === state.filter);
  $("#board").innerHTML = state.presets.stages.map(st => {
    const cards = list.filter(p => p.stage === st).sort((a, b) => (a.date || "9").localeCompare(b.date || "9"));
    return `<div class="col" data-stage="${esc(st)}"><div class="col-head">${esc(st)}<span class="count">${cards.length}</span></div><div class="col-body">${cards.map(p => {
      const w = ws(p.workspace), late = p.date && p.date < today && st !== last;
      return `<div class="card" draggable="true" data-id="${p.id}" style="--ws:${w.color}">
        <div class="t">${esc(p.title)}</div><div class="meta">
          <span class="chip ws">${esc(w.label)}</span>${w.status === "coming_soon" ? '<span class="chip soon">Coming Soon</span>' : ""}
          ${p.subject ? `<span class="chip">${esc(p.subject)}</span>` : ""}${p.date ? `<span class="chip ${late ? "late" : ""}">📅 ${p.date}</span>` : ""}</div>
        <div class="qcbar" title="QC ${(p.qc || []).filter(Boolean).length}/5">${(p.qc || []).map(q => `<i class="${q ? "on" : ""}"></i>`).join("")}</div></div>`;
    }).join("")}</div></div>`;
  }).join("");
  $$(".card").forEach(c => {
    c.ondragstart = e => { e.dataTransfer.setData("text/plain", c.dataset.id); c.classList.add("dragging"); };
    c.ondragend = () => c.classList.remove("dragging");
    c.onclick = () => openDrawer(c.dataset.id);
  });
  $$(".col").forEach(col => {
    col.ondragover = e => { e.preventDefault(); col.classList.add("over"); };
    col.ondragleave = e => { if (!col.contains(e.relatedTarget)) col.classList.remove("over"); };
    col.ondrop = async e => {
      e.preventDefault(); col.classList.remove("over");
      const id = e.dataTransfer.getData("text/plain"), p = state.projects.find(x => x.id === id);
      if (!p || p.stage === col.dataset.stage) return;
      try { await api("/api/projects/" + id, "PUT", { stage: col.dataset.stage }); await loadProjects(); }
      catch (x) { toast(x.message, "err"); if (col.dataset.stage === last) openDrawer(id, true); }
    };
  });
}
