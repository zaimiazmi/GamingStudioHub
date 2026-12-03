function toast(msg, type = "") {
  const t = $("#toast");
  t.textContent = msg; t.className = "show " + type;
  clearTimeout(t._h); t._h = setTimeout(() => (t.className = ""), 3500);
}
