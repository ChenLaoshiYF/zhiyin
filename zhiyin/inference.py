"""Local inference adapters. Model execution is owned by the engine workers."""
from pathlib import Path
import os
import re
from collections import Counter


def prepare_cuda():
    """Use installed CUDA 12 libraries for this process only."""
    if os.name != "nt":
        return
    local = Path(os.environ["LOCALAPPDATA"]) / "Programs"
    candidates = [local / "Ollama/lib/ollama/cuda_v12"]
    candidates.extend((local / "Python").glob("Python*/Lib/site-packages/torch/lib"))
    paths = os.environ["PATH"].split(os.pathsep)
    for path in candidates:
        if path.is_dir() and str(path) not in paths:
            paths.append(str(path))
    os.environ["PATH"] = os.pathsep.join(paths)


def threads():
    return min(6, max(2, (os.cpu_count() or 4) // 2))


def validate_model(directory, required):
    root = Path(directory)
    if not all((root / name).is_file() for name in required):
        raise FileNotFoundError(f"模型文件不完整：{root}")
    return root


class Recognizer:
    def __init__(self, directory, device, notice, glossary=""):
        if device != "cpu":
            prepare_cuda()
        from faster_whisper import WhisperModel

        root = validate_model(directory, ("model.bin", "tokenizer.json"))
        self.notice = notice
        self.hints = ", ".join(line.partition("=")[0] for line in glossary.splitlines() if "=" in line)[:240]
        self.open_model = WhisperModel
        self.directory = str(root)
        self.auto = device == "auto"
        self.device = "cpu" if device == "cpu" else "cuda"
        try:
            self.model = self.load(self.device)
        except (OSError, RuntimeError, ValueError):
            if not self.auto or self.device == "cpu":
                raise
            self.fallback()

    def load(self, device):
        return self.open_model(
            self.directory, device=device, compute_type="int8" if device == "cpu" else "float16",
            cpu_threads=threads(), local_files_only=True,
        )

    def fallback(self):
        self.notice("显卡推理不可用，正在切换到 CPU")
        self.model = self.load("cpu")
        self.device = "cpu"

    def recognize(self, audio, preview=False):
        def decode():
            segments, _ = self.model.transcribe(
                audio, language="ru", beam_size=1 if preview else 3, temperature=0.0, vad_filter=False,
                condition_on_previous_text=False, no_speech_threshold=0.55,
                log_prob_threshold=-1.0, compression_ratio_threshold=2.2,
                hotwords=self.hints or None, word_timestamps=False,
            )
            return " ".join(s.text.strip() for s in segments if s.text.strip())

        try:
            text = decode()
        except (OSError, RuntimeError):
            if self.device != "cuda" or not self.auto:
                raise
            self.fallback()
            text = decode()
        return text if re.search(r"[а-яё]", text, re.I) else ""


def numbers(text):
    return Counter(re.findall(r"\d+(?:[.,]\d+)?", text.replace(",", ".")))


class LocalTranslation:
    def __init__(self, directory, device="cpu"):
        from ctranslate2 import Translator
        from tokenizers import Tokenizer

        root = validate_model(directory, ("model.bin", "tokenizer.json", "shared_vocabulary.json"))
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.root = str(root)
        self.device = device
        try:
            self.engine = Translator(self.root, device=device,
                                     compute_type="float16" if device == "cuda" else "int8",
                                     intra_threads=threads())
        except (RuntimeError, ValueError):
            if device == "cpu":
                raise
            self.cpu()

    def cpu(self):
        from ctranslate2 import Translator
        self.engine = Translator(self.root, device="cpu", compute_type="int8", intra_threads=threads())
        self.device = "cpu"

    def translate(self, text):
        sentences = re.split(r"(?<=[!?…])\s+|(?<=\.)\s+(?=[А-ЯЁ])", text)
        source = [
            ["rus_Cyrl", *self.tokenizer.encode(sentence, add_special_tokens=False).tokens, "</s>"]
            for sentence in sentences if sentence.strip()
        ]
        try:
            results = self.engine.translate_batch(
                source, target_prefix=[["zho_Hans"]] * len(source), beam_size=4,
                num_hypotheses=4, return_scores=True, repetition_penalty=1.04,
                max_input_length=256, max_decoding_length=192,
            )
        except RuntimeError:
            if self.device == "cpu":
                raise
            self.cpu()
            return self.translate(text)
        decoded = []
        for sentence, item in zip(sentences, results):
            expected = numbers(sentence)
            candidates = []
            for hypothesis, score in zip(item.hypotheses, item.scores):
                ids = [self.tokenizer.token_to_id(token) for token in hypothesis[1:]]
                value = self.tokenizer.decode([i for i in ids if i is not None])
                actual = numbers(value)
                score -= 0.65 * sum((expected - actual).values())
                score -= 0.35 * sum((actual - expected).values())
                if not re.search(r"[\u3400-\u9fff]", value):
                    score -= 2
                candidates.append((score, value))
            decoded.append(max(candidates)[1])
        return "".join(decoded).strip()
