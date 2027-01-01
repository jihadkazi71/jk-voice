"""TinyASR engine wrapper. Models load once and stay in memory."""
from __future__ import annotations

import logging
import threading

log = logging.getLogger(__name__)

PACKS = {"bn": "bn", "en": "en-es-it-pt"}
LANGUAGE_NAMES = {"bn": "বাংলা", "en": "English"}


class EngineError(RuntimeError):
    pass


class Engine:
    def __init__(self, threads: int = 4):
        self.threads = threads
        self._models: dict = {}
        self._loading: dict = {}
        self._lock = threading.Lock()

    def is_loaded(self, language: str) -> bool:
        return language in self._models

    def load(self, language: str):
        """Load (once) and return the model for a language. Blocking.

        First load downloads the 30-38 MB pack with SHA-256 check into
        %LOCALAPPDATA%\\pytinyasr; after that it is fully offline.
        """
        with self._lock:
            if language in self._models:
                return self._models[language]
            event = self._loading.get(language)
            if event is None:
                event = threading.Event()
                self._loading[language] = event
                owner = True
            else:
                owner = False
        if not owner:
            event.wait(timeout=600)
            if language in self._models:
                return self._models[language]
            raise EngineError(f"{LANGUAGE_NAMES.get(language, language)} model load hoy nai")
        try:
            from pytinyasr import Model

            log.info("loading TinyASR pack %s", PACKS[language])
            model = Model.from_pretrained(PACKS[language], threads=self.threads)
            with self._lock:
                self._models[language] = model
            log.info("TinyASR pack %s ready, languages=%s", PACKS[language], model.languages)
            return model
        except Exception as exc:
            raise EngineError(f"Model load fail: {exc}") from exc
        finally:
            with self._lock:
                self._loading.pop(language, None)
            event.set()

    def load_async(self, language: str, on_done=None) -> None:
        def run():
            try:
                self.load(language)
                if on_done:
                    on_done(language, None)
            except Exception as exc:
                if on_done:
                    on_done(language, str(exc))

        threading.Thread(target=run, daemon=True, name=f"load-{language}").start()

    def open_stream(self, language: str, context: str | None = None, beam: int = 4):
        model = self.load(language)
        return model.stream(language, beam=beam, context=context or None)

    def transcribe_buffer(self, samples, language: str, context=None, beam: int = 4) -> str:
        return (self.transcribe_words(samples, language, context, beam).text or "").strip()

    def transcribe_words(self, samples, language: str, context=None, beam: int = 4):
        """Full Transcript with word timestamps (for code-switch alignment)."""
        model = self.load(language)
        return model.transcribe(samples, language, beam=beam, context=context or None)

    def close(self) -> None:
        with self._lock:
            models = list(self._models.values())
            self._models.clear()
        for model in models:
            try:
                model.close()
            except Exception:
                pass


def events_to_text(committed_words: list, events) -> tuple:
    """Fold stream events into (committed_words, display_text).

    Commit appends final words, Partial replaces the open tail,
    Replace swaps everything (paragraph mode), EndOfTurn is ignored.
    """
    from pytinyasr import Commit, Partial, Replace, join_words

    partial_words: list = []
    for event in events or []:
        if isinstance(event, Commit):
            committed_words = committed_words + list(event.words)
            partial_words = []
        elif isinstance(event, Partial):
            partial_words = list(event.open) + list(event.tail)
        elif isinstance(event, Replace):
            committed_words = list(event.words)
            partial_words = []
    display = join_words(committed_words + partial_words).strip()
    return committed_words, display
