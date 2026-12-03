// Tab 4 — Moodboard notebook
let cards = [], nbTag = "All", editCard = null;
async function loadNotebook() {
  cards = await api("/api/notebook");
  $("#nbFilter").innerHTML = ["All", "YouTube", "PRISM+"].map(t => `<button class="${t === nbTag ? "active" : ""}">${t}</button>`).join("");
  $$("#nbFilter button").forEach(b => b.onclick = () => { nbTag = b.textContent; loadNotebook(); });
  const list = cards.filter(c => nbTag === "All" || c.tag === nbTag);
  $("#nbGrid").innerHTML = list.map(c => `<div class="nb ${c.type === "image" || c.type === "file" ? c.type : c.color}" draggable="true" data-id="${c.id}">
    ${c.type === "image" ? `<img src="/references/${encodeURIComponent(c.file)}" alt="">` : ""}
    ${c.type === "file" ? `<div>📎 <a href="/references/${encodeURIComponent(c.file)}" target="_blank">${esc(c.file)}</a></div>` : ""}
    ${c.title ? `<h4>${esc(c.title)}</h4>` : ""}${c.type === "link" && c.url ? `<p><a href="${esc(c.url)}" target="_blank" rel="noopener">🔗 ${esc(c.url)}</a></p>` : ""}
    ${c.text ? `<p>${esc(c.text)}</p>` : ""}<div class="tag">${esc(c.tag)}</div></div>`).join("") || '<div class="empty">Drop images, paste a screenshot (⌘V), or add a sticky/link.</div>';
  let dragId = null;
  $$(".nb").forEach(el => {
    el.ondragstart = e => { dragId = el.dataset.id; el.classList.add("dragging"); e.dataTransfer.setData("text/x-nb", dragId); };
    el.ondragend = () => el.classList.remove("dragging");
    el.ondragover = e => { if (dragId) { e.preventDefault(); el.classList.add("over"); } };
    el.ondragleave = () => el.classList.remove("over");
    el.ondrop = async e => {
      if (!dragId) return; e.preventDefault(); e.stopPropagation(); el.classList.remove("over");
      const ids = cards.map(c => c.id).filter(i => i !== dragId); ids.splice(ids.indexOf(el.dataset.id), 0, dragId);
      dragId = null; await api("/api/notebook/order", "POST", { ids }); loadNotebook();
    };
    el.ondblclick = () => openCard(cards.find(c => c.id === el.dataset.id));
  });
}
function openCard(c, type) {
  editCard = c || { type: type || "note", tag: nbTag === "All" ? "YouTube" : nbTag, color: "yellow" };
  const f = $("#noteForm"); f.reset();
  f.title.value = editCard.title || ""; f.url.value = editCard.url || ""; f.text.value = editCard.text || ""; f.tag.value = editCard.tag; f.color.value = editCard.color === "none" ? "yellow" : editCard.color;
  $("#urlRow").style.display = editCard.type === "link" ? "" : "none";
  $("#noteTitle").textContent = c ? "Edit card" : editCard.type === "link" ? "New link" : "New sticky";
  $("#delNote").style.display = c ? "" : "none"; openModal("noteModal");
}
$("#addNote").onclick = () => openCard(null, "note");
$("#addLink").onclick = () => openCard(null, "link");
$("#noteForm").onsubmit = async e => {
  e.preventDefault(); const f = e.target;
  await api("/api/notebook", "POST", { id: editCard.id, type: editCard.type, title: f.title.value, url: f.url.value, text: f.text.value, tag: f.tag.value, color: f.color.value });
  $("#noteModal").close(); loadNotebook();
};
$("#delNote").onclick = async () => { if (confirm("Delete card? (image files stay in /references)")) { await api("/api/notebook/" + editCard.id, "DELETE"); $("#noteModal").close(); loadNotebook(); } };
async function uploadFiles(files) {
  if (!files.length) return;
  const fd = new FormData(); files.forEach(f => fd.append("files", f, f.name)); fd.append("tag", nbTag === "All" ? "YouTube" : nbTag);
  const r = await fetch("/api/notebook/upload", { method: "POST", body: fd });
  if (!r.ok) return toast((await r.json()).error || "Upload failed", "err");
  toast(`Saved ${files.length} file(s) to /references`, "ok"); loadNotebook();
}
const nbTab = $("#tab-notebook");
nbTab.addEventListener("dragover", e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); nbTab.classList.add("dropping"); } });
nbTab.addEventListener("dragleave", () => nbTab.classList.remove("dropping"));
nbTab.addEventListener("drop", e => { nbTab.classList.remove("dropping"); if (e.dataTransfer.files.length) { e.preventDefault(); uploadFiles([...e.dataTransfer.files]); } });
document.addEventListener("paste", e => {
  if (!nbTab.classList.contains("active") || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  const files = [...(e.clipboardData?.files || [])]; if (files.length) { e.preventDefault(); uploadFiles(files); }
});
