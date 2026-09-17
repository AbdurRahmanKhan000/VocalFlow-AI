import asyncio
import os
import re
import time
import edge_tts
import pygame


class TTSEngine:
    """Handles Edge-TTS speech synthesis and non-blocking audio output safely."""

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

    def __init__(self, output_dir: str = "temp_audio"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.current_audio_file = None
        pygame.mixer.init()

    def generate_audio_sync(self, text: str, voice_key: str, rate: str) -> str:
        return asyncio.run(self._generate_audio(text, voice_key, rate))

    async def _generate_audio(self, text: str, voice_key: str, rate: str) -> str:
        # Crucial: Safely release existing audio lock from Pygame
        self.stop_audio()

        # Clean up old temporary files
        self._cleanup_old_files()

        selected_voice = self.VOICES.get(voice_key, "en-US-AriaNeural")
        cleaned_text = " ".join(self._chunk_text(text))

        # Dynamic output filename avoids Windows OS locks
        filename = f"speech_{int(time.time() * 1000)}.mp3"
        target_path = os.path.join(self.output_dir, filename)

        communicate = edge_tts.Communicate(cleaned_text, selected_voice, rate=rate)
        await communicate.save(target_path)

        self.current_audio_file = target_path
        return target_path

    def _chunk_text(self, text: str, max_chars: int = 1500) -> list:
        sentences = re.split(r'(?<=[.!?]) +', text)
        chunks = []
        current = ""
        for s in sentences:
            if len(current) + len(s) <= max_chars:
                current += " " + s
            else:
                chunks.append(current.strip())
                current = s
        if current:
            chunks.append(current.strip())
        return chunks

    def play_audio(self):
        if self.current_audio_file and os.path.exists(self.current_audio_file):
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.load(self.current_audio_file)
                pygame.mixer.music.play()

    def pause_audio(self):
        pygame.mixer.music.pause()

    def unpause_audio(self):
        pygame.mixer.music.unpause()

    def stop_audio(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()  # Releases Windows file lock

    def _cleanup_old_files(self):
        """Removes previous audio clips to keep disk usage low."""
        for file in os.listdir(self.output_dir):
            file_path = os.path.join(self.output_dir, file)
            try:
                if os.path.isfile(file_path):
                    os.remove(file_path)
            except Exception:
                pass  # Skip if file is still locked by process