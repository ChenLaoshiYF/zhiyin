"""Translate engine events into models and commands for the desktop."""
from dataclasses import asdict
import logging
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, Property, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog

from . import VERSION
from .audio import output_devices
from .engine import Session
from .overlay import CaptionPanel
from .records import Archive, clock, write_text_atomic
from .translation import Remote

LOG = logging.getLogger(__name__)


class CaptionList(QAbstractListModel):
    names = ("number", "stamp", "russian", "chinese")
    start_role = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(self):
        super().__init__()
        self.items = []

    def roleNames(self):
        return {self.start_role + index: name.encode() for index, name in enumerate(self.names)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role):
        key = role - self.start_role
        if index.isValid() and 0 <= key < len(self.names):
            return self.items[index.row()][self.names[key]]
        return None

    def clear(self):
        self.beginResetModel()
        self.items.clear()
        self.endResetModel()

    def publish(self, entry):
        item = asdict(entry)
        item["stamp"] = clock(entry.start)
        row = len(self.items) - 1
        while row >= 0 and self.items[row]["number"] > entry.number:
            row -= 1
        if row >= 0 and self.items[row]["number"] == entry.number:
            self.items[row] = item
            self.dataChanged.emit(self.index(row), self.index(row))
        else:
            self.beginInsertRows(QModelIndex(), row + 1, row + 1)
            self.items.insert(row + 1, item)
            self.endInsertRows()
        if len(self.items) > 800:
            self.beginRemoveRows(QModelIndex(), 0, 0)
            self.items.pop(0)
            self.endRemoveRows()


class Controller(QObject):
    stateChanged = Signal()
    optionsChanged = Signal()
    archiveChanged = Signal()
    searchChanged = Signal()
    detailChanged = Signal()
    jump = Signal(int)
    event = Signal(str, object)
    quitReady = Signal()

    def __init__(self, app, settings, assets):
        super().__init__()
        self.app = app
        self.settings = settings
        self.assets = assets
        self.archive = Archive(settings.directory)
        self.archive.recover()
        self._captions = CaptionList()
        self._state = "idle"
        self._message = settings.notice
        self._source = ""
        self._compute = ""
        self._level = 0.0
        self._paused = False
        self.history_number = None
        self._latency = 0
        self._latest = {"russian": "", "chinese": ""}
        self._overlay = False
        self._pass_input = settings.values["click_through"]
        self._archive = []
        self._search = []
        self._detail = {}
        self.session = None
        self.quitting = False
        self.failed = False
        self.window = None
        self.event.connect(self.receive, Qt.ConnectionType.QueuedConnection)
        self.panel = CaptionPanel(assets, (
            ("back", "上一句", lambda: self.browse(-1)),
            ("arrow", "下一句", lambda: self.browse(1)),
            ("wave", "返回实时字幕", lambda: self.browse(0)),
            ("pause", "暂停 / 继续", self.pause),
            ("pin", "开启 / 关闭鼠标穿透", self.passInput),
            ("sliders", "复位到屏幕底部", self.resetOverlay),
            ("captions", "隐藏字幕窗", self.showOverlay),
        ))
        self.panel.configure(settings.snapshot())
        self.panel.set_pass_input(self._pass_input)
        self.refresh()

    @Property(int, notify=stateChanged)
    def latency(self):
        return self._latency

    def browse(self, delta):
        rows = self._captions.items
        if not rows:
            return
        current = self.history_number or rows[-1]["number"]
        number = max(rows[0]["number"], current + delta)
        self.history_number = number if delta and number < rows[-1]["number"] else None
        self.render_panel()

    def render_panel(self):
        row = self._latest
        if self.history_number:
            rows = self._captions.items
            row = next((item for item in rows if item["number"] == self.history_number), rows[0])
            self.panel.title.setText("回看  " + row["stamp"])
        else:
            self.panel.title.setText("实时预览" if row.get("partial") else "纸音  ·  俄汉同传")
        self.panel.set_caption(row["russian"], row["chinese"] or "正在翻译…")

    @Slot()
    def background(self):
        if not self._overlay:
            self.showOverlay()
        self.window.hide()

    @Property(str, constant=True)
    def version(self):
        return VERSION

    @Property(QObject, constant=True)
    def captions(self):
        return self._captions

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property(str, notify=stateChanged)
    def message(self):
        return self._message

    @Property(str, notify=stateChanged)
    def source(self):
        return self._source

    @Property(str, notify=stateChanged)
    def compute(self):
        return self._compute

    @Property(float, notify=stateChanged)
    def level(self):
        return self._level

    @Property(bool, notify=stateChanged)
    def paused(self):
        return self._paused

    @Property(bool, notify=stateChanged)
    def overlayVisible(self):
        return self._overlay

    @Property(bool, notify=stateChanged)
    def transparentInput(self):
        return self._pass_input

    @Property("QVariantMap", notify=stateChanged)
    def latest(self):
        return self._latest

    @Property("QVariantMap", notify=optionsChanged)
    def options(self):
        return self.settings.snapshot()

    @Property("QVariantList", notify=archiveChanged)
    def records(self):
        return self._archive

    @Property("QVariantList", notify=searchChanged)
    def matches(self):
        return self._search

    @Property("QVariantMap", notify=detailChanged)
    def detail(self):
        return self._detail

    @Slot()
    def start(self):
        self.start_session()

    def start_session(self, file=None, realtime=False):
        if self.session:
            return
        self.failed = False
        self._paused = False
        self._captions.clear()
        self.history_number = None
        self._latency = 0
        self._latest = {"russian": "", "chinese": ""}
        self._source = ""
        self._compute = ""
        self._level = 0.0
        self._state = "loading"
        self._message = "正在加载语音识别与翻译模型"
        self.panel.set_caption("", self._message)
        self.panel.title.setText("纸音  ·  俄汉同传")
        self.panel.set_paused(False)
        self.session = Session(self.options, self.event.emit, self.archive, file, realtime=realtime)
        self.stateChanged.emit()
        self.session.start()

    @Slot()
    def openAudio(self):
        path, _ = QFileDialog.getOpenFileName(
            None, "打开音频或视频", "", "音视频 (*.wav *.mp3 *.m4a *.ogg *.flac *.aac *.mp4 *.mkv *.webm);;全部文件 (*)",
        )
        if path:
            self.start_session(path)
            self.jump.emit(1)

    @Slot()
    def stop(self):
        if not self.session or self._state == "stopping":
            return
        self._state = "stopping"
        self._message = "正在完成处理并保存文稿"
        self.session.stop()
        self.stateChanged.emit()

    @Slot()
    def pause(self):
        if self.session and self._state in {"live", "files"}:
            self.session.set_paused(not self._paused)

    @Slot()
    def quit(self):
        self.quitting = True
        if self.session:
            self.stop()
            if self.window:
                self.window.hide()
        else:
            self.quitReady.emit()

    @Slot()
    def showOverlay(self):
        if self.panel.isVisible():
            self.panel.hide()
        else:
            if not self.panel.pos().x() and not self.panel.pos().y():
                self.resetOverlay()
            self.panel.show()
        self._overlay = self.panel.isVisible()
        self.stateChanged.emit()

    @Slot()
    def resetOverlay(self):
        screen = self.window.screen() if self.window else self.app.primaryScreen()
        self.panel.reset_position(self.options, screen)

    @Slot()
    def passInput(self):
        self._pass_input = not self._pass_input
        self.panel.set_pass_input(self._pass_input)
        self._message = "鼠标穿透已开启 · Ctrl+Shift+T 关闭" if self._pass_input else "鼠标穿透已关闭"
        self.stateChanged.emit()

    @Slot()
    def refresh(self):
        self._archive = self.archive.list([Path(self.options["transcript_dir"]), self.settings.legacy_records])
        self.archiveChanged.emit()

    @Slot(str)
    def search(self, query):
        terms = query.strip().casefold().split()
        matches = []
        if terms:
            for item in self._archive:
                try:
                    body = self.archive.read(item["key"])
                except (OSError, TypeError):
                    continue
                combined = (item["title"] + "\n" + body).casefold()
                if all(term in combined for term in terms):
                    line = next((s.strip("> #") for s in body.splitlines() if terms[0] in s.casefold()), "")
                    matches.append(item | {"snippet": line[:200]})
                if len(matches) == 100:
                    break
        self._search = matches
        self.searchChanged.emit()

    @Slot(str)
    def openRecord(self, key):
        item = next((row for row in self._archive if row["key"] == key), None)
        if not item:
            return
        try:
            body = self.archive.read(key)
        except (OSError, TypeError) as error:
            self._message = "无法打开文稿：" + str(error)
            self.stateChanged.emit()
            return
        self._detail = item | {"body": body}
        self.detailChanged.emit()
        self.jump.emit(5)

    @Slot()
    def exportRecord(self):
        if not self._detail:
            return
        destination, _ = QFileDialog.getSaveFileName(None, "导出文稿", "纸音文稿.md", "Markdown (*.md)")
        if destination:
            try:
                write_text_atomic(Path(destination), self._detail["body"])
                self._message = "已导出文稿"
            except OSError as error:
                self._message = "导出失败：" + str(error)
            self.stateChanged.emit()

    @Slot()
    def openFolder(self):
        directory = Path(self.options["transcript_dir"])
        try:
            directory.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory)))
        except OSError as error:
            self._message = "无法打开目录：" + str(error)
            self.stateChanged.emit()

    @Slot(str)
    def copy(self, text):
        QApplication.clipboard().setText(text)
        self._message = "已复制"
        self.stateChanged.emit()

    @Slot(str, result=str)
    def chooseFolder(self, value):
        current = Path(value)
        return QFileDialog.getExistingDirectory(None, "选择目录", str(current if current.is_dir() else current.parent))

    @Slot()
    def importConfig(self):
        current = str(self.settings.legacy_root or "")
        path, _ = QFileDialog.getOpenFileName(None, "导入旧版纸音设置", current, "JSON (*.json)")
        if not path:
            return
        try:
            self.settings.import_legacy(Path(path))
            self._message = "已导入旧版设置"
            self.applyOptions()
        except (OSError, TypeError, ValueError, AttributeError) as error:
            self._message = "导入失败：" + str(error)
        self.stateChanged.emit()

    def applyOptions(self):
        self.panel.configure(self.options)
        self._pass_input = self.options["click_through"]
        self.panel.set_pass_input(self._pass_input)
        self.optionsChanged.emit()
        self.refresh()

    @Slot("QVariantMap")
    def saveOptions(self, changes):
        try:
            self.settings.update(dict(changes))
            self._message = "设置已保存"
            self.applyOptions()
        except (OSError, ValueError) as error:
            self._message = "设置保存失败：" + str(error)
        self.stateChanged.emit()

    @Slot(result="QVariantList")
    def scanOutputs(self):
        try:
            return ["auto", *output_devices()]
        except (OSError, RuntimeError):
            return ["auto"]

    @Slot(str, str, str)
    def scanModels(self, provider, endpoint, key):
        import requests

        def work():
            try:
                with requests.Session() as client:
                    result = Remote(provider, endpoint, key, "", client).models()
                self.event.emit("notice", "可用模型 · " + ("、".join(result[:16]) if result else "无"))
                self.event.emit("models", result)
            except (requests.RequestException, ValueError, TypeError, KeyError):
                self.event.emit("notice", "检测失败，请检查服务地址、密钥和连接")
        Thread(target=work, daemon=True, name="zhiyin-provider-check").start()

    modelsReady = Signal("QVariantList")
    sessionFinished = Signal(str)

    @Slot(str, object)
    def receive(self, kind, data):
        if kind == "loading":
            if self._state != "stopping":
                self._message = data
        elif kind == "ready":
            self._source, self._compute = data["source"], data["compute"]
            if self._state != "stopping":
                self._state = "files" if data["file"] else "live"
                self.panel.set_caption("", "等待俄语声音")
                self._message = ""
                if not data["file"] and not self._overlay and self._captions.rowCount() == 0:
                    self.showOverlay()
        elif kind == "level":
            self._level = data
        elif kind == "latency":
            self._latency = data
        elif kind == "preview":
            self._latest = asdict(data) | {"partial": True}
            self.render_panel()
        elif kind == "caption":
            self._captions.publish(data)
            newest = self._captions.items[-1]
            if newest["number"] == data.number:
                self._latest = newest
                self.render_panel()
        elif kind in {"paused", "resumed"}:
            self._paused = kind == "paused"
            if self._paused:
                self.panel.title.setText("已暂停")
            elif self._latest["russian"]:
                self.render_panel()
            self._level = 0.0
            self.panel.set_paused(self._paused)
        elif kind == "error":
            self._message = data
            self.failed = True
        elif kind == "notice":
            self._message = data
            if "切换到 CPU" in data:
                self._compute = "cpu"
        elif kind == "models":
            self.modelsReady.emit(data)
        elif kind == "finished":
            if self._latest.get("partial"):
                self._latest = self._captions.items[-1] if self._captions.items else {"russian": "", "chinese": "本次同传已结束"}
                self.render_panel()
            self.panel.title.setText("同传结束 · 可回看")
            if not self._latest["russian"]:
                self.panel.set_caption("", self._message if self.failed else "本次同传已结束")
            self.session = None
            self._paused = False
            self._level = 0.0
            self._state = "idle"
            if not self.failed:
                self._message = ("文稿已保存 · " + Path(data).name) if data else "本次同传已结束"
            self.refresh()
            self.sessionFinished.emit(data)
            if self.quitting:
                self.quitReady.emit()
        self.stateChanged.emit()
