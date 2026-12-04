"""Zaimi Vocab & Title Bank (/api/vocab): browse/add words + templates, generate title ideas, send to Kanban."""
from flask import Blueprint, jsonify, request

from .. import malay_titler as mt
from ..store import err

bp = Blueprint("vocab", __name__, url_prefix="/api/vocab")


@bp.get("")
def bank():
    return jsonify(mt.load())


@bp.post("/word")
def add_word():
    d = request.get_json(force=True) or {}
    w, cat = (d.get("word") or "").strip(), d.get("category")
    b = mt.load()
    if cat not in b["categories"] or not w:
        return err("Pick a category and enter a word")
    if w.lower() in {x.lower() for x in b["categories"][cat]["words"]}:
        return err("Already in this category")
    b["categories"][cat]["words"].append(w)
    mt.save(b)
    return jsonify(b)


@bp.delete("/word")
def del_word():
    d = request.get_json(force=True) or {}
    b = mt.load()
    ws = b["categories"].get(d.get("category"), {}).get("words", [])
    if d.get("word") in ws:
        ws.remove(d["word"])
        mt.save(b)
    return jsonify(b)


@bp.post("/template")
def add_template():
    t = ((request.get_json(force=True) or {}).get("template") or "").strip().upper()
    b = mt.load()
    if not t or t in b["templates"]:
        return err("Enter a new template (use {verb} {noun} {noun2} {char} {rarity} {n})")
    b["templates"].append(t)
    mt.save(b)
    return jsonify(b)


@bp.get("/generate")
def generate():
    return jsonify({"title": mt.generate()})
