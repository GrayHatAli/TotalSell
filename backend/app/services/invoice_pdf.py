"""Invoice document template — the page a customer actually receives.

Every figure comes from the stored invoice (subtotal, discount, tax, total), so
the document cannot disagree with what was posted to the journal. Paid and
balance are derived from the payment records, with one exception: an invoice
posted as already settled (payment_method cash/bank at creation) has no Payment
row, so its status is what marks it paid.
"""

from decimal import Decimal
from html import escape
from typing import Any

from app.config import get_settings
from app.services.jalali import to_jalali

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "sale_title": "Sales invoice",
        "purchase_title": "Purchase invoice",
        "number": "No.",
        "date": "Date",
        "customer": "Customer",
        "supplier": "Supplier",
        "walk_in": "Walk-in",
        "item": "Item",
        "qty": "Qty",
        "price": "Unit price",
        "discount_pct": "Disc. %",
        "tax_pct": "Tax %",
        "line_total": "Amount",
        "subtotal": "Subtotal",
        "discount": "Discount",
        "tax": "Tax",
        "shipping": "Shipping",
        "total": "Total",
        "paid": "Paid",
        "balance": "Balance due",
        "notes": "Notes",
    },
    "fa": {
        "sale_title": "فاکتور فروش",
        "purchase_title": "فاکتور خرید",
        "number": "شماره",
        "date": "تاریخ",
        "customer": "مشتری",
        "supplier": "تأمین‌کننده",
        "walk_in": "مشتری گذری",
        "item": "کالا",
        "qty": "تعداد",
        "price": "قیمت واحد",
        "discount_pct": "تخفیف ٪",
        "tax_pct": "مالیات ٪",
        "line_total": "مبلغ",
        "subtotal": "جمع جزء",
        "discount": "تخفیف",
        "tax": "مالیات",
        "shipping": "حمل و نقل",
        "total": "جمع کل",
        "paid": "پرداخت شده",
        "balance": "مانده",
        "notes": "توضیحات",
    },
}

# WeasyPrint resolves these through fontconfig, so a Persian-capable font must be
# installed on the host (fonts-noto-core in the Docker image).
FONT_STACK = '"Vazirmatn", "Noto Sans Arabic", "Noto Sans", Tahoma, Arial, sans-serif'

# WeasyPrint 63 has no logical margin properties, so the totals block is aligned
# with physical margins per direction instead of margin-inline-start.
STYLE = f"""
  @page {{ size: A4; margin: 18mm; }}
  body {{ font-family: {FONT_STACK}; font-size: 11pt; color: #111; }}
  h1 {{ font-size: 16pt; margin: 0; }}
  .meta {{ color: #555; font-size: 9pt; margin-top: 1mm; }}
  .party {{ margin-top: 5mm; }}
  table.items {{ width: 100%; border-collapse: collapse; margin-top: 5mm; }}
  table.items th, table.items td {{ padding: 2mm 1mm; border-bottom: 1px solid #ddd; text-align: start; }}
  table.items .num {{ text-align: end; white-space: nowrap; }}
  table.totals {{ width: 70mm; margin: 4mm 0 0 auto; border-collapse: collapse; }}
  html[dir="rtl"] table.totals {{ margin: 4mm auto 0 0; }}
  table.totals td {{ padding: 1mm 0; border: 0; }}
  table.totals .amount {{ text-align: end; white-space: nowrap; }}
  table.totals tr.grand td {{ font-weight: bold; border-top: 1px solid #333; }}
  .notes {{ margin-top: 6mm; font-size: 9pt; color: #444; white-space: pre-wrap; }}
"""


def _money(value: Any) -> str:
    return f"{Decimal(str(value or 0)):,.2f}"


def _quantity(value: Any) -> str:
    return f"{Decimal(str(value or 0)):,.2f}"


def _totals_row(label: str, value: Any, css_class: str = "") -> str:
    klass = f' class="{css_class}"' if css_class else ""
    return f"<tr{klass}><td>{escape(label)}</td><td class=\"amount\">{_money(value)}</td></tr>"


def render_invoice_html(
    invoice: Any,
    party: Any,
    *,
    doc_type: str,
    paid: Decimal,
    locale: str = "en",
    store_name: str | None = None,
) -> str:
    labels = LABELS.get(locale, LABELS["en"])
    settings = get_settings()
    brand = (store_name or "").strip() or settings.app_name
    total = Decimal(str(invoice.total or 0))
    # An invoice marked paid at posting carries no Payment row.
    settled = total if invoice.payment_status == "paid" and paid == 0 else paid
    balance = total - settled

    rate_attr = "unit_cost" if doc_type == "purchase" else "unit_price"
    item_rows = []
    for item in invoice.items:
        item_rows.append(
            "<tr>"
            f"<td>{escape(getattr(item.product, 'name', '') or str(item.product_id or '—'))}</td>"
            f'<td class="num">{_quantity(item.quantity)}</td>'
            f'<td class="num">{_money(getattr(item, rate_attr, 0))}</td>'
            f'<td class="num">{_quantity(item.discount_pct)}</td>'
            f'<td class="num">{_quantity(item.tax_pct)}</td>'
            f'<td class="num">{_money(item.line_total)}</td>'
            "</tr>"
        )

    totals = [
        _totals_row(labels["subtotal"], invoice.subtotal),
    ]
    if Decimal(str(invoice.discount_amount or 0)) > 0:
        totals.append(_totals_row(labels["discount"], -Decimal(str(invoice.discount_amount))))
    if Decimal(str(invoice.tax_amount or 0)) > 0:
        totals.append(_totals_row(labels["tax"], invoice.tax_amount))
    shipping = Decimal(str(getattr(invoice, "shipping", 0) or 0))
    if shipping > 0:
        totals.append(_totals_row(labels["shipping"], shipping))
    totals.append(_totals_row(labels["total"], total, "grand"))
    totals.append(_totals_row(labels["paid"], settled))
    totals.append(_totals_row(labels["balance"], balance, "grand"))

    if doc_type == "sale":
        title = labels["sale_title"]
    else:
        title = labels["purchase_title"]
    party_label = labels["customer"] if doc_type == "sale" else labels["supplier"]
    party_name = getattr(party, "name", None) or labels["walk_in"]
    phone = getattr(party, "phone", None)

    notes = ""
    if invoice.notes:
        notes = f'<p class="notes">{escape(labels["notes"])}: {escape(invoice.notes)}</p>'

    return f"""<!DOCTYPE html>
<html lang="{escape(locale)}" dir="{'rtl' if locale == 'fa' else 'ltr'}">
<head><meta charset="utf-8"><style>{STYLE}</style></head>
<body>
  <h1>{escape(brand)}</h1>
  <div class="meta">{escape(title)} · {escape(labels["number"])} {escape(invoice.number)} · {escape(labels["date"])} {to_jalali(invoice.date) if locale == 'fa' else invoice.date.strftime('%Y-%m-%d')}</div>
  <div class="party"><strong>{escape(party_label)}:</strong> {escape(party_name)}{f' · {escape(phone)}' if phone else ''}</div>
  <table class="items">
    <thead><tr>
      <th>{escape(labels["item"])}</th>
      <th class="num">{escape(labels["qty"])}</th>
      <th class="num">{escape(labels["price"])}</th>
      <th class="num">{escape(labels["discount_pct"])}</th>
      <th class="num">{escape(labels["tax_pct"])}</th>
      <th class="num">{escape(labels["line_total"])}</th>
    </tr></thead>
    <tbody>{''.join(item_rows)}</tbody>
  </table>
  <table class="totals">{''.join(totals)}</table>
  {notes}
</body>
</html>
"""
