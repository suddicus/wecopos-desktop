from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt
from core.i18n import t


class DebtsView(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        label = QLabel(t("debts"))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)