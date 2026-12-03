// Top bar: System Health & Tools Status badges
async function loadHealth() {
  try {
    const h = await api("/api/health");
    $("#healthBadges").innerHTML = Object.entries(h).map(([k, ok]) => `<span class="hb ${ok ? "ok" : "no"}" title="${esc(k)}: ${ok ? "OK" : "missing"}">${ok ? "●" : "○"} ${esc(k)}</span>`).join("");
  } catch {}
}
loadHealth(); setInterval(loadHealth, 60000);
