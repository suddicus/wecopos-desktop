from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLineEdit, QComboBox, QHeaderView, QDialog,
    QFormLayout, QDoubleSpinBox, QMessageBox,
    QDialogButtonBox, QFrame
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor
from core.i18n import t
from core import auth
from api import client
from core.config import LOW_STOCK_THRESHOLD


# ── threads ─────────────────────────────────────────────────────

class FetchStock(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            self.done.emit(client.get("/stock/"))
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


class CreateStock(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.post("/stock/", self.payload))
        except Exception as e:
            self.error.emit(str(e))


class AdjustStock(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.patch("/stock/adjust", self.payload))
        except Exception as e:
            self.error.emit(str(e))


class FetchHistory(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, stock_id: str):
        super().__init__()
        self.stock_id = stock_id

    def run(self):
        try:
            self.done.emit(client.get(f"/stock/{self.stock_id}/history"))
        except Exception as e:
            self.error.emit(str(e))


# ── create stock entry dialog ────────────────────────────────────

class CreateStockDialog(QDialog):
    created = pyqtSignal(dict)

    def __init__(self, products: list, parent=None):
        super().__init__(parent)
        self.products = products
        self.setWindowTitle("Add Stock Entry")
        self.setMinimumWidth(400)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()

        self.product_combo = QComboBox()
        for p in self.products:
            self.product_combo.addItem(
                f"{p['product_name']} ({p['type']})", userData=p["id"]
            )
        form.addRow(t("product") + ":", self.product_combo)

        self.qty_spin = QDoubleSpinBox()
        self.qty_spin.setRange(0, 999_999)
        self.qty_spin.setDecimals(2)
        self.qty_spin.setValue(0)
        form.addRow(t("quantity") + ":", self.qty_spin)

        self.unit_input = QLineEdit()
        self.unit_input.setPlaceholderText("tons / bags / loads / units")
        form.addRow(t("unit") + ":", self.unit_input)

        root.addLayout(form)

        btn_box = QDialogButtonBox()
        self.save_btn = QPushButton(t("save"))
        self.save_btn.clicked.connect(self._submit)
        cancel_btn = QPushButton(t("cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_box.addButton(self.save_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        btn_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        root.addWidget(btn_box)

    def _submit(self):
        unit = self.unit_input.text().strip()
        if not unit:
            QMessageBox.warning(self, t("error"), "Unit required.")
            return
        if self.product_combo.count() == 0:
            QMessageBox.warning(self, t("error"), "No products available.")
            return

        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")

        payload = {
            "product_id": self.product_combo.currentData(),
            "quantity_left": self.qty_spin.value(),
            "unit": unit,
        }
        self._thread = CreateStock(payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, stock: dict):
        self.created.emit(stock)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── adjust stock dialog ──────────────────────────────────────────

class AdjustStockDialog(QDialog):
    adjusted = pyqtSignal(dict)

    def __init__(self, stock: dict, products: list, parent=None):
        super().__init__(parent)
        self.stock = stock
        self.products = products
        self.prod_map = {p["id"]: p for p in products}
        self.setWindowTitle("Adjust Stock")
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        # current info
        info_frame = QFrame()
        info_frame.setFrameShape(QFrame.Shape.StyledPanel)
        info_layout = QFormLayout(info_frame)
        info_layout.setContentsMargins(10, 8, 10, 8)

        prod = self.prod_map.get(self.stock.get("product_id", ""))
        prod_name = f"{prod['product_name']} ({prod['type']})" if prod else "—"
        info_layout.addRow("Product:", QLabel(prod_name))
        info_layout.addRow(
            "Current stock:",
            QLabel(
                f"{float(self.stock['quantity_left']):,.2f} "
                f"{self.stock.get('unit','')}"
            )
        )
        root.addWidget(info_frame)

        form = QFormLayout()

        self.reason_combo = QComboBox()
        self.reason_combo.addItems(["restock", "adjustment", "cancellation"])
        form.addRow("Reason:", self.reason_combo)

        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["Add (+)", "Deduct (-)"])
        form.addRow("Direction:", self.direction_combo)

        self.change_spin = QDoubleSpinBox()
        self.change_spin.setRange(0.01, 999_999)
        self.change_spin.setDecimals(2)
        self.change_spin.setValue(1)
        form.addRow("Amount:", self.change_spin)

        root.addLayout(form)

        # preview
        self.preview_label = QLabel()
        self.preview_label.setStyleSheet("color: gray; font-size: 12px;")
        root.addWidget(self.preview_label)
        self.change_spin.valueChanged.connect(self._update_preview)
        self.direction_combo.currentIndexChanged.connect(self._update_preview)
        self._update_preview()

        btn_box = QDialogButtonBox()
        self.save_btn = QPushButton(t("save"))
        self.save_btn.clicked.connect(self._submit)
        cancel_btn = QPushButton(t("cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_box.addButton(self.save_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        btn_box.addButton(cancel_btn, QDialogButtonBox.ButtonRole.RejectRole)
        root.addWidget(btn_box)

    def _update_preview(self):
        current = float(self.stock["quantity_left"])
        change = self.change_spin.value()
        if self.direction_combo.currentIndex() == 1:
            change = -change
        result = current + change
        color = "#A32D2D" if result < 0 else "#3B6D11"
        self.preview_label.setText(
            f"Result: {current:,.2f} → "
            f"<span style='color:{color}'>{result:,.2f}</span> "
            f"{self.stock.get('unit','')}"
        )

    def _submit(self):
        change = self.change_spin.value()
        if self.direction_combo.currentIndex() == 1:
            change = -change

        current = float(self.stock["quantity_left"])
        if current + change < 0:
            QMessageBox.warning(
                self, t("error"),
                "Result would be negative. Check amount."
            )
            return

        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")

        user = auth.get_user()
        payload = {
            "product_id": self.stock["product_id"],
            "change_amount": change,
            "reason": self.reason_combo.currentText(),
            "changed_by": user["id"],
        }
        self._thread = AdjustStock(payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, stock: dict):
        self.adjusted.emit(stock)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── stock history dialog ─────────────────────────────────────────

class StockHistoryDialog(QDialog):
    def __init__(self, stock: dict, products: list, parent=None):
        super().__init__(parent)
        self.stock = stock
        prod_map = {p["id"]: p for p in products}
        prod = prod_map.get(stock.get("product_id", ""))
        prod_name = f"{prod['product_name']} ({prod['type']})" if prod else "—"
        self.setWindowTitle(f"Stock History — {prod_name}")
        self.setMinimumWidth(520)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([
            "Change", "Reason", "Changed By", "Date"
        ])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn)

        self._load()

    def _load(self):
        self._thread = FetchHistory(self.stock["id"])
        self._thread.done.connect(self._populate)
        self._thread.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._thread.start()

    def _populate(self, history: list):
        self.table.setRowCount(len(history))
        for row, h in enumerate(history):
            change = float(h["change_amount"])
            change_item = QTableWidgetItem(
                f"{'+'if change >= 0 else ''}{change:,.2f}"
            )
            change_item.setForeground(
                QColor("#3B6D11") if change >= 0 else QColor("#A32D2D")
            )
            self.table.setItem(row, 0, change_item)
            self.table.setItem(row, 1, QTableWidgetItem(h.get("reason", "")))
            self.table.setItem(row, 2, QTableWidgetItem(
                str(h.get("changed_by", ""))
            ))
            self.table.setItem(row, 3, QTableWidgetItem(
                h.get("timestamp", "")[:19]
            ))


# ── main stock view ──────────────────────────────────────────────

class StockView(QWidget):
    def __init__(self):
        super().__init__()
        self.all_stock = []
        self.products = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # topbar
        top = QHBoxLayout()
        title = QLabel(t("stock"))
        title.setFont(QFont("Arial", 14, QFont.Weight.Medium))
        top.addWidget(title)
        top.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(t("search") + "...")
        self.search_input.setFixedWidth(180)
        self.search_input.textChanged.connect(self._filter)
        top.addWidget(self.search_input)

        self.level_filter = QComboBox()
        self.level_filter.addItems(["All levels", "Low stock", "In stock"])
        self.level_filter.currentTextChanged.connect(self._filter)
        top.addWidget(self.level_filter)

        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)

        add_btn = QPushButton("+ Stock Entry")
        add_btn.clicked.connect(self._add_stock)
        top.addWidget(add_btn)

        root.addLayout(top)

        # summary bar
        self.summary_frame = QFrame()
        self.summary_frame.setFrameShape(QFrame.Shape.StyledPanel)
        summary_layout = QHBoxLayout(self.summary_frame)
        summary_layout.setContentsMargins(12, 8, 12, 8)

        self.total_label = QLabel("Total entries: —")
        self.low_label = QLabel("Low stock: —")
        self.low_label.setStyleSheet("color: #A32D2D;")

        summary_layout.addWidget(self.total_label)
        summary_layout.addSpacing(24)
        summary_layout.addWidget(self.low_label)
        summary_layout.addStretch()
        root.addWidget(self.summary_frame)

        # table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "ID", t("product"), t("stock_level"), t("unit"), "Last Updated"
        ])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)

        # action row
        action_row = QHBoxLayout()
        self.count_label = QLabel("0 entries")
        self.count_label.setStyleSheet("color: gray; font-size: 12px;")
        action_row.addWidget(self.count_label)
        action_row.addStretch()

        history_btn = QPushButton("View History")
        history_btn.clicked.connect(self._view_history)
        action_row.addWidget(history_btn)

        adjust_btn = QPushButton("Adjust Stock")
        adjust_btn.clicked.connect(self._adjust_stock)
        action_row.addWidget(adjust_btn)

        root.addLayout(action_row)

    def refresh(self):
        self._fetch_stock = FetchStock()
        self._fetch_stock.done.connect(self._on_stock_loaded)
        self._fetch_stock.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._fetch_stock.start()

        self._fetch_prods = FetchProducts()
        self._fetch_prods.done.connect(self._on_products_loaded)
        self._fetch_prods.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._fetch_prods.start()

    def _on_products_loaded(self, products: list):
        self.products = products

    def _on_stock_loaded(self, stock: list):
        self.all_stock = stock
        low_count = sum(
            1 for s in stock
            if float(s["quantity_left"]) <= LOW_STOCK_THRESHOLD
        )
        self.total_label.setText(f"Total entries: {len(stock)}")
        self.low_label.setText(f"Low stock: {low_count}")
        self._filter()

    def _filter(self):
        query = self.search_input.text().strip().lower()
        level = self.level_filter.currentText()
        prod_map = {p["id"]: p for p in self.products}

        filtered = self.all_stock
        if level == "Low stock":
            filtered = [
                s for s in filtered
                if float(s["quantity_left"]) <= LOW_STOCK_THRESHOLD
            ]
        elif level == "In stock":
            filtered = [
                s for s in filtered
                if float(s["quantity_left"]) > LOW_STOCK_THRESHOLD
            ]
        if query:
            filtered = [
                s for s in filtered
                if query in s.get("display_id", "").lower()
                or query in prod_map.get(
                    s.get("product_id", ""), {}
                ).get("product_name", "").lower()
            ]

        self._populate_table(filtered, prod_map)
        self.count_label.setText(f"{len(filtered)} entries")

    def _populate_table(self, stock: list, prod_map: dict):
        self.table.setRowCount(len(stock))
        for row, s in enumerate(stock):
            qty = float(s["quantity_left"])
            is_low = qty <= LOW_STOCK_THRESHOLD
            prod = prod_map.get(s.get("product_id", ""))
            prod_name = (
                f"{prod['product_name']} ({prod['type']})"
                if prod else s.get("product_id", "—")
            )
            cells = [
                s.get("display_id", ""),
                prod_name,
                f"{qty:,.2f}",
                s.get("unit", ""),
                s.get("last_updated", "")[:19],
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                item.setData(Qt.ItemDataRole.UserRole, s)
                if col == 2 and is_low:
                    item.setForeground(QColor("#A32D2D"))
                self.table.setItem(row, col, item)

    def _get_selected_stock(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, t("error"), "Select a stock entry first.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def _add_stock(self):
        if not self.products:
            QMessageBox.warning(
                self, t("error"), "No products found. Add products first."
            )
            return
        dialog = CreateStockDialog(self.products, self)
        dialog.created.connect(lambda _: self.refresh())
        dialog.exec()

    def _adjust_stock(self):
        stock = self._get_selected_stock()
        if not stock:
            return
        dialog = AdjustStockDialog(stock, self.products, self)
        dialog.adjusted.connect(lambda _: self.refresh())
        dialog.exec()

    def _view_history(self):
        stock = self._get_selected_stock()
        if not stock:
            return
        StockHistoryDialog(stock, self.products, self).exec()