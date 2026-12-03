"""Reference & Moodboard Notebook (cards + uploads to /references)."""
from flask import Blueprint, jsonify, request, send_from_directory

from ..config import REFERENCES
from ..store import err, load, new_id, now, safe_name, save, stamp

bp = Blueprint("notebook", __name__)
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "webp", "heic", "svg"}
CARD_FIELDS = ("type", "tag", "title", "text", "url", "color")


@bp.get("/api/notebook")
def list_cards():
    return jsonify(load("notebook.json"))


@bp.post("/api/notebook")
def upsert_card():
    d = request.get_json(force=True) or {}
    cards = load("notebook.json")
    card = next((c for c in cards if c["id"] == d.get("id")), None)
    if card is None:
        card = {"id": new_id(), "created": now(), "type": "note", "tag": "YouTube", "color": "yellow"}
        cards.insert(0, card)
    card.update({k: d[k] for k in CARD_FIELDS if k in d})
    save("notebook.json", cards)
    return jsonify(card)


@bp.delete("/api/notebook/<cid>")
def delete_card(cid):  # files in /references are kept on purpose
    save("notebook.json", [c for c in load("notebook.json") if c["id"] != cid])
    return jsonify({"ok": True})


@bp.post("/api/notebook/order")
def reorder():
    pos = {cid: i for i, cid in enumerate((request.get_json(force=True) or {}).get("ids", []))}
    cards = load("notebook.json")
    cards.sort(key=lambda c: pos.get(c["id"], len(pos)))
    save("notebook.json", cards)
    return jsonify({"ok": True})


@bp.post("/api/notebook/upload")
def upload():
    files = request.files.getlist("files")
    if not files:
        return err("No files")
    tag = request.form.get("tag") or "YouTube"
    cards, created = load("notebook.json"), []
    for f in files:
        name = safe_name(f.filename) or "pasted.png"
        stem, _, ext = name.rpartition(".")
        if not stem:
            stem, ext = name, "png"
        fname = "{}_{}.{}".format(stem[:60], stamp(), ext.lower())
        f.save(REFERENCES / fname)
        card = {"id": new_id(), "created": now(), "type": "image" if ext.lower() in IMAGE_EXT else "file",
                "tag": tag, "title": stem[:60], "text": "", "file": fname, "color": "none"}
        cards.insert(0, card)
        created.append(card)
    save("notebook.json", cards)
    return jsonify(created)


@bp.get("/references/<path:name>")
def reference_file(name):
    return send_from_directory(REFERENCES, name)
