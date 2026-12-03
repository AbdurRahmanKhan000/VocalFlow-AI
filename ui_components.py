import customtkinter as ctk


class AnimatedPulseFrame(ctk.CTkFrame):
    """Accent frame with smooth animated glowing border states using Tk's event loop."""

    THEMES = {
        "red": [
            "#1E1E2E", "#4A1525", "#80122B", "#FF1744",
            "#FF5252", "#FF1744", "#80122B", "#4A1525",
        ],
        "cyan": [
            "#1E1E2E", "#2A2A40", "#3B3B58", "#1E88E5",
            "#00E676", "#1E88E5", "#3B3B58", "#2A2A40",
        ],
    }

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.is_animating = False
        self._after_id = None
        self._step_idx = 0
        self._colors = self.THEMES["cyan"]

    def start_pulse(self, color_theme: str = "cyan"):
        self._colors = self.THEMES.get(color_theme, self.THEMES["cyan"])
        if not self.is_animating:
            self.is_animating = True
            self._step_idx = 0
            self._animate_step()

    def stop_pulse(self):
        self.is_animating = False
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self.configure(border_color="#1E1E2E")

    def _animate_step(self):
        if not self.is_animating:
            return
        color = self._colors[self._step_idx % len(self._colors)]
        self.configure(border_color=color, border_width=2)
        self._step_idx += 1
        self._after_id = self.after(120, self._animate_step)
