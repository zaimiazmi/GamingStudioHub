// Tab 6 — Prompt Vault
let prompts = [], pCat = "All", editP = null;
async function loadPrompts() {
  prompts = await api("/api/prompts");
  const cats = ["All", ...new Set(prompts.map(p => p.category))];
  $("#pFilter").innerHTML = cats.map(c => `<button class="${c === pCat ? "active" : ""}">${esc(c)}</button>`).join("");
  $$("#pFilter button").forEach(b => b.onclick = () => { pCat = b.textContent; loadPrompts(); });
  $("#promptGrid").innerHTML = prompts.filter(p => pCat === "All" || p.category === pCat).map(p => `<div class="prompt">
    <div class="ph"><strong>${esc(p.title)}</strong><span class="cat ${/claude/i.test(p.category) ? "claude" : ""}">${esc(p.category)}</span></div>
    <pre>${esc(p.text)}</pre><div class="pa"><button class="btn primary" data-c="${p.id}">⧉ Copy</button><div class="spacer"></div><button class="btn" data-e="${p.id}">Edit</button><button class="btn danger" data-d="${p.id}">✕</button></div></div>`).join("");
  $$("[data-c]").forEach(b => b.onclick = () => copy(prompts.find(p => p.id === b.dataset.c).text, b));
  $$("[data-e]").forEach(b => b.onclick = () => openPrompt(prompts.find(p => p.id === b.dataset.e)));
  $$("[data-d]").forEach(b => b.onclick = async () => { if (confirm("Delete prompt?")) { await api("/api/prompts/" + b.dataset.d, "DELETE"); loadPrompts(); } });
}
function openPrompt(p) {
  editP = p || null; const f = $("#promptForm"); f.reset();
  f.title.value = p?.title || ""; f.category.value = p?.category || "Gemini Pro"; f.text.value = p?.text || ""; openModal("promptModal");
}
$("#newPrompt").onclick = () => openPrompt(null);
$("#promptForm").onsubmit = async e => {
  e.preventDefault(); const f = e.target;
  try { await api("/api/prompts", "POST", { id: editP?.id, title: f.title.value, category: f.category.value, text: f.text.value, workspace: editP?.workspace || "" }); $("#promptModal").close(); loadPrompts(); } catch (x) { toast(x.message, "err"); }
};
