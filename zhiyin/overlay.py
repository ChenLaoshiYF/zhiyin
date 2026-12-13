"""Independent always-on-top caption surface and window controls."""
import ctypes
import sys

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QIcon, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizeGrip, QVBoxLayout, QWidget


class CaptionPanel(QWidget):
    def __init__(self, assets, callbacks):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.flags = flags
        self.setWindowTitle("纸音 · 悬浮字幕")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMinimumSize(440, 140)
        self.top = QWidget()
        toolbar = QHBoxLayout(self.top)
        toolbar.setContentsMargins(0, 0, 0, 0)
        title = QLabel("纸音  ·  俄汉同传")
        self.title = title
        title.setStyleSheet("color: #b7d5cc; font-size: 13px")
        toolbar.addWidget(title)
        toolbar.addStretch()
        for icon, label, action in callbacks:
            button = QPushButton(QIcon(str(assets / (icon + "-light.svg"))), "")
            button.setFixedSize(33, 29)
            button.setAccessibleName(label)
            button.setToolTip(label)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(
                "QPushButton { background: rgba(226,242,231,25); border-radius: 8px; border: 0; }"
                "QPushButton:hover { background: rgba(226,242,231,55); }"
            )
            button.clicked.connect(action)
            toolbar.addWidget(button)
            if icon == "pause":
                self.pause_button = button
        self.assets = assets
        self.source = QLabel()
        self.target = QLabel()
        for label in (self.source, self.target):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self.source.setStyleSheet("color: #d3e9ff")
        self.target.setStyleSheet("color: #fffaf3; font-weight: 600")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 9, 17, 8)
        layout.setSpacing(4)
        layout.addWidget(self.top)
        layout.addWidget(self.source)
        layout.addWidget(self.target)
        layout.addStretch()
        grip = QSizeGrip(self)
        layout.addWidget(grip, 0, Qt.AlignmentFlag.AlignRight)
        self.alpha = 232
        self.pass_input = False
        self.passthrough_timer = QTimer(self)
        self.passthrough_timer.setInterval(33)
        self.passthrough_timer.timeout.connect(self.sync_passthrough)
        self.set_caption("", "等待同传")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(16, 29, 46, max(190, self.alpha)))
        painter.setPen(QPen(QColor(221, 240, 228, 142), 1.0))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 17, 17)

    def set_caption(self, russian, chinese):
        self.source.setVisible(bool(russian))
        self.source.setText(russian)
        self.target.setText(chinese)
        height = self.layout().totalHeightForWidth(self.width())
        if self.height() < height:
            bottom = self.geometry().bottom()
            self.resize(self.width(), height)
            self.move(self.x(), max(self.screen().availableGeometry().top(), bottom - height + 1))

    def configure(self, options):
        for label, family, size in [(self.source, "Segoe UI", options["source_font"]),
                                    (self.target, "Microsoft YaHei UI", options["target_font"])]:
            font = QFont(family)
            font.setPixelSize(size)
            label.setFont(font)
        self.alpha = int(255 * options["opacity"])
        self.update()

    def reset_position(self, options, screen):
        area = screen.availableGeometry()
        self.resize(min(options["width"], area.width() - 32), max(132, self.sizeHint().height()))
        self.move(QPoint(area.center().x() - self.width() // 2, area.bottom() - self.height() - 26))

    def set_paused(self, paused):
        self.pause_button.setIcon(QIcon(str(self.assets / ("play-light.svg" if paused else "pause-light.svg"))))
        self.pause_button.setToolTip("继续" if paused else "暂停")
        self.pause_button.setAccessibleName(self.pause_button.toolTip())

    def set_pass_input(self, enabled):
        if self.pass_input == enabled:
            return
        self.pass_input = enabled
        if sys.platform == "win32":
            if enabled and self.isVisible():
                self.passthrough_timer.start()
            else:
                self.passthrough_timer.stop()
            self.sync_passthrough()
            return
        showing = self.isVisible()
        position = self.pos()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        self.move(position)
        if showing:
            self.show()

    def showEvent(self, event):
        super().showEvent(event)
        if self.pass_input and sys.platform == "win32":
            self.passthrough_timer.start()
            self.sync_passthrough()

    def hideEvent(self, event):
        self.passthrough_timer.stop()
        super().hideEvent(event)

    def sync_passthrough(self):
        if not self.isVisible():
            return
        native = ctypes.c_void_p(int(self.winId()))
        user32 = ctypes.windll.user32
        flags = user32.GetWindowLongW(native, -20)
        cursor = self.top.mapFromGlobal(QCursor.pos())
        transparent = self.pass_input and not self.top.rect().contains(cursor)
        updated = flags | 0x20 if transparent else flags & ~0x20
        if updated != flags:
            user32.SetWindowLongW(native, -20, updated)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.windowHandle().startSystemMove()
            event.accept()
        else:
            super().mousePressEvent(event)
