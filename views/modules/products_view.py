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


# ── threads ─────────────────────────────────────────────────────

class FetchProducts(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            self.done.emit(client.get("/product/"))
        except Exception as e:
            self.error.emit(str(e))


class FetchCategories(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            self.done.emit(client.get("/product/categories"))
        except Exception as e:
            self.error.emit(str(e))


class SubmitProduct(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.post("/product/", self.payload))
        except Exception as e:
            self.error.emit(str(e))


class SubmitCategory(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.post("/product/categories", self.payload))
        except Exception as e:
            self.error.emit(str(e))


class UpdatePrice(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, product_id: str, payload: dict):
        super().__init__()
        self.product_id = product_id
        self.payload = payload

    def run(self):
        try:
            self.done.emit(
                client.patch(f"/product/{self.product_id}/price", self.payload)
            )
        except Exception as e:
            self.error.emit(str(e))


class DeactivateProduct(QThread):
    done = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, product_id: str):
        super().__init__()
        self.product_id = product_id

    def run(self):
        try:
            client.delete(f"/product/{self.product_id}")
            self.done.emit()
        except Exception as e:
            self.error.emit(str(e))


# ── add category dialog ──────────────────────────────────────────

class AddCategoryDialog(QDialog):
    created = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Category")
        self.setMinimumWidth(360)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Raw Material")
        form.addRow("Name:", self.name_input)

        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Optional description")
        form.addRow("Description:", self.desc_input)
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
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, t("error"), "Name required.")
            return
        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")
        payload = {
            "name": name,
            "description": self.desc_input.text().strip() or None
        }
        self._thread = SubmitCategory(payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, cat: dict):
        self.created.emit(cat)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── add product dialog ───────────────────────────────────────────

class AddProductDialog(QDialog):
    created = pyqtSignal(dict)

    def __init__(self, categories: list, parent=None):
        super().__init__(parent)
        self.categories = categories
        self.setWindowTitle("Add Product")
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Sharp Sand")
        form.addRow("Product name:", self.name_input)

        self.type_input = QLineEdit()
        self.type_input.setPlaceholderText("e.g. Fine, Coarse, 5/15...")
        form.addRow("Type:", self.type_input)

        self.category_combo = QComboBox()
        for cat in self.categories:
            self.category_combo.addItem(cat["name"], userData=cat["id"])
        form.addRow(t("category") + ":", self.category_combo)

        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0, 999_999_999)
        self.price_spin.setDecimals(0)
        self.price_spin.setPrefix("FCFA ")
        form.addRow("Price:", self.price_spin)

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
        name = self.name_input.text().strip()
        ptype = self.type_input.text().strip()
        if not name or not ptype:
            QMessageBox.warning(self, t("error"), "Name and type required.")
            return
        if self.category_combo.count() == 0:
            QMessageBox.warning(self, t("error"), "No categories. Add one first.")
            return

        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")

        payload = {
            "product_name": name,
            "type": ptype,
            "category_id": self.category_combo.currentData(),
            "price": self.price_spin.value(),
        }
        self._thread = SubmitProduct(payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, product: dict):
        self.created.emit(product)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── update price dialog ──────────────────────────────────────────

class UpdatePriceDialog(QDialog):
    updated = pyqtSignal(dict)

    def __init__(self, product: dict, parent=None):
        super().__init__(parent)
        self.product = product
        self.setWindowTitle(f"Update Price — {product['product_name']}")
        self.setMinimumWidth(360)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()
        current = QLabel(f"FCFA {float(self.product['price']):,.0f}")
        current.setStyleSheet("color: gray;")
        form.addRow("Current price:", current)

        self.new_price_spin = QDoubleSpinBox()
        self.new_price_spin.setRange(0, 999_999_999)
        self.new_price_spin.setDecimals(0)
        self.new_price_spin.setPrefix("FCFA ")
        self.new_price_spin.setValue(float(self.product["price"]))
        form.addRow("New price:", self.new_price_spin)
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
        new_price = self.new_price_spin.value()
        if new_price == float(self.product["price"]):
            QMessageBox.warning(self, t("error"), "Price unchanged.")
            return
        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")
        user = auth.get_user()
        payload = {
            "new_price": new_price,
            "changed_by": user["id"]
        }
        self._thread = UpdatePrice(self.product["id"], payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, product: dict):
        self.updated.emit(product)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── price history dialog ─────────────────────────────────────────

class PriceHistoryDialog(QDialog):
    def __init__(self, product: dict, parent=None):
        super().__init__(parent)
        self.product = product
        self.setWindowTitle(f"Price History — {product['product_name']}")
        self.setMinimumWidth(480)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([
            "Old Price", "New Price", "Changed By", "Date"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn)

        self._load()

    def _load(self):
        try:
            history = client.get(f"/product/{self.product['id']}/price-history")
            self.table.setRowCount(len(history))
            for row, h in enumerate(history):
                self.table.setItem(row, 0, QTableWidgetItem(
                    f"FCFA {float(h['old_price']):,.0f}"))
                self.table.setItem(row, 1, QTableWidgetItem(
                    f"FCFA {float(h['new_price']):,.0f}"))
                self.table.setItem(row, 2, QTableWidgetItem(
                    str(h.get("changed_by", ""))))
                self.table.setItem(row, 3, QTableWidgetItem(
                    h.get("timestamp", "")[:19]))
        except Exception as e:
            QMessageBox.warning(self, t("error"), str(e))


# ── main products view ───────────────────────────────────────────

class ProductsView(QWidget):
    def __init__(self):
        super().__init__()
        self.all_products = []
        self.categories = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # topbar
        top = QHBoxLayout()
        title = QLabel(t("products"))
        title.setFont(QFont("Arial", 14, QFont.Weight.Medium))
        top.addWidget(title)
        top.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(t("search") + "...")
        self.search_input.setFixedWidth(180)
        self.search_input.textChanged.connect(self._filter)
        top.addWidget(self.search_input)

        self.cat_filter = QComboBox()
        self.cat_filter.addItem("All categories")
        self.cat_filter.currentTextChanged.connect(self._filter)
        top.addWidget(self.cat_filter)

        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)

        add_cat_btn = QPushButton("+ Category")
        add_cat_btn.clicked.connect(self._add_category)
        top.addWidget(add_cat_btn)

        add_prod_btn = QPushButton("+ Product")
        add_prod_btn.clicked.connect(self._add_product)
        top.addWidget(add_prod_btn)

        root.addLayout(top)

        # table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ID", "Name", "Type", t("category"), "Price", "Active"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)

        # action row
        action_row = QHBoxLayout()
        self.count_label = QLabel("0 products")
        self.count_label.setStyleSheet("color: gray; font-size: 12px;")
        action_row.addWidget(self.count_label)
        action_row.addStretch()

        price_hist_btn = QPushButton("Price History")
        price_hist_btn.clicked.connect(self._view_price_history)
        action_row.addWidget(price_hist_btn)

        update_price_btn = QPushButton("Update Price")
        update_price_btn.clicked.connect(self._update_price)
        action_row.addWidget(update_price_btn)

        deactivate_btn = QPushButton("Deactivate")
        deactivate_btn.clicked.connect(self._deactivate)
        action_row.addWidget(deactivate_btn)

        root.addLayout(action_row)

    def refresh(self):
        self._fetch_cats = FetchCategories()
        self._fetch_cats.done.connect(self._on_cats_loaded)
        self._fetch_cats.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._fetch_cats.start()

        self._fetch_prods = FetchProducts()
        self._fetch_prods.done.connect(self._on_products_loaded)
        self._fetch_prods.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._fetch_prods.start()

    def _on_cats_loaded(self, cats: list):
        self.categories = cats
        self.cat_filter.clear()
        self.cat_filter.addItem("All categories")
        for cat in cats:
            self.cat_filter.addItem(cat["name"])

    def _on_products_loaded(self, products: list):
        self.all_products = products
        self._filter()

    def _filter(self):
        query = self.search_input.text().strip().lower()
        cat = self.cat_filter.currentText()

        filtered = self.all_products
        if cat != "All categories":
            filtered = [p for p in filtered if p.get("category_id")]
        if query:
            filtered = [
                p for p in filtered
                if query in p.get("product_name", "").lower()
                or query in p.get("type", "").lower()
                or query in p.get("display_id", "").lower()
            ]
        self._populate_table(filtered)
        self.count_label.setText(f"{len(filtered)} products")

    def _populate_table(self, products: list):
        self.table.setRowCount(len(products))
        cat_map = {c["id"]: c["name"] for c in self.categories}
        for row, p in enumerate(products):
            active = p.get("is_active", True)
            cells = [
                p.get("display_id", ""),
                p.get("product_name", ""),
                p.get("type", ""),
                cat_map.get(p.get("category_id", ""), "—"),
                f"FCFA {float(p['price']):,.0f}",
                "Yes" if active else "No",
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                item.setData(Qt.ItemDataRole.UserRole, p)
                if not active:
                    item.setForeground(QColor("gray"))
                self.table.setItem(row, col, item)

    def _get_selected_product(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, t("error"), "Select a product first.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def _add_category(self):
        dialog = AddCategoryDialog(self)
        dialog.created.connect(lambda _: self.refresh())
        dialog.exec()

    def _add_product(self):
        if not self.categories:
            QMessageBox.warning(
                self, t("error"), "Add a category first."
            )
            return
        dialog = AddProductDialog(self.categories, self)
        dialog.created.connect(lambda _: self.refresh())
        dialog.exec()

    def _update_price(self):
        product = self._get_selected_product()
        if not product:
            return
        dialog = UpdatePriceDialog(product, self)
        dialog.updated.connect(lambda _: self.refresh())
        dialog.exec()

    def _view_price_history(self):
        product = self._get_selected_product()
        if not product:
            return
        PriceHistoryDialog(product, self).exec()

    def _deactivate(self):
        product = self._get_selected_product()
        if not product:
            return
        if not product.get("is_active", True):
            QMessageBox.warning(self, t("error"), "Product already inactive.")
            return
        confirm = QMessageBox.question(
            self, "Confirm Deactivate",
            f"Deactivate '{product['product_name']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self._deactivate_thread = DeactivateProduct(product["id"])
        self._deactivate_thread.done.connect(self.refresh)
        self._deactivate_thread.error.connect(
            lambda e: QMessageBox.critical(self, t("error"), e)
        )
        self._deactivate_thread.start()