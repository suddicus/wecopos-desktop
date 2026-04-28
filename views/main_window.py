from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout,
    QVBoxLayout, QPushButton, QLabel,
    QStackedWidget, QFrame, QComboBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from core.i18n import t, set_language, get_language
from core import auth
from views.modules.dashboard_view import DashboardView
from views.modules.sales_view import SalesView
from views.modules.products_view import ProductsView
from views.modules.stock_view import StockView
from views.modules.customers_view import CustomersView
from views.modules.debts_view import DebtsView


class MainWindow(QMainWindow):
    def __init__(self, on_logout):
        super().__init__()
        self.on_logout = on_logout
        self.setMinimumSize(1100, 700)
        self.setWindowTitle("WecoPos")
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # sidebar
        self.sidebar = self._build_sidebar()
        layout.addWidget(self.sidebar)

        # content area
        self.stack = QStackedWidget()
        self.dashboard = DashboardView()
        self.sales = SalesView()
        self.products = ProductsView()
        self.stock = StockView()
        self.customers = CustomersView()
        self.debts = DebtsView()

        for view in [self.dashboard, self.sales, self.products,
                     self.stock, self.customers, self.debts]:
            self.stack.addWidget(view)

        layout.addWidget(self.stack)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setFixedWidth(200)
        sidebar.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(8, 16, 8, 16)
        layout.setSpacing(4)

        # app name
        app_label = QLabel("WecoPos")
        app_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        app_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(app_label)

        # user info
        user = auth.get_user()
        self.user_label = QLabel(f"{user['name']}\n{user['role'].capitalize()}")
        self.user_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.user_label.setWordWrap(True)
        layout.addWidget(self.user_label)

        layout.addSpacing(16)

        # nav buttons
        self.nav_buttons = []
        nav_items = [
            ("dashboard", 0),
            ("sales", 1),
            ("products", 2),
            ("stock", 3),
            ("customers", 4),
            ("debts", 5),
        ]
        for key, index in nav_items:
            btn = QPushButton(t(key))
            btn.setMinimumHeight(36)
            btn.clicked.connect(lambda _, i=index: self.stack.setCurrentIndex(i))
            layout.addWidget(btn)
            self.nav_buttons.append((key, btn))

        layout.addStretch()

        # language switcher
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["English", "Français"])
        self.lang_combo.setCurrentIndex(0 if get_language() == "en" else 1)
        self.lang_combo.currentIndexChanged.connect(self._switch_language)
        layout.addWidget(self.lang_combo)

        # logout
        self.logout_btn = QPushButton(t("logout"))
        self.logout_btn.clicked.connect(self._handle_logout)
        layout.addWidget(self.logout_btn)

        return sidebar

    def _switch_language(self, index: int):
        set_language("en" if index == 0 else "fr")
        self._refresh_labels()

    def _refresh_labels(self):
        for key, btn in self.nav_buttons:
            btn.setText(t(key))
        self.logout_btn.setText(t("logout"))

    def _handle_logout(self):
        auth.clear_auth()
        self.on_logout()