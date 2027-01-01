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
        self._gain = AdaptiveGain()

    def start(self) -> None:
        import sounddevice as sd

        def callback(indata, frames, time_info, status):
            if status:
                log.debug("mic status: %s", status)
            samples = indata[:, 0].copy()  # float32 mono
            import numpy as np

            rms = float(np.sqrt(np.mean(np.square(samples)))) if len(samples) else 0.0
            self.level = gated_level(rms)
            # Quiet voice gets boosted before TinyASR hears it.
            self.chunks.put(self._gain.process(samples))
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


# -- capture quality: gain, gate, trim, normalize ---------------------------

def gated_level(rms: float) -> float:
    """Waveform level 0..1 with a noise floor, so spike means voice."""
    return max(0.0, min(1.0, (rms - 0.004) * 9.0))


class AdaptiveGain:
    """Boost a quiet voice toward a target peak, never clip hard."""

    def __init__(self, target_peak: float = 0.7, max_gain: float = 4.0):
        self.target_peak = target_peak
        self.max_gain = max_gain
        self.gain = 1.0

    def process(self, samples):
        import numpy as np

        if len(samples) == 0:
            return samples
        peak = float(np.max(np.abs(samples)))
        if peak > 0.005:
            desired = min(self.max_gain,
                          max(1.0, self.target_peak / peak))
            # Smooth toward desired so volume does not pump.
            self.gain += (desired - self.gain) * 0.6
        if self.gain <= 1.01:
            return samples
        return np.clip(samples * self.gain, -0.99, 0.99).astype("float32")


def trim_silence(samples, sample_rate: int = SAMPLE_RATE,
                 pad_ms: int = 150, threshold: float = 0.008):
    """Trim leading/trailing silence, keep pad_ms of context."""
    import numpy as np

    if len(samples) == 0:
        return samples
    loud = np.where(np.abs(samples) > threshold)[0]
    if len(loud) == 0:
        return samples
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, int(loud[0]) - pad)
    end = min(len(samples), int(loud[-1]) + pad + 1)
    return samples[start:end]


def normalize_audio(samples, target_peak: float = 0.89,
                    max_gain: float = 16.0):
    """Peak-normalize final audio for the transcription pass."""
    import numpy as np

    if len(samples) == 0:
        return samples
    peak = float(np.max(np.abs(samples)))
    if peak <= 0.001:
        return samples
    gain = min(max_gain, target_peak / peak)
    if gain <= 1.01:
        return samples
    return np.clip(samples * gain, -0.99, 0.99).astype("float32")
