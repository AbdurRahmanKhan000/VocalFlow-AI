import threading
import time
import customtkinter as ctk

class AnimatedPulseFrame(ctk.CTkFrame):
    """Accent border frame with smooth pulsing glow animations."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.is_animating = False
        self._glow_thread = None

    def start_pulse(self):
        if not self.is_animating:
            self.is_animating = True
            self._glow_thread = threading.Thread(target=self._animate_loop, daemon=True)
            self._glow_thread.start()

    def stop_pulse(self):
        self.is_animating = False
        self.configure(border_color="#1E1E2E")

    def _animate_loop(self):
        # Oscillate border color between dark slate and vibrant cyan/purple
        colors = ["#1E1E2E", "#2A2A40", "#3B3B58", "#1E88E5", "#00E676", "#1E88E5", "#3B3B58", "#2A2A40"]
        idx = 0
        while self.is_animating:
            color = colors[idx % len(colors)]
            self.after(0, lambda c=color: self.configure(border_color=c, border_width=2))
            idx += 1
            time.sleep(0.12)