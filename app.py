import os
import threading
import tkinter as tk
from tkinter import filedialog
import customtkinter as ctk

from parsers import DocumentParser
from tts_engine import TTSEngine
from ui_components import AnimatedPulseFrame

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")


class VocalFlowApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VocalFlow AI — Neural Speech Studio")
        self.geometry("950x800")
        self.configure(fg_color="#0B0B0E")

        self.engine = TTSEngine()
        self.is_playing = False
        self.is_paused = False

        self._build_ui()

    def _build_ui(self):
        # Header Banner
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=25, pady=(15, 5))

        self.lbl_title = ctk.CTkLabel(
            self.header_frame, text="⚡ VOCALFLOW AI", font=ctk.CTkFont(size=28, weight="bold"), text_color="#00E676"
        )
        self.lbl_title.pack(anchor="w")

        self.lbl_subtitle = ctk.CTkLabel(
            self.header_frame,
            text="Ultra-Fast Neural Text & Document Speech Engine",
            font=ctk.CTkFont(size=12),
            text_color="#6C6C80",
        )
        self.lbl_subtitle.pack(anchor="w")

        # Quick Text Entry Bar
        self.quick_frame = ctk.CTkFrame(self, fg_color="#141419", corner_radius=12, border_width=1, border_color="#1F1F28")
        self.quick_frame.pack(fill="x", padx=25, pady=8)

        self.lbl_quick = ctk.CTkLabel(self.quick_frame, text="Quick Voice Bar:", font=ctk.CTkFont(weight="bold", size=13))
        self.lbl_quick.pack(side="left", padx=15, pady=12)

        self.entry_quick = ctk.CTkEntry(
            self.quick_frame,
            placeholder_text="Type or paste a quick sentence here to speak instantly...",
            fg_color="#0B0B0E",
            border_color="#262633",
            height=38,
        )
        self.entry_quick.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=12)

        self.btn_quick_speak = ctk.CTkButton(
            self.quick_frame,
            text="Speak Text",
            fg_color="#00E676",
            text_color="#000000",
            hover_color="#00C853",
            height=38,
            font=ctk.CTkFont(weight="bold"),
            command=self.speak_quick_text,
        )
        self.btn_quick_speak.pack(side="right", padx=15, pady=12)

        # Document & Voice Controls Frame
        self.settings_frame = ctk.CTkFrame(self, fg_color="#141419", corner_radius=12, border_width=1, border_color="#1F1F28")
        self.settings_frame.pack(fill="x", padx=25, pady=8)

        self.btn_file = ctk.CTkButton(
            self.settings_frame,
            text="📂 Load Document (PDF, DOCX, PPTX, TXT)",
            fg_color="#2979FF",
            hover_color="#1565C0",
            height=36,
            font=ctk.CTkFont(weight="bold"),
            command=self.browse_file,
        )
        self.btn_file.grid(row=0, column=0, padx=15, pady=12, sticky="w")

        self.lbl_file_path = ctk.CTkLabel(
            self.settings_frame, text="No document selected", text_color="#6C6C80", font=ctk.CTkFont(size=12)
        )
        self.lbl_file_path.grid(row=0, column=1, columnspan=3, padx=10, pady=12, sticky="w")

        # Voice Selector
        self.lbl_voice = ctk.CTkLabel(self.settings_frame, text="Voice Accent:", font=ctk.CTkFont(size=13))
        self.lbl_voice.grid(row=1, column=0, padx=15, pady=(0, 12), sticky="w")

        self.combo_voice = ctk.CTkOptionMenu(
            self.settings_frame,
            values=list(TTSEngine.VOICES.keys()),
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=260,
        )
        self.combo_voice.grid(row=1, column=1, padx=10, pady=(0, 12), sticky="w")

        # Speed Rate Selector
        self.lbl_rate = ctk.CTkLabel(self.settings_frame, text="Speed Rate:", font=ctk.CTkFont(size=13))
        self.lbl_rate.grid(row=1, column=2, padx=15, pady=(0, 12), sticky="w")

        self.combo_rate = ctk.CTkOptionMenu(
            self.settings_frame,
            values=["-25%", "-10%", "+0%", "+15%", "+30%", "+50%"],
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=100,
        )
        self.combo_rate.set("+0%")
        self.combo_rate.grid(row=1, column=3, padx=10, pady=(0, 12), sticky="w")

        # Text Display Area
        self.pulse_container = AnimatedPulseFrame(self, fg_color="#141419", corner_radius=12, border_color="#1F1F28")
        self.pulse_container.pack(fill="both", expand=True, padx=25, pady=8)

        self.txt_preview = ctk.CTkTextbox(
            self.pulse_container,
            wrap="word",
            fg_color="#0B0B0E",
            text_color="#E0E0E5",
            font=ctk.CTkFont(family="Consolas", size=13),
            undo=True,
        )
        self.txt_preview.pack(fill="both", expand=True, padx=10, pady=10)
        self.txt_preview.insert("1.0", "Document preview or raw text will appear here...")

        # Progress & Status Display
        self.status_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.status_frame.pack(fill="x", padx=25, pady=2)

        self.lbl_status = ctk.CTkLabel(self.status_frame, text="● Ready", text_color="#00E676", font=ctk.CTkFont(size=12))
        self.lbl_status.pack(side="left")

        self.progress_bar = ctk.CTkProgressBar(self.status_frame, height=6, progress_color="#00E676")
        self.progress_bar.set(0.0)
        self.progress_bar.pack(side="right", fill="x", expand=True, padx=(20, 0))

        # Bottom Control Bar
        self.ctrl_frame = ctk.CTkFrame(self, fg_color="#141419", corner_radius=12, border_width=1, border_color="#1F1F28")
        self.ctrl_frame.pack(fill="x", padx=25, pady=12)

        self.btn_generate = ctk.CTkButton(
            self.ctrl_frame,
            text="▶ Synthesize Audio",
            fg_color="#00E676",
            text_color="#000000",
            hover_color="#00C853",
            height=40,
            font=ctk.CTkFont(weight="bold", size=14),
            command=self.start_generation_thread,
        )
        self.btn_generate.pack(side="left", padx=15, pady=12)

        self.btn_play = ctk.CTkButton(
            self.ctrl_frame,
            text="Play",
            fg_color="#262633",
            height=40,
            state="disabled",
            command=self.toggle_playback,
        )
        self.btn_play.pack(side="left", padx=8, pady=12)

        self.btn_stop = ctk.CTkButton(
            self.ctrl_frame,
            text="Stop",
            fg_color="#262633",
            height=40,
            state="disabled",
            command=self.stop_playback,
        )
        self.btn_stop.pack(side="left", padx=8, pady=12)

    def browse_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Supported Documents", "*.pdf *.docx *.pptx *.txt"), ("All Files", "*.*")]
        )
        if file_path:
            self.stop_playback()
            self.lbl_file_path.configure(text=os.path.basename(file_path), text_color="#00E676")
            try:
                self.progress_bar.configure(mode="indeterminate")
                self.progress_bar.start()
                extracted = DocumentParser.extract_text(file_path)
                self.txt_preview.delete("1.0", tk.END)
                self.txt_preview.insert("1.0", extracted)
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate")
                self.progress_bar.set(1.0)
                self.lbl_status.configure(text=f"● Parsed ({len(extracted)} chars)", text_color="#00E676")
            except Exception as e:
                self.progress_bar.stop()
                self.lbl_status.configure(text=f"● Parse Error: {str(e)}", text_color="#FF5252")

    def speak_quick_text(self):
        text = self.entry_quick.get().strip()
        if text:
            self.stop_playback()
            self.txt_preview.delete("1.0", tk.END)
            self.txt_preview.insert("1.0", text)
            self.start_generation_thread()

    def start_generation_thread(self):
        text = self.txt_preview.get("1.0", tk.END).strip()
        if not text:
            self.lbl_status.configure(text="● Error: Text area is empty.", text_color="#FF5252")
            return

        self.stop_playback()
        self.btn_generate.configure(state="disabled")
        self.lbl_status.configure(text="● Synthesizing Neural Audio...", text_color="#FFD54F")
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        self.pulse_container.start_pulse()

        threading.Thread(target=self._async_pipeline, args=(text,), daemon=True).start()

    def _async_pipeline(self, text):
        try:
            voice_key = self.combo_voice.get()
            rate = self.combo_rate.get()
            self.engine.generate_audio_sync(text, voice_key, rate)
            self.after(0, self._on_generation_success)
        except Exception as e:
            self.after(0, self._on_generation_failure, str(e))

    def _on_generation_success(self):
        self.pulse_container.stop_pulse()
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(1.0)
        self.btn_generate.configure(state="normal")
        self.btn_play.configure(state="normal", fg_color="#2979FF", text="Pause")
        self.btn_stop.configure(state="normal", fg_color="#FF5252")
        self.lbl_status.configure(text="● Generation Complete!", text_color="#00E676")

        # Auto Play
        self.engine.play_audio()
        self.is_playing = True
        self.is_paused = False

    def _on_generation_failure(self, err_msg):
        self.pulse_container.stop_pulse()
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.btn_generate.configure(state="normal")
        self.lbl_status.configure(text=f"● Error: {err_msg}", text_color="#FF5252")

    def toggle_playback(self):
        if not self.is_playing and not self.is_paused:
            self.engine.play_audio()
            self.is_playing = True
            self.btn_play.configure(text="Pause", fg_color="#FFB300")
            self.lbl_status.configure(text="● Playing Audio...", text_color="#2979FF")
        elif self.is_playing and not self.is_paused:
            self.engine.pause_audio()
            self.is_playing = False
            self.is_paused = True
            self.btn_play.configure(text="Resume", fg_color="#2979FF")
            self.lbl_status.configure(text="● Audio Paused.", text_color="#FFD54F")
        elif self.is_paused:
            self.engine.unpause_audio()
            self.is_playing = True
            self.is_paused = False
            self.btn_play.configure(text="Pause", fg_color="#FFB300")
            self.lbl_status.configure(text="● Playing Audio...", text_color="#2979FF")

    def stop_playback(self):
        self.engine.stop_audio()
        self.is_playing = False
        self.is_paused = False
        self.btn_play.configure(text="Play", fg_color="#262633", state="disabled")
        self.btn_stop.configure(fg_color="#262633", state="disabled")
        self.lbl_status.configure(text="● Stopped.", text_color="#00E676")


if __name__ == "__main__":
    app = VocalFlowApp()
    app.mainloop()