// Tab 7: Second Brain (daily check-in, weekly YouTube targets, channel learnings)
let brain = null;
const BR_FIELDS = ["recorded", "edited", "wins", "blockers", "notes"];
function fillDaily(day) {
  const f = $("#brDaily"), e = brain.daily.find(d => d.date === day) || {};
  f.date.value = day;
  BR_FIELDS.forEach(k => (f[k].value = e[k] || ""));
}
function renderBrain() {
  $("#brWeek").textContent = brain.week;
  $("#brTargets").innerHTML = ["yt-long", "yt-shorts", "yt-affiliate"].filter(id => brain.targets[id]).map(id => [id, brain.targets[id]]).map(([id, t]) => {
    const pct = t.target ? Math.min(100, Math.round((t.done / t.target) * 100)) : 0;
    return `<div class="br-target" data-ws="${id}"><div class="row-h"><b>${esc(brain.labels[id])}</b><span class="muted small">${t.done} / ${t.target}</span></div>
      <div class="progress"><div style="width:${pct}%;background:${pct >= 100 ? "var(--ok)" : "var(--accent)"}"></div></div>
      <div class="row-h"><span><button class="btn icon" data-d="-1">−</button> <button class="btn icon" data-d="1">+</button></span>
      <label class="inline">Target <input type="number" min="0" value="${t.target}" data-t></label></div></div>`;
  }).join("");
  $$("#brTargets .br-target").forEach(el => {
    const id = el.dataset.ws, t = brain.targets[id];
    $$("[data-d]", el).forEach(b => b.onclick = () => saveTarget(id, { done: Math.max(0, t.done + +b.dataset.d) }));
    $("[data-t]", el).onchange = e => saveTarget(id, { target: +e.target.value });
  });
  $("#brLearnings").innerHTML = brain.learnings.map(l => `<li>${esc(l.text)} <button class="btn icon danger" data-del="${l.id}" title="Delete">✕</button></li>`).join("") || `<li class="muted">No learnings yet.</li>`;
  $$("#brLearnings [data-del]").forEach(b => b.onclick = async () => { brain = await api("/api/brain/learnings/" + b.dataset.del, "DELETE"); renderBrain(); });
  $("#brHistory").innerHTML = brain.daily.map(d => `<button type="button" class="chip" data-day="${d.date}">${d.date}${d.wins ? " ✓" : ""}</button>`).join("");
  $$("#brHistory [data-day]").forEach(b => b.onclick = () => fillDaily(b.dataset.day));
}
async function saveTarget(id, body) {
  try { brain = await api("/api/brain/targets/" + id, "PUT", body); renderBrain(); } catch (x) { toast(x.message, "err"); }
}
async function loadBrain() {
  brain = await api("/api/brain");
  renderBrain();
  fillDaily($("#brDaily").date.value || brain.today);
}
$("#brDate").onchange = e => fillDaily(e.target.value);
$("#brDaily").onsubmit = async e => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(e.target));
  try { brain = await api("/api/brain/daily", "PUT", body); renderBrain(); toast("Check-in saved", "ok"); } catch (x) { toast(x.message, "err"); }
};
$("#brLearnForm").onsubmit = async e => {
  e.preventDefault();
  try { brain = await api("/api/brain/learnings", "POST", { text: e.target.text.value }); e.target.reset(); renderBrain(); } catch (x) { toast(x.message, "err"); }
};
