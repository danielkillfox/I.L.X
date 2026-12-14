import sys
from PySide6.QtWidgets import *

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("I.L.X")
        self.resize(360, 180)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Введите имя")

        self.button = QPushButton("Поздороваться")
        self.result = QLabel("")

        layout = QVBoxLayout()
        layout.addWidget(self.input)
        layout.addWidget(self.button)
        layout.addWidget(self.result)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        # Сигнал clicked вызывает метод greet
        self.button.clicked.connect(self.greet)

    def greet(self):
        name = self.input.text().strip() or "мир"
        self.result.setText(f"Привет, {name}!")


app = QApplication(sys.argv)
window = MainWindow()
window.show()
sys.exit(app.exec())