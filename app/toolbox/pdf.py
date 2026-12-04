"""PDF Studio (pypdf + PyMuPDF)."""
from pathlib import Path

import pymupdf
from pypdf import PdfReader, PdfWriter

from . import P, num, pages, tool
from .images import flat, load

PDF = ["pdf"]


def write(writer, out, name):
    path = Path(out) / name
    with open(path, "wb") as fh:
        writer.write(fh)
    return path


def picked(f, spec):
    r = PdfReader(f)
    return r, pages(spec, len(r.pages))


@tool("pdf-merge", "pdf", "Merge PDFs", "Combine PDFs in the order you add them.", PDF, multi=True)
def merge(files, p, out):
    w = PdfWriter()
    for f in files:
        w.append(str(f))
    return [write(w, out, "merged.pdf")]


@tool("pdf-split", "pdf", "Split into Pages", "One PDF per page, bundled as a ZIP.", PDF, force_zip=True)
def split(files, p, out):
    r = PdfReader(files[0])
    res = []
    for i, page in enumerate(r.pages, 1):
        w = PdfWriter()
        w.add_page(page)
        res.append(write(w, out, "{}_p{:03d}.pdf".format(files[0].stem, i)))
    return res


@tool("pdf-extract", "pdf", "Extract Pages", "Keep only the pages you list (e.g. 1-3,5).", PDF, [P("pages", "Pages", "text", "1-3")])
def extract(files, p, out):
    r, idx = picked(files[0], p.get("pages"))
    w = PdfWriter()
    for i in idx:
        w.add_page(r.pages[i])
    return [write(w, out, files[0].stem + "_extract.pdf")]


@tool("pdf-delete", "pdf", "Delete Pages", "Remove the pages you list.", PDF, [P("pages", "Pages to delete", "text", "2")])
def delete(files, p, out):
    r, idx = picked(files[0], p.get("pages"))
    w = PdfWriter()
    for i, page in enumerate(r.pages):
        if i not in idx:
            w.add_page(page)
    if not len(w.pages):
        raise ValueError("That would delete every page")
    return [write(w, out, files[0].stem + "_trimmed.pdf")]


@tool("pdf-reorder", "pdf", "Reorder Pages", "New page order, e.g. 3,1,2,4-.", PDF, [P("order", "New order", "text", "2,1")])
def reorder(files, p, out):
    r, idx = picked(files[0], p.get("order"))
    w = PdfWriter()
    for i in idx:
        w.add_page(r.pages[i])
    return [write(w, out, files[0].stem + "_reordered.pdf")]


@tool("pdf-rotate", "pdf", "Rotate Pages", "Rotate all or some pages.", PDF,
      [P("angle", "Rotate clockwise", "select", "90", ["90", "180", "270"]), P("pages", "Pages (blank = all)", "text", "")])
def rotate(files, p, out):
    r = PdfReader(files[0])
    idx = set(pages(p["pages"], len(r.pages))) if (p.get("pages") or "").strip() else set(range(len(r.pages)))
    w = PdfWriter()
    for i, page in enumerate(r.pages):
        w.add_page(page)
        if i in idx:
            w.pages[-1].rotate(int(p.get("angle", 90)))
    return [write(w, out, files[0].stem + "_rotated.pdf")]


@tool("pdf-compress", "pdf", "Compress PDF", "Downsample images and clean the file. Text stays sharp.", PDF,
      [P("dpi", "Image DPI", "select", "150", ["72", "100", "150", "200"]), P("quality", "JPEG quality", "number", 70)])
def compress(files, p, out):
    doc = pymupdf.open(files[0])
    dpi = int(p.get("dpi", 150))
    try:
        doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=num(p, "quality", 70, 20, 95, int))
    except (AttributeError, TypeError):
        pass  # older PyMuPDF: structural compression only
    path = Path(out) / (files[0].stem + "_compressed.pdf")
    doc.save(path, garbage=4, deflate=True, clean=True)
    return [path]


@tool("img-to-pdf", "pdf", "Images → PDF", "HEIC, JPG, PNG… into one PDF, one image per page.", ["image"],
      [P("page", "Page size", "select", "fit image", ["fit image", "A4"])], multi=True)
def images_to_pdf(files, p, out):
    doc = pymupdf.open()
    for f in files:
        im = flat(load(f))
        tmp = Path(out) / (f.stem + "_tmp.jpg")
        im.save(tmp, "JPEG", quality=92)
        if p.get("page") == "A4":
            page = doc.new_page(width=595, height=842)
            r = page.rect + (24, 24, -24, -24)
        else:
            page = doc.new_page(width=im.width * 72 / 150, height=im.height * 72 / 150)
            r = page.rect
        page.insert_image(r, filename=str(tmp), keep_proportion=True)
        tmp.unlink()
    path = Path(out) / "images.pdf"
    doc.save(path, garbage=3, deflate=True)
    return [path]


@tool("pdf-to-img", "pdf", "PDF → Images", "Every page (or a range) as PNG or JPG.", PDF,
      [P("format", "Format", "select", "png", ["png", "jpg"]), P("dpi", "DPI", "select", "150", ["72", "150", "200", "300"]), P("pages", "Pages (blank = all)", "text", "")])
def pdf_to_img(files, p, out):
    doc = pymupdf.open(files[0])
    idx = pages(p["pages"], len(doc)) if (p.get("pages") or "").strip() else range(len(doc))
    fmt, res = p.get("format", "png"), []
    for i in idx:
        path = Path(out) / "{}_p{:03d}.{}".format(files[0].stem, i + 1, fmt)
        doc[i].get_pixmap(dpi=int(p.get("dpi", 150))).save(path, jpg_quality=90) if fmt == "jpg" else doc[i].get_pixmap(dpi=int(p.get("dpi", 150))).save(path)
        res.append(path)
    return res


@tool("pdf-text", "pdf", "PDF → Text", "Extract all text to a .txt file.", PDF)
def pdf_text(files, p, out):
    doc = pymupdf.open(files[0])
    path = Path(out) / (files[0].stem + ".txt")
    path.write_text("\n\n".join("--- Page {} ---\n{}".format(i + 1, pg.get_text()) for i, pg in enumerate(doc)), "utf-8")
    return [path]


@tool("pdf-info", "pdf", "PDF Info", "Pages, size, metadata, encryption.", PDF)
def pdf_info(files, p, out):
    doc = pymupdf.open(files[0])
    return {"file": files[0].name, "pages": len(doc), "size_kb": round(files[0].stat().st_size / 1024, 1), "encrypted": doc.is_encrypted,
            "page_size_pt": [round(doc[0].rect.width), round(doc[0].rect.height)] if len(doc) else None,
            "metadata": {k: v for k, v in (doc.metadata or {}).items() if v}}


@tool("pdf-number", "pdf", "Add Page Numbers", "“Page 1 of N” footer on every page.", PDF,
      [P("position", "Position", "select", "bottom-center", ["bottom-center", "bottom-right"]), P("start", "Start at", "number", 1)])
def number(files, p, out):
    doc = pymupdf.open(files[0])
    start = num(p, "start", 1, cast=int)
    for i, pg in enumerate(doc):
        text = "Page {} of {}".format(i + start, len(doc) + start - 1)
        r = pg.rect
        w = pymupdf.get_text_length(text, fontsize=9)
        x = r.width - w - 36 if p.get("position") == "bottom-right" else (r.width - w) / 2
        pg.insert_text((x, r.height - 20), text, fontsize=9, color=(0.35, 0.35, 0.35))
    path = Path(out) / (files[0].stem + "_numbered.pdf")
    doc.save(path, garbage=3, deflate=True)
    return [path]
