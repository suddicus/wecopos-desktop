from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLineEdit, QHeaderView, QDialog, QFormLayout,
    QMessageBox, QDialogButtonBox, QComboBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from core.i18n import t
from api import client


# ── threads ─────────────────────────────────────────────────────

class FetchCustomers(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            all_users = client.get("/user/")
            customers = [u for u in all_users if u["role"].upper() == "CUSTOMER"]
            self.done.emit(customers)
        except Exception as e:
            self.error.emit(str(e))


class RegisterCustomer(QThread):
    done = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, payload: dict):
        super().__init__()
        self.payload = payload

    def run(self):
        try:
            self.done.emit(client.post("/auth/register", self.payload,
                                       authenticated=False))
        except Exception as e:
            self.error.emit(str(e))


class FetchCustomerDebts(QThread):
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, customer_id: str):
        super().__init__()
        self.customer_id = customer_id

    def run(self):
        try:
            self.done.emit(client.get(f"/debt/customer/{self.customer_id}"))
        except Exception as e:
            self.error.emit(str(e))


# ── register customer dialog ─────────────────────────────────────

class RegisterCustomerDialog(QDialog):
    registered = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Register Customer")
        self.setMinimumWidth(400)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(20, 16, 20, 16)

        form = QFormLayout()

        self.first_name = QLineEdit()
        self.first_name.setPlaceholderText("First name")
        form.addRow("First name:", self.first_name)

        self.last_name = QLineEdit()
        self.last_name.setPlaceholderText("Last name")
        form.addRow("Last name:", self.last_name)

        self.email = QLineEdit()
        self.email.setPlaceholderText("email@example.com")
        form.addRow(t("email") + ":", self.email)

        self.telephone = QLineEdit()
        self.telephone.setPlaceholderText("+237 6XX XXX XXX")
        form.addRow("Telephone:", self.telephone)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Temporary password")
        form.addRow(t("password") + ":", self.password)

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
        first = self.first_name.text().strip()
        last = self.last_name.text().strip()
        email = self.email.text().strip()
        password = self.password.text().strip()

        if not all([first, last, email, password]):
            QMessageBox.warning(self, t("error"),
                                "First name, last name, email and password required.")
            return

        self.save_btn.setEnabled(False)
        self.save_btn.setText("Saving...")

        payload = {
            "first_name": first,
            "last_name": last,
            "email": email,
            "telephone": self.telephone.text().strip() or None,
            "password": password,
            "role": "customer"
        }
        self._thread = RegisterCustomer(payload)
        self._thread.done.connect(self._on_done)
        self._thread.error.connect(self._on_error)
        self._thread.start()

    def _on_done(self, result: dict):
        self.registered.emit(result)
        self.accept()

    def _on_error(self, msg: str):
        self.save_btn.setEnabled(True)
        self.save_btn.setText(t("save"))
        QMessageBox.critical(self, t("error"), msg)


# ── customer debt detail dialog ──────────────────────────────────

class CustomerDebtDialog(QDialog):
    def __init__(self, customer: dict, parent=None):
        super().__init__(parent)
        self.customer = customer
        name = f"{customer['first_name']} {customer['last_name']}"
        self.setWindowTitle(f"Debts — {name}")
        self.setMinimumWidth(560)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        # customer info
        form = QFormLayout()
        form.addRow("Name:", QLabel(
            f"{self.customer['first_name']} {self.customer['last_name']}"
        ))
        form.addRow(t("email") + ":", QLabel(self.customer.get("email", "—")))
        form.addRow("Tel:", QLabel(self.customer.get("telephone") or "—"))
        root.addLayout(form)

        root.addWidget(QLabel("Debts:"))

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ID", "Sale", t("total"), t("paid"),
            t("balance"), "Settled"
        ])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table)

        # totals
        self.total_debt_label = QLabel("Total outstanding: —")
        self.total_debt_label.setStyleSheet("color: #A32D2D; font-weight: 500;")
        root.addWidget(self.total_debt_label)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        root.addWidget(close_btn)

        self._load()

    def _load(self):
        self._thread = FetchCustomerDebts(self.customer["id"])
        self._thread.done.connect(self._populate)
        self._thread.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._thread.start()

    def _populate(self, debts: list):
        self.table.setRowCount(len(debts))
        total_outstanding = 0.0
        for row, d in enumerate(debts):
            balance = float(d["balance"])
            if not d["is_settled"]:
                total_outstanding += balance
            settled = "Yes" if d["is_settled"] else "No"
            cells = [
                d.get("display_id", ""),
                str(d.get("sale_id", ""))[:8] + "...",
                f"{float(d['initial_amount']):,.0f}",
                f"{float(d['amount_paid']):,.0f}",
                f"{balance:,.0f}",
                settled,
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(val)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                if col == 4 and not d["is_settled"]:
                    from PyQt6.QtGui import QColor
                    item.setForeground(QColor("#A32D2D"))
                self.table.setItem(row, col, item)

        self.total_debt_label.setText(
            f"Total outstanding: {total_outstanding:,.0f} FCFA"
        )


# ── main customers view ──────────────────────────────────────────

class CustomersView(QWidget):
    def __init__(self):
        super().__init__()
        self.all_customers = []
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # topbar
        top = QHBoxLayout()
        title = QLabel(t("customers"))
        title.setFont(QFont("Arial", 14, QFont.Weight.Medium))
        top.addWidget(title)
        top.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(t("search") + "...")
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self._filter)
        top.addWidget(self.search_input)

        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)

        register_btn = QPushButton("+ Register Customer")
        register_btn.clicked.connect(self._register)
        top.addWidget(register_btn)

        root.addLayout(top)

        # table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ID", "Name", t("email"), "Telephone",
            t("status"), "Registered"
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
        self.table.doubleClicked.connect(self._view_debts)
        root.addWidget(self.table)

        # action row
        action_row = QHBoxLayout()
        self.count_label = QLabel("0 customers")
        self.count_label.setStyleSheet("color: gray; font-size: 12px;")
        action_row.addWidget(self.count_label)
        action_row.addStretch()
        debts_btn = QPushButton("View Debts")
        debts_btn.clicked.connect(self._view_debts)
        action_row.addWidget(debts_btn)
        root.addLayout(action_row)

        hint = QLabel("Double-click a customer to view their debts.")
        hint.setStyleSheet("color: gray; font-size: 11px;")
        root.addWidget(hint)

    def refresh(self):
        self._thread = FetchCustomers()
        self._thread.done.connect(self._on_loaded)
        self._thread.error.connect(
            lambda e: QMessageBox.warning(self, t("error"), e)
        )
        self._thread.start()

    def _on_loaded(self, customers: list):
        self.all_customers = customers
        self._filter()

    def _filter(self):
        query = self.search_input.text().strip().lower()
        filtered = self.all_customers
        if query:
            filtered = [
                c for c in filtered
                if query in c.get("first_name", "").lower()
                or query in c.get("last_name", "").lower()
                or query in c.get("email", "").lower()
                or query in (c.get("telephone") or "").lower()
                or query in c.get("display_id", "").lower()
            ]
        self._populate_table(filtered)
        self.count_label.setText(f"{len(filtered)} customers")

    def _populate_table(self, customers: list):
        from PyQt6.QtGui import QColor
        self.table.setRowCount(len(customers))
        for row, c in enumerate(customers):
            active = c.get("is_active", True)
            cells = [
                c.get("display_id", ""),
                f"{c.get('first_name','')} {c.get('last_name','')}",
                c.get("email", ""),
                c.get("telephone") or "—",
                "Active" if active else "Inactive",
                c.get("date_created", "")[:10],
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                item.setData(Qt.ItemDataRole.UserRole, c)
                if not active:
                    item.setForeground(QColor("gray"))
                self.table.setItem(row, col, item)

    def _get_selected(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, t("error"), "Select a customer first.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def _register(self):
        dialog = RegisterCustomerDialog(self)
        dialog.registered.connect(lambda _: self.refresh())
        dialog.exec()

    def _view_debts(self):
        customer = self._get_selected()
        if not customer:
            return
        CustomerDebtDialog(customer, self).exec()