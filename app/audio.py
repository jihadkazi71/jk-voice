"""Microphone capture at 16 kHz mono, exactly what TinyASR accepts."""
from __future__ import annotations

import logging
import queue

log = logging.getLogger(__name__)
SAMPLE_RATE = 16000
CHUNK = 1600  # 0.1 second


class MicError(RuntimeError):
    pass


def list_input_devices() -> list:
    """[{'name': str, 'index': int}] for input devices, default first."""
    try:
        import sounddevice as sd

        devices = []
        default = sd.default.device[0]
        for index, info in enumerate(sd.query_devices()):
            if info.get("max_input_channels", 0) > 0:
                devices.append({"name": info["name"], "index": index,
                                "default": index == default})
        devices.sort(key=lambda d: not d["default"])
        return devices
    except Exception as exc:
        log.warning("mic list fail: %s", exc)
        return []


def resolve_device(name: str):
    if not name:
        return None
    for device in list_input_devices():
        if device["name"] == name:
            return device["index"]
    log.warning("mic %r not found, using default", name)
    return None


class MicRecorder:
    """Push-to-talk recorder. Callback fills a queue; consumer thread reads."""

    def __init__(self, device_name: str = "", on_level=None, on_frame=None):
        self.device_name = device_name
        self.on_level = on_level
        self.on_frame = on_frame
        self.chunks: queue.Queue = queue.Queue()
        self._stream = None
        self.level = 0.0

    def start(self) -> None:
        import sounddevice as sd

        def callback(indata, frames, time_info, status):
            if status:
                log.debug("mic status: %s", status)
            samples = indata[:, 0].copy()  # float32 mono
            self.chunks.put(samples)
            import numpy as np

            rms = float(np.sqrt(np.mean(np.square(samples)))) if len(samples) else 0.0
            self.level = min(1.0, rms * 6.0)
            if self.on_frame is not None:
                self.on_frame(rms)
            if self.on_level is not None:
                self.on_level(self.level)

        try:
            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=CHUNK,
                device=resolve_device(self.device_name),
                callback=callback,
            )
            self._stream.start()
        except Exception as exc:
            raise MicError(
                "Microphone khula jay nai. Windows Settings > Privacy > "
                f"Microphone check koro. ({exc})"
            ) from exc

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        self.chunks.put(None)  # end marker for the consumer
