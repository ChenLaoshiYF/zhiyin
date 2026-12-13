# 纸音 2.1 · Windows 俄汉同传

纸音是 Windows 上的俄汉听译软件。它可以监听系统播放的声音，也可以打开音视频文件。双语字幕支持悬浮显示，同传文稿可以在本机搜索并导出为 Markdown。

[下载 Windows x64 版](https://github.com/ChenLaoshiYF/zhiyin/releases/latest) · [词汐](https://github.com/ChenLaoshiYF/Slovo)

## 2.1 的变化

- 识别和离线翻译可共用 NVIDIA GPU。程序会查找本机 Ollama 的 CUDA 12 目录和 Python 环境中的 cuDNN。自动模式遇到不兼容的显卡环境时切回 CPU。
- 实时监听在 GPU 可用时先给出可修订的短段预览。预览只在本地翻译和混合模式显示。确认后的句子进入文稿。
- 离线翻译对四个候选结果按模型分数和数字一致性排序。术语表可给识别提供提示。API 精译可参考前面三句，并对数字变化做检查。
- 悬浮窗上方左右箭头回看前后句，波形键返回实时位置。主窗口关闭时可选保留字幕、全部退出或取消。保留字幕后，从系统托盘重新打开纸音。
- 本地设置可能包含明文 API 密钥。启用远程翻译会将原文和相关上下文发送给选定服务。默认使用离线翻译。

## 使用

1. 双击 Windows 应用目录中的 `纸音.exe`。保留同目录的 `_internal` 文件夹。
2. 点击「同传 → 开始同传」，状态显示输出设备后播放俄语音频。处理本地音视频可用「打开音频」。
3. 在「字幕」中查看本轮历史。悬浮字幕支持拖动、缩放、暂停、复位和鼠标穿透。用 `Ctrl+Shift+T` 切换穿透。
4. 在「文稿」中打开记录，在「搜索」中输入俄语原文或中文译文，在「我的」中调整设置。

「我的 → 导入旧版设置」可以从旧 `config.json` 读取设备、翻译方式、术语、字幕样式和自定义文稿目录。2.1 的设置和 SQLite 索引存放在 `%LOCALAPPDATA%\Zhiyin2`。

## 运行和构建

需要 64 位 Windows、Python 3.12 或更新版本。Windows 压缩包包含应用运行环境，模型权重和 NVIDIA 运行库需要另行准备。首次使用请按下方说明准备模型。

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py
.\.venv\Scripts\python -m pip install pyinstaller
.\.venv\Scripts\python -m PyInstaller zhiyin.spec
```

换机后，把识别权重放入 `models/faster-whisper-large-v3-turbo`，把 CTranslate2 INT8 翻译权重放入 `models/nllb-200-int8`，或者在「我的」里选这两处目录。在源码目录下，可在独立的模型准备环境安装 `ctranslate2 transformers torch`，运行 `python tools/prepare_models.py --legacy "旧版的 models 目录"`。省略 `--legacy` 会从 Hugging Face 下载模型。选择 CUDA 推理时，系统还须有与 CTranslate2 构建匹配的 NVIDIA 运行库。

## 实现

- Windows WASAPI Loopback 和文件转码共用 16 kHz PCM 通道。Silero 对 32 ms 帧做语音检测，在近静音处切分连续讲话，并保留语音前的短缓冲。
- 采集、识别和翻译独立运行。字幕先展示俄语原文，译文按句更新同一条字幕。暂停系统采集时丢弃尚未发布的旧段落，结束时完成已入队段落。
- ASR 继续使用可兼容旧权重的 Whisper Large-v3 Turbo。NLLB 600M 权重转换为 CTranslate2 INT8，翻译运行时无需 PyTorch。选用本机 Ollama 或远程 API 精译时，先展示离线初译，再更新译文。
- SQLite 按句写入，结束时生成带时间戳的 Markdown 文件。应用下次启动时会尝试补导出上次未完成的文稿。
- 桌面工作区使用 Qt Quick，采用侧栏、风景主卡和居中双语字幕。新 Logo 为纸页折角和声音波形。照片署名及许可见 `zhiyin/assets/photography.json`。

接口参考可查 [PyAudioWPatch 的 WASAPI 示例](https://github.com/s0d3s/PyAudioWPatch/blob/master/examples/pawp_record_wasapi_loopback.py) 和 [CTranslate2 的 NLLB 指南](https://opennmt.net/CTranslate2/guides/transformers#nllb)。

## 延迟和译文检查

在 RTX 5070 Laptop 上，以相同的 12 条俄语合成短句依次运行两个版本。排除第一条冷启动，旧版 CPU 识别加离线翻译的中位耗时为 12 611 ms，新版 GPU 为 377 ms。新版识别与翻译各自的中位耗时为 255 ms 和 135 ms。测量从已解码的音频进入识别开始，到首版中文返回为止。硬件路径同时发生了变化。该数据不含语音时长、切分、排队和界面刷新。状态栏另显示最近一个确认片段从入队到初译完成的实际耗时。

本轮检查覆盖矩阵行列式、导体电阻和俄语数量词等。样本用于调整规则，无法给出独立测试集准确率。日常问候和长句仍可能误译或遗漏信息，建议结合俄语原文复核。

## 技术参考

- [Whisper-Streaming](https://github.com/ufal/whisper_streaming) 与 [SimulStreaming](https://github.com/ufal/SimulStreaming) 提供了流式确认策略的参考。本项目使用定时预览和停顿定稿。
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) 与 [CTranslate2 解码选项](https://opennmt.net/CTranslate2/decoding.html)。
- [NLLB 模型说明和使用条件](https://huggingface.co/facebook/nllb-200-distilled-600M)。模型单独取得，项目的 MIT 许可适用于自有源码。
