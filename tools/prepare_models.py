"""Convert the installed NLLB checkpoint and prepare a portable model directory."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from ctranslate2.converters import TransformersConverter


def main():
    parser = argparse.ArgumentParser(description="准备纸音离线模型目录")
    parser.add_argument("--legacy", type=Path, help="旧版纸音 models 目录")
    parser.add_argument("--destination", type=Path, default=Path("models"))
    args = parser.parse_args()
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    whisper_name = "faster-whisper-large-v3-turbo"
    nllb_name = "nllb-200-distilled-600M"
    nllb = str(args.legacy / nllb_name) if args.legacy else "facebook/" + nllb_name
    whisper = destination / whisper_name
    translation = destination / "nllb-200-int8"
    if not (whisper / "model.bin").is_file():
        if args.legacy:
            shutil.copytree(args.legacy / whisper_name, whisper, dirs_exist_ok=True)
        else:
            from huggingface_hub import snapshot_download

            snapshot_download(
                "mobiuslabsgmbh/faster-whisper-large-v3-turbo", local_dir=whisper,
                allow_patterns=["*.json", "model.bin"],
            )
    if not (translation / "model.bin").is_file():
        with TemporaryDirectory(dir=destination) as temporary:
            staging = Path(temporary) / translation.name
            converter = TransformersConverter(nllb, copy_files=["tokenizer.json"])
            converter.convert(str(staging), quantization="int8")
            staging.replace(translation)
    print(f"模型已准备好：{destination}")


if __name__ == "__main__":
    main()
