// Shared helpers + global state
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const state = { presets: { stages: [], workspaces: [] }, projects: [], filter: "all" };
const ws = id => state.presets.workspaces.find(w => w.id === id) || { label: id, qc: [], color: "#888" };

async function api(url, method = "GET", body) {
  const r = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}
const fmtBytes = b => { const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0; while (b >= 1024 && i < 4) { b /= 1024; i++; } return b.toFixed(i > 2 ? 1 : 0) + " " + u[i]; };
const fmtTime = t => new Date(t * 1000).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
const fmtStamp = s => s.replace(/(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)/, "$1-$2-$3 $4:$5:$6");
async function copy(text, btn) {
  await navigator.clipboard.writeText(text);
  if (btn) { const o = btn.textContent; btn.textContent = "✓ Copied"; setTimeout(() => (btn.textContent = o), 1200); }
}
function openModal(id) { $("#" + id).showModal(); }
document.addEventListener("click", e => {
  if (e.target.closest("[data-close]")) e.target.closest("dialog").close();
  const o = e.target.closest("[data-open]");
  if (o) api("/api/capcut/open", "POST", { target: o.dataset.open }).catch(x => toast(x.message, "err"));
  const p = e.target.closest("[data-pick]");
  if (p) api("/api/pick-file", "POST", { kind: "video" }).then(r => r.path && ($("#" + p.dataset.pick).value = r.path));
});
