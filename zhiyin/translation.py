"""Translation selection and deterministic glossary post-processing."""
import hashlib
import re
import secrets
from urllib.parse import urlsplit

import requests

from .inference import LocalTranslation, numbers
from collections import deque

PROMPT = "你是俄语同传译员。把输入翻译成自然、简洁的简体中文，保留数字、单位和人名。只输出译文。"
HAN = re.compile(r"[\u3400-\u9fff]")


def glossary_pairs(value):
    pairs = {}
    for line in value.splitlines():
        original, sep, translated = line.partition("=")
        if sep and original.strip() and translated.strip():
            pairs[original.strip()] = translated.strip()
    return pairs


def parse_endpoint(provider, endpoint):
    base = (endpoint or ("http://127.0.0.1:11434" if provider == "ollama"
                         else "https://api.deepseek.com/v1")).strip().rstrip("/")
    url = urlsplit(base)
    if url.scheme not in {"http", "https"} or not url.netloc or url.username or url.password:
        raise ValueError("请输入有效的 API 服务地址")
    if url.query or url.fragment:
        raise ValueError("API 地址应为服务根地址")
    if provider == "ollama":
        return base.removesuffix("/api").removesuffix("/v1")
    return base.removesuffix("/chat/completions")


class Remote:
    def __init__(self, provider, endpoint, key, model, client):
        self.provider = provider
        self.base = parse_endpoint(provider, endpoint)
        self.model = model.strip()
        self.client = client
        self.headers = {"Authorization": f"Bearer {key}"} if key.strip() else {}

    def models(self):
        route = "/api/tags" if self.provider == "ollama" else "/models"
        response = self.client.get(self.base + route, headers=self.headers, timeout=(3, 7))
        response.raise_for_status()
        payload = response.json()
        key = "models" if self.provider == "ollama" else "data"
        field = "name" if self.provider == "ollama" else "id"
        return sorted(item[field] for item in payload.get(key, []) if item.get(field))

    def translate(self, text, system, draft="", timeout=12):
        if not self.model:
            raise ValueError("请先填写翻译模型名称")
        user = text if not draft else f"俄语原文：{text}\n初译：{draft}\n请校正初译，保留原句意思。"
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        ollama = self.provider == "ollama"
        payload = {"model": self.model, "messages": messages, "stream": False}
        if ollama:
            payload["options"] = {"temperature": 0.1, "num_predict": 256}
        else:
            payload.update(max_tokens=512, temperature=0.1)
        route = "/api/chat" if ollama else "/chat/completions"
        response = self.client.post(
            self.base + route, headers=self.headers, json=payload, timeout=(3, timeout),
        )
        response.raise_for_status()
        obj = response.json()
        if ollama:
            return str(obj["message"]["content"]).strip()
        return str(obj["choices"][0]["message"]["content"]).strip()


class Translation:
    def __init__(self, settings):
        self.settings = settings
        self.client = requests.Session()
        self.mode = settings["backend"]
        self.glossary = glossary_pairs(settings["glossary"])
        self.context = deque(maxlen=3)
        self.local = None
        self.remote = None
        self.refiner = None
        if self.mode in {"local", "hybrid"}:
            self.local = LocalTranslation(settings["mt_model"], settings.get("mt_device", "cpu"))
        if self.mode in {"hybrid", "cloud"}:
            self.remote = Remote(
                settings["provider"], settings["endpoint"], settings["api_key"], settings["model"],
                self.client,
            )
            if not self.remote.model:
                raise ValueError("请在设置中填写翻译模型名称")
        if self.mode == "local" and settings["refiner"].strip():
            self.refiner = Remote("ollama", "", "", settings["refiner"], self.client)
        if self.mode == "fast" and settings["fast_provider"] == "baidu":
            if not settings["baidu_appid"] or not settings["baidu_secret"]:
                raise ValueError("请在设置中填写百度翻译 App ID 和密钥")

    def close(self):
        self.client.close()

    def prompt(self, text):
        selected = [
            f"{ru}={zh}" for ru, zh in self.glossary.items() if ru.casefold() in text.casefold()
        ]
        context = "\n".join(self.context)
        return (PROMPT + (" 优先使用术语 " + "，".join(selected[:24]) if selected else "")
                + ("\n前文仅供消歧，勿重复翻译\n" + context if context else ""))

    def fast(self, text):
        settings = self.settings
        if settings["fast_provider"] == "baidu":
            appid = settings["baidu_appid"]
            salt = str(secrets.randbelow(1_000_000_000))
            sign = hashlib.md5((appid + text + salt + settings["baidu_secret"]).encode()).hexdigest()
            response = self.client.post(
                "https://fanyi-api.baidu.com/api/trans/vip/translate",
                data={"q": text, "from": "ru", "to": "zh", "appid": appid, "salt": salt, "sign": sign},
                timeout=(3, 8),
            )
            response.raise_for_status()
            value = response.json()
            if "error_code" in value:
                raise ValueError("百度翻译返回错误 " + str(value["error_code"]))
            return "".join(item["dst"] for item in value["trans_result"])

        # MyMemory accepts at most 500 UTF-8 bytes per request.
        parts, part = [], ""
        for word in re.findall(r"\S+\s*", text):
            if len(word.encode()) > 480:
                raise ValueError("在线词典收到过长的单词")
            if len((part + word).encode()) > 480:
                parts.append(part.strip())
                part = ""
            part += word
        if part.strip():
            parts.append(part.strip())
        translations = []
        for phrase in parts:
            response = self.client.get(
                "https://api.mymemory.translated.net/get",
                params={"q": phrase, "langpair": "ru|zh-CN"}, timeout=(3, 8),
            )
            response.raise_for_status()
            value = response.json()
            if str(value.get("responseStatus")) != "200":
                raise ValueError("在线词典服务暂时无法翻译")
            translations.append(value["responseData"]["translatedText"])
        return "".join(translations)

    def apply_terms(self, source, text):
        if re.search(r"определител\w*\s+матриц", source, re.I):
            text = re.sub(r"(?:标识符|决定因素|行列值|决定器|判别式|确定量)", "行列式", text)
        if re.search(r"прочита\w*.*\bтекст\b", source, re.I):
            text = text.replace("这句话", "这篇课文")
        if re.search(r"углов\s+треугольник", source, re.I):
            text = text.replace("三角形的角度总和", "三角形的内角和")
        replacements = {
            r"закон\w*\s+ома\b": (r"(?:奥姆|奥摩|欧母|欧姆)(?:的)?(?:定律|法则|法律)", "欧姆定律"),
            r"сил[ауые]\s+тока\b": (r"电流(?:的)?强度", "电流"),
            r"последовательн\w*\s+(?:соедин|резистор)": (r"顺序连接|连续连接|序列连接", "串联"),
            r"параллельн\w*\s+(?:соедин|ветв)": (r"平行连接|并行连接|平行相连", "并联"),
        }
        for condition, (replace, term) in replacements.items():
            if re.search(condition, source, re.I):
                text = re.sub(replace, term, text)
        electrical = re.search(r"\b(?:ток\w*|ом[ауе]?|резистор\w*|электр\w*|вольт\w*|проводник\w*)\b", source, re.I)
        if electrical and re.search(r"сопротивлен\w*", source, re.I):
            text = text.replace("阻力", "电阻")
            if "площади сечения" in source:
                text = text.replace("截面。", "横截面积。")
        if electrical and re.search(r"напряжени\w*", source, re.I):
            text = text.replace("压力", "电压")
        if electrical and re.search(r"напряжени\w*.{0,40}дел[еёи]\w*.{0,24}сопротивлен", source, re.I):
            text = re.sub(r"电压(?:分为|分成|除以)电阻", "电压除以电阻", text)
        for original, chinese in self.glossary.items():
            if original.casefold() == source.strip(" .?!").casefold():
                return chinese
            text = re.sub(re.escape(original), lambda _: chinese, text, flags=re.I)
        text = re.sub(r"(?<=[\u3400-\u9fff]),", "，", text.strip())
        text = re.sub(r"(?<=[\u3400-\u9fff])\.(?=\s|[\u3400-\u9fff]|$)", "。", text)
        return text

    def first_pass(self, text):
        if self.local:
            normalized = re.sub(r"(?<![\d.,])\b(\d+)\s+(тысяч\w*|миллион\w*)\b",
                                lambda m: str(int(m[1]) * (1000 if m[2].lower().startswith("тысяч") else 1000000)),
                                text, flags=re.I)
            result = self.local.translate(normalized)
            if normalized != text and len(numbers(normalized)) == 1 and len(numbers(result)) == 1:
                result = re.sub(r"\d+(?:\.\d+)?[万亿]?", next(iter(numbers(normalized))), result, count=1)
        elif self.remote:
            result = self.remote.translate(text, self.prompt(text))
        else:
            result = self.fast(text)
        return self.apply_terms(text, result) if HAN.search(result) else ""

    def refine(self, text, draft):
        service = self.remote if self.mode == "hybrid" else self.refiner
        if not service or not draft:
            return ""
        result = service.translate(text, self.prompt(text), draft=draft, timeout=6)
        if numbers(text) and numbers(result) != numbers(text):
            return ""
        return self.apply_terms(text, result) if HAN.search(result) else ""
