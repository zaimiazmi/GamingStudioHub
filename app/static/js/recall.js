// Second Brain → Chat & Session Recall (timeline, search/tags, Copy Resume Prompt, Full Studio Context .md)
const RC = { items: [], tags: [], tag: "", q: "", timer: null };
const RC_ICON = { "Claude Code": "🟣", "Gemini Pro": "🔷", "Editing": "🎬", "Strategy": "🧭" };
async function loadRecall() {
  try {
    const d = await api(`/api/recall?q=${encodeURIComponent(RC.q)}&tag=${encodeURIComponent(RC.tag)}`);
    RC.items = d.items; RC.tags = d.tags;
    $("#rcCount").textContent = `${d.total} session${d.total === 1 ? "" : "s"}`;
    const sel = $("#rcForm").tag;
    if (!sel.options.length) sel.innerHTML = d.tags.map(t => `<option>${esc(t)}</option>`).join("");
    if (!$("#rcForm").date.value) $("#rcForm").date.value = new Date().toLocaleDateString("en-CA");
    renderRecall();
  } catch (x) { toast(x.message, "err"); }
}
function renderRecall() {
  $("#rcTags").innerHTML = [["", "All"]].concat(RC.tags.map(t => [t, RC_ICON[t] + " " + t])).map(([k, l]) => `<button data-tag="${esc(k)}" class="${RC.tag === k ? "active" : ""}">${esc(l)}</button>`).join("");
  $("#rcList").innerHTML = RC.items.map(e => `<div class="rc-card" data-id="${e.id}">
      <div class="row-h"><b>${RC_ICON[e.tag] || ""} ${esc(e.title)}</b><span class="muted small">${esc(e.date)} · ${esc(e.tag)}</span></div>
      ${e.summary ? `<p>${esc(e.summary)}</p>` : ""}
      ${e.decisions ? `<p class="small"><b>Decisions:</b> ${esc(e.decisions)}</p>` : ""}
      ${e.next_steps ? `<p class="small"><b>Next:</b> ${esc(e.next_steps)}</p>` : ""}
      <div class="rc-acts"><button class="btn primary" data-a="resume">📋 Copy Resume Prompt</button><button class="btn" data-a="ctx">📦 Copy Full Studio Context (.md)</button>
        <a class="btn" href="/api/recall/context?id=${e.id}&download=1" data-a="dl">⬇ Download Context .md</a><span class="spacer"></span>
        <button class="btn icon" data-a="edit" title="Edit">✎</button><button class="btn icon danger" data-a="del" title="Delete">✕</button></div></div>`).join("")
    || `<div class="empty">${RC.q || RC.tag ? "No sessions match." : "No sessions yet. Save a summary of your last Claude or Gemini chat to resume it later in one click."}</div>`;
}
function rcFill(e = {}) {
  const f = $("#rcForm");
  ["id", "title", "summary", "decisions", "next_steps", "prompt"].forEach(k => (f[k].value = e[k] || ""));
  f.tag.value = e.tag || RC.tags[0] || "Claude Code"; f.date.value = e.date || new Date().toLocaleDateString("en-CA");
  $("#rcSave").textContent = e.id ? "Update session" : "Save session";
}
$("#rcForm").onsubmit = async ev => {
  ev.preventDefault();
  const body = Object.fromEntries(new FormData(ev.target)), id = body.id; delete body.id;
  try { await api("/api/recall" + (id ? "/" + id : ""), id ? "PUT" : "POST", body); toast(id ? "Session updated" : "Session saved ✓", "ok"); rcFill(); loadRecall(); tbUse?.("studio:recall"); }
  catch (x) { toast(x.message, "err"); }
};
$("#rcReset").onclick = () => rcFill();
$("#rcCtxAll").onclick = async e => { const d = await api("/api/recall/context"); await copy(d.text, e.target); toast("Studio context copied — paste into a new chat", "ok"); };
$("#rcSearch").oninput = e => { clearTimeout(RC.timer); RC.timer = setTimeout(() => { RC.q = e.target.value.trim(); loadRecall(); }, 200); };
$("#rcTags").onclick = e => { const b = e.target.closest("[data-tag]"); if (b) { RC.tag = b.dataset.tag; loadRecall(); } };
$("#rcList").onclick = async e => {
  const b = e.target.closest("[data-a]"), card = e.target.closest(".rc-card"); if (!b || !card) return;
  const id = card.dataset.id, item = RC.items.find(x => x.id === id);
  if (b.dataset.a === "dl") return tbUse?.("studio:recall");
  e.preventDefault();
  try {
    if (b.dataset.a === "resume") { const d = await api("/api/recall/resume/" + id); await copy(d.text, b); toast("Resume prompt copied ✓", "ok"); tbUse?.("studio:recall"); }
    if (b.dataset.a === "ctx") { const d = await api("/api/recall/context?id=" + id); await copy(d.text, b); toast(`Full context copied (${Math.round(d.text.length / 1000)}k chars)`, "ok"); tbUse?.("studio:recall"); }
    if (b.dataset.a === "edit") { rcFill(item); $("#rcForm").scrollIntoView({ behavior: "smooth", block: "center" }); $("#rcForm").title.focus({ preventScroll: true }); }
    if (b.dataset.a === "del" && confirm(`Delete session “${item.title}”? This can't be undone.`)) { await api("/api/recall/" + id, "DELETE"); toast("Session deleted", "ok"); loadRecall(); }
  } catch (x) { toast(x.message, "err"); }
};
$("#recallBtn").onclick = () => { goStudio("brain", "#recallPanel"); tbUse("studio:recall"); };
