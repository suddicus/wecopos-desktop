from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QFrame,
    QGridLayout, QSizePolicy, QPushButton, QHeaderView
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor
from core.i18n import t
from api import client
import requests

from core.config import LOW_STOCK_THRESHOLD


class FetchDashboardData(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def run(self):
        try:
            sales = client.get("/sale/")
            stock = client.get("/stock/")
            debts = client.get("/debt/unsettled")

            from datetime import date
            today = date.today().isoformat()
            today_sales = [s for s in sales if s["sale_date"][:10] == today]
            completed_today = [s for s in today_sales if s["status"] == "completed"]
            revenue_today = sum(float(s["total_amount"]) for s in completed_today)

            low_stock = [
                s for s in stock
                if float(s["quantity_left"]) <= LOW_STOCK_THRESHOLD
            ]

            recent_sales = sorted(
                sales, key=lambda s: s["sale_date"], reverse=True
            )[:10]

            top_debts = sorted(
                debts, key=lambda d: float(d["balance"]), reverse=True
            )[:5]

            self.done.emit({
                "total_sales_today": len(today_sales),
                "revenue_today": revenue_today,
                "low_stock": low_stock,
                "unsettled_debts": len(debts),
                "recent_sales": recent_sales,
                "top_debts": top_debts,
            })
        except Exception as e:
            self.error.emit(str(e))


class StatCard(QFrame):
    def __init__(self, label: str, value: str, sub: str = "", danger: bool = False):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("""
            QFrame {
                background: palette(window);
                border-radius: 8px;
                border: 0.5px solid palette(mid);
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        lbl = QLabel(label)
        lbl.setStyleSheet("font-size: 11px; color: gray;")
        layout.addWidget(lbl)

        self.value_label = QLabel(value)
        font = QFont()
        font.setPointSize(18)
        font.setWeight(QFont.Weight.Medium)
        self.value_label.setFont(font)
        if danger:
            self.value_label.setStyleSheet("color: #A32D2D;")
        layout.addWidget(self.value_label)

        if sub:
            sub_lbl = QLabel(sub)
            sub_lbl.setStyleSheet("font-size: 11px; color: gray;")
            layout.addWidget(sub_lbl)

    def update_value(self, value: str):
        self.value_label.setText(value)


class DashboardView(QWidget):
    def __init__(self):
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(16)

        # top row: title + refresh
        top_row = QHBoxLayout()
        title = QLabel(t("dashboard"))
        title.setFont(QFont("Arial", 14, QFont.Weight.Medium))
        top_row.addWidget(title)
        top_row.addStretch()
        self.refresh_btn = QPushButton("↻  Refresh")
        self.refresh_btn.setFixedHeight(30)
        self.refresh_btn.clicked.connect(self.refresh)
        top_row.addWidget(self.refresh_btn)
        root.addLayout(top_row)

        # stat cards
        cards_layout = QGridLayout()
        cards_layout.setSpacing(10)

        self.card_sales = StatCard(t("total_sales"), "—", "today")
        self.card_revenue = StatCard(t("total_revenue"), "—", "FCFA")
        self.card_low_stock = StatCard(t("low_stock"), "—", "items", danger=True)
        self.card_debts = StatCard(t("unsettled_debts"), "—", "outstanding", danger=True)

        for i, card in enumerate([
            self.card_sales, self.card_revenue,
            self.card_low_stock, self.card_debts
        ]):
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            cards_layout.addWidget(card, 0, i)

        root.addLayout(cards_layout)

        # recent sales table
        sales_label = QLabel("Recent sales")
        sales_label.setStyleSheet("font-size: 12px; font-weight: 500; color: gray;")
        root.addWidget(sales_label)

        self.sales_table = QTableWidget()
        self.sales_table.setColumnCount(6)
        self.sales_table.setHorizontalHeaderLabels([
            "ID", t("name"), "Items", t("total"), t("paid"), t("status")
        ])
        self.sales_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.sales_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sales_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sales_table.setAlternatingRowColors(True)
        self.sales_table.verticalHeader().setVisible(False)
        self.sales_table.setMaximumHeight(220)
        root.addWidget(self.sales_table)

        # bottom row: low stock + top debts
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)

        # low stock panel
        low_stock_frame = QFrame()
        low_stock_frame.setFrameShape(QFrame.Shape.StyledPanel)
        low_stock_frame.setStyleSheet("border-radius: 8px; border: 0.5px solid palette(mid);")
        ls_layout = QVBoxLayout(low_stock_frame)
        ls_layout.setContentsMargins(12, 10, 12, 10)
        ls_label = QLabel(t("low_stock"))
        ls_label.setStyleSheet("font-size: 12px; font-weight: 500; color: gray;")
        ls_layout.addWidget(ls_label)
        self.low_stock_table = QTableWidget()
        self.low_stock_table.setColumnCount(3)
        self.low_stock_table.setHorizontalHeaderLabels(["Product", t("quantity"), t("unit")])
        self.low_stock_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.low_stock_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.low_stock_table.verticalHeader().setVisible(False)
        self.low_stock_table.setMaximumHeight(160)
        ls_layout.addWidget(self.low_stock_table)
        bottom_row.addWidget(low_stock_frame)

        # top debts panel
        debts_frame = QFrame()
        debts_frame.setFrameShape(QFrame.Shape.StyledPanel)
        debts_frame.setStyleSheet("border-radius: 8px; border: 0.5px solid palette(mid);")
        d_layout = QVBoxLayout(debts_frame)
        d_layout.setContentsMargins(12, 10, 12, 10)
        d_label = QLabel(t("unsettled_debts"))
        d_label.setStyleSheet("font-size: 12px; font-weight: 500; color: gray;")
        d_layout.addWidget(d_label)
        self.debts_table = QTableWidget()
        self.debts_table.setColumnCount(3)
        self.debts_table.setHorizontalHeaderLabels(["ID", t("balance"), "Settled"])
        self.debts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.debts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.debts_table.verticalHeader().setVisible(False)
        self.debts_table.setMaximumHeight(160)
        d_layout.addWidget(self.debts_table)
        bottom_row.addWidget(debts_frame)

        root.addLayout(bottom_row)
        root.addStretch()

    def refresh(self):
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("Loading...")
        self._thread = FetchDashboardData()
        self._thread.done.connect(self._populate)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_error(self, msg: str):
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("↻  Refresh")
        for card in [self.card_sales, self.card_revenue,
                     self.card_low_stock, self.card_debts]:
            card.update_value("Err")

    def _populate(self, data: dict):
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("↻  Refresh")

        # stat cards
        self.card_sales.update_value(str(data["total_sales_today"]))
        self.card_revenue.update_value(f"{data['revenue_today']:,.0f}")
        self.card_low_stock.update_value(str(len(data["low_stock"])))
        self.card_debts.update_value(str(data["unsettled_debts"]))

        # recent sales table
        sales = data["recent_sales"]
        self.sales_table.setRowCount(len(sales))
        status_colors = {
            "completed": QColor("#EAF3DE"),
            "pending": QColor("#FAEEDA"),
            "cancelled": QColor("#FCEBEB"),
        }
        for row, sale in enumerate(sales):
            status = sale.get("status", "")
            cells = [
                sale.get("display_id", ""),
                sale.get("customer_id") or "Walk-in",
                "—",  # items count needs separate call — stub for now
                f"{float(sale['total_amount']):,.0f}",
                f"{float(sale['amount_paid']):,.0f}",
                status.capitalize(),
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                if col == 5:
                    item.setBackground(status_colors.get(status, QColor("transparent")))
                self.sales_table.setItem(row, col, item)

        # low stock table
        low = data["low_stock"]
        self.low_stock_table.setRowCount(len(low))
        for row, stock in enumerate(low):
            self.low_stock_table.setItem(row, 0, QTableWidgetItem(stock.get("product_id", "")))
            qty_item = QTableWidgetItem(str(stock.get("quantity_left", "")))
            qty_item.setForeground(QColor("#A32D2D"))
            self.low_stock_table.setItem(row, 1, qty_item)
            self.low_stock_table.setItem(row, 2, QTableWidgetItem(stock.get("unit", "")))

        # debts table
        debts = data["top_debts"]
        self.debts_table.setRowCount(len(debts))
        for row, debt in enumerate(debts):
            self.debts_table.setItem(row, 0, QTableWidgetItem(debt.get("display_id", "")))
            bal_item = QTableWidgetItem(f"{float(debt['balance']):,.0f}")
            bal_item.setForeground(QColor("#A32D2D"))
            self.debts_table.setItem(row, 1, bal_item)
            settled = "Yes" if debt.get("is_settled") else "No"
            self.debts_table.setItem(row, 2, QTableWidgetItem(settled))