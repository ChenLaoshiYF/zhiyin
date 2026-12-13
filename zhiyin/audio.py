"""Audio sources deliver contiguous, mono 16 kHz float PCM."""
from queue import Empty, Full, Queue
from time import monotonic

import numpy as np

RATE = 16_000
FRAME = 512


def mono_16k(resampler, frame):
    for sample in resampler.resample(frame):
        yield sample.to_ndarray().reshape(-1)


def file_audio(path, stop, on_ready, realtime=False):
    import av

    on_ready(path.name)
    resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError("文件中没有音频轨")
        started = monotonic()
        samples = 0
        for frame in container.decode(audio=0):
            if stop.is_set():
                return
            for block in mono_16k(resampler, frame):
                if realtime and stop.wait(max(0, samples / RATE - (monotonic() - started))):
                    return
                samples += block.size
                yield block
        yield from mono_16k(resampler, None)


def pick_device(driver, device):
    if device.strip().lower() in {"", "auto"}:
        return driver.get_default_wasapi_loopback()
    for candidate in driver.get_loopback_device_info_generator():
        if device.casefold() in candidate["name"].casefold():
            return candidate
    raise ValueError("未找到指定的音频输出设备")


def output_devices():
    import pyaudiowpatch as pa

    with pa.PyAudio() as driver:
        return [item["name"] for item in driver.get_loopback_device_info_generator()]


def loopback_audio(device, stop, on_ready, on_gap):
    import av
    import pyaudiowpatch as pa

    incoming = Queue(maxsize=32)

    def capture(data, count, timing, flags):
        try:
            incoming.put_nowait((data, flags))
        except Full:
            try:
                incoming.get_nowait()
            except Empty:
                pass
            incoming.put_nowait((data, True))
        return None, pa.paComplete if stop.is_set() else pa.paContinue

    with pa.PyAudio() as driver:
        selected = pick_device(driver, device)
        rate = int(selected["defaultSampleRate"])
        channels = int(selected["maxInputChannels"])
        stream = driver.open(
            format=pa.paInt16, channels=channels, rate=rate, input=True,
            input_device_index=int(selected["index"]), frames_per_buffer=max(256, rate // 40),
            stream_callback=capture, start=False,
        )
        try:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
            stream.start_stream()
            on_ready(selected["name"].replace(" [Loopback]", ""))
            while not stop.is_set():
                try:
                    data, discontinuity = incoming.get(timeout=0.12)
                except Empty:
                    if not stream.is_active() and not stop.is_set():
                        raise RuntimeError("输出设备已断开或停止响应")
                    continue
                if not data:
                    continue
                if discontinuity:
                    on_gap()
                    resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
                    yield None
                pcm = np.frombuffer(data, dtype=np.int16).reshape(-1, channels)
                mono = pcm.mean(axis=1, dtype=np.float32) / 32768.0
                frame = av.AudioFrame.from_ndarray(mono[None, :], format="flt", layout="mono")
                frame.sample_rate = rate
                yield from mono_16k(resampler, frame)
        finally:
            stream.close()


def live_audio(device, stop, on_ready, on_gap, on_reconnect):
    opened = False

    def ready(name):
        nonlocal opened
        opened = True
        on_ready(name)

    failures = 0
    while not stop.is_set():
        try:
            for block in loopback_audio(device, stop, ready, on_gap):
                failures = 0
                yield block
            return
        except (OSError, RuntimeError):
            if not opened or failures >= 4:
                raise
            if stop.is_set():
                return
            failures += 1
            yield None
            on_reconnect()
            if stop.wait(min(2.0, 0.35 * 2 ** failures)):
                return
