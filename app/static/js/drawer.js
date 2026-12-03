// Card drawer: title/desc/tags, QC gate, CapCut folder, context copy
let cur = null;
async function openDrawer(id, warn = false) {
  cur = state.projects.find(p => p.id === id); if (!cur) return;
  const w = ws(cur.workspace), d = $("#drawer");
  const scripts = await api("/api/scripts"), all = [...scripts.youtube, ...scripts.prism];
  const drafts = (await api("/api/capcut/drafts").catch(() => ({ drafts: [] }))).drafts;
  const opt = (v, l, sel) => `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(l)}</option>`;
  d.innerHTML = `<div class="drawer-head"><h3>${esc(cur.title)}</h3><button class="btn" id="dClose">✕</button></div>
  <div class="drawer-body">
    ${w.status === "coming_soon" ? '<div class="banner">🚧 YouTube: Affiliate is Coming Soon — template ready, pipeline not active yet.</div>' : ""}
    <div class="meta"><span class="chip ws" style="--ws:${w.color}">${esc(w.label)}</span><span class="chip">${esc(cur.stage)}</span></div>
    <label>Title<input id="dTitle" value="${esc(cur.title)}"></label>
    <div class="row2"><label style="flex:1">${esc(w.subject_label || "Subject")}<input id="dSubject" value="${esc(cur.subject)}"></label><label>Target date<input id="dDate" type="date" value="${cur.date || ""}"></label></div>
    <label>Description <textarea id="dDesc" placeholder="Click ✨ Generate to fill from the ${esc(w.label)} template">${esc(cur.description)}</textarea></label>
    <label>Tags (comma separated)<input id="dTags" value="${esc((cur.tags || []).join(", "))}"></label>
    <div class="row2"><button class="btn" id="dGen">✨ Generate Title/Desc</button><button class="btn" id="dCopyTitle">Copy Title</button><button class="btn" id="dCopyDesc">Copy Description</button><button class="btn" id="dCopyTags">Copy Tags</button></div>
    <label>Linked script<select id="dScript">${opt("", "— none —", cur.script)}${all.map(s => opt(s.key, s.key, cur.script)).join("")}</select></label>
    <label>CapCut draft<select id="dDraft">${opt("", "— none —", cur.draft)}${drafts.map(x => opt(x.name, x.name, cur.draft)).join("")}</select></label>
    <label>Notes<textarea id="dNotes" style="min-height:70px">${esc(cur.notes)}</textarea></label>
    <div class="qc ${warn ? "warn" : ""}"><div class="lbl">QC Gate — all 5 required for Published</div>${w.qc.map((q, i) => `<label><input type="checkbox" data-q="${i}" ${(cur.qc || [])[i] ? "checked" : ""}> ${esc(q)}</label>`).join("")}</div>
    <div class="row2"><button class="btn" id="dOpenCap">📂 Open CapCut Folder</button><button class="btn" id="dCtx">⧉ Copy Full Context (Gemini/Claude)</button></div>
    <div class="row2"><button class="btn primary" id="dSave">Save</button><div class="spacer"></div><button class="btn danger" id="dDel">Delete</button></div>
  </div>`;
  d.classList.add("open");
  const collect = () => ({ title: $("#dTitle").value, subject: $("#dSubject").value, date: $("#dDate").value, description: $("#dDesc").value,
    tags: $("#dTags").value.split(",").map(t => t.trim()).filter(Boolean), script: $("#dScript").value, draft: $("#dDraft").value, notes: $("#dNotes").value,
    qc: $$("[data-q]", d).map(i => i.checked) });
  $("#dClose").onclick = closeDrawer;
  $("#dGen").onclick = async () => { await api("/api/projects/" + cur.id, "PUT", collect()); const g = await api(`/api/projects/${cur.id}/generate`, "POST"); $("#dTitle").value = g.title; $("#dDesc").value = g.description; $("#dTags").value = g.tags.join(", "); };
  $("#dCopyTitle").onclick = e => copy($("#dTitle").value, e.target);
  $("#dCopyDesc").onclick = e => copy($("#dDesc").value, e.target);
  $("#dCopyTags").onclick = e => copy($("#dTags").value, e.target);
  $("#dOpenCap").onclick = () => api("/api/capcut/open", "POST", { draft: $("#dDraft").value, target: "capcut" }).catch(x => toast(x.message, "err"));
  $("#dCtx").onclick = async e => { await api("/api/projects/" + cur.id, "PUT", collect()); copy((await api(`/api/projects/${cur.id}/context`)).text, e.target); };
  $("#dSave").onclick = async () => { try { await api("/api/projects/" + cur.id, "PUT", collect()); toast("Saved", "ok"); await loadProjects(); closeDrawer(); } catch (x) { toast(x.message, "err"); } };
  $("#dDel").onclick = async () => { if (confirm("Delete this production?")) { await api("/api/projects/" + cur.id, "DELETE"); closeDrawer(); loadProjects(); } };
}
function closeDrawer() { $("#drawer").classList.remove("open"); cur = null; }
document.addEventListener("keydown", e => { if (e.key === "Escape" && cur) closeDrawer(); });
