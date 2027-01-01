"""Pure mic capture health logic: frames/level in, state out.

States: 'ok' (voice level seen recently), 'warning' (frames arriving
but near silence for over 2.5s), 'error' (no frames within 1.0s of
start, or the stream reported an error). No Qt, no audio imports, so
unit tests drive it with a fake clock.
"""
from __future__ import annotations

NO_FRAME_SECONDS = 1.0
SILENCE_SECONDS = 2.5
VOICE_RMS = 0.006  # raw float32 RMS above this counts as voice


class CaptureHealth:
    def __init__(self, started_at: float):
        self.started_at = started_at
        self.frames = 0
        self.last_frame_at = None
        self.last_voice_at = None
        self._error = False

    def frame(self, now: float, rms: float) -> None:
        self.frames += 1
        self.last_frame_at = now
        if rms >= VOICE_RMS:
            self.last_voice_at = now

    def stream_error(self) -> None:
        self._error = True

    def state(self, now: float) -> str:
        if self._error:
            return "error"
        if self.frames == 0:
            return "error" if now - self.started_at >= NO_FRAME_SECONDS else "ok"
        if self.last_voice_at is not None:
            silent_for = now - self.last_voice_at
        else:
            silent_for = now - self.started_at
        if silent_for >= SILENCE_SECONDS:
            return "warning"
        return "ok"
