"""Session orchestration. Recognition and translation use independent bounded workers."""
from dataclasses import dataclass, replace
import logging
import time
import numpy as np
from pathlib import Path
from queue import Empty, Full, Queue
import sqlite3
from threading import Event, Lock, Thread

import requests

from .audio import file_audio, live_audio
from .inference import Recognizer
from .segmentation import Segmenter, SpeechDetector, Utterance
from .translation import Translation

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Caption:
    number: int
    start: float
    end: float
    russian: str
    chinese: str = ""
    received: float = 0.0


class Session:
    def __init__(self, settings, emitter, archive, file=None, realtime=False):
        self.settings = settings
        self.emitter = emitter
        self.archive = archive
        self.file = Path(file) if file else None
        self.realtime = realtime
        self.closed = Event()
        self.abort = Event()
        self.lock = Lock()
        self.paused = False
        self.file_gate = Event()
        self.file_gate.set()
        self.generation = 0
        self.sequence = 0
        self.record_id = None
        self.asr_queue = Queue(maxsize=12)
        self.mt_queue = Queue(maxsize=18)
        self.thread = Thread(target=self.run, name="zhiyin-session", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self, *, immediate=False):
        if immediate:
            self.abort.set()
        self.closed.set()
        self.file_gate.set()

    def set_paused(self, paused):
        with self.lock:
            self.paused = paused
            if self.file:
                if paused:
                    self.file_gate.clear()
                else:
                    self.file_gate.set()
            else:
                self.generation += 1
        self.emitter("paused" if paused else "resumed", "")

    def valid(self, generation):
        with self.lock:
            return self.current(generation)

    def current(self, generation):
        return generation == self.generation and (self.file or not self.paused) and not self.abort.is_set()

    def enqueue(self, queue, item):
        if self.file:
            while not self.abort.is_set():
                try:
                    queue.put(item, timeout=0.15)
                    return
                except Full:
                    if not self.valid(item[0]):
                        return
            return
        try:
            queue.put_nowait(item)
        except Full:
            try:
                skipped = queue.get_nowait()
            except Empty:
                skipped = None
            if skipped is not None and isinstance(skipped[1], Caption):
                self.emitter("caption", replace(skipped[1], chinese="（翻译队列繁忙）"))
            queue.put_nowait(item)
            self.emitter("notice", "处理速度跟不上音频，已跳过较早的片段")

    def run(self):
        self.emitter("loading", "正在加载语音识别与翻译模型")
        workers = []
        translator = None
        failure = None
        location = None
        try:
            segmenter = Segmenter(SpeechDetector())
            recognizer = Recognizer(
                self.settings["asr_model"], self.settings["device"],
                lambda text: self.emitter("notice", text),
                self.settings["glossary"],
            )
            if self.closed.is_set():
                return
            if recognizer.device == "cuda":
                recognizer.recognize(np.zeros(8000, dtype=np.float32), preview=True)
            translator = Translation(self.settings | {"mt_device": recognizer.device})
            if translator.local and recognizer.device == "cuda":
                translator.local.translate("Добрый день.")
            if self.closed.is_set():
                return
            workers = [
                Thread(target=self.worker, args=(self.recognize, recognizer), name="zhiyin-asr"),
                Thread(target=self.worker, args=(self.translate, translator), name="zhiyin-mt"),
            ]
            for worker in workers:
                worker.start()
            self.consume_audio(segmenter, recognizer.device)
        except Exception as error:
            LOG.exception("Session failed")
            failure = str(error) or type(error).__name__
        finally:
            if workers:
                for queue, worker in zip((self.asr_queue, self.mt_queue), workers):
                    while worker.is_alive():
                        try:
                            queue.put(None, timeout=0.15)
                            break
                        except Full:
                            continue
                    if worker.ident is not None:
                        worker.join()
            if translator:
                translator.close()
            if self.record_id:
                try:
                    location = self.archive.finish(self.record_id)
                except (OSError, ValueError, sqlite3.Error):
                    LOG.exception("Markdown export failed")
                    self.emitter("notice", "文稿保存在历史记录中，导出 Markdown 失败")
            if failure:
                self.emitter("error", failure)
            self.emitter("finished", str(location or ""))

    def worker(self, operation, adapter):
        try:
            operation(adapter)
        except Exception:
            LOG.exception("Engine worker failed")
            self.emitter("error", "处理线程遇到错误，详见本地日志")
            self.stop(immediate=True)

    def consume_audio(self, segmenter, compute):
        def ready(source):
            if self.settings["save"] and self.record_id is None:
                self.record_id = self.archive.start(source, self.settings["transcript_dir"])
            self.emitter("ready", {"source": source, "compute": compute, "file": bool(self.file)})

        if self.file:
            source = file_audio(self.file, self.closed, ready, self.realtime)
        else:
            def gap():
                self.emitter("notice", "音频采集短暂中断，已继续监听")
            def reconnected():
                self.emitter("notice", "输出设备已断开，正在重新连接")
            source = live_audio(self.settings["output_device"], self.closed, ready, gap, reconnected)

        generation = -1
        elapsed = 0
        preview_at = 0
        try:
            for pcm in source:
                if self.file:
                    self.file_gate.wait()
                    if self.closed.is_set():
                        break
                with self.lock:
                    active_generation, paused = self.generation, self.paused
                if generation != active_generation or pcm is None:
                    segmenter.reset()
                    generation = active_generation
                if pcm is None:
                    continue
                if paused and not self.file:
                    segmenter.skip(pcm.size)
                    continue
                elapsed += pcm.size
                if elapsed >= 1600:
                    self.emitter("level", min(1.0, float(abs(pcm).max(initial=0)) * 2.3))
                    elapsed = 0
                for segment in segmenter.feed(pcm):
                    self.enqueue(self.asr_queue, (generation, segment, time.monotonic(), False))
                if (not self.file and compute == "cuda" and len(segmenter.active) >= 55
                        and segmenter.position >= preview_at and self.asr_queue.empty()
                        and not segmenter.silent):
                    preview_at = segmenter.position + 24000
                    audio = np.concatenate(segmenter.active)
                    partial = Utterance(segmenter.begin / 16000, segmenter.position / 16000, audio)
                    self.enqueue(self.asr_queue, (generation, partial, time.monotonic(), True))
            if self.valid(generation):
                tail = segmenter.finish()
                if tail:
                    self.enqueue(self.asr_queue, (generation, tail, time.monotonic(), False))
        finally:
            source.close()

    def recognize(self, recognizer):
        while (item := self.asr_queue.get()) is not None:
            generation, segment, received, partial = item
            if not self.valid(generation):
                continue
            try:
                text = recognizer.recognize(segment.audio, preview=partial)
            except (OSError, RuntimeError, ValueError) as error:
                LOG.exception("Recognition failed")
                self.emitter("error", f"语音识别失败：{error}")
                self.stop(immediate=True)
                return
            with self.lock:
                accepted = self.current(generation)
                if not text or not accepted:
                    continue
                caption = Caption(self.sequence + 1, segment.start, segment.end, text, received=received)
                if not partial:
                    self.sequence += 1
                    self.publish(caption)
            if not partial or (self.mt_queue.empty() and self.settings["backend"] in {"local", "hybrid"}):
                self.enqueue(self.mt_queue, (generation, caption, partial))

    def publish(self, caption):
        if self.record_id:
            self.archive.save(self.record_id, caption)
        self.emitter("caption", caption)

    def translate(self, translator):
        while (item := self.mt_queue.get()) is not None:
            generation, caption, partial = item
            if not self.valid(generation):
                continue
            try:
                draft = translator.first_pass(caption.russian)
            except (requests.RequestException, ValueError, RuntimeError, KeyError, IndexError):
                LOG.warning("Translation request failed")
                self.emitter("notice", "这一句翻译失败，已保留俄语原文")
                draft = ""
            with self.lock:
                if not self.current(generation):
                    continue
                value = replace(caption, chinese=draft or "（暂无译文）")
                if partial:
                    if caption.number > self.sequence and draft:
                        self.emitter("preview", value)
                    continue
                self.publish(value)
                self.emitter("latency", round((time.monotonic() - caption.received) * 1000))
            try:
                refined = translator.refine(caption.russian, draft)
            except (requests.RequestException, ValueError, RuntimeError, KeyError, IndexError):
                LOG.warning("Optional refinement unavailable")
                refined = ""
            if refined and refined != draft:
                with self.lock:
                    if self.current(generation):
                        self.publish(replace(caption, chinese=refined))
            translator.context.append(caption.russian + " → " + (refined or draft))
