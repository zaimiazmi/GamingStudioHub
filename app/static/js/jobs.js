// Top bar: ⚙️ Job tray — every running Lab/Gallery job with progress, ETA, live RAM and Stop (polls /api/lab/jobs)
const JOB_NAMES = { regen: "✨ Regenerate metadata", shorts: "✂️ Shorts slicer", longform: "🎬 Long-form draft", "rough-cut": "✂️ Rough cut", frames: "🖼 Grab frames" };
let jobsTimer = null, jobsSeen = {};

function jobEta(j) {
  if (j.status !== "running") return j.status === "done" ? "✓ done" : j.status === "cancelled" ? "🛑 stopped" : "✗ error";
  if (j.queued) return "⏳ queued";
  const p = j.progress || 0, left = p > 0.03 ? j.elapsed * (1 - p) / p : 0;
  return left ? `~${left < 90 ? Math.round(left) + "s" : Math.round(left / 60) + "m"} left` : "starting…";
}

function renderJobs(d) {
  const btn = $("#jobsBtn"), panel = $("#jobsPanel"), run = d.jobs.filter(j => j.status === "running");
  const lowRam = d.ram.free_gb < 2.5;
  btn.hidden = !d.jobs.length && !lowRam;
  btn.classList.toggle("busy", run.length > 0);
  btn.classList.toggle("low", lowRam);
  const top = run[0];
  btn.innerHTML = run.length
    ? `<span class="spin">⚙️</span> ${run.length} job${run.length > 1 ? "s" : ""} · ${top.queued ? "queued" : Math.round(top.progress * 100) + "%"}<i class="jb-bar" style="width:${Math.round(top.progress * 100)}%"></i>`
    : lowRam ? `⚠️ RAM ${d.ram.free_gb} GB free` : "✓ Jobs done";
  panel.innerHTML = `<div class="jp-ram ${lowRam ? "low" : ""}">RAM free <b>${d.ram.free_gb} GB</b> of ${d.ram.total_gb} GB · Hub uses ${(d.ram.hub_mb / 1024).toFixed(1)} GB${lowRam ? "<br>⚠️ Low RAM: close Safari tabs or press 🛑 Stop. The AI titler waits or uses a smaller model." : ""}</div>`
    + (d.jobs.length ? d.jobs.map(j => `<div class="jp-job ${j.status}">
        <div class="row-h"><b>${JOB_NAMES[j.kind] || esc(j.kind)}</b><span class="spacer"></span><span class="muted small">${fmtClock(j.elapsed)} · ${jobEta(j)}</span></div>
        <div class="progress"><div style="width:${Math.round((j.status === "done" ? 1 : j.progress) * 100)}%"></div></div>
        <div class="jp-line small muted">${esc(j.error || j.line || "")}</div></div>`).join("") : `<div class="muted small">No jobs running.</div>`)
    + (run.length ? `<button class="btn danger stop-ram" title="Cancel jobs, kill ffmpeg, unload AI models">🛑 Stop all &amp; Free RAM</button>` : "");
  d.jobs.forEach(j => {  // finished while you were on another tab → tell once
    if (jobsSeen[j.id] === "running" && j.status !== "running")
      toast(`${JOB_NAMES[j.kind] || j.kind}: ${j.status === "done" ? "done ✓" : j.status === "cancelled" ? "stopped" : "failed"}`, j.status === "done" ? "ok" : "err");
    jobsSeen[j.id] = j.status;
  });
  return run.length;
}

async function pollJobs() {
  clearTimeout(jobsTimer);
  let busy = 0;
  if (!document.hidden) try { busy = renderJobs(await api("/api/lab/jobs")); } catch {}
  jobsTimer = setTimeout(pollJobs, busy ? 2000 : 8000);  // fast while working, slow when idle
}

$("#jobsBtn").onclick = e => { e.stopPropagation(); $("#jobsPanel").hidden = !$("#jobsPanel").hidden; };
document.addEventListener("click", e => { if (!e.target.closest("#jobsPanel, #jobsBtn")) $("#jobsPanel").hidden = true; });
document.addEventListener("visibilitychange", () => { if (!document.hidden) pollJobs(); });
pollJobs();
