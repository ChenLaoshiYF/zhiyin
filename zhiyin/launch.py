"""Desktop entry point, tray, and Windows keyboard shortcut."""
import argparse
from collections import deque
import ctypes
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QLockFile, QTimer, QUrl
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon
from shiboken6 import delete

from .controller import Controller
from .settings import Settings, data_directory, write_text_atomic


class Hotkey(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.registered = False
        if sys.platform == "win32":
            self.registered = bool(ctypes.windll.user32.RegisterHotKey(None, 3020, 0x4006, ord("T")))

    def nativeEventFilter(self, event_type, pointer):
        if self.registered and event_type == b"windows_dispatcher_MSG":
            from ctypes.wintypes import MSG

            message = MSG.from_address(int(pointer))
            if message.message == 0x0312 and message.wParam == 3020:
                self.callback()
                return True, 0
        return False, 0

    def close(self):
        if self.registered:
            ctypes.windll.user32.UnregisterHotKey(None, 3020)


def main():
    parser = argparse.ArgumentParser(prog="纸音")
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--realtime", action="store_true")
    parser.add_argument("--listen", action="store_true")
    parser.add_argument("--overlay", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    directory = data_directory()
    directory.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        handlers=[RotatingFileHandler(directory / "zhiyin.log", encoding="utf-8",
                                      maxBytes=2_000_000, backupCount=2)],
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    app = QApplication([sys.argv[0]])
    app.setApplicationName("纸音")
    app.setOrganizationName("ChenLaoshiYF")
    app.setQuitOnLastWindowClosed(False)
    palette = QPalette()
    for role, color in {
        "Window": "#e7eee4", "WindowText": "#25403a", "Base": "#f4f7ed",
        "AlternateBase": "#e3ede2", "Text": "#25403a", "Button": "#e8f0e5",
        "ButtonText": "#25403a", "Mid": "#a2b6aa", "Highlight": "#3e756b",
        "HighlightedText": "#f8faf3", "PlaceholderText": "#657871",
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    app.setPalette(palette)
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ChenLaoshiYF.Zhiyin.2")
    lock = QLockFile(str(directory / "instance.lock"))
    if not lock.tryLock(50):
        QMessageBox.information(None, "纸音", "纸音已经运行，可在任务栏或托盘中打开。")
        return 1

    package = Path(__file__).resolve().parent
    assets = package / "assets"
    app.setWindowIcon(QIcon(str(assets / "logo.ico")))
    app_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else package.parent
    controller = Controller(app, Settings(directory, app_dir), assets)
    controller.quitReady.connect(app.quit)

    QQuickStyle.setStyle("Basic")
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("studio", controller)
    warnings = deque(maxlen=50)

    def report_warnings(items):
        for item in items:
            warning = item.toString()
            warnings.append(warning)
            logging.getLogger("qml").warning(warning)

    engine.warnings.connect(report_warnings)
    engine.load(QUrl.fromLocalFile(str(package / "qml" / "Main.qml")))
    if not engine.rootObjects():
        if not args.report:
            QMessageBox.critical(None, "纸音", "界面加载失败。详情见 zhiyin.log。")
        return 2
    window = engine.rootObjects()[0]
    controller.window = window

    def show_window():
        if window.visibility().name == "Minimized":
            window.showNormal()
        else:
            window.show()
        window.raise_()
        window.requestActivate()

    tray = QSystemTrayIcon(app.windowIcon(), app)
    tray.setToolTip("纸音 · 俄汉同传")
    menu = QMenu()
    menu.addAction("打开纸音", show_window)
    menu.addAction("显示 / 隐藏悬浮字幕", controller.showOverlay)
    menu.addAction("切换鼠标穿透", controller.passInput)
    menu.addAction("退出纸音", controller.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: show_window() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()
    app.setQuitOnLastWindowClosed(False)

    hotkey = Hotkey(controller.passInput)
    app.installNativeEventFilter(hotkey)
    app.aboutToQuit.connect(hotkey.close)
    if args.overlay:
        QTimer.singleShot(100, controller.showOverlay)
    if args.audio:
        QTimer.singleShot(180, lambda: controller.start_session(args.audio, args.realtime))
    elif args.listen:
        QTimer.singleShot(180, controller.start)
    if args.report:
        import json

        def finish(path):
            report = {
                "document": path, "captions": controller._captions.items,
                "status": controller.message, "failed": controller.failed,
                "qml_warnings": list(warnings), "compute": controller.compute,
            }
            write_text_atomic(args.report, json.dumps(report, ensure_ascii=False, indent=2))
            controller.quit()

        controller.sessionFinished.connect(finish)
    status = app.exec()
    tray.hide()
    controller.panel.close()
    controller.window = None
    delete(engine)
    return status
