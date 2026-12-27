import sys
from datetime import datetime

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QVBoxLayout, QWidget,
)

from service import InputError, StreamTip, eth, parse_amount

STYLE = """
QWidget {background:#0e1020;color:#f4f4ff;font:15px "Arial"}
QLabel {background:transparent}
QFrame#card {background:#191d32;border:1px solid #2a3049;border-radius:20px}
QLabel#brand {font-size:29px;font-weight:bold;color:#b8abff}
QLabel#title {font-size:21px;font-weight:bold}
QLabel#metric {font-size:24px;font-weight:bold;color:#7aebc7}
QLabel#hint {color:#b0b8d2;font-size:13px}
QLabel#online {background:#153633;color:#81edc8;border-radius:14px;padding:8px 14px}
QLineEdit,QListWidget {background:#101426;border:1px solid #343953;border-radius:11px;padding:10px;selection-background-color:#7050ca}
QLineEdit:focus {border:1px solid #a48aff}
QPushButton {background:#2a304d;border:0;border-radius:10px;padding:10px 14px;color:#e3defc;font-weight:bold}
QPushButton:hover {background:#404767}
QPushButton#primary {background:#7753ed;color:white;padding:14px;font-size:16px}
QPushButton#primary:hover {background:#906aff}
QPushButton:disabled {background:#33374b;color:#aaaac0}
QListWidget {border:0;background:#191d32;padding:0}
QListWidget::item {border-bottom:1px solid #303550;padding:12px 0}
"""


def label(text, style="hint"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def card(layout, stretch=1):
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(22, 18, 22, 18)
    box.setSpacing(10)
    layout.addWidget(frame, stretch)
    return box


class Request(QThread):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.result = self.error = None

    def run(self):
        try:
            self.result = self.operation()
        except (InputError, ConnectionError) as error:
            self.error = str(error)
        except Exception:
            self.error = "Перевірте Hardhat і деплой. Перед повтором оновіть історію."
        finally:
            self.operation = None


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("StreamTip • Донати стримеру")
        self.setStyleSheet(STYLE)
        self.resize(1020, 695)
        self.job = None
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        root.setSpacing(16)
        top = QHBoxLayout()
        root.addLayout(top)
        top.addWidget(label("◈  StreamTip", "brand"))
        top.addStretch()
        self.network = label("Підключення…")
        top.addWidget(self.network)
        self.refresh = QPushButton("Оновити")
        self.refresh.clicked.connect(self.load)
        top.addWidget(self.refresh)
        stats = QHBoxLayout()
        stats.setSpacing(14)
        root.addLayout(stats)
        self.metrics = []
        for title in ("Усього донатів", "Отримав стример", "Доступна комісія"):
            box = card(stats)
            box.addWidget(label(title))
            metric = label("…", "metric")
            self.metrics.append(metric)
            box.addWidget(metric)
        body = QHBoxLayout()
        body.setSpacing(14)
        root.addLayout(body, 1)
        form = card(body, 10)
        form.addWidget(label("Підтримати стримера", "title"))
        self.recipient = label("Адреса отримувача")
        form.addWidget(self.recipient)
        form.addWidget(label("Сума в ETH"))
        self.amount = QLineEdit("1")
        form.addWidget(self.amount)
        amounts = QHBoxLayout()
        form.addLayout(amounts)
        for value in ("0.01", "0.1", "0.5", "1"):
            button = QPushButton(value)
            button.clicked.connect(lambda _, v=value: self.amount.setText(v))
            amounts.addWidget(button)
        self.split = label("")
        self.amount.textChanged.connect(self.preview)
        self.preview()
        form.addWidget(self.split)
        self.caption = label("Коментар")
        form.addWidget(self.caption)
        self.message = QLineEdit()
        self.message.setPlaceholderText("Напишіть кілька слів підтримки")
        self.message.textChanged.connect(self.counter)
        self.counter("")
        form.addWidget(self.message)
        form.addWidget(label("Приватний ключ  ·  лише тестовий Hardhat"))
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText("0x…")
        form.addWidget(self.key)
        form.addStretch()
        self.submit = QPushButton("Надіслати донат")
        self.submit.setObjectName("primary")
        self.submit.clicked.connect(lambda: self.send(False))
        form.addWidget(self.submit)
        history = card(body, 11)
        self.heading = label("Останні донати", "title")
        history.addWidget(self.heading)
        self.items = QListWidget()
        self.items.setWordWrap(True)
        history.addWidget(self.items, 1)
        history.addWidget(label("Комісія сервісу 5%  ·  зняття лише для власника #0"))
        self.withdraw = QPushButton("Вивести комісію")
        self.withdraw.clicked.connect(lambda: self.send(True))
        history.addWidget(self.withdraw)
        self.status = label("Завантаження…")
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.load()

    def preview(self):
        try:
            value = parse_amount(self.amount.text())
            fee = value * 5 // 100
            text = f"Стримеру {eth(value-fee)}    •    Комісія {eth(fee)}"
        except ValueError as error:
            text = str(error)
        self.split.setWordWrap(True)
        self.split.setText(text)

    def counter(self, text):
        self.caption.setText(f"Публічний коментар   ·   {len(text.encode())} / 280 байтів")

    def start(self, operation, callback):
        for widget in (self.refresh, self.submit, self.withdraw, self.key, self.message, self.amount):
            widget.setEnabled(False)
        self.job = Request(operation)
        self.job.finished.connect(callback)
        self.job.start()

    def complete(self):
        for widget in (self.refresh, self.submit, self.withdraw, self.key, self.message, self.amount):
            widget.setEnabled(True)
        job, self.job = self.job, None
        job.deleteLater()
        return job

    def load(self, notice=""):
        self.notice = notice if isinstance(notice, str) else ""
        self.status.setText(self.notice or "Оновлення…")
        self.start(lambda: StreamTip().snapshot(), self.loaded)

    def loaded(self):
        job = self.complete()
        self.network.setObjectName("hint" if job.error else "online")
        self.network.setStyleSheet(STYLE)
        self.network.setText("Немає зв’язку" if job.error else "●  Hardhat   /   31337")
        if job.error:
            self.status.setText(self.notice + "  " + job.error)
            self.submit.setEnabled(False)
            self.withdraw.setEnabled(False)
            return
        total, paid, fees, address, count, rows = job.result
        for widget, value in zip(self.metrics, (total, paid, fees)):
            widget.setText(eth(value))
        self.recipient.setText(address)
        self.recipient.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.heading.setText(f"Останні донати   ·   {count}")
        self.items.clear()
        if not rows:
            self.items.addItem("Поки що донатів немає. Будьте першим!")
        for sender, value, timestamp, message in rows:
            time = datetime.fromtimestamp(timestamp).strftime("%d.%m  %H:%M")
            self.items.addItem(f"{eth(value)}     {sender[:8]}…{sender[-4:]}     {time}\n{message or 'Без коментаря'}")
        self.status.setText(self.notice or "Локальна мережа  •  Газ оплачується окремо. Ключ очищується після натискання.")

    def send(self, withdraw):
        key = self.key.text()
        self.key.clear()
        amount, message = self.amount.text(), self.message.text()
        self.status.setText("Очікуємо підтвердження…")
        self.withdrawing = withdraw
        self.start(lambda: StreamTip().send(key, amount, message, withdraw), self.sent)

    def sent(self):
        job = self.complete()
        if job.error:
            self.status.setText(job.error)
            return
        if not self.withdrawing and job.result.startswith("Підтверджено"):
            self.message.clear()
        self.load(job.result)

    def closeEvent(self, event):
        if self.job:
            event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())
