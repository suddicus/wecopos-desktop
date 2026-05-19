def print_receipt_escpos(sale: dict, items: list):
    """
    ESC/POS thermal printer.
    Install: pip install python-escpos
    Configure printer below.
    """
    try:
        from escpos.printer import Usb, Network, Serial
        # TODO: configure your printer connection
        # p = Usb(0x04b8, 0x0202)       # USB example
        # p = Network("192.168.1.100")   # Network example
        # p = Serial("/dev/ttyUSB0")     # Serial example
        raise NotImplementedError("Configure printer connection first.")
    except ImportError:
        raise RuntimeError("python-escpos not installed. Run: pip install python-escpos")


def _format_receipt(sale: dict, items: list) -> str:
    lines = []
    lines.append("=" * 32)
    lines.append("WECOPOS".center(32))
    lines.append("=" * 32)
    lines.append(f"Sale: {sale.get('display_id','')}")
    lines.append(f"Date: {sale.get('sale_date','')[:19]}")
    lines.append("-" * 32)
    for item in items:
        lines.append(f"{item['product_name'][:20]}")
        lines.append(
            f"  {item['quantity']} x {float(item['unit_price']):,.0f}"
            f" = {float(item['amount']):,.0f}"
        )
    lines.append("-" * 32)
    lines.append(f"TOTAL:   {float(sale['total_amount']):>12,.0f}")
    lines.append(f"PAID:    {float(sale['amount_paid']):>12,.0f}")
    balance = float(sale["total_amount"]) - float(sale["amount_paid"])
    lines.append(f"BALANCE: {balance:>12,.0f}")
    lines.append("=" * 32)
    lines.append("Thank you!".center(32))
    return "\n".join(lines)