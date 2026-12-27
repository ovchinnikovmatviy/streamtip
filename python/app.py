import re
import sys
from datetime import datetime

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (
    QApplication, QBoxLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QTextEdit, QSizePolicy, QVBoxLayout, QWidget,
)

from service import InputError, StreamTip, eth, parse_amount
from theme import COLORS, GAP, MARGIN, SMALL, STYLE


class SelectableText(QTextEdit):
    """Wrap comments and hashes visually, preserving their exact clipboard text."""

    def __init__(self, text=""):
        super().__init__()
        self.setReadOnly(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)
        self.setPlainText(text)

    def fit(self, size):
        self.setFixedHeight(int(size.height()) + 2)


class FlowLabel(QLabel):
    """Allow breaks inside long unspaced values without rounding amounts."""

    def setText(self, text):
        def break_token(match):
            return "\u200b".join(match.group())

        # Limit added break opportunities to long alphanumeric runs.
        super().setText(re.sub(r"[0-9.]{12,}", break_token, text))


def label(text="", style="hint", wrap=False):
    item = FlowLabel() if wrap else QLabel()
    item.setText(text)
    item.setObjectName(style)
    item.setTextFormat(Qt.PlainText)
    if wrap:
        item.setWordWrap(True)
        item.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return item


def line(vertical=False):
    item = QFrame()
    item.setObjectName("line")
    if vertical:
        item.setFixedWidth(1)
    else:
        item.setFixedHeight(1)
    return item


def tint(item, color):
    item.setStyleSheet(f"color: {COLORS[color]}")


def row(parent, spacing=SMALL):
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    parent.addLayout(layout)
    return layout


def button(text, style="secondary"):
    item = QPushButton(text)
    item.setObjectName(style)
    item.setCursor(Qt.PointingHandCursor)
    item.setFocusPolicy(Qt.StrongFocus)
    return item


class AmountField(QLineEdit):
    def __init__(self):
        super().__init__("1")
        self.setTextMargins(0, 0, 42, 0)
        self.unit = label("ETH")
        self.unit.setParent(self)
        self.unit.setAttribute(Qt.WA_TransparentForMouseEvents)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.unit.setGeometry(self.width()-44, 0, 36, self.height())


class History(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumHeight(155)
        self.setAccessibleName("Останні донати")

    def populate(self, rows):
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(0, 0, 6, 0)
        box.setSpacing(0)
        self.comments = []
        if not rows:
            empty = label("Тут з’явиться перший донат", "comment")
            empty.setAlignment(Qt.AlignCenter)
            box.addWidget(empty)
        else:
            self.columns(box, "Сума", "Відправник", "Час", True)
            box.addSpacing(10)
            for sender, value, timestamp, message in rows:
                box.addWidget(line())
                box.addSpacing(12)
                time = datetime.fromtimestamp(timestamp).strftime("%d.%m  %H:%M")
                self.columns(box, eth(value), sender, time)
                box.addSpacing(5)
                comment = SelectableText(message or "Без коментаря")
                box.addWidget(comment)
                self.comments.append(comment)
                box.addSpacing(12)
            box.addStretch()
        self.setWidget(content)
        self.update_height()

    def update_height(self):
        if self.widget():
            layout = self.widget().layout()
            self.widget().setMinimumHeight(max(0, layout.heightForWidth(self.viewport().width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_height()

    @staticmethod
    def columns(box, amount, sender, time, heading=False):
        layout = row(box)
        value = label(amount, "hint" if heading else "number", True)
        address = label(sender if heading else sender[:7]+"…"+sender[-4:],
                        "hint" if heading else "mono")
        address.setToolTip(sender)
        address.setMinimumWidth(100)
        clock = label(time, "hint" if heading else "mono")
        clock.setFixedWidth(92)
        clock.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(value, 1)
        layout.addWidget(address, 1)
        layout.addWidget(clock)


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
        self.setObjectName("window")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(420, 400)
        self.job = None
        self.online = self.has_fees = False
        self.narrow = None
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.scroll)
        self.page = QWidget()
        self.page.setObjectName("page")
        root = QVBoxLayout(self.page)
        root.setContentsMargins(MARGIN, GAP, MARGIN, GAP)
        root.setSpacing(GAP)
        top = row(root)
        top.addWidget(label("StreamTip", "brand"))
        top.addStretch()
        self.dot = label("●")
        self.network = label("Hardhat  /  31337")
        top.addWidget(self.dot)
        top.addWidget(self.network)
        top.addSpacing(SMALL)
        self.refresh = button("Оновити")
        self.refresh.clicked.connect(lambda: self.load())
        top.addWidget(self.refresh)
        self.summary(root)
        self.body = row(root, MARGIN)
        root.setStretchFactor(self.body, 1)
        self.form = QVBoxLayout()
        self.form.setSpacing(10)
        self.body.addLayout(self.form, 45)
        self.build_form()
        self.divider = line(True)
        self.body.addWidget(self.divider)
        history = QVBoxLayout()
        history.setSpacing(12)
        self.body.addLayout(history, 55)
        self.build_history(history)
        self.status = SelectableText("Завантаження…")
        root.addWidget(self.status)
        self.scroll.setWidget(self.page)
        self.resize(1020, 612)
        self.load()

    def summary(self, root):
        band = QFrame()
        band.setObjectName("summary")
        root.addWidget(band)
        layout = QHBoxLayout(band)
        layout.setContentsMargins(20, GAP, 20, GAP)
        layout.setSpacing(20)
        self.metrics = []
        self.summary_layout = layout
        self.separators = []
        for title in ("Усього донатів", "Отримав стример", "Доступна комісія"):
            if self.metrics:
                divider = line(True)
                self.separators.append(divider)
                layout.addWidget(divider)
            box = QVBoxLayout()
            box.setSpacing(4)
            layout.addLayout(box, 1)
            box.addWidget(label(title))
            number = row(box)
            value = label("…", "value", True)
            self.metrics.append(value)
            number.addWidget(value)
            value.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            unit = label("ETH")
            unit.setContentsMargins(0, 0, 0, 5)
            number.addWidget(unit, 0, Qt.AlignBottom)
            number.addStretch()

    def build_form(self):
        form = self.form
        form.addWidget(label("Підтримати стримера", "title"))
        self.recipient = label("", "mono")
        self.recipient.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addWidget(self.recipient)
        form.addSpacing(SMALL)
        form.addWidget(label("Сума", "caption"))
        self.amount = AmountField()
        self.amount.setAccessibleName("Сума в ETH")
        form.addWidget(self.amount)
        amounts = row(form)
        self.presets = {}
        for value in ("0.01", "0.1", "0.5", "1"):
            choice = button(value, "preset")
            choice.setCheckable(True)
            choice.clicked.connect(lambda _, v=value: self.choose(v))
            amounts.addWidget(choice, 1)
            self.presets[parse_amount(value)] = choice
        self.split = label(wrap=True)
        self.amount.textChanged.connect(self.preview)
        self.preview()
        form.addWidget(self.split)
        form.addSpacing(SMALL)
        caption = row(form)
        caption.addWidget(label("Публічний коментар", "caption"))
        caption.addStretch()
        self.counter = label("0 / 280 байтів")
        caption.addWidget(self.counter)
        self.message = QLineEdit()
        self.message.setAccessibleName("Публічний коментар")
        self.message.setPlaceholderText("Напишіть кілька слів підтримки")
        self.message.textChanged.connect(self.update_counter)
        form.addWidget(self.message)
        form.addSpacing(SMALL)
        key_title = row(form)
        key_title.addWidget(label("Приватний ключ", "caption"))
        key_title.addStretch()
        key_title.addWidget(label("Лише тестовий Hardhat"))
        self.key = QLineEdit()
        self.key.setAccessibleName("Приватний ключ тестового акаунта")
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText("0x…")
        form.addWidget(self.key)
        form.addSpacing(SMALL)
        self.submit = button("Надіслати донат", "primary")
        self.submit.clicked.connect(lambda: self.send(False))
        form.addWidget(self.submit)
        form.addStretch()

    def build_history(self, history):
        heading = row(history)
        heading.addWidget(label("Останні донати", "title"))
        heading.addStretch()
        self.count = label()
        heading.addWidget(self.count)
        self.items = History()
        history.addWidget(self.items, 100)
        self.items.setMaximumHeight(308)
        history.addWidget(line())
        fees = row(history)
        info = QVBoxLayout()
        info.setSpacing(4)
        fees.addLayout(info, 1)
        info.addWidget(label("Комісія сервісу · 5%"))
        info.addWidget(label("Лише для власника #0"))
        self.withdraw = button("Вивести комісію")
        self.withdraw.clicked.connect(lambda: self.send(True))
        fees.addWidget(self.withdraw)
        history.addStretch(1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 850
        if narrow != self.narrow:
            self.narrow = narrow
            self.body.setDirection(QBoxLayout.TopToBottom if narrow else QBoxLayout.LeftToRight)
            self.body.setStretch(0, 0 if narrow else 45)
            self.divider.setVisible(not narrow)
            self.items.setMinimumHeight(235 if narrow else 155)
        compact = self.width() < 640
        self.summary_layout.setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)
        self.summary_layout.setSpacing(10 if compact else 20)
        for divider in self.separators:
            divider.setVisible(not compact)
        self.page.setMinimumHeight(1110 if compact else 960 if narrow else 610)

    def choose(self, value):
        self.amount.setText(value)
        self.preview()

    def preview(self):
        try:
            value = parse_amount(self.amount.text())
            fee = value * 5 // 100
            text = f"Стримеру {eth(value-fee)}    ·    Комісія {eth(fee)}"
        except ValueError as error:
            value, text = None, str(error)
        tint(self.split, "muted" if value else "error")
        self.split.setText(text)
        for amount, choice in self.presets.items():
            choice.setChecked(amount == value)

    def update_counter(self, text):
        size = len(text.encode())
        self.counter.setText(f"{size} / 280 байтів")
        tint(self.counter, "error" if size > 280 else "muted")

    def busy(self, active):
        for widget in (self.refresh, self.key, self.message, self.amount, *self.presets.values()):
            widget.setEnabled(not active)
        self.submit.setEnabled(self.online and not active)
        self.withdraw.setEnabled(self.online and self.has_fees and not active)

    def start(self, operation, callback):
        self.busy(True)
        self.job = Request(operation)
        self.job.finished.connect(callback)
        self.job.start()

    def complete(self):
        job, self.job = self.job, None
        job.deleteLater()
        return job

    def notify(self, text, tone="muted"):
        self.status.show()
        self.status.setToolTip(text)
        self.status.setPlainText(text)
        tint(self.status, tone)

    def load(self, notice=""):
        self.notice = notice
        tint(self.dot, "warning")
        self.notify("Оновлення даних…", "warning")
        self.start(lambda: StreamTip().snapshot(), self.loaded)

    def loaded(self):
        job = self.complete()
        self.online = not job.error
        self.network.setText("Hardhat  /  31337" if self.online else "Немає зв’язку")
        tint(self.dot, "success" if self.online else "error")
        if job.error:
            self.notify((self.notice + "  " + job.error).strip(), "error")
        else:
            total, paid, fees, address, count, rows = job.result
            self.has_fees = fees > 0
            for widget, value in zip(self.metrics, (total, paid, fees)):
                number = eth(value).split()[0]
                widget.setText(number)
                widget.setStyleSheet(f"font-size: {30 if len(number)<9 else 16}px")
            self.recipient.setText(address)
            self.recipient.setToolTip(address)
            self.count.setText(f"Усього: {count}")
            self.items.populate(rows)
            if self.notice:
                self.notify(self.notice, "success" if self.notice.startswith("Підтверджено") else "warning")
            else:
                self.status.hide()
        self.busy(False)

    def send(self, withdraw):
        key = self.key.text()
        self.key.clear()
        amount, message = self.amount.text(), self.message.text()
        self.notify("Очікуємо підтвердження…", "warning")
        self.withdrawing = withdraw
        self.start(lambda: StreamTip().send(key, amount, message, withdraw), self.sent)

    def sent(self):
        job = self.complete()
        if job.error:
            self.notify(job.error, "error")
            self.busy(False)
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
