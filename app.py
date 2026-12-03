import json
import os
import threading
import tkinter as tk
from tkinter import filedialog
import customtkinter as ctk

from parsers import DocumentParser
from stt_engine import STTEngine
from tts_engine import TTSEngine
from ui_components import AnimatedPulseFrame

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")


class VocalFlowApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VocalFlow AI — Neural Speech Studio")
        self.geometry("1040x920")
        self.configure(fg_color="#0B0B0E")

        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "vocalflow_logo.ico")
        if os.path.isfile(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        self.tts_engine = TTSEngine()
        self.stt_engine = STTEngine()

        self.is_playing = False
        self.is_paused = False
        self.is_synthesizing = False
        self.last_synthesized_key = None
        self._playback_poll_id = None
        self._config_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "config.json"
        )

        self._build_ui()
        self._load_config()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=25, pady=(15, 5))

        self.lbl_title = ctk.CTkLabel(
            self.header_frame,
            text="⚡ VOCALFLOW AI",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color="#00E676",
        )
        self.lbl_title.pack(anchor="w")

        self.lbl_subtitle = ctk.CTkLabel(
            self.header_frame,
            text="Bidirectional Speech Studio — Ultra-Fast Recognition & Neural TTS Ingestion",
            font=ctk.CTkFont(size=12),
            text_color="#6C6C80",
        )
        self.lbl_subtitle.pack(anchor="w")

        self.tabview = ctk.CTkTabview(
            self,
            fg_color="#141419",
            border_width=1,
            border_color="#1F1F28",
            segmented_button_selected_color="#00E676",
            segmented_button_selected_hover_color="#00C853",
            text_color="#E0E0E5",
        )
        self.tabview.pack(fill="both", expand=True, padx=25, pady=8)

        self.tab_stt = self.tabview.add("🎙️ Speech-to-Text (STT)")
        self.tab_tts = self.tabview.add("🔊 Text-to-Speech (TTS)")

        self._build_stt_page()
        self._build_tts_page()

        self.status_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.status_frame.pack(fill="x", padx=25, pady=(2, 10))

        self.lbl_status = ctk.CTkLabel(
            self.status_frame, text="● Ready", text_color="#00E676", font=ctk.CTkFont(size=12)
        )
        self.lbl_status.pack(side="left")

        self.progress_bar = ctk.CTkProgressBar(self.status_frame, height=6, progress_color="#00E676")
        self.progress_bar.set(0.0)
        self.progress_bar.pack(side="right", fill="x", expand=True, padx=(20, 0))

    # --- PAGE 1: STT BUILDER ---
    def _build_stt_page(self):
        self.action_bar = ctk.CTkFrame(
            self.tab_stt, fg_color="#181820", corner_radius=10, border_width=1, border_color="#2A2A38"
        )
        self.action_bar.pack(fill="x", padx=10, pady=8)

        self.btn_dictate_stt = ctk.CTkButton(
            self.action_bar,
            text="🎙️ Dictate Speech",
            fg_color="#FF1744",
            text_color="#FFFFFF",
            hover_color="#D50000",
            height=36,
            font=ctk.CTkFont(weight="bold"),
            command=self.toggle_stt_dictation,
        )
        self.btn_dictate_stt.pack(side="left", padx=10, pady=8)

        self.btn_copy = ctk.CTkButton(
            self.action_bar,
            text="📋 Copy",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=36,
            width=80,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.action_copy_text,
        )
        self.btn_copy.pack(side="left", padx=4, pady=8)

        self.btn_export = ctk.CTkButton(
            self.action_bar,
            text="💾 Export (TXT/DOCX)",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.action_export_text,
        )
        self.btn_export.pack(side="left", padx=4, pady=8)

        self.btn_transcribe_file = ctk.CTkButton(
            self.action_bar,
            text="📁 Audio File",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=36,
            width=105,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.action_transcribe_audio_file,
        )
        self.btn_transcribe_file.pack(side="left", padx=4, pady=8)

        self.btn_clear_stt = ctk.CTkButton(
            self.action_bar,
            text="🗑️ Clear",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=36,
            width=75,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.txt_stt_preview.delete("1.0", tk.END),
        )
        self.btn_clear_stt.pack(side="left", padx=4, pady=8)

        self.btn_send_tts = ctk.CTkButton(
            self.action_bar,
            text="🚀 Send to TTS Studio",
            fg_color="#00E676",
            text_color="#000000",
            hover_color="#00C853",
            height=36,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.action_send_to_tts,
        )
        self.btn_send_tts.pack(side="right", padx=10, pady=8)

        # STT Settings Bar (Language & Microphone)
        self.stt_settings_bar = ctk.CTkFrame(
            self.tab_stt, fg_color="#141419", corner_radius=10, border_width=1, border_color="#1F1F28"
        )
        self.stt_settings_bar.pack(fill="x", padx=10, pady=(0, 6))

        ctk.CTkLabel(
            self.stt_settings_bar, text="Language:", font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(12, 6), pady=6)

        self.combo_stt_lang = ctk.CTkOptionMenu(
            self.stt_settings_bar,
            values=list(STTEngine.LANGUAGES.keys()),
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=160,
        )
        self.combo_stt_lang.set("English (US)")
        self.combo_stt_lang.pack(side="left", padx=(0, 16), pady=6)

        ctk.CTkLabel(
            self.stt_settings_bar, text="Microphone:", font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(0, 6), pady=6)

        mics = STTEngine.list_microphones()
        self._mic_map = {"Default Microphone": None}
        for idx, name in enumerate(mics):
            label = f"{idx}: {name[:42]}"
            self._mic_map[label] = idx

        self.combo_stt_mic = ctk.CTkOptionMenu(
            self.stt_settings_bar,
            values=list(self._mic_map.keys()),
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=260,
        )
        self.combo_stt_mic.set("Default Microphone")
        self.combo_stt_mic.pack(side="left", padx=(0, 12), pady=6)

        self.chk_clean_fillers = ctk.CTkCheckBox(
            self.stt_settings_bar,
            text="Clean Fillers (um/uh)",
            font=ctk.CTkFont(size=12),
            fg_color="#00E676",
            hover_color="#00C853",
            text_color="#E0E0E5",
        )
        self.chk_clean_fillers.select()
        self.chk_clean_fillers.pack(side="right", padx=12, pady=6)

        # MAIN STT DISPLAY WORKSPACE
        self.pulse_container_stt = AnimatedPulseFrame(
            self.tab_stt, fg_color="#141419", corner_radius=12, border_color="#1F1F28"
        )
        self.pulse_container_stt.pack(fill="both", expand=True, padx=10, pady=8)

        self.txt_stt_preview = ctk.CTkTextbox(
            self.pulse_container_stt,
            wrap="word",
            fg_color="#0B0B0E",
            text_color="#E0E0E5",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            undo=True,
        )
        self.txt_stt_preview.pack(fill="both", expand=True, padx=10, pady=10)
        self.txt_stt_preview._textbox.configure(spacing1=3, spacing2=2, spacing3=5, padx=12, pady=10)

    # --- PAGE 2: TTS BUILDER ---
    def _build_tts_page(self):
        self.tts_quick_frame = ctk.CTkFrame(
            self.tab_tts, fg_color="#181820", corner_radius=10, border_width=1, border_color="#262633"
        )
        self.tts_quick_frame.pack(fill="x", padx=10, pady=8)

        self.lbl_quick_tts = ctk.CTkLabel(
            self.tts_quick_frame, text="Quick Input / Speak:", font=ctk.CTkFont(weight="bold", size=13)
        )
        self.lbl_quick_tts.pack(side="left", padx=15, pady=12)

        self.entry_quick_tts = ctk.CTkEntry(
            self.tts_quick_frame,
            placeholder_text="Type phrase and press Enter to speak immediately...",
            fg_color="#0B0B0E",
            border_color="#262633",
            height=38,
        )
        self.entry_quick_tts.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=12)
        self.entry_quick_tts.bind("<Return>", lambda _e: self.speak_quick_input())

        self.btn_quick_speak = ctk.CTkButton(
            self.tts_quick_frame,
            text="🗣️ Speak",
            fg_color="#00E676",
            text_color="#000000",
            hover_color="#00C853",
            height=38,
            width=110,
            font=ctk.CTkFont(weight="bold"),
            command=self.speak_quick_input,
        )
        self.btn_quick_speak.pack(side="right", padx=(0, 15), pady=12)

        # Settings
        self.settings_frame = ctk.CTkFrame(
            self.tab_tts, fg_color="#141419", corner_radius=12, border_width=1, border_color="#1F1F28"
        )
        self.settings_frame.pack(fill="x", padx=10, pady=6)

        self.btn_file = ctk.CTkButton(
            self.settings_frame,
            text="📂 Load Document (PDF, DOCX, PPTX, TXT)",
            fg_color="#2979FF",
            hover_color="#1565C0",
            height=36,
            font=ctk.CTkFont(weight="bold"),
            command=self.browse_file,
        )
        self.btn_file.grid(row=0, column=0, padx=15, pady=10, sticky="w")

        self.lbl_file_path = ctk.CTkLabel(
            self.settings_frame, text="No document selected", text_color="#6C6C80", font=ctk.CTkFont(size=12)
        )
        self.lbl_file_path.grid(row=0, column=1, columnspan=3, padx=10, pady=10, sticky="w")

        self.lbl_stats = ctk.CTkLabel(
            self.settings_frame, text="0 words • ~0s", text_color="#6C6C80", font=ctk.CTkFont(size=12)
        )
        self.lbl_stats.grid(row=0, column=4, columnspan=2, padx=15, pady=10, sticky="e")

        self.lbl_voice = ctk.CTkLabel(self.settings_frame, text="Voice:", font=ctk.CTkFont(size=13))
        self.lbl_voice.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="w")

        self.combo_voice = ctk.CTkOptionMenu(
            self.settings_frame,
            values=list(TTSEngine.VOICES.keys()),
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=240,
        )
        self.combo_voice.grid(row=1, column=1, padx=8, pady=(0, 10), sticky="w")

        self.lbl_rate = ctk.CTkLabel(self.settings_frame, text="Speed:", font=ctk.CTkFont(size=13))
        self.lbl_rate.grid(row=1, column=2, padx=(10, 4), pady=(0, 10), sticky="w")

        self.combo_rate = ctk.CTkOptionMenu(
            self.settings_frame,
            values=["-25%", "-10%", "+0%", "+15%", "+30%", "+50%"],
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=90,
            command=lambda _v: self._update_text_stats(),
        )
        self.combo_rate.set("+0%")
        self.combo_rate.grid(row=1, column=3, padx=4, pady=(0, 10), sticky="w")

        self.lbl_pitch = ctk.CTkLabel(self.settings_frame, text="Pitch:", font=ctk.CTkFont(size=13))
        self.lbl_pitch.grid(row=1, column=4, padx=(10, 4), pady=(0, 10), sticky="w")

        self.combo_pitch = ctk.CTkOptionMenu(
            self.settings_frame,
            values=["-20Hz", "-10Hz", "+0Hz", "+10Hz", "+20Hz"],
            fg_color="#0B0B0E",
            button_color="#262633",
            button_hover_color="#38384D",
            width=95,
        )
        self.combo_pitch.set("+0Hz")
        self.combo_pitch.grid(row=1, column=5, padx=(4, 15), pady=(0, 10), sticky="w")

        # Workspace
        self.txt_tts_input = ctk.CTkTextbox(
            self.tab_tts,
            wrap="word",
            fg_color="#0B0B0E",
            text_color="#E0E0E5",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            undo=True,
        )
        self.txt_tts_input.pack(fill="both", expand=True, padx=10, pady=8)
        self.txt_tts_input._textbox.configure(spacing1=3, spacing2=2, spacing3=5, padx=14, pady=12)
        self.txt_tts_input.bind("<KeyRelease>", lambda _e: self._update_text_stats())

        # Controls
        self.ctrl_frame = ctk.CTkFrame(
            self.tab_tts, fg_color="#141419", corner_radius=12, border_width=1, border_color="#1F1F28"
        )
        self.ctrl_frame.pack(fill="x", padx=10, pady=8)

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
            text="Play / Pause",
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

        self.btn_export_mp3 = ctk.CTkButton(
            self.ctrl_frame,
            text="💾 Save MP3",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=40,
            state="disabled",
            command=self.export_mp3,
        )
        self.btn_export_mp3.pack(side="left", padx=8, pady=12)

        self.btn_clear_tts = ctk.CTkButton(
            self.ctrl_frame,
            text="🗑️ Clear",
            fg_color="#262633",
            hover_color="#3B3B52",
            height=40,
            width=75,
            command=self._clear_tts_workspace,
        )
        self.btn_clear_tts.pack(side="left", padx=8, pady=12)

        ctk.CTkLabel(self.ctrl_frame, text="Vol:", font=ctk.CTkFont(size=12)).pack(
            side="right", padx=(6, 15), pady=12
        )
        self.slider_volume = ctk.CTkSlider(
            self.ctrl_frame,
            from_=0.0,
            to=1.0,
            width=110,
            command=self.tts_engine.set_playback_volume,
        )
        self.slider_volume.set(1.0)
        self.slider_volume.pack(side="right", padx=6, pady=12)

    # --- STATS ---
    def _update_text_stats(self):
        text = self.txt_tts_input.get("1.0", tk.END).strip()
        words = len(text.split()) if text else 0
        rate_str = self.combo_rate.get().replace("%", "")
        try:
            rate_mult = 1.0 + (int(rate_str) / 100.0)
        except ValueError:
            rate_mult = 1.0
        est_seconds = int((words / (150.0 * max(0.5, rate_mult))) * 60) if words else 0
        if est_seconds >= 60:
            dur = f"~{est_seconds // 60}m {est_seconds % 60}s"
        else:
            dur = f"~{est_seconds}s"
        self.lbl_stats.configure(text=f"{words} words • {dur}")

    # --- STT DICTATION ---
    def toggle_stt_dictation(self):
        if not self.stt_engine.is_dictating:
            lang_label = self.combo_stt_lang.get()
            lang_code = STTEngine.LANGUAGES.get(lang_label, "en-US")
            mic_idx = self._mic_map.get(self.combo_stt_mic.get())

            self.btn_dictate_stt.configure(text="🛑 Stop Listening", fg_color="#FF5252")
            self.lbl_status.configure(text="● Calibrating microphone...", text_color="#FFD54F")
            self.progress_bar.configure(mode="indeterminate", progress_color="#FF1744")
            self.progress_bar.start()
            self.pulse_container_stt.start_pulse(color_theme="red")

            self.stt_engine.start_toggle_dictation(
                on_success=lambda t: self.after(0, self._on_stt_success, t),
                on_error=lambda e: self.after(0, self._on_stt_failure, e),
                on_ready=lambda: self.after(0, self._on_stt_ready),
                language=lang_code,
                device_index=mic_idx,
                clean_fillers=bool(self.chk_clean_fillers.get()),
            )
        else:
            self.stt_engine.stop_dictation()
            self._reset_stt_ui()
            self.lbl_status.configure(text="● Dictation stopped.", text_color="#00E676")

    def _on_stt_ready(self):
        if self.stt_engine.is_dictating:
            self.lbl_status.configure(
                text="● Listening continuously... Click Stop when done", text_color="#FF1744"
            )

    def _on_stt_success(self, text: str):
        existing = self.txt_stt_preview.get("1.0", "end-1c")
        if existing and not existing.endswith((" ", "\n")) and not text.startswith("\n"):
            self.txt_stt_preview.insert(tk.END, f" {text}")
        else:
            self.txt_stt_preview.insert(tk.END, text)
        self.txt_stt_preview.see(tk.END)
        self.lbl_status.configure(text="● Transcribed phrase!", text_color="#00E676")

    def _on_stt_failure(self, err_msg: str):
        if not self.stt_engine.is_dictating:
            self._reset_stt_ui()
        self.lbl_status.configure(text=f"● STT: {err_msg}", text_color="#FF5252")

    def _reset_stt_ui(self):
        self.btn_dictate_stt.configure(text="🎙️ Dictate Speech", fg_color="#FF1744")
        self.pulse_container_stt.stop_pulse()
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate", progress_color="#00E676")
        self.progress_bar.set(0.0)

    # --- STT ACTIONS ---
    def action_copy_text(self):
        text = self.txt_stt_preview.get("1.0", tk.END).strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.lbl_status.configure(text="● Copied text to clipboard!", text_color="#00E676")

    def action_export_text(self):
        text = self.txt_stt_preview.get("1.0", tk.END).strip()
        if text:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".docx",
                filetypes=[("Word Document", "*.docx"), ("Text File", "*.txt")],
            )
            if file_path:
                try:
                    DocumentParser.export_text(text, file_path)
                    self.lbl_status.configure(
                        text=f"● Saved to {os.path.basename(file_path)}", text_color="#00E676"
                    )
                except Exception as e:
                    self.lbl_status.configure(text=f"● Export Error: {e}", text_color="#FF5252")

    def action_transcribe_audio_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Audio Files", "*.wav *.flac *.aiff *.aif"), ("All Files", "*.*")]
        )
        if not file_path:
            return
        lang_code = STTEngine.LANGUAGES.get(self.combo_stt_lang.get(), "en-US")
        clean_fillers = bool(self.chk_clean_fillers.get())
        self.lbl_status.configure(
            text=f"● Transcribing {os.path.basename(file_path)}...", text_color="#FFD54F"
        )
        self.progress_bar.configure(mode="indeterminate", progress_color="#00E676")
        self.progress_bar.start()

        def _worker():
            try:
                text = self.stt_engine.transcribe_audio_file(
                    file_path, language=lang_code, clean_fillers=clean_fillers
                )
                self.after(0, self._on_file_transcribe_done, text)
            except Exception as e:
                self.after(0, self._on_file_transcribe_err, str(e))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_file_transcribe_done(self, text: str):
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(1.0)
        self._on_stt_success(text)
        self.lbl_status.configure(text="● Audio file transcribed!", text_color="#00E676")

    def _on_file_transcribe_err(self, err: str):
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.lbl_status.configure(text=f"● STT File Error: {err[:120]}", text_color="#FF5252")

    def action_send_to_tts(self):
        text = self.txt_stt_preview.get("1.0", tk.END).strip()
        if text:
            self.txt_tts_input.delete("1.0", tk.END)
            self.txt_tts_input.insert("1.0", text)
            self._update_text_stats()
            self.tabview.set("🔊 Text-to-Speech (TTS)")
            self.lbl_status.configure(text="● Transferred text to TTS workspace!", text_color="#00E676")

    # --- TTS QUICK SPEAK ---
    def speak_quick_input(self):
        text = self.entry_quick_tts.get().strip()
        if text:
            self.txt_tts_input.delete("1.0", tk.END)
            self.txt_tts_input.insert("1.0", text)
            self._update_text_stats()
            self.start_generation_thread()

    # --- TTS ENGINE ---
    def browse_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Supported Documents", "*.pdf *.docx *.pptx *.txt"), ("All Files", "*.*")]
        )
        if not file_path:
            return
        self.stop_playback()
        self.lbl_file_path.configure(text=f"Loading {os.path.basename(file_path)}...", text_color="#FFD54F")
        self.lbl_status.configure(text="● Extracting document text...", text_color="#FFD54F")

        def _parse_worker():
            try:
                extracted = DocumentParser.extract_text(file_path)
                self.after(0, self._on_file_parsed, file_path, extracted)
            except Exception as e:
                self.after(0, self._on_file_parse_error, str(e))

        threading.Thread(target=_parse_worker, daemon=True).start()

    def _on_file_parsed(self, file_path: str, extracted: str):
        self.lbl_file_path.configure(text=os.path.basename(file_path), text_color="#00E676")
        self.txt_tts_input.delete("1.0", tk.END)
        self.txt_tts_input.insert("1.0", extracted)
        self._update_text_stats()
        self.lbl_status.configure(text="● Document loaded!", text_color="#00E676")

    def _on_file_parse_error(self, err_msg: str):
        self.lbl_file_path.configure(text="Load failed", text_color="#FF5252")
        self.lbl_status.configure(text=f"● Parse Error: {err_msg}", text_color="#FF5252")

    def start_generation_thread(self):
        text = self.txt_tts_input.get("1.0", tk.END).strip()
        if not text:
            return

        voice_key = self.combo_voice.get()
        rate = self.combo_rate.get()
        pitch = self.combo_pitch.get()
        synth_key = (text, voice_key, rate, pitch)

        if synth_key == self.last_synthesized_key and self.tts_engine.current_audio_file and os.path.isfile(self.tts_engine.current_audio_file):
            self._on_generation_success(synth_key)
            return

        self.stop_playback()
        self.is_synthesizing = True
        self.btn_generate.configure(state="disabled")
        self.lbl_status.configure(text="● Synthesizing Neural Audio...", text_color="#FFD54F")
        self.progress_bar.configure(mode="determinate", progress_color="#00E676")
        self.progress_bar.set(0.0)

        threading.Thread(
            target=self._async_pipeline, args=(text, voice_key, rate, pitch, synth_key), daemon=True
        ).start()

    def _async_pipeline(self, text: str, voice_key: str, rate: str, pitch: str, synth_key: tuple):
        try:
            def _on_prog(done: int, total: int):
                if total > 0:
                    self.after(0, self.progress_bar.set, done / total)

            def _on_first_chunk(first_path: str):
                self.after(0, self._on_stream_started, first_path)

            self.tts_engine.generate_audio_sync(
                text,
                voice_key,
                rate,
                pitch=pitch,
                on_progress=_on_prog,
                on_first_chunk_ready=_on_first_chunk,
            )
            self.after(0, self._on_generation_success, synth_key)
        except Exception as e:
            self.after(0, self._on_generation_failure, str(e))

    def _on_stream_started(self, first_path: str):
        if not self.is_playing:
            self.btn_play.configure(state="normal", fg_color="#FFB300", text="Pause")
            self.btn_stop.configure(state="normal", fg_color="#FF5252")
            self.lbl_status.configure(text="● Streaming Neural Audio...", text_color="#00E676")
            self.tts_engine.play_audio(volume=self.slider_volume.get(), file_path=first_path)
            self.is_playing = True
            self.is_paused = False
            self._schedule_playback_poll()

    def _on_generation_success(self, synth_key: tuple):
        self.is_synthesizing = False
        self.last_synthesized_key = synth_key
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(1.0)
        self.btn_generate.configure(state="normal")
        self.btn_play.configure(state="normal", fg_color="#FFB300", text="Pause")
        self.btn_stop.configure(state="normal", fg_color="#FF5252")
        self.btn_export_mp3.configure(state="normal", fg_color="#2979FF")

        if not self.is_playing:
            self.lbl_status.configure(text="● Playing Neural Audio", text_color="#00E676")
            self.tts_engine.play_audio(volume=self.slider_volume.get())
            self.is_playing = True
            self.is_paused = False
            self._schedule_playback_poll()

    def _on_generation_failure(self, err_msg: str):
        self.is_synthesizing = False
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(0.0)
        self.btn_generate.configure(state="normal")
        if "403" in err_msg and "speech.platform.bing.com" in err_msg:
            short_err = "Edge-TTS rejected connection (HTTP 403). Check network/clock or update edge-tts."
        else:
            short_err = err_msg.splitlines()[0][:120]
        self.lbl_status.configure(text=f"● Error: {short_err}", text_color="#FF5252")

    def _schedule_playback_poll(self):
        if self._playback_poll_id is not None:
            try:
                self.after_cancel(self._playback_poll_id)
            except Exception:
                pass
        self._playback_poll_id = self.after(250, self._poll_playback)

    def _poll_playback(self):
        self._playback_poll_id = None
        if self.is_playing and not self.is_paused:
            if self.tts_engine.is_busy():
                elapsed = self.tts_engine.get_elapsed_seconds()
                mins, secs = divmod(elapsed, 60)
                prefix = "Streaming" if self.is_synthesizing else "Playing"
                self.lbl_status.configure(
                    text=f"● {prefix} Neural Audio ({mins:02d}:{secs:02d})",
                    text_color="#00E676",
                )
            else:
                if self.tts_engine.advance_queue(volume=self.slider_volume.get()):
                    self._schedule_playback_poll()
                    return
                if self.is_synthesizing or self.tts_engine.has_queued_chunks():
                    self._schedule_playback_poll()
                    return
                self.is_playing = False
                self.is_paused = False
                self.btn_play.configure(text="Replay", fg_color="#2979FF")
                self.lbl_status.configure(text="● Playback finished", text_color="#00E676")
                return
            self._schedule_playback_poll()

    def toggle_playback(self):
        if not self.is_playing and not self.is_paused:
            self.tts_engine.play_audio(volume=self.slider_volume.get())
            self.is_playing = True
            self.btn_play.configure(text="Pause", fg_color="#FFB300")
            self.lbl_status.configure(text="● Playing Neural Audio", text_color="#00E676")
            self._schedule_playback_poll()
        elif self.is_playing and not self.is_paused:
            self.tts_engine.pause_audio()
            self.is_playing = False
            self.is_paused = True
            self.btn_play.configure(text="Resume", fg_color="#2979FF")
            self.lbl_status.configure(text="● Paused", text_color="#FFD54F")
        elif self.is_paused:
            self.tts_engine.unpause_audio()
            self.is_playing = True
            self.is_paused = False
            self.btn_play.configure(text="Pause", fg_color="#FFB300")
            self.lbl_status.configure(text="● Playing Neural Audio", text_color="#00E676")
            self._schedule_playback_poll()

    def stop_playback(self):
        if self._playback_poll_id is not None:
            try:
                self.after_cancel(self._playback_poll_id)
            except Exception:
                pass
            self._playback_poll_id = None
        self.tts_engine.stop_audio()
        self.is_playing = False
        self.is_paused = False
        self.btn_play.configure(text="Play / Pause", fg_color="#262633", state="disabled")
        self.btn_stop.configure(fg_color="#262633", state="disabled")

    def export_mp3(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".mp3",
            filetypes=[("MP3 Audio", "*.mp3")],
        )
        if file_path:
            try:
                saved = self.tts_engine.export_audio(file_path)
                self.lbl_status.configure(
                    text=f"● Exported audio to {os.path.basename(saved)}", text_color="#00E676"
                )
            except Exception as e:
                self.lbl_status.configure(text=f"● Export Error: {e}", text_color="#FF5252")

    def _clear_tts_workspace(self):
        self.stop_playback()
        self.txt_tts_input.delete("1.0", tk.END)
        self.lbl_file_path.configure(text="No document selected", text_color="#6C6C80")
        self._update_text_stats()
        self.lbl_status.configure(text="● Cleared TTS workspace", text_color="#00E676")

    def _bind_shortcuts(self):
        self.bind("<Control-Return>", lambda _e: self.start_generation_thread())
        self.bind("<Control-s>", self._shortcut_export)
        self.bind("<Escape>", self._shortcut_stop)

    def _shortcut_export(self, _event=None):
        if self.tabview.get() == "🎙️ Speech-to-Text (STT)":
            self.action_export_text()
        elif self.btn_export_mp3.cget("state") == "normal":
            self.export_mp3()

    def _shortcut_stop(self, _event=None):
        if self.stt_engine.is_dictating:
            self.toggle_stt_dictation()
        elif self.is_playing or self.is_paused:
            self.stop_playback()

    def _load_config(self):
        if not os.path.isfile(self._config_path):
            return
        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if not isinstance(cfg, dict):
                return
            if cfg.get("voice") in TTSEngine.VOICES:
                self.combo_voice.set(cfg["voice"])
            if cfg.get("rate") in ["-25%", "-10%", "+0%", "+15%", "+30%", "+50%"]:
                self.combo_rate.set(cfg["rate"])
            if cfg.get("pitch") in ["-20Hz", "-10Hz", "+0Hz", "+10Hz", "+20Hz"]:
                self.combo_pitch.set(cfg["pitch"])
            if isinstance(cfg.get("volume"), (int, float)):
                self.slider_volume.set(max(0.0, min(1.0, float(cfg["volume"]))))
            if cfg.get("stt_language") in STTEngine.LANGUAGES:
                self.combo_stt_lang.set(cfg["stt_language"])
            if cfg.get("stt_mic") in self._mic_map:
                self.combo_stt_mic.set(cfg["stt_mic"])
            if cfg.get("clean_fillers") is False:
                self.chk_clean_fillers.deselect()
            if cfg.get("active_tab") in ("🎙️ Speech-to-Text (STT)", "🔊 Text-to-Speech (TTS)"):
                self.tabview.set(cfg["active_tab"])
        except Exception:
            pass

    def _save_config(self):
        cfg = {
            "voice": self.combo_voice.get(),
            "rate": self.combo_rate.get(),
            "pitch": self.combo_pitch.get(),
            "volume": round(float(self.slider_volume.get()), 2),
            "stt_language": self.combo_stt_lang.get(),
            "stt_mic": self.combo_stt_mic.get(),
            "clean_fillers": bool(self.chk_clean_fillers.get()),
            "active_tab": self.tabview.get(),
        }
        try:
            with open(self._config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception:
            pass

    def _on_close(self):
        self._save_config()
        self.stt_engine.stop_dictation()
        self.stop_playback()
        self.tts_engine.shutdown(clean_cache=True)
        self.destroy()


if __name__ == "__main__":
    app = VocalFlowApp()
    app.mainloop()
