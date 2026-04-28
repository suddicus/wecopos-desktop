import sys
from PyQt6.QtWidgets import QApplication, QStackedWidget
from views.login_view import LoginView
from views.main_window import MainWindow


class App(QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.root = QStackedWidget()
        self.root.setWindowTitle("WecoPos")
        self.root.setMinimumSize(1100, 700)

        self._show_login()
        self.root.show()

    def _show_login(self):
        self.login_view = LoginView(on_login_success=self._show_main)
        self.root.addWidget(self.login_view)
        self.root.setCurrentWidget(self.login_view)

    def _show_main(self):
        self.main_window = MainWindow(on_logout=self._handle_logout)
        self.root.addWidget(self.main_window)
        self.root.setCurrentWidget(self.main_window)

    def _handle_logout(self):
        self.root.setCurrentWidget(self.login_view)


if __name__ == "__main__":
    app = App(sys.argv)
    sys.exit(app.exec())