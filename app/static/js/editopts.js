// ✂️ Edit Options (Template builder + AIO Inbox): Basic = cut only where your mic wave is flat; Performative = tighter + zooms
const EDIT_MODES = {
  basic: { target_min: 0, gap: 1.5, pad: 0.5, zoom: false, sfx: "off", coldopen: false, popups: false },
  performative: { target_min: 12, gap: 0.7, pad: 0.2, zoom: true, sfx: "sedang", coldopen: true, popups: true },
};

function editOptsHTML(p, s = {}) {
  s = Object.assign({ mode: "basic", mic_db: 9, bgm: true, stickers: true, fill: true, introoutro: true }, EDIT_MODES[s.mode || "basic"], s);
  const ck = k => s[k] ? "checked" : "";
  return `
    <div class="row">
      <label>✂️ Edit<select id="${p}EdMode" title="Both cut on YOUR VOICE (mic wave), never the game/BGM">
        <option value="basic">🟢 Basic: cut flat (silent) mic only</option>
        <option value="performative">🔥 Performative: tight + best moments + zoom</option></select></label>
      <label>Target (min)<input id="${p}EdTarget" type="number" min="0" max="60" value="${s.target_min}" title="0 = keep everything you say"></label>
      <label>Flat &gt; (s)<input id="${p}EdGap" type="number" min="0.3" max="10" step="0.1" value="${s.gap}" title="Mic flat longer than this = cut"></label>
      <label>Padding (s)<input id="${p}EdPad" type="number" min="0" max="2" step="0.05" value="${s.pad}" title="Kept before/after your voice"></label>
      <label>Voice boost (dB)<input id="${p}EdMic" type="number" min="0" max="20" value="${s.mic_db}"></label>
    </div>
    <details class="ed-more" id="${p}EdMore">
      <summary>⚙️ Edit options <span class="muted" id="${p}EdSum"></span></summary>
      <div class="ed-grid">
        <div class="ed-col"><b>✂️ Cut</b>
          <label class="check" title="Cuts your 3, 2, 1, START sync countdown and lines you restart in the intro / outro (keeps the last try)"><input id="${p}EdIO" type="checkbox" ${ck("introoutro")}> Intro countdown + intro/outro repeats</label>
          <label>🔁 Ulang cakap<select id="${p}EdRetake" title="Phrases you say twice. A pause before the 2nd time = retake (stumble); none = emphasis (kept)">
            <option value="off">Off</option><option value="mark">📝 Mark (Remarks)</option><option value="cut">✂️ Cut retakes + mark rest</option></select></label>
          <label>🤬 Bahasa kasar<select id="${p}EdKasar" title="Whisper listens to your dialogue for words on your list (adds ~2-4 min)">
            <option value="off">Off</option><option value="list">📋 List times only</option><option value="bleep">📢 Bleep</option>
            <option value="mute">🔇 Mute</option><option value="cut">✂️ Cut out</option></select></label>
          <button class="btn" type="button" id="${p}EdWords" title="Edit the bahasa kasar word list">✏️ Words</button>
        </div>
        <div class="ed-col"><b>🎬 Look</b>
          <label class="check"><input id="${p}EdFill" type="checkbox" ${ck("fill")}> 🖼 Fill frame (no black bars)</label>
          <label class="check"><input id="${p}EdZoom" type="checkbox" ${ck("zoom")}> 🔍 Punch-in zoom</label>
          <label class="check" title="Your loudest ~6s first, a TV-static glitch, then the intro"><input id="${p}EdCold" type="checkbox" ${ck("coldopen")}> 🎬 Cold open teaser</label>
          <label class="check" title="Big yellow word when you shout alamak / lari / weh…"><input id="${p}EdPop" type="checkbox" ${ck("popups")}> 💬 Pop-up text</label>
          <label class="check"><input id="${p}EdStk" type="checkbox" ${ck("stickers")}> 🔔 Subscribe stickers</label>
        </div>
        <div class="ed-col"><b>🔊 Sound</b>
          <label>Auto SFX<select id="${p}EdSfx" title="Sound effect on your big reactions, from your bahan edit/SFX folder; mood from what you say (needs Whisper)">
            <option value="off">Off</option><option value="sikit">Sikit (1 / 90s)</option><option value="sedang">Sedang (1 / 45s)</option>
            <option value="banyak">Banyak (1 / 25s)</option></select></label>
          <label class="check"><input id="${p}EdBgm" type="checkbox" ${ck("bgm")}> 🎵 Loop template BGM</label>
        </div>
      </div>
    </details>`;
}

async function editWords() {
  const cur = (await api("/api/lab/profanity")).words;
  const v = prompt("Bahasa kasar list (comma separated; 'kepala bapak' = a phrase):", cur.join(", "));
  if (v === null) return;
  const r = await api("/api/lab/profanity", "POST", { words: v.split(",") });
  toast(`🤬 ${r.words.length} words saved`);
}

function editOptsBind(p, mode = "basic", kasar = "off", sfx, retake = "off") {
  const sel = $(`#${p}EdMode`);
  sel.value = mode;
  $(`#${p}EdKasar`).value = kasar;
  $(`#${p}EdRetake`).value = retake;
  $(`#${p}EdSfx`).value = sfx || EDIT_MODES[mode].sfx;
  $(`#${p}EdWords`).onclick = () => editWords().catch(e => toast(e.message, "error"));
  const sum = () => {
    const on = [["EdIO", "intro"], ["EdFill", "fill"], ["EdZoom", "zoom"], ["EdCold", "cold open"], ["EdPop", "pop-up"], ["EdStk", "stickers"], ["EdBgm", "BGM"]]
      .filter(([k]) => $(`#${p}${k}`).checked).map(([, n]) => n);
    for (const [k, n] of [["EdSfx", "SFX"], ["EdRetake", "ulang"], ["EdKasar", "kasar"]]) { const v = $(`#${p}${k}`).value; if (v !== "off") on.push(`${n} ${v}`); }
    $(`#${p}EdSum`).textContent = "· " + (on.join(" · ") || "all off");
  };
  $(`#${p}EdMore`).onchange = sum;
  sel.onchange = () => {  // a mode is a preset: fill its values, you can still change each one
    const m = EDIT_MODES[sel.value];
    $(`#${p}EdTarget`).value = m.target_min; $(`#${p}EdGap`).value = m.gap; $(`#${p}EdPad`).value = m.pad; $(`#${p}EdZoom`).checked = m.zoom; $(`#${p}EdSfx`).value = m.sfx;
    $(`#${p}EdCold`).checked = m.coldopen; $(`#${p}EdPop`).checked = m.popups;
    sum();
  };
  sum();
}

function editOptsRead(p) {
  return { mode: $(`#${p}EdMode`).value, target_min: +$(`#${p}EdTarget`).value, gap: +$(`#${p}EdGap`).value, pad: +$(`#${p}EdPad`).value,
    mic_db: +$(`#${p}EdMic`).value, zoom: $(`#${p}EdZoom`).checked, bgm: $(`#${p}EdBgm`).checked, stickers: $(`#${p}EdStk`).checked,
    kasar: $(`#${p}EdKasar`).value, sfx: $(`#${p}EdSfx`).value, fill: $(`#${p}EdFill`).checked,
    coldopen: $(`#${p}EdCold`).checked, popups: $(`#${p}EdPop`).checked,
    retake: $(`#${p}EdRetake`).value, introoutro: $(`#${p}EdIO`).checked };
}
