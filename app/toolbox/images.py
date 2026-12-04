"""Images & iPhone + Social image tools (Pillow, pillow-heif, rembg)."""
import io
from pathlib import Path

import pillow_heif
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from PIL.ExifTags import GPSTAGS, TAGS

from . import P, num, tool

pillow_heif.register_heif_opener()
IMG = ["image"]
FMT = P("format", "Output format", "select", "jpg", ["jpg", "png", "webp"])
QUALITY = P("quality", "Quality (1–100)", "number", 85)
_rembg = {}


def load(p):
    return ImageOps.exif_transpose(Image.open(p))


def flat(im, bg=(255, 255, 255)):
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, bg)
        base.paste(im, mask=im.split()[-1])
        return base
    return im.convert("RGB")


def save(im, out, stem, fmt="jpg", quality=85):
    fmt = {"jpeg": "jpg"}.get(fmt.lower(), fmt.lower())
    path = Path(out) / "{}.{}".format(stem, fmt)
    if fmt == "jpg":
        flat(im).save(path, "JPEG", quality=int(quality), optimize=True, progressive=True)
    elif fmt == "webp":
        im.save(path, "WEBP", quality=int(quality), method=6)
    else:
        (im if im.mode in ("RGB", "RGBA", "L", "LA", "P") else im.convert("RGBA")).save(path, "PNG", optimize=True)
    return path


def under(im, out, stem, max_kb, fmt="jpg"):
    """Highest JPEG/WebP quality that fits max_kb."""
    lo, hi, best = 30, 95, None
    while lo <= hi:
        q = (lo + hi) // 2
        buf = io.BytesIO()
        (flat(im) if fmt == "jpg" else im).save(buf, "JPEG" if fmt == "jpg" else "WEBP", quality=q, optimize=True)
        if buf.tell() <= max_kb * 1024:
            best, lo = q, q + 1
        else:
            hi = q - 1
    return save(im, out, stem, fmt, best or 30)


def cover(im, w, h):
    return ImageOps.fit(flat(im) if im.mode != "RGB" else im, (w, h), Image.LANCZOS, centering=(0.5, 0.5))


@tool("img-convert", "images", "HEIC / Image Converter", "Batch HEIC, PNG, WebP, JPG… → JPG, PNG or WebP. iPhone photos keep their rotation.",
      IMG, [FMT, QUALITY], multi=True)
def convert(files, p, out):
    return [save(load(f), out, f.stem, p.get("format", "jpg"), num(p, "quality", 85, 1, 100, int)) for f in files]


@tool("img-remove-bg", "images", "AI Remove Background", "Transparent PNG cut-out (rembg, runs locally; first use downloads the model once).",
      IMG, [P("model", "Model", "select", "u2net", ["u2net", "isnet-general-use", "u2netp"], "u2netp is fastest")], multi=True)
def remove_bg(files, p, out):
    from rembg import new_session, remove
    m = p.get("model") or "u2net"
    _rembg.setdefault(m, new_session(m))
    return [save(remove(load(f).convert("RGBA"), session=_rembg[m]), out, f.stem + "_nobg", "png") for f in files]


@tool("img-compress", "images", "Image Compressor", "Shrink images. Set a target size in KB or a quality.",
      IMG, [P("format", "Output", "select", "jpg", ["jpg", "webp"]), QUALITY, P("max_kb", "Target max size (KB, 0 = use quality)", "number", 0)], multi=True)
def compress(files, p, out):
    fmt, kb = p.get("format", "jpg"), num(p, "max_kb", 0, 0, cast=int)
    return [under(load(f), out, f.stem + "_small", kb, fmt) if kb else save(load(f), out, f.stem + "_small", fmt, num(p, "quality", 75, 1, 100, int))
            for f in files]


@tool("img-resize", "images", "Image Resizer", "Resize by width/height (keeps ratio when one is 0) or by percent.",
      IMG, [P("width", "Width px (0 = auto)", "number", 1280), P("height", "Height px (0 = auto)", "number", 0),
            P("percent", "Or percent (0 = off)", "number", 0), FMT, QUALITY], multi=True)
def resize(files, p, out):
    res = []
    for f in files:
        im = load(f)
        pct, w, h = num(p, "percent", 0, 0), num(p, "width", 0, 0, cast=int), num(p, "height", 0, 0, cast=int)
        if pct:
            w, h = round(im.width * pct / 100), round(im.height * pct / 100)
        elif w and not h:
            h = round(im.height * w / im.width)
        elif h and not w:
            w = round(im.width * h / im.height)
        if not (w and h):
            raise ValueError("Set a width, height or percent")
        res.append(save(im.resize((w, h), Image.LANCZOS), out, "{}_{}x{}".format(f.stem, w, h), p.get("format", "jpg"), num(p, "quality", 85, 1, 100, int)))
    return res


@tool("img-crop", "images", "Image Cropper", "Center-crop to an aspect ratio, or crop an exact box.",
      IMG, [P("aspect", "Aspect", "select", "1:1", ["1:1", "16:9", "9:16", "4:5", "4:3", "3:2", "custom box"]),
            P("x", "Box left px", "number", 0), P("y", "Box top px", "number", 0), P("w", "Box width px", "number", 0), P("h", "Box height px", "number", 0), FMT], multi=True)
def crop(files, p, out):
    res = []
    for f in files:
        im = load(f)
        if p.get("aspect") == "custom box":
            x, y, w, h = (num(p, k, 0, 0, cast=int) for k in "xywh")
            if not (w and h):
                raise ValueError("Set box width and height")
            im = im.crop((x, y, min(x + w, im.width), min(y + h, im.height)))
        else:
            a, b = (int(v) for v in p.get("aspect", "1:1").split(":"))
            w = min(im.width, round(im.height * a / b))
            h = round(w * b / a)
            im = ImageOps.fit(im, (w, h), Image.LANCZOS)
        res.append(save(im, out, f.stem + "_crop", p.get("format", "jpg"), 92))
    return res


@tool("img-rotate", "images", "Rotate / Flip", "Rotate 90/180/270° and/or mirror.",
      IMG, [P("rotate", "Rotate clockwise", "select", "90", ["0", "90", "180", "270"]), P("flip", "Flip", "select", "none", ["none", "horizontal", "vertical"]), FMT], multi=True)
def rotate(files, p, out):
    res = []
    for f in files:
        im = load(f).rotate(-int(p.get("rotate", 90)), expand=True)
        im = ImageOps.mirror(im) if p.get("flip") == "horizontal" else ImageOps.flip(im) if p.get("flip") == "vertical" else im
        res.append(save(im, out, f.stem + "_rot", p.get("format", "jpg"), 92))
    return res


@tool("img-exif", "images", "EXIF Metadata Inspector", "Camera, date, GPS and every EXIF tag in your photo.", IMG, multi=True)
def exif(files, p, out):
    data = {}
    for f in files:
        im = Image.open(f)
        ex, tags = im.getexif(), {}
        for k, v in ex.items():
            tags[TAGS.get(k, str(k))] = str(v)[:200]
        gps = ex.get_ifd(0x8825)
        if gps:
            tags["GPS"] = {GPSTAGS.get(k, str(k)): str(v) for k, v in gps.items()}
        data[f.name] = {"size": "{}x{}".format(*im.size), "format": im.format, "has_gps": bool(gps), "exif": tags or "No EXIF data"}
    return data


@tool("img-exif-strip", "images", "EXIF / GPS Stripper", "Remove all metadata (location, camera, date) before sharing.", IMG, [FMT, QUALITY], multi=True)
def exif_strip(files, p, out):
    res = []
    for f in files:
        im = load(f)
        clean = Image.new(im.mode, im.size)
        clean.putdata(list(im.getdata())) if im.mode == "P" else clean.paste(im)
        res.append(save(clean, out, f.stem + "_clean", p.get("format", "jpg"), num(p, "quality", 90, 1, 100, int)))
    return res


@tool("img-grayscale", "images", "Black & White", "Grayscale with optional contrast boost.", IMG, [P("contrast", "Contrast (1 = same)", "number", 1.2), FMT], multi=True)
def grayscale(files, p, out):
    return [save(ImageEnhance.Contrast(ImageOps.grayscale(load(f))).enhance(num(p, "contrast", 1.2, 0.1, 3)), out, f.stem + "_bw", p.get("format", "jpg"), 92)
            for f in files]


@tool("img-watermark", "images", "Text Watermark", "Stamp your handle on images (e.g. @Zaimi).",
      IMG, [P("text", "Text", "text", "@Zaimi"), P("position", "Position", "select", "bottom-right", ["bottom-right", "bottom-left", "top-right", "top-left", "center"]),
            P("opacity", "Opacity %", "number", 60), P("size", "Size % of width", "number", 5), FMT], multi=True)
def watermark(files, p, out):
    res = []
    for f in files:
        im = load(f).convert("RGBA")
        size = max(12, round(im.width * num(p, "size", 5, 1, 30) / 100))
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", size)
        except OSError:
            font = ImageFont.load_default(size)
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        text = p.get("text") or "@Zaimi"
        x0, y0, x1, y1 = d.textbbox((0, 0), text, font=font, stroke_width=max(1, size // 12))
        tw, th, m = x1 - x0, y1 - y0, round(size * 0.6)
        pos = p.get("position", "bottom-right")
        x = m if "left" in pos else im.width - tw - m if "right" in pos else (im.width - tw) // 2
        y = m if "top" in pos else im.height - th - m if "bottom" in pos else (im.height - th) // 2
        a = round(255 * num(p, "opacity", 60, 5, 100) / 100)
        d.text((x - x0, y - y0), text, font=font, fill=(255, 255, 255, a), stroke_width=max(1, size // 12), stroke_fill=(0, 0, 0, a))
        res.append(save(Image.alpha_composite(im, layer), out, f.stem + "_wm", p.get("format", "jpg"), 92))
    return res


@tool("img-palette", "images", "Color Palette from Image", "Top colors (HEX) from a picture, for thumbnails and branding.", IMG, [P("colors", "How many colors", "number", 6)])
def palette(files, p, out):
    im = flat(load(files[0]))
    im.thumbnail((300, 300))
    q = im.quantize(colors=num(p, "colors", 6, 2, 16, int), method=Image.Quantize.MEDIANCUT)
    pal, counts = q.getpalette(), sorted(q.getcolors(), reverse=True)
    return {"palette": ["#{:02X}{:02X}{:02X}".format(*pal[i * 3:i * 3 + 3]) for _, i in counts]}


@tool("img-zip", "images", "Batch Rename → ZIP", "Rename files sequentially (prefix_001…) and bundle into one ZIP.",
      ["image", "pdf", "video", "audio", "other"], [P("prefix", "Name prefix", "text", "zaimi")], multi=True, force_zip=True)
def zip_batch(files, p, out):
    res = []
    for i, f in enumerate(files, 1):
        dest = Path(out) / "{}_{:03d}{}".format(p.get("prefix") or "file", i, f.suffix.lower())
        dest.write_bytes(f.read_bytes())
        res.append(dest)
    return res


# ---------- Social & YouTube kit ----------
@tool("yt-thumbnail", "social", "YouTube Thumbnail Optimizer", "1280×720 crop, contrast + color boost, sharpened, JPG under 2 MB.",
      IMG, [P("boost", "Pop (0–2)", "number", 1)], multi=True)
def yt_thumb(files, p, out):
    k = num(p, "boost", 1, 0, 2)
    res = []
    for f in files:
        im = cover(load(f), 1280, 720)
        im = ImageEnhance.Contrast(im).enhance(1 + 0.15 * k)
        im = ImageEnhance.Color(im).enhance(1 + 0.25 * k)
        im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=int(60 * k) + 20, threshold=3))
        res.append(under(im, out, f.stem + "_thumb_1280x720", 1990, "jpg"))
    return res


SIZES = {"1:1 (1080×1080)": (1080, 1080), "4:5 (1080×1350)": (1080, 1350), "9:16 (1080×1920)": (1080, 1920), "16:9 (1920×1080)": (1920, 1080)}


@tool("platform-resize", "social", "Platform Image Resizer", "Instagram / TikTok / YouTube sizes. Crop to fill, or fit on a blurred background.",
      IMG, [P("size", "Size", "select", "9:16 (1080×1920)", list(SIZES)), P("mode", "Mode", "select", "blur fit", ["blur fit", "crop fill"]), FMT], multi=True)
def platform(files, p, out):
    w, h = SIZES.get(p.get("size"), (1080, 1920))
    res = []
    for f in files:
        im = flat(load(f))
        if p.get("mode") == "crop fill":
            canvas = cover(im, w, h)
        else:
            canvas = cover(im, w, h).filter(ImageFilter.GaussianBlur(40))
            fg = ImageOps.contain(im, (w, h), Image.LANCZOS)
            canvas.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
        res.append(save(canvas, out, "{}_{}x{}".format(f.stem, w, h), p.get("format", "jpg"), 90))
    return res
