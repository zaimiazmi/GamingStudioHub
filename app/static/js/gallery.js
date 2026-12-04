// Lab card 4: Live Export Gallery & Publish Kit (preview, 1-click copy, sharp frames, Move to Mac Trash)
const GA = { filter: "all", cards: [] };
const GA_FIELDS = [["title", "Title", 1], ["description", "Description", 6], ["pinned", "Pinned Comment", 1], ["captions", "Full Captions / Transcript", 4]];
const gaUrl = rel => "/api/gallery/file/" + rel.split("/").map(encodeURIComponent).join("/");
function gaCard(c, i) {
  const val = k => k === "captions" ? c.captions : c.meta[k];
  return `<div class="ga-card ${c.kind}" data-i="${i}">
    <video class="ga-video" data-src="${gaUrl(c.id)}#t=0.1" controls preload="metadata" playsinline></video>
    <div class="ga-body">
      <div class="row-h"><b class="ga-name" title="${esc(c.id)}">${esc(c.folder)}/${esc(c.name)}</b><span class="chip">${c.kind === "short" ? "9:16 Short" : "16:9 Long"} · ${fmtBytes(c.size)}</span></div>
      ${GA_FIELDS.map(([k, label, rows]) => `<label>${label}${k === "title" ? ` <span class="ga-cnt">${[...(val(k) || "")].length}/100</span>` : ""}<textarea data-f="${k}" rows="${rows}" placeholder="${c.kind === "long" ? "No _meta.md for rough-cuts. Type or paste here." : ""}">${esc(val(k))}</textarea>
        <button type="button" class="btn ga-copy" data-copy="${k}">Copy ${label.split(" /")[0]}</button></label>`).join("")}
      ${c.thumbs.length ? `<div class="ga-thumbs">${c.thumbs.map(t => `<a href="${gaUrl(t)}" target="_blank" title="${esc(t.split("/").pop())}"><img src="${gaUrl(t)}" loading="lazy"></a>`).join("")}</div>` : ""}
      <div class="ga-prog" hidden><div class="progress"><div style="width:0%"></div></div><span class="ga-pct"></span></div>
      <div class="job ga-job" hidden></div>
      <div class="row-h">${c.kind === "short" ? `<button type="button" class="btn" data-act="regen" title="New title, description and file name from the clip's transcript + on-screen text (Gemma 4 → Qwen3.5 local AI, sees the frames, offline). No re-render.">✨ Fix / Regenerate Metadata</button><button type="button" class="btn" data-act="regen" data-batch="1" title="Same, for every clip in ${esc(c.folder)}">✨ Whole batch</button>` : ""}<button type="button" class="btn" data-act="frames">🖼 Grab 5 Sharp Frames</button><button type="button" class="btn danger" data-act="trash">🗑 Move to Mac Trash</button></div>
    </div></div>`;
}
function gaPct(j) {  // "37% · ~4m left" from progress + elapsed
  const p = j.progress || 0, last = [...(j.log || [])].reverse().find(Boolean) || "";
  if (j.status !== "running") return j.status === "done" ? "100% ✓ done" : j.status === "cancelled" ? "🛑 stopped" : "✗ " + (j.error || "error");
  if (last.includes("⏳ Queued")) return "⏳ Queued, waiting for the other batch";
  const left = p > 0.03 ? j.elapsed * (1 - p) / p : 0;
  return `${Math.round(p * 100)}%` + (left ? ` · ~${left < 90 ? Math.round(left) + "s" : Math.round(left / 60) + "m"} left` : " · loading AI model…");
}
function renderGallery() {
  const n = k => GA.cards.filter(c => c.kind === k).length;
  $("#gaCount").textContent = `${n("short")} shorts · ${n("long")} long`;
  $("#gaFilter").innerHTML = [["all", "All"], ["short", "Shorts"], ["long", "Long"]].map(([k, l]) => `<button data-f="${k}" class="${GA.filter === k ? "active" : ""}">${l}</button>`).join("");
  const list = GA.cards.map((c, i) => [c, i]).filter(([c]) => GA.filter === "all" || c.kind === GA.filter);
  $("#gaGrid").innerHTML = list.map(([c, i]) => gaCard(c, i)).join("") || `<p class="muted small">No exports yet. Slice Shorts or run a Rough-Cut and they appear here.</p>`;
  $("#gaGrid").querySelectorAll(".ga-video").forEach(v => GA_IO.observe(v));
}
// Only videos near the screen hold a decoder: 60+ <video> at once cost Safari 1+ GB of RAM
const GA_IO = new IntersectionObserver(es => es.forEach(({ target: v, isIntersecting: on }) => {
  if (on && !v.getAttribute("src")) v.src = v.dataset.src;
  else if (!on && v.getAttribute("src") && v.paused) { v.removeAttribute("src"); v.load(); }  // free the decoder
}), { rootMargin: "600px 0px" });
async function loadGallery() { try { GA.cards = await api("/api/gallery"); renderGallery(); } catch (x) { toast(x.message, "err"); } }
$("#gaRefresh").onclick = loadGallery;
$("#gaGrid").oninput = e => {
  if (e.target.dataset.f !== "title") return;
  const n = [...e.target.value].length, c = $(".ga-cnt", e.target.parentElement);
  c.textContent = `${n}/100`; c.classList.toggle("over", n > 100); c.classList.toggle("warn", n > 70 && n <= 100);
};
$("#gaFilter").onclick = e => { const b = e.target.closest("[data-f]"); if (b) { GA.filter = b.dataset.f; renderGallery(); } };
$("#gaGrid").onclick = async e => {
  const el = e.target.closest(".ga-card"); if (!el) return;
  const c = GA.cards[+el.dataset.i];
  const cp = e.target.closest("[data-copy]");
  if (cp) {
    const text = $(`textarea[data-f="${cp.dataset.copy}"]`, el).value.trim();
    if (!text) return toast("Nothing to copy yet", "err");
    const label = cp.textContent.replace(/^Copy /, "");
    await copy(text, cp);
    if (c.kind === "short" && (cp.dataset.copy === "title" || cp.dataset.copy === "description")) {  // 🧠 copied = your final version → the AI learns it
      try {
        const r = await api("/api/gallery/learn", "POST", { id: c.id, field: cp.dataset.copy, text });
        if (r.learned) { c.meta[cp.dataset.copy] = text; return toast(`${label} copied ✓ · 🧠 AI ${r.edited ? "learned your edit" : "noted your approval"} (${r.stats.total} learned)`, "ok"); }
      } catch (x) { /* learning never blocks copying */ }
    }
    return toast(`${label} copied ✓`, "ok");
  }
  const b = e.target.closest("[data-act]"); if (!b) return;
  if (b.dataset.act === "frames" || b.dataset.act === "regen") {
    const box = $(".ga-job", el), pg = $(".ga-prog", el); box.hidden = false; pg.hidden = false;
    const regen = b.dataset.act === "regen";
    b.disabled = true;
    try {
      const r = regen ? await api("/api/gallery/regen", "POST", { id: c.id, batch: !!b.dataset.batch }) : await api("/api/gallery/frames", "POST", { id: c.id });
      const wait = async () => { const j = await api("/api/lab/job/" + r.job); box.textContent = (j.log || []).join("\n"); box.scrollTop = box.scrollHeight;
        $(".progress div", pg).style.width = Math.round(j.progress * 100) + "%"; $(".ga-pct", pg).textContent = gaPct(j);
        if (j.status === "running") return setTimeout(wait, 1200);
        b.disabled = false;
        if (j.status === "done") { toast(regen ? "Metadata regenerated ✓" : "5 frames saved to exports/thumbnails", "ok"); loadGallery(); } else toast(j.error || (regen ? "Regenerate failed" : "Frame grab failed"), "err"); };
      wait();
    } catch (x) { b.disabled = false; toast(x.message, "err"); }
  } else if (b.dataset.act === "trash") {
    if (!confirm(`Move "${c.folder}/${c.name}" to the Mac Trash?\n\nIncludes its _meta.md, .srt and grabbed frames. They'll be grouped in a folder "Removed by Claude - <date time>" and logged in the Trash log. Restore any time from Trash.`)) return;
    try {
      const r = await api("/api/gallery/trash", "POST", { id: c.id });
      toast(`Moved "${r.entry.folder}" (${r.entry.items.length} items) to Trash`, "ok");
      loadGallery(); if (typeof loadArchive === "function") loadArchive();
    } catch (x) { toast(x.message, "err"); }
  }
};
