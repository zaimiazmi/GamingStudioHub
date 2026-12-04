// Top bar: Arsenal & Active Stack modal (live install status + 1-click trigger prompts)
let arsenalItems = [];
$("#arsenalBtn").onclick = async () => {
  try { arsenalItems = await api("/api/arsenal"); } catch (x) { return toast(x.message, "err"); }
  const groups = {};
  arsenalItems.forEach((it, i) => (groups[it.kind] ||= []).push([it, i]));
  $("#arsenalBody").innerHTML = Object.entries(groups).map(([kind, items]) => `<h4 class="sub">${esc(kind)}s</h4>` + items.map(([it, i]) =>
    `<div class="ars"><div><b>${esc(it.name)}</b> ${it.ok ? '<span class="off">100% Offline</span>' : '<span class="off no">Not installed</span>'}
      <div class="muted small">${esc(it.detail)}</div></div><button class="btn" data-copy="${i}">Copy Trigger Prompt</button></div>`).join("")).join("");
  $$("#arsenalBody [data-copy]").forEach(b => b.onclick = () => copy(arsenalItems[+b.dataset.copy].prompt, b));
  openModal("arsenalModal");
};
