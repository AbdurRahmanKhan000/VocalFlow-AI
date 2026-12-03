import asyncio
from collections import deque
import hashlib
import os
import re
import shutil
import threading
from typing import Callable, Optional
import edge_tts
import pygame


class TTSEngine:
    """Handles Edge-TTS speech synthesis with parallel chunking, caching, and audio playback."""

    VOICES = {
        "Aria — US Female": "en-US-AriaNeural",
        "Guy — US Male": "en-US-GuyNeural",
        "Jenny — US Female (Conversational)": "en-US-JennyNeural",
        "Christopher — US Male (Neural)": "en-US-ChristopherNeural",
        "Sonia — UK Female": "en-GB-SoniaNeural",
        "Ryan — UK Male": "en-GB-RyanNeural",
        "Natasha — AU Female": "en-AU-NatashaNeural",
        "William — AU Male": "en-AU-WilliamNeural",
        "Neerja — IN Female": "en-IN-NeerjaNeural",
        "Prabhat — IN Male": "en-IN-PrabhatNeural",
        "Liam — CA Male": "en-CA-LiamNeural",
    }

    RATE_RE = re.compile(r"^[+-]\d{1,3}%$")
    PITCH_RE = re.compile(r"^[+-]\d{1,3}Hz$")
    MAX_CACHE_FILES = 15
    MAX_CONCURRENT_CHUNKS = 3

    def __init__(self, output_dir: str = "temp_audio"):
        self.output_dir = os.path.abspath(output_dir)
        os.makedirs(self.output_dir, exist_ok=True)
        self.current_audio_file: Optional[str] = None
        self._playback_queue: deque[str] = deque()
        self._playback_lock = threading.Lock()
        self._mixer_ready = False
        self._init_mixer()

    def _init_mixer(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._mixer_ready = True
        except pygame.error:
            self._mixer_ready = False

    @classmethod
    def validate_rate(cls, rate: str) -> str:
        if not isinstance(rate, str) or not cls.RATE_RE.match(rate.strip()):
            raise ValueError(f"Invalid rate format: {rate!r}. Expected e.g. '+0%' or '-10%'.")
        return rate.strip()

    @classmethod
    def validate_pitch(cls, pitch: str) -> str:
        if not isinstance(pitch, str) or not cls.PITCH_RE.match(pitch.strip()):
            raise ValueError(f"Invalid pitch format: {pitch!r}. Expected e.g. '+0Hz' or '-10Hz'.")
        return pitch.strip()

    @staticmethod
    def normalize_text_for_tts(text: str) -> str:
        """Cleans markdown/bullet artifacts and collapses redundant whitespace for natural speech."""
        if not text:
            return ""
        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
        # Strip markdown headings, decorative slide bars, & bold/italic markers
        cleaned = re.sub(r"━━\s*(Slide\s+\d+)\s*━━", r"\1.", cleaned)
        cleaned = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", cleaned)
        cleaned = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", cleaned)
        cleaned = re.sub(r"_{1,2}([^_]+)_{1,2}", r"\1", cleaned)
        # Replace bullet symbols at line starts
        cleaned = re.sub(r"(?m)^\s*[•▪◦‣\-*]\s+", "", cleaned)
        # Replace raw URLs with a short spoken placeholder
        cleaned = re.sub(r"https?://\S+", "web link", cleaned)
        # Collapse spaces/tabs on each line
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        return cleaned.strip()

    def _chunk_text(self, text: str, max_chars: int = 1500) -> list[str]:
        """Splits text on paragraph, sentence, and word boundaries without exceeding max_chars."""
        normalized = self.normalize_text_for_tts(text)
        if not normalized:
            return []

        paragraphs = [p.strip() for p in re.split(r"\n+", normalized) if p.strip()]
        units: list[str] = []
        for para in paragraphs:
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", para) if s.strip()]
            for sent in sentences:
                if len(sent) <= max_chars:
                    units.append(sent)
                else:
                    # Hard-split oversized sentences on word boundaries
                    words = sent.split(" ")
                    buf = ""
                    for w in words:
                        if not buf:
                            buf = w
                        elif len(buf) + 1 + len(w) <= max_chars:
                            buf += " " + w
                        else:
                            units.append(buf)
                            buf = w
                    if buf:
                        units.append(buf)

        chunks: list[str] = []
        current = ""
        for u in units:
            if not current:
                current = u
            elif len(current) + 1 + len(u) <= max_chars:
                current += " " + u
            else:
                chunks.append(current)
                current = u
        if current:
            chunks.append(current)
        return chunks

    def _cache_path(self, text: str, voice_id: str, rate: str, pitch: str) -> str:
        digest = hashlib.sha256(
            f"{voice_id}|{rate}|{pitch}|{text}".encode("utf-8")
        ).hexdigest()[:16]
        filename = f"speech_{digest}.mp3"
        target = os.path.abspath(os.path.join(self.output_dir, filename))
        if not target.startswith(self.output_dir + os.sep) and target != self.output_dir:
            raise ValueError("Resolved cache path escapes output directory.")
        return target

    def generate_audio_sync(
        self,
        text: str,
        voice_key: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_first_chunk_ready: Optional[Callable[[str], None]] = None,
    ) -> str:
        return asyncio.run(
            self._generate_audio(
                text,
                voice_key,
                rate,
                pitch,
                on_progress=on_progress,
                on_first_chunk_ready=on_first_chunk_ready,
            )
        )

    async def _synthesize_chunk(
        self,
        sem: asyncio.Semaphore,
        idx: int,
        chunk_text: str,
        voice_id: str,
        rate: str,
        pitch: str,
    ) -> tuple[int, bytes]:
        async with sem:
            communicate = edge_tts.Communicate(
                chunk_text, voice_id, rate=rate, pitch=pitch
            )
            audio_parts = []
            async for message in communicate.stream():
                if message.get("type") == "audio":
                    audio_parts.append(message["data"])
            return idx, b"".join(audio_parts)

    async def _generate_audio(
        self,
        text: str,
        voice_key: str,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_first_chunk_ready: Optional[Callable[[str], None]] = None,
    ) -> str:
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        rate = self.validate_rate(rate)
        pitch = self.validate_pitch(pitch)
        selected_voice = self.VOICES.get(voice_key, voice_key if "-" in voice_key else "en-US-AriaNeural")

        chunks = self._chunk_text(text)
        if not chunks:
            raise ValueError("No speakable text found after normalization.")

        target_path = self._cache_path(" ".join(chunks), selected_voice, rate, pitch)

        # Cache hit
        if os.path.isfile(target_path) and os.path.getsize(target_path) > 0:
            self.stop_audio()
            os.utime(target_path, None)
            self.current_audio_file = target_path
            if on_progress:
                on_progress(len(chunks), len(chunks))
            if on_first_chunk_ready:
                on_first_chunk_ready(target_path)
            return target_path

        self.stop_audio()

        sem = asyncio.Semaphore(self.MAX_CONCURRENT_CHUNKS)
        tasks = [
            asyncio.create_task(
                self._synthesize_chunk(sem, i, chunk, selected_voice, rate, pitch)
            )
            for i, chunk in enumerate(chunks)
        ]

        results: dict[int, bytes] = {}
        completed = 0
        total = len(tasks)
        next_to_stream = 0
        stream_started = False
        digest_prefix = os.path.splitext(os.path.basename(target_path))[0]

        for coro in asyncio.as_completed(tasks):
            idx, data = await coro
            results[idx] = data
            completed += 1
            if on_progress:
                on_progress(completed, total)

            if total > 1 and on_first_chunk_ready:
                while next_to_stream in results:
                    part_path = os.path.join(
                        self.output_dir, f"{digest_prefix}_part{next_to_stream}.mp3"
                    )
                    with open(part_path, "wb") as pf:
                        pf.write(results[next_to_stream])
                    if not stream_started:
                        stream_started = True
                        self.current_audio_file = part_path
                        on_first_chunk_ready(part_path)
                    else:
                        self.enqueue_chunk(part_path)
                    next_to_stream += 1

        tmp_path = target_path + ".tmp"
        with open(tmp_path, "wb") as f:
            for i in range(total):
                f.write(results[i])
        os.replace(tmp_path, target_path)

        self.current_audio_file = target_path
        if total == 1 and on_first_chunk_ready:
            on_first_chunk_ready(target_path)
        self._evict_old_cache()
        return target_path

    def export_audio(self, dest_path: str) -> str:
        """Copies the currently synthesized MP3 to a user-chosen destination."""
        if not self.current_audio_file or not os.path.isfile(self.current_audio_file):
            raise FileNotFoundError("No synthesized audio available to export.")
        abs_dest = os.path.abspath(dest_path)
        if os.path.splitext(abs_dest)[1].lower() != ".mp3":
            raise ValueError("Export destination must be an .mp3 file.")
        parent = os.path.dirname(abs_dest)
        if parent:
            os.makedirs(parent, exist_ok=True)
        shutil.copy2(self.current_audio_file, abs_dest)
        return abs_dest

    @staticmethod
    async def fetch_voices(language_prefix: str = "en-") -> dict[str, str]:
        """Fetches available Edge-TTS neural voices filtered by language prefix."""
        voices = await edge_tts.list_voices()
        result = {}
        for v in voices:
            locale = v.get("Locale", "")
            if language_prefix and not locale.startswith(language_prefix):
                continue
            short_name = v.get("ShortName", "")
            friendly = v.get("FriendlyName", short_name)
            gender = v.get("Gender", "")
            label = f"{friendly.split(' - ')[0]} ({locale}, {gender})"
            result[label] = short_name
        return result

    def enqueue_chunk(self, file_path: str):
        with self._playback_lock:
            self._playback_queue.append(file_path)

    def advance_queue(self, volume: float = 1.0) -> bool:
        """Plays the next queued chunk if the mixer is idle. Returns True if a chunk started."""
        if not self._mixer_ready or self.is_busy():
            return False
        with self._playback_lock:
            if not self._playback_queue:
                return False
            next_file = self._playback_queue.popleft()
        if os.path.exists(next_file):
            pygame.mixer.music.load(next_file)
            pygame.mixer.music.set_volume(max(0.0, min(1.0, float(volume))))
            pygame.mixer.music.play()
            return True
        return False

    def has_queued_chunks(self) -> bool:
        with self._playback_lock:
            return len(self._playback_queue) > 0

    def get_elapsed_seconds(self) -> int:
        if self._mixer_ready and pygame.mixer.get_init():
            pos_ms = pygame.mixer.music.get_pos()
            if pos_ms >= 0:
                return pos_ms // 1000
        return 0

    def play_audio(self, volume: float = 1.0, file_path: Optional[str] = None):
        target = file_path or self.current_audio_file
        if not self._mixer_ready:
            self._init_mixer()
        if self._mixer_ready and target and os.path.exists(target):
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.load(target)
                pygame.mixer.music.set_volume(max(0.0, min(1.0, float(volume))))
                pygame.mixer.music.play()

    def set_playback_volume(self, volume: float):
        if self._mixer_ready and pygame.mixer.get_init():
            pygame.mixer.music.set_volume(max(0.0, min(1.0, float(volume))))

    def is_busy(self) -> bool:
        if self._mixer_ready and pygame.mixer.get_init():
            return bool(pygame.mixer.music.get_busy())
        return False

    def pause_audio(self):
        if self._mixer_ready and pygame.mixer.get_init():
            pygame.mixer.music.pause()

    def unpause_audio(self):
        if self._mixer_ready and pygame.mixer.get_init():
            pygame.mixer.music.unpause()

    def stop_audio(self):
        with self._playback_lock:
            self._playback_queue.clear()
        if self._mixer_ready and pygame.mixer.get_init():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()

    def _evict_old_cache(self):
        files = []
        for name in os.listdir(self.output_dir):
            path = os.path.join(self.output_dir, name)
            if os.path.isfile(path) and name.endswith(".mp3"):
                files.append((os.path.getmtime(path), path))
        if len(files) <= self.MAX_CACHE_FILES:
            return
        files.sort()  # oldest first
        to_delete = len(files) - self.MAX_CACHE_FILES
        for _, path in files[:to_delete]:
            if path == self.current_audio_file:
                continue
            try:
                os.remove(path)
            except OSError:
                pass

    def shutdown(self, clean_cache: bool = True):
        self.stop_audio()
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        self._mixer_ready = False
        if clean_cache and os.path.isdir(self.output_dir):
            for name in os.listdir(self.output_dir):
                path = os.path.join(self.output_dir, name)
                if os.path.isfile(path) and name.endswith((".mp3", ".tmp")):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
