"""Utilities & Creator Business: sponsorship invoice / receipt PDF (PyMuPDF, offline)."""
import html
import re
from datetime import date
from pathlib import Path

import pymupdf

from . import P, num, tool


def money(v, cur):
    return "{} {:,.2f}".format(cur, v)


@tool("invoice-pdf", "utils", "Sponsorship Invoice / Receipt PDF", "Clean A4 invoice or receipt for brand deals. One item per line: Description | Qty | Price.", [],
      [P("kind", "Type", "select", "INVOICE", ["INVOICE", "RECEIPT", "QUOTATION"]), P("number", "Number", "text", "INV-001"),
       P("date", "Date", "text", date.today().isoformat()), P("due", "Due date (invoice)", "text", ""),
       P("sender", "From (you)", "textarea", "Zaimi (@Zaimi)\nYouTube Content Creator\nMalaysia"),
       P("client", "Bill to", "textarea", "Brand Sdn. Bhd.\nAddress"),
       P("items", "Items (Description | Qty | Price)", "textarea", "Dedicated YouTube video integration | 1 | 1500\nYouTube Shorts mention | 2 | 300"),
       P("currency", "Currency", "text", "RM"), P("tax", "Tax %", "number", 0),
       P("payment", "Payment details", "textarea", "Bank: \nAccount name: \nAccount no: "), P("notes", "Notes", "textarea", "Thank you for the collaboration!")],
      min_files=0)
def invoice(files, p, out):
    cur, tax = (p.get("currency") or "RM").strip(), num(p, "tax", 0, 0, 100)
    rows, sub = [], 0.0
    for line in (p.get("items") or "").splitlines():
        parts = [x.strip() for x in line.split("|")]
        if not parts[0]:
            continue
        qty = float(re.sub(r"[^\d.]", "", parts[1]) or 1) if len(parts) > 1 else 1
        price = float(re.sub(r"[^\d.]", "", parts[2]) or 0) if len(parts) > 2 else 0
        sub += qty * price
        rows.append("<tr><td>{}</td><td class=r>{:g}</td><td class=r>{}</td><td class=r>{}</td></tr>".format(
            html.escape(parts[0]), qty, money(price, cur), money(qty * price, cur)))
    if not rows:
        raise ValueError("Add at least one item line: Description | Qty | Price")
    t = sub * tax / 100
    br = lambda s: html.escape(s or "").replace("\n", "<br>")
    kind = p.get("kind", "INVOICE")
    doc_html = """
<style>
* {{ font-family: sans-serif; }} body {{ font-size: 10pt; color: #222; }}
h1 {{ font-size: 24pt; color: #7c5cff; margin: 0 0 4pt 0; }} .muted {{ color: #777; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 14pt; }}
th {{ text-align: left; background: #f1effa; padding: 6pt; font-size: 9pt; }} td {{ padding: 6pt; border-bottom: 1px solid #e5e5e5; }}
.r {{ text-align: right; }} .tot td {{ border: none; padding: 3pt 6pt; }} .grand td {{ font-weight: bold; font-size: 12pt; }}
.box {{ margin-top: 14pt; }}
</style>
<h1>{kind}</h1>
<p class="muted">No. <b>{number}</b> &nbsp;·&nbsp; Date {date}{due}</p>
<table><tr><td style="border:none;width:50%;vertical-align:top"><b>From</b><br>{sender}</td>
<td style="border:none;vertical-align:top"><b>{to_label}</b><br>{client}</td></tr></table>
<table><tr><th>Description</th><th class=r>Qty</th><th class=r>Price</th><th class=r>Amount</th></tr>{rows}</table>
<table class="tot"><tr><td class=r style="width:75%">Subtotal</td><td class=r>{sub}</td></tr>
{taxrow}<tr class="grand"><td class=r>{total_label}</td><td class=r>{total}</td></tr></table>
<div class="box"><b>Payment details</b><br>{payment}</div>
<div class="box muted">{notes}</div>
""".format(kind=kind, number=html.escape(p.get("number") or ""), date=html.escape(p.get("date") or ""),
           due=" &nbsp;·&nbsp; Due {}".format(html.escape(p["due"])) if p.get("due") and kind == "INVOICE" else "",
           sender=br(p.get("sender")), client=br(p.get("client")), to_label="Received from" if kind == "RECEIPT" else "Bill to",
           rows="".join(rows), sub=money(sub, cur),
           taxrow="<tr><td class=r>Tax {:g}%</td><td class=r>{}</td></tr>".format(tax, money(t, cur)) if tax else "",
           total_label="Total paid" if kind == "RECEIPT" else "Total due", total=money(sub + t, cur),
           payment=br(p.get("payment")), notes=br(p.get("notes")))
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_htmlbox(page.rect + (48, 48, -48, -48), doc_html)
    path = Path(out) / "{}_{}.pdf".format(kind.lower(), re.sub(r"[^\w\-]", "_", p.get("number") or "001"))
    doc.save(path, garbage=3, deflate=True)
    return [path]
