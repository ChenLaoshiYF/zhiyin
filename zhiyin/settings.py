"""Versioned settings and read-only import of 0.1.x preferences."""
import json
import os
from copy import deepcopy
from pathlib import Path

DEFAULTS = {
    "asr_model": "",
    "mt_model": "",
    "device": "auto",
    "output_device": "auto",
    "backend": "local",
    "endpoint": "",
    "provider": "openai",
    "api_key": "",
    "model": "",
    "fast_provider": "mymemory",
    "baidu_appid": "",
    "baidu_secret": "",
    "refiner": "",
    "glossary": "",
    "save": True,
    "transcript_dir": "",
    "source_font": 19,
    "target_font": 22,
    "opacity": 0.91,
    "width": 720,
    "click_through": False,
}
MODELS = {"asr_model": "faster-whisper-large-v3-turbo", "mt_model": "nllb-200-int8"}


def data_directory():
    given = os.environ.get("ZHIYIN_DATA_DIR")
    return Path(given) if given else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Zhiyin2"


def read_object(path):
    result = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(result, dict):
        raise ValueError("配置文件必须包含 JSON 对象")
    return result


def write_text_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


class Settings:
    def __init__(self, directory, app_directory):
        self.directory = directory
        self.path = directory / "settings.json"
        self.values = deepcopy(DEFAULTS)
        self.legacy_records = None
        self.notice = ""
        self.roots = [app_directory / "models"]
        links = app_directory / "model-locations.json"
        if links.is_file():
            try:
                self.roots.extend(Path(value) for value in read_object(links).get("roots", []))
            except (OSError, TypeError, ValueError):
                self.notice = "模型位置文件无法读取，可在设置中选取模型。"
        legacy_root = os.environ.get("ZHIYIN_LEGACY_DIR")
        local = Path(os.environ.get("USERPROFILE", Path.home()))
        candidates = [
            Path(legacy_root) if legacy_root else app_directory,
            local / "Desktop" / "QingOH-WorkSpace" / "projects" / "俄汉同传",
        ]
        self.legacy_root = next((path for path in candidates if (path / "config.json").is_file()), None)
        if self.legacy_root:
            self.roots.append(self.legacy_root / "models")
            self.legacy_records = self.legacy_root / "文稿"
        if self.path.is_file():
            try:
                stored = read_object(self.path)
                for key, default in DEFAULTS.items():
                    value = stored.get(key, default)
                    if type(value) is type(default) or (
                        key == "opacity" and type(value) is int
                    ):
                        self.values[key] = value
            except (OSError, ValueError):
                self.notice = "设置文件无法读取，已使用默认值。"
        self.values["opacity"] = min(1.0, max(0.5, self.values["opacity"]))
        self.values["width"] = min(1600, max(420, self.values["width"]))
        for key in ("source_font", "target_font"):
            self.values[key] = min(48, max(12, self.values[key]))

    def default_model(self, key):
        relative = MODELS[key]
        for root in self.roots:
            candidate = root / relative
            if (candidate / "model.bin").is_file():
                return str(candidate)
        return str(self.roots[0] / relative)

    def snapshot(self):
        values = dict(self.values)
        for key in MODELS:
            values[key] = values[key] or self.default_model(key)
        values["transcript_dir"] = values["transcript_dir"] or str(self.directory / "文稿")
        return values

    def update(self, new_values):
        verified = {key: value for key, value in new_values.items() if key in DEFAULTS}
        values = self.values | verified
        write_text_atomic(self.path, json.dumps(values, ensure_ascii=False, indent=2) + "\n")
        self.values = values

    def import_legacy(self, file=None):
        root = self.legacy_root
        if file is None:
            if root is None:
                raise ValueError("请选择旧版纸音的 config.json")
            file = root / "config.json"
        obj = read_object(file)
        asr = obj.get("asr") or {}
        translation = obj.get("translate") or {}
        ui = obj.get("ui") or {}
        audio = obj.get("audio") or {}
        cloud = translation.get("cloud") or {}
        fast = translation.get("fast") or {}
        glossary = obj.get("glossary") or {}
        model = file.parent / asr.get("model", "models/faster-whisper-large-v3-turbo")
        transcript = file.parent / (obj.get("transcript_dir") or "文稿")
        backend = translation.get("backend", "local")
        provider = "ollama" if cloud.get("provider") == "ollama" else "openai"
        patch = {
            "backend": backend if backend in {"local", "hybrid", "cloud", "fast"} else "local",
            "device": asr.get("device", "auto"),
            "output_device": audio.get("loopback_device", "auto"),
            "provider": provider,
            "endpoint": cloud.get("base_url", ""),
            "api_key": cloud.get("api_key", ""),
            "model": cloud.get("model", ""),
            "fast_provider": fast.get("provider", "mymemory"),
            "baidu_appid": fast.get("appid", ""),
            "baidu_secret": fast.get("secret", ""),
            "glossary": "\n".join(f"{ru}={zh}" for ru, zh in glossary.items()),
            "save": bool(obj.get("save_transcript", True)),
            "transcript_dir": str(transcript),
            "source_font": min(48, max(12, int(ui.get("font_size", 19)))),
            "target_font": min(48, max(12, int(ui.get("font_size_zh", 22)))),
            "opacity": min(1.0, max(0.5, float(ui.get("opacity", 0.91)))),
            "width": min(1600, max(420, int(ui.get("width", 720)))),
            "click_through": bool(ui.get("click_through", False)),
            "refiner": translation.get("local_refiner_model", ""),
        }
        if (model / "model.bin").is_file():
            patch["asr_model"] = str(model)
        self.update(patch)
        self.legacy_records = transcript
