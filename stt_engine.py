import re
import threading
from typing import Callable, Optional
import speech_recognition as sr


class STTEngine:
    """Handles continuous speech recognition with non-blocking calibration and auto-formatting."""

    LANGUAGES = {
        "English (US)": "en-US",
        "English (UK)": "en-GB",
        "English (IN)": "en-IN",
        "English (AU)": "en-AU",
        "Urdu (PK)": "ur-PK",
        "Arabic (SA)": "ar-SA",
        "Spanish (ES)": "es-ES",
        "French (FR)": "fr-FR",
        "German (DE)": "de-DE",
    }

    LANGUAGE_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,4}){0,2}$")

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8
        self.recognizer.non_speaking_duration = 0.4
        self.is_dictating = False
        self._calibrated = False
        self._cancel_requested = False
        self._lock = threading.Lock()
        self._stop_listening_fn: Optional[Callable] = None

    @staticmethod
    def list_microphones() -> list[str]:
        try:
            return list(sr.Microphone.list_microphone_names())
        except Exception:
            return []

    @classmethod
    def validate_language(cls, language: str) -> str:
        if not isinstance(language, str) or not cls.LANGUAGE_RE.match(language.strip()):
            raise ValueError(f"Invalid language code: {language!r}")
        return language.strip()

    @staticmethod
    def _select_best_transcript(result) -> str:
        """Extracts the highest-confidence transcript from SpeechRecognition output."""
        if isinstance(result, str):
            return result
        if isinstance(result, dict):
            alternatives = result.get("alternative") or []
            if not alternatives:
                return ""
            best = max(
                alternatives,
                key=lambda item: float(item.get("confidence", 0.0)),
            )
            return str(best.get("transcript", ""))
        return ""

    def format_text_grammar(self, text: str, spoken_punctuation: bool = True) -> str:
        """Applies rule-based grammar, capitalization, and punctuation post-processing."""
        if not text or not text.strip():
            return ""

        formatted = re.sub(r"[ \t]+", " ", text.strip())

        if spoken_punctuation:
            punct_commands = [
                (r"\bnew line\b|\bnewline\b", "\n"),
                (r"\bquestion mark\b", "?"),
                (r"\bexclamation mark\b|\bexclamation point\b", "!"),
                (r"\bfull stop\b|\bperiod\b", "."),
                (r"\bcomma\b", ","),
            ]
            for pattern, repl in punct_commands:
                formatted = re.sub(pattern, repl, formatted, flags=re.IGNORECASE)
            formatted = re.sub(r"[ \t]+([.,?!])", r"\1", formatted)
            formatted = re.sub(r"([.,?!])(?=[A-Za-z0-9])", r"\1 ", formatted)
            formatted = re.sub(r"[ \t]*\n[ \t]*", "\n", formatted)

        # Capitalize standalone "i" and contractions ("i'm", "i've", "i'll", "i'd")
        formatted = re.sub(r"\bi(?=(?:'[a-z]+)?\b)", "I", formatted)

        # Domain & filler fixes
        replacements = {
            r"\bget got\b": "got",
            r"\bvocal flow\b": "VocalFlow",
            r"\ba i\b": "AI",
        }
        for pattern, replacement in replacements.items():
            formatted = re.sub(pattern, replacement, formatted, flags=re.IGNORECASE)

        # Capitalize start of string and start of each sentence/line
        formatted = re.sub(
            r"(^|[.!?]\s+|\n)([a-z])",
            lambda m: m.group(1) + m.group(2).upper(),
            formatted,
        )

        # Ensure trailing punctuation if not ending with punctuation or newline
        if formatted and not formatted.endswith((".", "?", "!", "\n")):
            formatted += "."

        return formatted

    def start_toggle_dictation(
        self,
        on_success: Callable[[str], None],
        on_error: Callable[[str], None],
        language: str = "en-US",
        device_index: Optional[int] = None,
        on_ready: Optional[Callable[[], None]] = None,
        spoken_punctuation: bool = True,
    ):
        language = self.validate_language(language)

        with self._lock:
            if self.is_dictating:
                return
            self._cancel_requested = False
            self.is_dictating = True

        def _callback(recognizer, audio):
            if not self.is_dictating:
                return
            try:
                raw_result = recognizer.recognize_google(
                    audio, language=language, show_all=True
                )
                raw_text = self._select_best_transcript(raw_result)
                if not raw_text:
                    on_error("Could not understand audio clearly.")
                    return
                clean_text = self.format_text_grammar(
                    raw_text, spoken_punctuation=spoken_punctuation
                )
                on_success(clean_text)
            except sr.UnknownValueError:
                on_error("Could not understand audio clearly.")
            except sr.RequestError as e:
                on_error(f"Network error: {e}")
            except Exception as e:
                on_error(str(e))

        def _start_worker():
            try:
                mic = sr.Microphone(device_index=device_index)
                if not self._calibrated:
                    with mic as source:
                        self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    self._calibrated = True

                with self._lock:
                    if self._cancel_requested:
                        self.is_dictating = False
                        return
                    self._stop_listening_fn = self.recognizer.listen_in_background(
                        mic, _callback, phrase_time_limit=30
                    )
                if on_ready:
                    on_ready()
            except Exception as e:
                with self._lock:
                    self.is_dictating = False
                    self._stop_listening_fn = None
                on_error(f"Microphone initialization failed: {str(e)}")

        threading.Thread(target=_start_worker, daemon=True).start()

    def stop_dictation(self):
        with self._lock:
            self._cancel_requested = True
            self.is_dictating = False
            stop_fn = self._stop_listening_fn
            self._stop_listening_fn = None

        if stop_fn:
            try:
                stop_fn(wait_for_stop=False)
            except Exception:
                pass
