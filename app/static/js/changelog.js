// "What's New" modal: data/CHANGELOG.md + last 5 git commits; green dot clears once viewed
let newsData = null;
async function initNews() {
  try {
    newsData = await api("/api/changelog");
    $("#verBadge").textContent = newsData.version;
    let seen = ""; try { seen = localStorage.getItem("seenVersion") || ""; } catch {}
    $("#newDot").hidden = seen === newsData.version;
  } catch {}
}
$("#newsBtn").onclick = async () => {
  await initNews();
  if (!newsData) return;
  $("#newsVer").textContent = newsData.version;
  $("#newsBody").innerHTML = md(newsData.markdown);
  $("#newsCommits").innerHTML = newsData.commits.map(c => `<div><code>${esc(c.hash)}</code> <span class="muted">${esc(c.date)}</span> ${esc(c.subject)}</div>`).join("") || `<p class="muted small">No commits.</p>`;
  try { localStorage.setItem("seenVersion", newsData.version); } catch {}
  $("#newDot").hidden = true;
  openModal("newsModal");
};
initNews();
