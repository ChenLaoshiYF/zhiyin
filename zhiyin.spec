from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

base = Path(SPECPATH)
data = [
    (str(base / "zhiyin" / "qml"), "zhiyin/qml"),
    (str(base / "zhiyin" / "assets"), "zhiyin/assets"),
] + collect_data_files("faster_whisper", includes=["assets/*.onnx"])

analysis = Analysis(
    ["main.py"],
    pathex=[str(base)],
    datas=data,
    hiddenimports=["PySide6.QtQuick", "PySide6.QtSvg", "pyaudiowpatch"],
    excludes=[
        "torch", "torchvision", "tensorflow", "transformers", "PyQt5", "PyQt6", "matplotlib",
        "scipy", "pandas", "PIL", "IPython", "onnx", "tkinter", "playwright", "sympy",
        "pytest", "jedi", "numba", "cv2",
    ],
)
packed = PYZ(analysis.pure)
program = EXE(
    packed, analysis.scripts, [],
    exclude_binaries=True, name="纸音", console=False, upx=False,
    icon=str(base / "zhiyin" / "assets" / "logo.ico"),
)
distribution = COLLECT(
    program, analysis.binaries, analysis.datas,
    upx=False, name="纸音 2.1 Windows",
)
