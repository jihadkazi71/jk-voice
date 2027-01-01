"""End-to-end pipeline check on sample WAV files (16 kHz mono).

Usage: python tools/pipeline_check.py mixed.wav en.wav
Prints raw bn, code-switched final, en transcript, latencies.
"""
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from app.cleanup import clean_text
from app.codeswitch import apply_dictionary, dual_model_replace
from app.engine import Engine, events_to_text


def read_wav(path):
    with wave.open(path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
        rate = handle.getframerate()
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    assert rate == 16000, f"{path} is {rate} Hz, need 16000"
    return samples


def check_mixed(engine: Engine, path: str):
    audio = read_wav(path)
    duration = len(audio) / 16000
    t0 = time.monotonic()
    result = engine.transcribe_words(audio, "bn", beam=4)
    bn_seconds = time.monotonic() - t0
    raw = (result.text or "").strip()

    t0 = time.monotonic()
    en_result = engine.transcribe_words(audio, "en", beam=4)
    dual_seconds = time.monotonic() - t0
    text, replacements = dual_model_replace(list(result.words), list(en_result.words))
    text = apply_dictionary(text)
    final = clean_text(text, language="bn")

    # Streaming path with 0.1s chunks.
    t0 = time.monotonic()
    committed, display, partial_events = [], "", 0
    stream = engine.open_stream("bn", beam=4)
    for i in range(0, len(audio), 1600):
        events = stream.push(audio[i:i + 1600])
        partial_events += len(events)
        committed, display = events_to_text(committed, events)
    committed, display = events_to_text(committed, stream.finish())
    stream_seconds = time.monotonic() - t0

    print(f"\n== MIXED {path} ({duration:.1f}s audio)")
    print(f"raw bn        : {raw}")
    print(f"en model heard: {(en_result.text or '').strip()}")
    print(f"dual replaced : {replacements}")
    print(f"FINAL         : {final}")
    print(f"stream final  : {display.strip()}")
    print(f"latency bn={bn_seconds:.2f}s dual-en={dual_seconds:.2f}s "
          f"stream={stream_seconds:.2f}s partial_events={partial_events} "
          f"RTF={bn_seconds / duration:.2f}")
    return final


def check_english(engine: Engine, path: str):
    audio = read_wav(path)
    duration = len(audio) / 16000
    t0 = time.monotonic()
    raw = engine.transcribe_buffer(audio, "en", beam=4)
    seconds = time.monotonic() - t0
    print(f"\n== ENGLISH {path} ({duration:.1f}s audio)")
    print(f"raw en : {raw}")
    print(f"FINAL  : {clean_text(raw, language='en')}")
    print(f"latency={seconds:.2f}s RTF={seconds / duration:.2f}")


if __name__ == "__main__":
    engine = Engine(threads=4)
    t0 = time.monotonic()
    engine.load("bn")
    engine.load("en")
    print(f"models loaded in {time.monotonic() - t0:.1f}s "
          f"(first run includes download)")
    for path in sys.argv[1:-1]:
        check_mixed(engine, path)
    if len(sys.argv) > 1:
        check_english(engine, sys.argv[-1])
