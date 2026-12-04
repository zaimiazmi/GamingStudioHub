// 📘 User Manual modal: USER_MANUAL.md, opened from What's New and Arsenal
$$("[data-manual]").forEach(b => b.onclick = async () => {
  try { $("#manualBody").innerHTML = md((await api("/api/manual")).markdown); } catch (x) { return toast(x.message, "err"); }
  b.closest("dialog")?.close();
  openModal("manualModal");
});
