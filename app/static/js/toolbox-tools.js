// Daily Toolbox: client-side (instant, in-browser) tools. Each run(p) returns text | {html} | {json} (or a Promise of one).
const TF = (name, label, type = "text", def = "", options = [], help = "") => ({ name, label, type, default: def, options, help });
const IN = (label = "Input", def = "") => TF("input", label, "textarea", def);
const ZAIMI_FOOTER = "Hi aku Zaimi boleh panggil aku gbz/zai/zaimi/mi .. ikut korang! Welcome to Zaimi's channel, hope you all ENJOY!\nJangan lupa LIKE, SHARE & SUBSCRIBE!\n\nFollow Zaimi:\nTikTok: https://www.tiktok.com/@muhdzaimi143\nInstagram: https://www.instagram.com/gbzaimi/";
const tbTable = rows => `<div class="tb-table-wrap"><table class="tb-table">${rows.map((r, i) => `<tr>${r.map(c => i ? `<td>${esc(c)}</td>` : `<th>${esc(c)}</th>`).join("")}</tr>`).join("")}</table></div>`;
const tbKV = obj => tbTable([["", ""]].concat(Object.entries(obj))).replace(/<tr><th><\/th><th><\/th><\/tr>/, "");
const words = s => (s.match(/[\p{L}\p{N}'’-]+/gu) || []);
const hms = s => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
const toSec = t => t.split(":").map(Number).reduce((a, b) => a * 60 + b, 0);

function parseCSV(text, delim) {
  delim = delim || ((text.split("\n")[0].match(/\t/g) || []).length > (text.split("\n")[0].match(/,/g) || []).length ? "\t" : text.split("\n")[0].includes(";") && !text.split("\n")[0].includes(",") ? ";" : ",");
  const rows = []; let row = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
    else if (c === '"') q = true;
    else if (c === delim) { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows.filter(r => r.some(c => c.trim() !== ""));
}
const csvCell = v => { v = v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
const b64e = s => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
const b64d = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").replace(/\s/g, "") + "===".slice((s.length + 3) % 4)), c => c.charCodeAt(0)));
function lcsDiff(a, b) {
  const n = a.length, m = b.length, L = [...Array(n + 1)].map(() => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out = []; let i = 0, j = 0;
  while (i < n && j < m) { if (a[i] === b[j]) { out.push([" ", a[i]]); i++; j++; } else if (L[i + 1][j] >= L[i][j + 1]) out.push(["-", a[i++]]); else out.push(["+", b[j++]]); }
  while (i < n) out.push(["-", a[i++]]); while (j < m) out.push(["+", b[j++]]);
  return out;
}
const hexRgb = h => { h = h.replace("#", ""); if (h.length === 3) h = [...h].map(c => c + c).join(""); const n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
const rgbHex = rgb => "#" + rgb.map(v => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, "0")).join("");
const lum = rgb => { const [r, g, b] = rgb.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
function rgbHsl([r, g, b]) {
  r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2; let h = 0, s = 0;
  if (mx !== mn) { const d = mx - mn; s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn); h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h *= 60; }
  return [Math.round(h), Math.round(s * 100), Math.round(l * 100)];
}
function hslRgb(h, s, l) {
  s /= 100; l /= 100; const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
  return [0, 8, 4].map(n => 255 * (l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))));
}
const LOREM = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua ut enim ad minim veniam quis nostrud exercitation ullamco laboris nisi aliquip ex ea commodo consequat duis aute irure in reprehenderit voluptate velit esse cillum fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt culpa qui officia deserunt mollit anim id est laborum".split(" ");
const UNITS = {
  Length: { m: 1, km: 1000, cm: 0.01, mm: 0.001, inch: 0.0254, ft: 0.3048, yd: 0.9144, mile: 1609.344 },
  Weight: { kg: 1, g: 0.001, mg: 1e-6, lb: 0.45359237, oz: 0.028349523125, tonne: 1000 },
  "Data size": { B: 1, KB: 1024, MB: 1024 ** 2, GB: 1024 ** 3, TB: 1024 ** 4, "Mbit": 125000, "Gbit": 1.25e8 },
  Time: { sec: 1, min: 60, hour: 3600, day: 86400, week: 604800, frame_30fps: 1 / 30, frame_60fps: 1 / 60 },
  Speed: { "km/h": 1, "m/s": 3.6, mph: 1.609344, knot: 1.852 },
  Temperature: { C: "C", F: "F", K: "K" },
};

const CLIENT_TOOLS = [
  // ---------- Social & YouTube Kit ----------
  { id: "yt-title-check", cat: "social", name: "YouTube Title Checker", desc: "Length (0/100), mobile cut-off, CAPS, (Roblox Malaysia) tag rules for Long / Shorts / Affiliate.",
    params: [TF("title", "Title", "textarea", "NENEK SERAM KEJAR AKU SAMPAI PAGI 😱 (Roblox Malaysia)"), TF("kind", "Format", "select", "Long", ["Long", "Shorts", "Affiliate"])],
    run: p => {
      const t = p.title.trim(), n = [...t].length, caps = (t.match(/[A-Z]/g) || []).length / Math.max(1, (t.match(/[a-z]/gi) || []).length);
      const tag = /\(Roblox Malaysia\)/i.test(t), rows = [["Check", "Result"]];
      rows.push(["Length", `${n}/100 ${n > 100 ? "❌ too long" : n > 70 ? "⚠️ long (mobile cuts ~60–70)" : "✅"}`]);
      rows.push(["First 60 chars (mobile)", [...t].slice(0, 60).join("")]);
      rows.push(["CAPS ratio", Math.round(caps * 100) + "% " + (p.kind === "Affiliate" ? (caps > 0.6 ? "⚠️ calmer for product titles" : "✅") : caps > 0.5 ? "✅ Zaimi ALL-CAPS style" : "⚠️ Zaimi gaming titles are mostly CAPS")]);
      rows.push(["(Roblox Malaysia)", p.kind === "Affiliate" ? (tag ? "❌ remove — use #SetupGaming on Affiliate" : "✅ not used (correct)") : tag ? "✅" : "❌ add (Roblox Malaysia)"]);
      if (p.kind === "Shorts") rows.push(["#shorts", /#shorts/i.test(t) ? "✅" : "⚠️ add #shorts"]);
      rows.push(["Emoji", ((t.match(/\p{Extended_Pictographic}/gu) || []).length || 0) + " (1–2 is ideal)"]);
      return { html: tbTable(rows) };
    } },
  { id: "desc-builder", cat: "social", name: "Description Builder (Zaimi footer)", desc: "2-sentence summary + chapters + Zaimi socials footer + hashtags, ready to paste.",
    params: [TF("summary", "Summary (2 sentences, Malay)", "textarea", ""), TF("chapters", "Chapters (optional)", "textarea", ""), TF("kind", "Format", "select", "Long", ["Long", "Shorts", "Affiliate"]), TF("tags", "Hashtags", "text", "#roblox #robloxmalaysia #zaimi")],
    run: p => [p.summary.trim() || "[2-sentence exciting Malay summary]", p.kind === "Affiliate" ? "Disclosure: Link affiliate, aku mungkin dapat komisen dari pembelian." : "", p.chapters.trim() ? "Chapters:\n" + p.chapters.trim() : "",
      ZAIMI_FOOTER, (p.kind === "Affiliate" ? p.tags.replace(/#robloxmalaysia|#roblox/gi, "").trim() + " #SetupGaming" : p.tags + (p.kind === "Shorts" && !/#shorts/i.test(p.tags) ? " #shorts" : "")).replace(/\s+/g, " ").trim()].filter(Boolean).join("\n\n") },
  { id: "chapters", cat: "social", name: "YouTube Chapters Formatter", desc: "Turns 'time label' lines into valid YouTube chapters (starts 0:00, ≥3, ≥10s apart).",
    params: [IN("Lines like: 0 Intro / 1:35 Masuk rumah / 4:10 Kena kejar", "0 Intro\n1:35 Masuk rumah nenek\n4:10 Kena kejar!\n7:42 Ending")],
    run: p => {
      const rows = p.input.split("\n").map(l => l.trim().match(/^\[?((?:\d+:)?\d+(?::\d+)?)\]?\s*[-–—:|]?\s*(.+)$/)).filter(Boolean).map(m => [toSec(m[1]), m[2].trim()]).sort((a, b) => a[0] - b[0]);
      if (!rows.length) return "Enter lines like: 1:35 Masuk rumah";
      if (rows[0][0] !== 0) rows.unshift([0, "Intro"]);
      const warn = []; if (rows.length < 3) warn.push("⚠️ YouTube needs at least 3 chapters");
      rows.forEach((r, i) => i && r[0] - rows[i - 1][0] < 10 && warn.push(`⚠️ "${r[1]}" is <10s after the previous chapter`));
      return rows.map(r => hms(r[0]) + " " + r[1]).join("\n") + (warn.length ? "\n\n" + warn.join("\n") : "");
    } },
  { id: "hashtag-gen", cat: "social", name: "Hashtag Generator", desc: "Game + topic → YouTube / TikTok hashtags (first 3 show above the title).",
    params: [TF("game", "Game / product", "text", "Nenek Seram"), TF("topic", "Topic words", "text", "horror lucu kawan"), TF("kind", "Format", "select", "Long", ["Long", "Shorts", "Affiliate", "TikTok"])],
    run: p => {
      const tag = s => "#" + s.toLowerCase().normalize("NFKD").replace(/[^\p{L}\p{N}]/gu, "");
      const base = p.kind === "Affiliate" ? ["#SetupGaming", "#zaimi", "#gamingsetup"] : ["#roblox", "#robloxmalaysia", "#zaimi"];
      const extra = [p.game && tag(p.game), ...p.topic.split(/[,\s]+/).filter(Boolean).map(tag)];
      if (p.kind === "Shorts") extra.unshift("#shorts"); if (p.kind === "TikTok") extra.push("#fyp", "#fypmalaysia", "#robloxtiktok");
      const all = [...new Set(base.concat(extra).filter(t => t && t.length > 1))].slice(0, 15);
      return all.join(" ") + `\n\n(${all.length} tags · YouTube ignores all if >60)`;
    } },
  { id: "yt-tags", cat: "social", name: "YouTube Tags Builder (500 chars)", desc: "Comma-separated tag list trimmed to YouTube's 500-character limit.",
    params: [IN("Tags (one per line or comma)", "roblox malaysia\nzaimi\nroblox horror\nnenek seram roblox")],
    run: p => { const t = [...new Set(p.input.split(/[,\n]/).map(x => x.trim()).filter(Boolean))]; let out = [];
      for (const x of t) { if ([...out, x].join(",").length + 2 * [...out, x].filter(y => y.includes(" ")).length > 500) break; out.push(x); }
      return out.join(", ") + `\n\n${out.join(",").length}/500 chars · ${out.length}/${t.length} tags kept`; } },
  { id: "caption-format", cat: "social", name: "Caption Line Splitter", desc: "Splits a script/transcript into short punchy caption lines for CapCut or Shorts.",
    params: [IN("Text", "Weh korang tengok ni nenek tu tengah kejar aku sampai aku jatuh tangga"), TF("words", "Words per line", "number", 4), TF("caps", "UPPERCASE", "checkbox", true)],
    run: p => { const w = words(p.input), n = Math.max(1, +p.words || 4), out = [];
      for (let i = 0; i < w.length; i += n) out.push(w.slice(i, i + n).join(" ")); return (p.caps ? out.map(x => x.toUpperCase()) : out).join("\n"); } },
  { id: "char-counter", cat: "social", name: "Platform Character Counter", desc: "Live count against YouTube, Shorts, TikTok, Instagram and X limits.",
    params: [IN("Text")],
    run: p => { const n = [...p.input].length; return { html: tbTable([["Field", "Limit", "Used", ""]].concat([["YouTube title", 100], ["YouTube description", 5000], ["YouTube tags", 500], ["Pinned comment", 10000], ["TikTok caption", 2200], ["Instagram caption", 2200], ["Instagram bio", 150], ["X / Twitter post", 280]]
      .map(([k, l]) => [k, l, n, n > l ? "❌ +" + (n - l) : "✅ " + (l - n) + " left"]))) }; } },
  { id: "extractor", cat: "social", name: "Hashtag / Link / Mention Extractor", desc: "Pulls #hashtags, @mentions, URLs, emails and timestamps out of any text.",
    params: [IN("Text")],
    run: p => { const g = re => [...new Set(p.input.match(re) || [])]; const S = { "Hashtags": g(/#[\p{L}\p{N}_]+/gu), "Mentions": g(/@[\w.]+/g), "URLs": g(/https?:\/\/[^\s)>"']+/g), "Emails": g(/[\w.+-]+@[\w-]+\.[\w.]+/g), "Timestamps": g(/\b(?:\d+:)?\d{1,2}:\d{2}\b/g) };
      return Object.entries(S).map(([k, v]) => `## ${k} (${v.length})\n${v.join("\n")}`).join("\n\n"); } },

  // ---------- Text, Data & Dev ----------
  { id: "word-count", cat: "text", name: "Word Counter & Script Timer", desc: "Words, characters, sentences, reading time and spoken length (Malay ~150 wpm).",
    params: [IN("Text"), TF("wpm", "Speaking speed (wpm)", "number", 150)], accept: ["text"],
    run: p => { const w = words(p.input).length; return { html: tbKV({ Words: w, Characters: [...p.input].length, "No spaces": p.input.replace(/\s/g, "").length, Sentences: (p.input.match(/[^.!?]+[.!?]+/g) || []).length,
      Paragraphs: p.input.split(/\n\s*\n/).filter(x => x.trim()).length, "Reading time": hms(w / 230 * 60), "Spoken length": hms(w / Math.max(60, +p.wpm || 150) * 60) }) }; } },
  { id: "json-format", cat: "text", name: "JSON Formatter & Validator", desc: "Pretty-print, minify or validate JSON (shows the error position).",
    params: [IN("JSON", '{"name":"Zaimi","subs":1000}'), TF("mode", "Mode", "select", "Pretty (2 spaces)", ["Pretty (2 spaces)", "Pretty (4 spaces)", "Minify", "Sort keys"])], accept: ["text"],
    run: p => { let v; try { v = JSON.parse(p.input); } catch (e) { return "❌ Invalid JSON: " + e.message; }
      const sort = x => Array.isArray(x) ? x.map(sort) : x && typeof x === "object" ? Object.fromEntries(Object.keys(x).sort().map(k => [k, sort(x[k])])) : x;
      return p.mode === "Minify" ? JSON.stringify(v) : JSON.stringify(p.mode === "Sort keys" ? sort(v) : v, null, p.mode.includes("4") ? 4 : 2); } },
  { id: "csv-viewer", cat: "text", name: "CSV Viewer & Cleaner", desc: "Table view of CSV/TSV with trimmed cells, de-duplicated and blank rows removed.",
    params: [IN("CSV", "title,views\nNenek Seram,1200\nLucky Block,900"), TF("dedupe", "Remove duplicate rows", "checkbox", true)], accept: ["text"],
    run: p => { let r = parseCSV(p.input).map(x => x.map(c => c.trim())); if (p.dedupe) { const s = new Set(); r = r.filter(x => { const k = x.join("\u0001"); return s.has(k) ? false : s.add(k); }); }
      return { html: `<p class="muted small">${r.length - 1} rows × ${r[0]?.length || 0} columns</p>` + tbTable(r.slice(0, 500)), text: r.map(x => x.map(csvCell).join(",")).join("\n") }; } },
  { id: "csv-json", cat: "text", name: "CSV → JSON", desc: "First row becomes keys; numbers are auto-detected.",
    params: [IN("CSV", "title,views\nNenek Seram,1200")], accept: ["text"],
    run: p => { const [h, ...r] = parseCSV(p.input); if (!h) return "";
      return JSON.stringify(r.map(x => Object.fromEntries(h.map((k, i) => [k.trim(), x[i] !== undefined && x[i] !== "" && !isNaN(x[i]) ? +x[i] : x[i] ?? ""]))), null, 2); } },
  { id: "json-csv", cat: "text", name: "JSON → CSV", desc: "Array of objects to CSV (nested values become JSON).",
    params: [IN("JSON array", '[{"title":"Nenek Seram","views":1200}]')], accept: ["text"],
    run: p => { let v; try { v = JSON.parse(p.input); } catch (e) { return "❌ " + e.message; } if (!Array.isArray(v)) v = [v];
      const keys = [...new Set(v.flatMap(o => Object.keys(o || {})))]; return [keys.map(csvCell).join(","), ...v.map(o => keys.map(k => csvCell(o?.[k])).join(","))].join("\n"); } },
  { id: "markdown-preview", cat: "text", name: "Markdown Preview", desc: "Live preview of Markdown (scripts, notes, READMEs).",
    params: [IN("Markdown", "# Hook\n**Weh korang!** Nenek ni gila…\n\n- Point 1\n- Point 2")], accept: ["text"],
    run: p => ({ html: `<div class="md">${md(p.input)}</div>` }) },
  { id: "text-clean", cat: "text", name: "Text Cleaner", desc: "Trim, collapse spaces, drop empty lines, straighten smart quotes, strip emoji or HTML.",
    params: [IN("Text"), TF("empty", "Remove empty lines", "checkbox", true), TF("quotes", "Straighten quotes/dashes", "checkbox", true), TF("emoji", "Remove emoji", "checkbox", false), TF("html", "Strip HTML tags", "checkbox", false)], accept: ["text"],
    run: p => { let t = p.input; if (p.html) t = t.replace(/<[^>]+>/g, ""); if (p.quotes) t = t.replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, "-").replace(/…/g, "...");
      if (p.emoji) t = t.replace(/[\p{Extended_Pictographic}️‍]/gu, ""); t = t.split("\n").map(l => l.replace(/[ \t]+/g, " ").trim()); if (p.empty) t = t.filter(Boolean); return t.join("\n"); } },
  { id: "case-convert", cat: "text", name: "Case Converter", desc: "UPPER, lower, Title, Sentence, camelCase, snake_case, kebab-case, aLtErNaTe.",
    params: [IN("Text", "nenek seram kejar aku"), TF("mode", "Case", "select", "UPPER", ["UPPER", "lower", "Title Case", "Sentence case", "camelCase", "PascalCase", "snake_case", "kebab-case", "CONSTANT_CASE", "aLtErNaTe"])],
    run: p => { const t = p.input, w = words(t.toLowerCase());
      return { UPPER: t.toUpperCase(), lower: t.toLowerCase(), "Title Case": t.toLowerCase().replace(/(^|\s)(\p{L})/gu, (m, a, b) => a + b.toUpperCase()), "Sentence case": t.toLowerCase().replace(/(^\s*|[.!?]\s+)(\p{L})/gu, (m, a, b) => a + b.toUpperCase()),
        camelCase: w.map((x, i) => i ? x[0].toUpperCase() + x.slice(1) : x).join(""), PascalCase: w.map(x => x[0].toUpperCase() + x.slice(1)).join(""), snake_case: w.join("_"), "kebab-case": w.join("-"), CONSTANT_CASE: w.join("_").toUpperCase(),
        aLtErNaTe: [...t].map((c, i) => i % 2 ? c.toUpperCase() : c.toLowerCase()).join("") }[p.mode]; } },
  { id: "regex-tester", cat: "text", name: "Regex Tester", desc: "Live matches, groups and replace preview.",
    params: [TF("pattern", "Pattern", "text", "(\\d+):(\\d{2})"), TF("flags", "Flags", "text", "g"), IN("Test text", "Hook 0:03, jumpscare 1:45, ending 9:12"), TF("replace", "Replace with (optional)", "text", "")],
    run: p => { let re; try { re = new RegExp(p.pattern, p.flags.includes("g") ? p.flags : p.flags + "g"); } catch (e) { return "❌ " + e.message; }
      const m = [...p.input.matchAll(re)].slice(0, 300); const out = m.map((x, i) => `${i + 1}. "${x[0]}" @${x.index}${x.length > 1 ? "  groups: " + x.slice(1).map(g => JSON.stringify(g)).join(", ") : ""}`);
      return `${m.length} match(es)\n` + out.join("\n") + (p.replace ? "\n\n## Replaced\n" + p.input.replace(re, p.replace) : ""); } },
  { id: "text-diff", cat: "text", name: "Text Diff (compare)", desc: "Line-by-line differences between two versions of a script or file.",
    params: [TF("a", "Original", "textarea", ""), TF("b", "Changed", "textarea", "")],
    run: p => { const a = p.a.split("\n"), b = p.b.split("\n"); if (a.length * b.length > 4e6) return "Too large to diff in the browser (max ~2000×2000 lines)";
      const d = lcsDiff(a, b), add = d.filter(x => x[0] === "+").length, del = d.filter(x => x[0] === "-").length;
      return { html: `<p class="muted small">+${add} added · −${del} removed</p><pre class="tb-diff">${d.map(([s, l]) => `<span class="${s === "+" ? "add" : s === "-" ? "del" : ""}">${s} ${esc(l)}</span>`).join("\n")}</pre>`, text: d.map(([s, l]) => s + " " + l).join("\n") }; } },
  { id: "base64", cat: "text", name: "Base64 Encode / Decode", desc: "UTF-8 safe Base64 (also decodes URL-safe Base64).",
    params: [IN("Text"), TF("mode", "Mode", "select", "Encode", ["Encode", "Decode"])],
    run: p => { try { return p.mode === "Encode" ? b64e(p.input) : b64d(p.input.trim()); } catch (e) { return "❌ Not valid Base64"; } } },
  { id: "url-encode", cat: "text", name: "URL Encode / Decode + Parser", desc: "Encode/decode components and break a URL into its parts and query params.",
    params: [IN("Text or URL", "https://www.youtube.com/watch?v=abc123&t=90s"), TF("mode", "Mode", "select", "Parse URL", ["Parse URL", "Encode", "Decode"])],
    run: p => { if (p.mode === "Encode") return encodeURIComponent(p.input); if (p.mode === "Decode") { try { return decodeURIComponent(p.input.replace(/\+/g, " ")); } catch { return "❌ Malformed"; } }
      try { const u = new URL(p.input.trim()); return { html: tbKV({ Protocol: u.protocol, Host: u.host, Path: u.pathname, Hash: u.hash, ...Object.fromEntries([...u.searchParams].map(([k, v]) => ["?" + k, v])) }) }; } catch { return "❌ Not a full URL"; } } },
  { id: "html-entities", cat: "text", name: "HTML Entities Encode / Decode", desc: "Escape <, >, &, quotes — or turn &amp;-style entities back into text.",
    params: [IN("Text"), TF("mode", "Mode", "select", "Encode", ["Encode", "Decode"])],
    run: p => p.mode === "Encode" ? p.input.replace(/[&<>"' -￿]/g, c => /[&<>"']/.test(c) ? esc(c) : "&#" + c.codePointAt(0) + ";") : Object.assign(document.createElement("textarea"), { innerHTML: p.input }).value },
  { id: "hash", cat: "text", name: "Hash Generator (SHA)", desc: "SHA-1 / SHA-256 / SHA-384 / SHA-512 of text (Web Crypto, offline).",
    params: [IN("Text")],
    run: async p => { const data = new TextEncoder().encode(p.input), out = [];
      for (const a of ["SHA-1", "SHA-256", "SHA-384", "SHA-512"]) out.push([a, [...new Uint8Array(await crypto.subtle.digest(a, data))].map(b => b.toString(16).padStart(2, "0")).join("")]);
      return { html: tbTable([["Algorithm", "Hex digest"]].concat(out)), text: out.map(x => x.join(": ")).join("\n") }; } },
  { id: "uuid", cat: "text", name: "UUID / ID Generator", desc: "Random UUID v4s, short IDs or nanoid-style IDs.",
    params: [TF("count", "How many", "number", 5), TF("kind", "Type", "select", "UUID v4", ["UUID v4", "Short (8 hex)", "Nano (21 chars)"])],
    run: p => [...Array(Math.min(500, Math.max(1, +p.count || 1)))].map(() => p.kind === "UUID v4" ? crypto.randomUUID() : p.kind.startsWith("Short") ? crypto.randomUUID().slice(0, 8)
      : [...crypto.getRandomValues(new Uint8Array(21))].map(b => "useandom-26T198340PX75pxJACKVERYMINDBUSHWOLF_GQZbfghjklqvwyzrict"[b & 63]).join("")).join("\n") },
  { id: "timestamp", cat: "text", name: "Timestamp Converter", desc: "Unix seconds/ms ⇄ local time, ISO, and Malaysia time (UTC+8).",
    params: [TF("input", "Unix time, ISO date, or 'now'", "text", "now")],
    run: p => { const s = p.input.trim(); let d = s === "now" || !s ? new Date() : /^\d{9,10}$/.test(s) ? new Date(+s * 1000) : /^\d{12,13}$/.test(s) ? new Date(+s) : new Date(s);
      if (isNaN(d)) return "❌ Can't read that date"; return { html: tbKV({ "Unix (s)": Math.floor(d / 1000), "Unix (ms)": +d, "ISO (UTC)": d.toISOString(), Local: d.toString(), "Malaysia (UTC+8)": d.toLocaleString("en-MY", { timeZone: "Asia/Kuala_Lumpur" }) }) }; } },
  { id: "jwt-decode", cat: "text", name: "JWT Decoder", desc: "Decode a JWT header and payload (no signature check), with expiry time.",
    params: [IN("JWT")],
    run: p => { const [h, b] = p.input.trim().split("."); try { const H = JSON.parse(b64d(h)), B = JSON.parse(b64d(b));
      return JSON.stringify({ header: H, payload: B, ...(B.exp ? { expires: new Date(B.exp * 1000).toString(), expired: B.exp * 1000 < Date.now() } : {}) }, null, 2); } catch { return "❌ Not a valid JWT"; } } },
  { id: "lorem", cat: "text", name: "Lorem Ipsum Generator", desc: "Placeholder paragraphs, sentences or words.",
    params: [TF("count", "Count", "number", 3), TF("unit", "Unit", "select", "Paragraphs", ["Paragraphs", "Sentences", "Words"])],
    run: p => { const n = Math.min(200, Math.max(1, +p.count || 1)), w = k => [...Array(k)].map(() => LOREM[Math.floor(Math.random() * LOREM.length)]);
      const sent = () => { const s = w(8 + Math.floor(Math.random() * 10)).join(" "); return s[0].toUpperCase() + s.slice(1) + "."; };
      return p.unit === "Words" ? w(n).join(" ") : p.unit === "Sentences" ? [...Array(n)].map(sent).join(" ") : [...Array(n)].map(() => [...Array(5)].map(sent).join(" ")).join("\n\n"); } },
  { id: "number-base", cat: "text", name: "Number Base Converter", desc: "Decimal ⇄ binary ⇄ octal ⇄ hex (big numbers OK).",
    params: [TF("input", "Number", "text", "255"), TF("from", "From base", "select", "10", ["2", "8", "10", "16"])],
    run: p => { try { const s = p.input.trim().replace(/^0[xbo]/i, ""), base = BigInt(p.from); let v = 0n;
      for (const c of s.toLowerCase()) { const d = BigInt(parseInt(c, 36)); if (d >= base || isNaN(parseInt(c, 36))) throw 0; v = v * base + d; }
      return { html: tbKV({ Binary: v.toString(2), Octal: v.toString(8), Decimal: v.toString(10), Hex: v.toString(16).toUpperCase() }) }; } catch { return "❌ Invalid digits for base " + p.from; } } },
  { id: "find-replace", cat: "text", name: "Find & Replace (bulk)", desc: "Replace text with optional case-insensitive / whole-word / regex.",
    params: [IN("Text"), TF("find", "Find", "text", ""), TF("replace", "Replace with", "text", ""), TF("ci", "Ignore case", "checkbox", true), TF("word", "Whole word", "checkbox", false), TF("regex", "Regex", "checkbox", false)], accept: ["text"],
    run: p => { if (!p.find) return p.input; let src = p.regex ? p.find : p.find.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); if (p.word) src = "\\b" + src + "\\b";
      try { const re = new RegExp(src, "g" + (p.ci ? "i" : "")); const n = (p.input.match(re) || []).length; return p.input.replace(re, p.replace) + `\n\n— ${n} replacement(s)`; } catch (e) { return "❌ " + e.message; } } },
  { id: "line-tools", cat: "text", name: "Line Tools (sort / unique / shuffle)", desc: "Sort A–Z or by length, remove duplicates, reverse, shuffle, number or trim lines.",
    params: [IN("Lines"), TF("op", "Operation", "select", "Remove duplicates", ["Remove duplicates", "Sort A→Z", "Sort Z→A", "Sort by length", "Reverse", "Shuffle", "Number lines", "Remove empty"])], accept: ["text"],
    run: p => { let l = p.input.split("\n"); const col = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
      l = { "Remove duplicates": () => [...new Set(l)], "Sort A→Z": () => l.sort(col.compare), "Sort Z→A": () => l.sort(col.compare).reverse(), "Sort by length": () => l.sort((a, b) => a.length - b.length), Reverse: () => l.reverse(),
        Shuffle: () => l.map(x => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]), "Number lines": () => l.map((x, i) => `${i + 1}. ${x}`), "Remove empty": () => l.filter(x => x.trim()) }[p.op]();
      return l.join("\n"); } },
  { id: "string-escape", cat: "text", name: "String Escape / Unescape", desc: "Escape text for JSON/JS strings, or unescape \\n \\t \\u sequences.",
    params: [IN("Text"), TF("mode", "Mode", "select", "Escape", ["Escape", "Unescape"])],
    run: p => { if (p.mode === "Escape") return JSON.stringify(p.input).slice(1, -1); try { return JSON.parse('"' + p.input.replace(/(^|[^\\])"/g, '$1\\"') + '"'); } catch (e) { return "❌ " + e.message; } } },
  { id: "slugify", cat: "text", name: "Slug / Filename Maker", desc: "Turns titles into clean URL slugs or safe file names.",
    params: [IN("Text", "NENEK SERAM Kejar Aku!! (Roblox Malaysia)"), TF("sep", "Separator", "select", "-", ["-", "_"])],
    run: p => p.input.split("\n").map(s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, p.sep).replace(new RegExp(`^\\${p.sep}+|\\${p.sep}+$`, "g"), "")).join("\n") },
  { id: "srt-text", cat: "text", name: "SRT → Plain Text", desc: "Strip numbers and timestamps from .srt / .vtt subtitles to get a clean transcript.",
    params: [IN("SRT / VTT"), TF("join", "Join into paragraphs", "checkbox", true)], accept: ["text"],
    run: p => { const l = p.input.replace(/\r/g, "").split("\n").filter(x => x.trim() && !/^\d+$/.test(x.trim()) && !/-->/.test(x) && !/^WEBVTT/.test(x)).map(x => x.replace(/<[^>]+>/g, "").trim());
      return p.join ? [...new Set(l)].join(" ").replace(/\s+/g, " ") : l.join("\n"); } },
  { id: "srt-shift", cat: "text", name: "SRT Time Shifter", desc: "Shift every subtitle earlier/later by N seconds (fix out-of-sync captions).",
    params: [IN("SRT"), TF("offset", "Shift (seconds, + later / − earlier)", "number", 0.5)], accept: ["text"],
    run: p => { const off = Math.round((+p.offset || 0) * 1000);
      return p.input.replace(/(\d\d):(\d\d):(\d\d)[,.](\d{3})/g, (m, h, mi, s, ms) => { let t = Math.max(0, ((+h * 60 + +mi) * 60 + +s) * 1000 + +ms + off);
        const f = (v, n = 2) => String(v).padStart(n, "0"); return `${f(Math.floor(t / 3600000))}:${f(Math.floor(t / 60000) % 60)}:${f(Math.floor(t / 1000) % 60)},${f(t % 1000, 3)}`; }); } },

  // ---------- Utilities & Creator Business ----------
  { id: "qr", cat: "utils", name: "QR Code Generator", desc: "Offline QR for links, Wi-Fi, text — download PNG or SVG.",
    params: [IN("Text or link", "https://www.youtube.com/@ZaimiRoblox"), TF("ecl", "Error correction", "select", "M", ["L", "M", "Q", "H"]), TF("fg", "Color", "color", "#000000"), TF("bg", "Background", "color", "#ffffff")],
    run: p => { if (!p.input) return ""; const q = QR.encode(p.input, p.ecl), o = { fg: p.fg, bg: p.bg }, s = QR.svg(q, o);
      return { html: `<div class="tb-qr">${s}</div><p class="muted small">Version ${q.version} · ECC ${q.ecl} · ${q.size}×${q.size}</p>
        <a class="btn" download="qr.png" href="${QR.png(q, o)}">⬇ PNG</a> <a class="btn" download="qr.svg" href="data:image/svg+xml;charset=utf-8,${encodeURIComponent(s)}">⬇ SVG</a>` }; } },
  { id: "wifi-qr", cat: "utils", name: "Wi-Fi QR Code", desc: "Guests scan to join your Wi-Fi (stays offline).",
    params: [TF("ssid", "Network name", "text", ""), TF("pass", "Password", "text", ""), TF("sec", "Security", "select", "WPA", ["WPA", "WEP", "nopass"])],
    run: p => { if (!p.ssid) return "Enter the network name"; const e = s => s.replace(/([\\;,:"])/g, "\\$1"); const q = QR.encode(`WIFI:T:${p.sec};S:${e(p.ssid)};P:${e(p.pass)};;`, "M");
      return { html: `<div class="tb-qr">${QR.svg(q)}</div><a class="btn" download="wifi-qr.png" href="${QR.png(q)}">⬇ PNG</a>` }; } },
  { id: "password", cat: "utils", name: "Password Generator", desc: "Strong random passwords or passphrases (crypto RNG) with strength estimate.",
    params: [TF("length", "Length", "number", 20), TF("kind", "Type", "select", "Characters", ["Characters", "Passphrase (words)", "PIN"]), TF("symbols", "Include symbols", "checkbox", true), TF("count", "How many", "number", 5)],
    run: p => { const n = Math.min(128, Math.max(4, +p.length || 16)), rnd = k => crypto.getRandomValues(new Uint32Array(1))[0] % k;
      const set = p.kind === "PIN" ? "0123456789" : "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789" + (p.symbols ? "!@#$%^&*-_=+?" : "");
      const one = () => p.kind.startsWith("Pass") ? [...Array(Math.max(4, Math.round(n / 5)))].map(() => LOREM[rnd(LOREM.length)]).join("-") + "-" + rnd(100) : [...Array(n)].map(() => set[rnd(set.length)]).join("");
      const bits = p.kind.startsWith("Pass") ? Math.max(4, Math.round(n / 5)) * Math.log2(LOREM.length) + 6.6 : n * Math.log2(set.length);
      return [...Array(Math.min(50, Math.max(1, +p.count || 1)))].map(one).join("\n") + `\n\n≈${Math.round(bits)} bits of entropy ${bits >= 80 ? "💪 strong" : bits >= 60 ? "👍 ok" : "⚠️ weak"}`; } },
  { id: "color", cat: "utils", name: "Color Converter & Palette", desc: "HEX/RGB/HSL, tints & shades, complementary colors, and WCAG contrast vs white/black.",
    params: [TF("color", "Color", "color", "#7c5cff"), TF("text", "Or type HEX / rgb()", "text", "")],
    run: p => { let rgb; const t = p.text.trim(); const m = t.match(/(\d+)\D+(\d+)\D+(\d+)/); rgb = /^#?[0-9a-f]{3,6}$/i.test(t) ? hexRgb(t) : m ? [+m[1], +m[2], +m[3]] : hexRgb(p.color);
      const [h, s, l] = rgbHsl(rgb), hex = rgbHex(rgb), sw = c => `<span class="tb-sw" style="background:${c}" title="${c}" data-copy-text="${c}">${c}</span>`;
      const shades = [90, 75, 60, 45, 30, 15].map(L => rgbHex(hslRgb(h, s, L))), harmony = [0, 30, 150, 180, 210, 330].map(d => rgbHex(hslRgb((h + d) % 360, s, l)));
      const cw = contrast(rgb, [255, 255, 255]).toFixed(2), cb = contrast(rgb, [0, 0, 0]).toFixed(2);
      return { html: tbKV({ HEX: hex.toUpperCase(), RGB: `rgb(${rgb.join(", ")})`, HSL: `hsl(${h}, ${s}%, ${l}%)`, "Contrast vs white": `${cw}:1 ${cw >= 4.5 ? "✅ AA" : "❌"}`, "Contrast vs black": `${cb}:1 ${cb >= 4.5 ? "✅ AA" : "❌"}` })
        + `<p class="small muted">Tints & shades (click to copy)</p><div class="tb-sws">${shades.map(sw).join("")}</div><p class="small muted">Harmony: analogous · complementary · split</p><div class="tb-sws">${harmony.map(sw).join("")}</div>`, text: hex }; } },
  { id: "aspect-ratio", cat: "utils", name: "Aspect Ratio Calculator", desc: "Find the missing width/height, simplify ratios, see YouTube/Shorts/IG presets.",
    params: [TF("w", "Width", "number", 1920), TF("h", "Height", "number", 1080), TF("newW", "New width (→ height)", "number", 1280)],
    run: p => { const g = (a, b) => b ? g(b, a % b) : a, w = +p.w, h = +p.h; if (!w || !h) return "Enter width and height"; const d = g(w, h);
      return { html: tbKV({ Ratio: `${w / d}:${h / d}`, Decimal: (w / h).toFixed(4), [`Height at width ${p.newW}`]: Math.round(+p.newW * h / w), "YouTube 16:9": "1920×1080 · 3840×2160", "Shorts / TikTok 9:16": "1080×1920", "Instagram feed 4:5": "1080×1350", "Thumbnail": "1280×720 (≤2 MB)" }) }; } },
  { id: "unit-convert", cat: "utils", name: "Unit Converter", desc: "Length, weight, data size, time/frames, speed, temperature.",
    params: [TF("value", "Value", "number", 1), TF("kind", "Kind", "select", "Data size", Object.keys(UNITS)), TF("from", "From unit", "text", "GB")],
    run: p => { const U = UNITS[p.kind], v = +p.value; if (!(p.from in U)) return `Pick a unit: ${Object.keys(U).join(", ")}`;
      if (p.kind === "Temperature") { const c = p.from === "C" ? v : p.from === "F" ? (v - 32) * 5 / 9 : v - 273.15; return { html: tbKV({ "°C": +c.toFixed(2), "°F": +(c * 9 / 5 + 32).toFixed(2), K: +(c + 273.15).toFixed(2) }) }; }
      const base = v * U[p.from]; return { html: tbKV(Object.fromEntries(Object.entries(U).map(([k, f]) => [k, +(base / f).toPrecision(8)]))) }; } },
  { id: "yt-earnings", cat: "utils", name: "YouTube Earnings (RPM) Estimator", desc: "Views × RPM → monthly/yearly estimate in RM, Long vs Shorts.",
    params: [TF("views", "Monthly views", "number", 100000), TF("rpm", "RPM (RM per 1,000 views)", "number", 4), TF("shorts", "Shorts monthly views", "number", 500000), TF("srpm", "Shorts RPM (RM)", "number", 0.2), TF("sponsor", "Sponsorships / month (RM)", "number", 0)],
    run: p => { const l = +p.views / 1000 * +p.rpm, s = +p.shorts / 1000 * +p.srpm, sp = +p.sponsor, m = l + s + sp, f = v => "RM " + v.toLocaleString("en-MY", { maximumFractionDigits: 2 });
      return { html: tbKV({ "Long-form": f(l), Shorts: f(s), Sponsorships: f(sp), "Monthly total": f(m), "Yearly": f(m * 12), "Daily": f(m / 30) }) }; } },
  { id: "date-diff", cat: "utils", name: "Date Difference & Countdown", desc: "Days between dates, add/subtract days, countdown to an upload or deadline.",
    params: [TF("a", "Start date", "date", new Date().toISOString().slice(0, 10)), TF("b", "End date", "date", ""), TF("add", "Or add days to start", "number", 30)],
    run: p => { const A = new Date(p.a); if (isNaN(A)) return "Pick a start date"; const r = {};
      if (p.b) { const B = new Date(p.b), d = Math.round((B - A) / 864e5); Object.assign(r, { Days: d, Weeks: (d / 7).toFixed(1), "Weekdays": [...Array(Math.abs(d))].filter((_, i) => { const x = new Date(+A + Math.sign(d) * (i + 1) * 864e5).getDay(); return x && x < 6; }).length }); }
      const C = new Date(+A + (+p.add || 0) * 864e5); r[`Start + ${p.add} days`] = C.toDateString(); r["From today"] = Math.round((A - new Date().setHours(0, 0, 0, 0)) / 864e5) + " days"; return { html: tbKV(r) }; } },
  { id: "percent", cat: "utils", name: "Percentage & Growth Calculator", desc: "X% of Y, X is what % of Y, % change (subs/views growth), CTR.",
    params: [TF("x", "X", "number", 250), TF("y", "Y", "number", 5000)],
    run: p => { const x = +p.x, y = +p.y; return { html: tbKV({ [`${x}% of ${y}`]: +(x / 100 * y).toFixed(4), [`${x} is what % of ${y}`]: y ? +(x / y * 100).toFixed(3) + "%" : "—", [`Change ${x} → ${y}`]: x ? +((y - x) / x * 100).toFixed(2) + "%" : "—",
      "CTR (X clicks / Y impressions)": y ? +(x / y * 100).toFixed(2) + "%" : "—" }) }; } },
  { id: "focus-timer", cat: "utils", name: "Focus Timer (Pomodoro)", desc: "Editing sprints: 25/5 or custom, with a chime at the end. Keeps running while open.",
    params: [TF("work", "Focus minutes", "number", 25), TF("rest", "Break minutes", "number", 5)],
    run: p => ({ html: `<div class="tb-timer" data-work="${+p.work || 25}" data-rest="${+p.rest || 5}"><div class="tb-clock">${String(+p.work || 25).padStart(2, "0")}:00</div><div class="muted small tb-phase">Focus</div>
      <button class="btn primary" data-t="start">▶ Start</button> <button class="btn" data-t="reset">↺ Reset</button></div>`, mount: tbTimer }) },
];

function tbTimer(root) {
  const el = $(".tb-timer", root); if (!el) return;
  let left = +el.dataset.work * 60, phase = "Focus", h = null;
  const draw = () => { $(".tb-clock", el).textContent = hms(left).padStart(5, "0"); $(".tb-phase", el).textContent = phase; document.title = h ? `${hms(left)} ${phase} · Hub` : "Production Hub"; };
  const chime = () => { try { const a = new AudioContext(), o = a.createOscillator(); o.frequency.value = 880; o.connect(a.destination); o.start(); o.stop(a.currentTime + 0.4); } catch {} };
  el.onclick = e => { const t = e.target.dataset.t; if (!t) return;
    if (t === "start") { if (h) { clearInterval(h); h = null; e.target.textContent = "▶ Start"; } else { e.target.textContent = "⏸ Pause"; h = setInterval(() => { if (--left <= 0) { chime(); phase = phase === "Focus" ? "Break" : "Focus"; left = +el.dataset[phase === "Focus" ? "work" : "rest"] * 60; toast(`⏰ ${phase} time`, "ok"); } if (!document.body.contains(el)) { clearInterval(h); document.title = "Production Hub"; return; } draw(); }, 1000); } }
    if (t === "reset") { clearInterval(h); h = null; phase = "Focus"; left = +el.dataset.work * 60; $("[data-t=start]", el).textContent = "▶ Start"; }
    draw(); };
}
