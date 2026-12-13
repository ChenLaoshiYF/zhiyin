"""Streaming neural VAD with hysteresis, preroll and sample-accurate offsets."""
from collections import deque
from dataclasses import dataclass

import numpy as np

from .audio import FRAME, RATE


@dataclass(frozen=True)
class Utterance:
    start: float
    end: float
    audio: np.ndarray


class SpeechDetector:
    def __init__(self):
        from faster_whisper.vad import get_vad_model

        self.session = get_vad_model().session
        self.reset()

    def reset(self):
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros_like(self.h)
        self.context = np.zeros(64, dtype=np.float32)

    def __call__(self, frame):
        samples = np.concatenate((self.context, frame))[None, :]
        score, self.h, self.c = self.session.run(
            None, {"input": samples, "h": self.h, "c": self.c},
        )
        self.context = frame[-64:].copy()
        return float(score.item())


class Segmenter:
    def __init__(self, detector):
        self.detector = detector
        self.position = 0
        self.buffer = np.empty(0, dtype=np.float32)
        self.pre = deque(maxlen=9)
        self.active = []
        self.probabilities = []
        self.onset = 0
        self.voiced = 0
        self.silent = 0
        self.begin = 0

    def reset(self):
        self.position += self.buffer.size
        self.buffer = np.empty(0, dtype=np.float32)
        self.pre.clear()
        self.active.clear()
        self.probabilities.clear()
        self.onset = self.voiced = self.silent = 0
        self.detector.reset()

    def skip(self, samples):
        self.position += samples

    def feed(self, pcm):
        samples = np.concatenate((self.buffer, pcm))
        complete = samples.size - samples.size % FRAME
        self.buffer = samples[complete:].copy()
        for start in range(0, complete, FRAME):
            frame = samples[start:start + FRAME].copy()
            self.position += FRAME
            score = self.detector(frame)
            if not self.active:
                self.pre.append(frame)
                self.onset = self.onset + 1 if score >= 0.55 else 0
                if self.onset == 3:
                    self.active = list(self.pre)
                    self.probabilities = [0.0] * (len(self.active) - self.onset) + [score] * self.onset
                    self.begin = self.position - len(self.active) * FRAME
                    self.voiced = self.onset
                    self.pre.clear()
                continue
            self.active.append(frame)
            self.probabilities.append(score)
            if score >= 0.35:
                self.voiced += 1
                self.silent = 0
            else:
                self.silent += 1
            if self.silent >= 12 or (len(self.active) >= 118 and self.silent >= 7):
                segment = self.flush()
                if segment is not None:
                    yield segment
            elif len(self.active) >= 350:
                yield self.split()

    def split(self):
        # Prefer the center of a brief dip in speech near the maximum duration.
        scores = np.asarray(self.probabilities, dtype=np.float32)
        smoothed = np.convolve(scores, np.full(5, 0.2, dtype=np.float32), mode="same")
        candidates = np.arange(285, len(scores) - 6)
        cut = int(candidates[np.argmin(smoothed[candidates] + (len(scores) - candidates) * 0.002)])
        samples = np.concatenate(self.active[:cut])
        boundary = self.begin + samples.size
        result = Utterance(self.begin / RATE, boundary / RATE, samples)
        self.active = self.active[cut:]
        self.probabilities = self.probabilities[cut:]
        self.begin = boundary
        self.voiced = sum(score >= 0.35 for score in self.probabilities)
        return result

    def finish(self):
        if self.buffer.size and self.active:
            tail = self.buffer
            self.buffer = np.empty(0, dtype=np.float32)
            self.active.append(tail)
            self.position += tail.size
        return self.flush()

    def flush(self):
        result = None
        if self.active and self.voiced >= 5:
            trim = max(0, self.silent - 4)
            frames = self.active[:-trim] if trim else self.active
            samples = np.concatenate(frames)
            result = Utterance(self.begin / RATE, (self.begin + samples.size) / RATE, samples)
        self.active = []
        self.probabilities = []
        self.pre.clear()
        self.onset = self.voiced = self.silent = 0
        return result
