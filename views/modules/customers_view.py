from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
from core.i18n import t


class CustomersView(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        label = QLabel(t("customers"))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)