import tempfile
import os


def print_receipt_label(sale: dict, items: list):
    """
    Regular label/A4 printer via system print dialog.
    Generates HTML receipt and prints via OS.
    """
    html = _build_receipt_html(sale, items)
    with tempfile.NamedTemporaryFile(
        delete=False, suffix=".html", mode="w", encoding="utf-8"
    ) as f:
        f.write(html)
        tmp_path = f.name

    # open in browser → user prints from there
    import webbrowser
    webbrowser.open(f"file://{tmp_path}")


def _build_receipt_html(sale: dict, items: list) -> str:
    rows = ""
    for item in items:
        rows += f"""
        <tr>
            <td>{item['product_name']}</td>
            <td style="text-align:right">{item['quantity']}</td>
            <td style="text-align:right">{float(item['unit_price']):,.0f}</td>
            <td style="text-align:right">{float(item['amount']):,.0f}</td>
        </tr>"""

    balance = float(sale["total_amount"]) - float(sale["amount_paid"])
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: Arial, sans-serif; max-width: 400px; margin: 40px auto; font-size: 13px; }}
  h1 {{ text-align: center; font-size: 18px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0; }}
  th {{ border-bottom: 1px solid #000; padding: 4px; text-align: left; font-size: 11px; }}
  td {{ padding: 4px; border-bottom: 0.5px solid #ddd; }}
  .totals {{ margin-top: 8px; text-align: right; }}
  .totals p {{ margin: 2px 0; }}
  .bold {{ font-weight: bold; }}
  hr {{ border: none; border-top: 1px solid #000; }}
</style>
</head>
<body>
<h1>WecoPos</h1>
<hr>
<p><b>Sale:</b> {sale.get('display_id','')}</p>
<p><b>Date:</b> {sale.get('sale_date','')[:19]}</p>
<table>
  <thead>
    <tr><th>Product</th><th>Qty</th><th>Unit Price</th><th>Amount</th></tr>
  </thead>
  <tbody>{rows}</tbody>
</table>
<div class="totals">
  <p>Total: <b>{float(sale['total_amount']):,.0f} FCFA</b></p>
  <p>Paid: {float(sale['amount_paid']):,.0f} FCFA</p>
  <p>Balance: <b style="color:{'red' if balance > 0 else 'green'}">{balance:,.0f} FCFA</b></p>
</div>
<hr>
<p style="text-align:center">Thank you!</p>
</body>
</html>"""