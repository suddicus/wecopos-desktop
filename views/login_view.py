from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from core.i18n import t, set_language, get_language
from core import auth
from api import client
import requests


class LoginView(QWidget):
    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        self._build_ui()

    def _build_ui(self):
        self.setMinimumSize(400, 500)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.setSpacing(20)
        root.setContentsMargins(60, 60, 60, 60)

        # language switcher
        lang_row = QHBoxLayout()
        lang_row.addStretch()
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["English", "Français"])
        self.lang_combo.setCurrentIndex(0 if get_language() == "en" else 1)
        self.lang_combo.currentIndexChanged.connect(self._switch_language)
        lang_row.addWidget(self.lang_combo)
        root.addLayout(lang_row)

        # title
        self.title = QLabel("WecoPos")
        self.title.setFont(QFont("Arial", 24, QFont.Weight.Bold))
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.title)

        # card frame
        card = QFrame()
        card.setFrameShape(QFrame.Shape.StyledPanel)
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(12)
        card_layout.setContentsMargins(24, 24, 24, 24)

        # email
        self.email_label = QLabel(t("email"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("example@email.com")
        card_layout.addWidget(self.email_label)
        card_layout.addWidget(self.email_input)

        # password
        self.password_label = QLabel(t("password"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        card_layout.addWidget(self.password_label)
        card_layout.addWidget(self.password_input)

        # login button
        self.login_btn = QPushButton(t("login"))
        self.login_btn.setMinimumHeight(40)
        self.login_btn.clicked.connect(self._handle_login)
        card_layout.addWidget(self.login_btn)

        # error label
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red;")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(self.error_label)

        root.addWidget(card)
        root.addStretch()

        # enter key triggers login
        self.password_input.returnPressed.connect(self._handle_login)

    def _switch_language(self, index: int):
        set_language("en" if index == 0 else "fr")
        self._refresh_labels()

    def _refresh_labels(self):
        self.email_label.setText(t("email"))
        self.password_label.setText(t("password"))
        self.login_btn.setText(t("login"))

    def _handle_login(self):
        email = self.email_input.text().strip()
        password = self.password_input.text().strip()

        if not email or not password:
            self.error_label.setText(t("invalid_credentials"))
            return

        self.login_btn.setEnabled(False)
        self.login_btn.setText("...")

        try:
            response = client.post(
                "/auth/login",
                {"email": email, "password": password},
                authenticated=False
            )
            auth.set_auth(response["access_token"], response["user"])
            self.on_login_success()
        except requests.HTTPError as e:
            if e.response.status_code == 401:
                self.error_label.setText(t("invalid_credentials"))
            else:
                self.error_label.setText(str(e))
        except Exception:
            self.error_label.setText(t("network_error"))
        finally:
            self.login_btn.setEnabled(True)
            self.login_btn.setText(t("login"))