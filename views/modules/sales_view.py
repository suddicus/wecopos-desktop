from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLineEdit, QComboBox, QHeaderView, QFrame,
    QDialog, QFormLayout, QDoubleSpinBox, QSpinBox,
    QMessageBox, QScrollArea, QSizePolicy,
    QDialogButtonBox, QTextEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor
from core.i18n import t
from core import auth
from api import client


# ── background threads ──────────────────────────────────────────

class FetchSales(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            self.done.emit(client.get("/sale/"))
        except Exception as e:
            self.error.emit(str(e))


class FetchProducts(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            self.done.emit(client.get("/product/"))
        except Exception as e:
            self.error.emit(str(e))


class SubmitSale(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.post("/sale/", self.payload))
        except Exception as e:
            self.error.emit(str(e))


class CancelSaleThread(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, sale_id: str, cancelled_by: str):
        super().__init__()
        self.sale_id = sale_id
        self.cancelled_by = cancelled_by

    def run(self):
        try:
            self.done.emit(
                client.patch(f"/sale/{self.sale_id}/cancel",
                             {"cancelled_by": self.cancelled_by})
            )
        except Exception as e:
            self.error.emit(str(e))


# ── sale item row widget (used in new sale dialog) ───────────────

class SaleItemRow(QFrame):
    removed = pyqtSignal(object)

    def __init__(self, products: list):
        super().__init__()
        self.products = products
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(8)

        self.product_combo = QComboBox()
        self.product_combo.setMinimumWidth(160)
        for p in products:
            self.product_combo.addItem(
                f"{p['product_name']} ({p['type']})", userData=p
            )
        layout.addWidget(self.product_combo)

        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setRange(0.01, 99999)
        self.qty_spin.setDecimals(2)
        self.qty_spin.setValue(1)
        self.qty_spin.setFixedWidth(80)
        self.qty_spin.valueChanged.connect(self._recalc)
        layout.addWidget(QLabel(t("quantity")))
        layout.addWidget(self.qty_spin)

        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("Location (opt.)")
        self.location_input.setFixedWidth(110)
        layout.addWidget(self.location_input)

        self.amount_label = QLabel("0")
        self.amount_label.setFixedWidth(90)
        self.amount_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(QLabel(t("amount") + ":"))
        layout.addWidget(self.amount_label)

        remove_btn = QPushButton("✕")
        remove_btn.setFixedSize(24, 24)
        remove_btn.clicked.connect(lambda: self.removed.emit(self))
        layout.addWidget(remove_btn)

        self.product_combo.currentIndexChanged.connect(self._recalc)
        self._recalc()

    def _recalc(self):
        p = self.product_combo.currentData()
        if p:
            amount = float(p["price"]) * self.qty_spin.value()
            self.amount_label.setText(f"{amount:,.0f}")

    def get_data(self) -> dict | None:
        p = self.product_combo.currentData()
        if not p:
            return None
        qty = self.qty_spin.value()
        return {
            "product_id": p["id"],
            "product_name": p["product_name"],
            "quantity": qty,
            "unit_price": float(p["price"]),
            "amount": float(p["price"]) * qty,
            "location": self.location_input.text().strip() or None,
        }

    def get_amount(self) -> float:
        p = self.product_combo.currentData()
        if not p:
            return 0.0
        return float(p["price"]) * self.qty_spin.value()


# ── new sale dialog ──────────────────────────────────────────────

class NewSaleDialog(QDialog):
    sale_created = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("new_sale"))
        self.setMinimumWidth(640)
        self.setMinimumHeight(500)
        self.products = []
        self.item_rows: list[SaleItemRow] = []
        self._build_ui()
        self._load_products()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        # customer id (optional)
        cust_row = QHBoxLayout()
        cust_row.addWidget(QLabel("Customer ID (optional):"))
        self.customer_input = QLineEdit()
        self.customer_input.setPlaceholderText("UUID — leave blank for walk-in")
        cust_row.addWidget(self.customer_input)
        root.addLayout(cust_row)

        # notes
        notes_row = QHBoxLayout()
        notes_row.addWidget(QLabel("Notes:"))
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Optional notes")
        notes_row.addWidget(self.notes_input)
        root.addLayout(notes_row)

        # items section
        items_label = QHBoxLayout()
        items_label.addWidget(QLabel("Items"))
        items_label.addStretch()
        add_item_btn = QPushButton("+ Add Item")
        add_item_btn.clicked.connect(self._add_item_row)
        items_label.addWidget(add_item_btn)
        root.addLayout(items_label)

        # scroll area for items
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.items_container = QWidget()
        self.items_layout = QVBoxLayout(self.items_container)
        self.items_layout.setSpacing(4)
        self.items_layout.setContentsMargins(0, 0, 0, 0)
        self.items_layout.addStretch()
        scroll.setWidget(self.items_container)
        scroll.setMinimumHeight(180)
        root.addWidget(scroll)

        # totals
        totals_frame = QFrame()
        totals_frame.setFrameShape(QFrame.Shape.StyledPanel)
        totals_layout = QFormLayout(totals_frame)
        totals_layout.setContentsMargins(12, 8, 12, 8)

        self.total_label = QLabel("0 FCFA")
        self.total_label.setFont(QFont("Arial", 13, QFont.Weight.Medium))
        totals_layout.addRow(t("total") + ":", self.total_label)

        self.paid_spin = QDoubleSpinBox()
        self.paid_spin.setRange(0, 999_999_999)
        self.paid_spin.setDecimals(0)
        self.paid_spin.setPrefix("FCFA ")
        self.paid_spin.valueChanged.connect(self._update_balance)
        totals_layout.addRow(t("paid") + ":", self.paid_spin)

        self.balance_label = QLabel("0 FCFA")
        self.balance_label.setStyleSheet("color: #A32D2D;")
        totals_layout.addRow(t("balance") + ":", self.balance_label)

        root.addWidget(totals_frame)

        # buttons
        btn_box = QDialogButtonBox()
        self.submit_btn = QPushButton(t("save"))
        self.submit_btn.setEnabled(False)
        self.submit_btn.clicked.connect(self._submit)
        cancel_btn = QPushButton(t("cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_box.addButton(self.submit_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        btn_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        root.addWidget(btn_box)

    def _load_products(self):
        self._fetch = FetchProducts()
        self._fetch.done.connect(self._on_products_loaded)
        self._fetch.error.connect(lambda e: QMessageBox.warning(self, t("error"), e))
        self._fetch.start()

    def _on_products_loaded(self, products: list):
        self.products = products
        self.submit_btn.setEnabled(True)
        self._add_item_row()  # start with one row

    def _add_item_row(self):
        if not self.products:
            return
        row = SaleItemRow(self.products)
        row.removed.connect(self._remove_item_row)
        row.qty_spin.valueChanged.connect(self._update_total)
        row.product_combo.currentIndexChanged.connect(self._update_total)
        # insert before stretch
        self.items_layout.insertWidget(
            self.items_layout.count() - 1, row
        )
        self.item_rows.append(row)
        self._update_total()

    def _remove_item_row(self, row: SaleItemRow):
        self.items_layout.removeWidget(row)
        row.deleteLater()
        self.item_rows.remove(row)
        self._update_total()

    def _update_total(self):
        total = sum(r.get_amount() for r in self.item_rows)
        self.total_label.setText(f"{total:,.0f} FCFA")
        self._update_balance()

    def _update_balance(self):
        total = sum(r.get_amount() for r in self.item_rows)
        paid = self.paid_spin.value()
        balance = max(0, total - paid)
        self.balance_label.setText(f"{balance:,.0f} FCFA")

    def _submit(self):
        items = [r.get_data() for r in self.item_rows]
        items = [i for i in items if i]

        if not items:
            QMessageBox.warning(self, t("error"), "Add at least one item.")
            return

        total = sum(i["amount"] for i in items)
        paid = self.paid_spin.value()
        customer_id = self.customer_input.text().strip() or None

        if paid < total and not customer_id:
            QMessageBox.warning(
                self, t("error"),
                "Customer ID required for credit sales."
            )
            return

        user = auth.get_user()
        payload = {
            "employee_id": user["id"],
            "customer_id": customer_id,
            "total_amount": total,
            "amount_paid": paid,
            "notes": self.notes_input.text().strip() or None,
            "items": items,
        }

        self.submit_btn.setEnabled(False)
        self.submit_btn.setText("Saving...")

        self._submit_thread = SubmitSale(payload)
        self._submit_thread.done.connect(self._on_sale_created)
        self._submit_thread.error.connect(self._on_submit_error)
        self._submit_thread.start()

    def _on_sale_created(self, sale: dict):
        self.sale_created.emit(sale)
        self.accept()

    def _on_submit_error(self, msg: str):
        self.submit_btn.setEnabled(True)
        self.submit_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── sale detail dialog ───────────────────────────────────────────

class SaleDetailDialog(QDialog):
    def __init__(self, sale: dict, parent=None):
        super().__init__(parent)
        self.sale = sale
        self.setWindowTitle(f"Sale {sale.get('display_id', '')}")
        self.setMinimumWidth(500)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(20, 16, 20, 16)

        # sale info
        info = QFormLayout()
        info.addRow("ID:", QLabel(self.sale.get("display_id", "")))
        info.addRow(t("date") + ":", QLabel(self.sale.get("sale_date", "")[:19]))
        info.addRow(t("status") + ":", QLabel(self.sale.get("status", "").capitalize()))
        info.addRow(t("total") + ":", QLabel(f"{float(self.sale['total_amount']):,.0f} FCFA"))
        info.addRow(t("paid") + ":", QLabel(f"{float(self.sale['amount_paid']):,.0f} FCFA"))
        balance = float(self.sale["total_amount"]) - float(self.sale["amount_paid"])
        bal_label = QLabel(f"{balance:,.0f} FCFA")
        if balance > 0:
            bal_label.setStyleSheet("color: #A32D2D;")
        info.addRow(t("balance") + ":", bal_label)
        root.addLayout(info)

        # items table
        root.addWidget(QLabel("Items:"))
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(5)
        self.items_table.setHorizontalHeaderLabels([
            t("product"), t("quantity"), t("unit_price"), t("amount"), "Location"
        ])
        self.items_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.items_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.items_table.verticalHeader().setVisible(False)
        self.items_table.setMaximumHeight(200)
        root.addWidget(self.items_table)
        self._load_items()

        # action buttons
        btn_row = QHBoxLayout()
        print_esc = QPushButton(t("print_receipt") + " (ESC/POS)")
        print_esc.clicked.connect(lambda: self._print("escpos"))
        print_label = QPushButton(t("print_receipt") + " (Label)")
        print_label.clicked.connect(lambda: self._print("label"))
        close_btn = QPushButton(t("cancel"))
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(print_esc)
        btn_row.addWidget(print_label)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def _load_items(self):
        try:
            items = client.get(f"/sale/{self.sale['id']}/items")
            self.items_table.setRowCount(len(items))
            for row, item in enumerate(items):
                self.items_table.setItem(row, 0, QTableWidgetItem(item["product_name"]))
                self.items_table.setItem(row, 1, QTableWidgetItem(str(item["quantity"])))
                self.items_table.setItem(row, 2, QTableWidgetItem(f"{float(item['unit_price']):,.0f}"))
                self.items_table.setItem(row, 3, QTableWidgetItem(f"{float(item['amount']):,.0f}"))
                self.items_table.setItem(row, 4, QTableWidgetItem(item.get("location") or "—"))
        except Exception as e:
            QMessageBox.warning(self, t("error"), str(e))

    def _print(self, mode: str):
        try:
            items = client.get(f"/sale/{self.sale['id']}/items")
            if mode == "escpos":
                from printing.receipt_printer import print_receipt_escpos
                print_receipt_escpos(self.sale, items)
            else:
                from printing.label_printer import print_receipt_label
                print_receipt_label(self.sale, items)
            QMessageBox.information(self, t("success"), "Sent to printer.")
        except Exception as e:
            QMessageBox.critical(self, t("error"), str(e))


# ── main sales view ──────────────────────────────────────────────

class SalesView(QWidget):
    def __init__(self):
        super().__init__()
        self.all_sales = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # topbar
        top = QHBoxLayout()
        title = QLabel(t("sales"))
        title.setFont(QFont("Arial", 14, QFont.Weight.Medium))
        top.addWidget(title)
        top.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(t("search") + "...")
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self._filter)
        top.addWidget(self.search_input)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "Pending", "Completed", "Cancelled"])
        self.status_filter.currentTextChanged.connect(self._filter)
        top.addWidget(self.status_filter)

        self.refresh_btn = QPushButton("↻")
        self.refresh_btn.setFixedWidth(32)
        self.refresh_btn.clicked.connect(self.refresh)
        top.addWidget(self.refresh_btn)

        new_btn = QPushButton(f"+ {t('new_sale')}")
        new_btn.clicked.connect(self._open_new_sale)
        top.addWidget(new_btn)

        root.addLayout(top)

        # table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Customer", t("date"), t("total"),
            t("paid"), t("balance"), t("status")
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self._open_detail)
        root.addWidget(self.table)

        # bottom action row
        action_row = QHBoxLayout()
        self.count_label = QLabel("0 sales")
        self.count_label.setStyleSheet("color: gray; font-size: 12px;")
        action_row.addWidget(self.count_label)
        action_row.addStretch()
        cancel_btn = QPushButton("Cancel Selected Sale")
        cancel_btn.clicked.connect(self._cancel_selected)
        action_row.addWidget(cancel_btn)
        root.addLayout(action_row)

    def refresh(self):
        self.refresh_btn.setEnabled(False)
        self._thread = FetchSales()
        self._thread.done.connect(self._on_sales_loaded)
        self._thread.error.connect(lambda e: QMessageBox.warning(self, t("error"), e))
        self._thread.start()

    def _on_sales_loaded(self, sales: list):
        self.refresh_btn.setEnabled(True)
        self.all_sales = sorted(sales, key=lambda s: s["sale_date"], reverse=True)
        self._filter()

    def _filter(self):
        query = self.search_input.text().strip().lower()
        status = self.status_filter.currentText().lower()

        filtered = self.all_sales
        if status != "all":
            filtered = [s for s in filtered if s["status"] == status]
        if query:
            filtered = [
                s for s in filtered
                if query in s.get("display_id", "").lower()
                or query in str(s.get("customer_id", "")).lower()
            ]

        self._populate_table(filtered)
        self.count_label.setText(f"{len(filtered)} sales")

    def _populate_table(self, sales: list):
        status_colors = {
            "completed": QColor("#EAF3DE"),
            "pending":   QColor("#FAEEDA"),
            "cancelled": QColor("#FCEBEB"),
        }
        self.table.setRowCount(len(sales))
        for row, sale in enumerate(sales):
            total = float(sale["total_amount"])
            paid = float(sale["amount_paid"])
            balance = total - paid
            status = sale.get("status", "")
            color = status_colors.get(status, QColor("transparent"))

            cells = [
                sale.get("display_id", ""),
                str(sale.get("customer_id") or "Walk-in"),
                sale.get("sale_date", "")[:10],
                f"{total:,.0f}",
                f"{paid:,.0f}",
                f"{balance:,.0f}",
                status.capitalize(),
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                item.setBackground(color)
                item.setData(Qt.ItemDataRole.UserRole, sale)
                self.table.setItem(row, col, item)

    def _open_new_sale(self):
        dialog = NewSaleDialog(self)
        dialog.sale_created.connect(self._on_sale_created)
        dialog.exec()

    def _on_sale_created(self, sale: dict):
        QMessageBox.information(
            self, t("success"),
            f"Sale {sale.get('display_id')} created."
        )
        self.refresh()
        # auto-open detail for printing
        detail = SaleDetailDialog(sale, self)
        detail.exec()

    def _open_detail(self):
        row = self.table.currentRow()
        if row < 0:
            return
        sale = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if sale:
            SaleDetailDialog(sale, self).exec()

    def _cancel_selected(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, t("error"), "Select a sale first.")
            return
        sale = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if not sale:
            return
        if sale["status"] == "cancelled":
            QMessageBox.warning(self, t("error"), "Sale already cancelled.")
            return

        confirm = QMessageBox.question(
            self, "Confirm Cancel",
            f"Cancel sale {sale['display_id']}? Stock will be restored.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        user = auth.get_user()
        self._cancel_thread = CancelSaleThread(sale["id"], user["id"])
        self._cancel_thread.done.connect(lambda _: self.refresh())
        self._cancel_thread.error.connect(
            lambda e: QMessageBox.critical(self, t("error"), e)
        )
        self._cancel_thread.start()