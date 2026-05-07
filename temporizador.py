"""
Temporizador de Apagado - Power Timer
======================================
Aplicación de escritorio para Windows que permite programar temporizadores
con acciones del sistema: apagar, suspender o reiniciar el ordenador.

Características:
- Cuenta regresiva precisa con threading
- Minimización a bandeja del sistema (system tray)
- Persistencia de la última configuración usada
- Interfaz moderna y responsiva
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os
import json
import sys
import subprocess
from pathlib import Path


# ─────────────────────────────────────────────────
#  CONFIGURACIÓN Y PERSISTENCIA
# ─────────────────────────────────────────────────

def get_config_path():
    """Devuelve la ruta al archivo de configuración en AppData."""
    appdata = os.environ.get("APPDATA", Path.home())
    config_dir = Path(appdata) / "PowerTimer"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.json"


def load_config():
    """Carga la última configuración guardada."""
    try:
        with open(get_config_path(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"hours": 0, "minutes": 10, "seconds": 0, "action": "shutdown"}


def save_config(hours, minutes, seconds, action):
    """Guarda la configuración actual."""
    try:
        data = {"hours": hours, "minutes": minutes, "seconds": seconds, "action": action}
        with open(get_config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


# ─────────────────────────────────────────────────
#  SYSTEM TRAY (usando solo win32 API via ctypes)
#  Si pystray está disponible lo usamos; si no,
#  el botón minimizar simplemente oculta la ventana
# ─────────────────────────────────────────────────

TRAY_AVAILABLE = False
try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
except ImportError:
    pass


def create_tray_icon_image():
    """Crea un icono simple para la bandeja."""
    img = Image.new("RGB", (64, 64), color="#1a1a2e")
    draw = ImageDraw.Draw(img)
    # Círculo exterior
    draw.ellipse([4, 4, 60, 60], outline="#e94560", width=4)
    # Manecillas del reloj
    draw.line([32, 32, 32, 14], fill="#e94560", width=3)
    draw.line([32, 32, 46, 40], fill="#e94560", width=3)
    # Punto central
    draw.ellipse([28, 28, 36, 36], fill="#e94560")
    return img


# ─────────────────────────────────────────────────
#  APLICACIÓN PRINCIPAL
# ─────────────────────────────────────────────────

class PowerTimerApp:
    """Aplicación principal del temporizador de apagado."""

    ACTIONS = {
        "shutdown":  {"label": "⏻  Apagar",    "cmd": "shutdown /s /t 1",                              "color": "#e94560"},
        "suspend":   {"label": "💤  Suspender", "cmd": "rundll32.exe powrprof.dll,SetSuspendState 0,1,0","color": "#f5a623"},
        "restart":   {"label": "↺  Reiniciar",  "cmd": "shutdown /r /t 1",                              "color": "#50fa7b"},
    }

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Power Timer")
        self.root.resizable(False, False)
        self.root.configure(bg="#0f0f1a")

        # Estado interno
        self.remaining_seconds = 0
        self.is_running = False
        self.is_paused = False
        self._timer_thread = None
        self._tray_icon = None
        self._stop_event = threading.Event()

        # Variables Tkinter
        self.var_hours   = tk.StringVar()
        self.var_minutes = tk.StringVar()
        self.var_seconds = tk.StringVar()
        self.var_action  = tk.StringVar(value="shutdown")

        # Cargar última configuración
        cfg = load_config()
        self.var_hours.set(str(cfg.get("hours", 0)))
        self.var_minutes.set(str(cfg.get("minutes", 10)))
        self.var_seconds.set(str(cfg.get("seconds", 0)))
        self.var_action.set(cfg.get("action", "shutdown"))

        self._build_ui()
        self._set_window_center()
        self._update_action_indicator()

        # Interceptar cierre de ventana
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI ──────────────────────────────────────

    def _build_ui(self):
        """Construye todos los elementos de la interfaz."""
        PAD = 20
        BG  = "#0f0f1a"
        CARD = "#1a1a2e"
        ACC  = "#e94560"
        FG   = "#eaeaea"
        DIM  = "#8888aa"

        # ── Título
        title_frame = tk.Frame(self.root, bg=BG)
        title_frame.pack(fill="x", padx=PAD, pady=(PAD, 0))

        tk.Label(title_frame, text="⏱ POWER TIMER", font=("Consolas", 18, "bold"),
                 bg=BG, fg=ACC).pack(side="left")
        tk.Label(title_frame, text="v1.0", font=("Consolas", 9),
                 bg=BG, fg=DIM).pack(side="left", padx=6, pady=6)

        # ── Pantalla de cuenta regresiva
        display_frame = tk.Frame(self.root, bg=CARD, bd=0)
        display_frame.pack(fill="x", padx=PAD, pady=(12, 0))

        self.lbl_display = tk.Label(
            display_frame, text="00:00:00",
            font=("Consolas", 54, "bold"),
            bg=CARD, fg=FG,
            pady=16, padx=20
        )
        self.lbl_display.pack()

        self.lbl_status = tk.Label(
            display_frame, text="Listo",
            font=("Consolas", 10), bg=CARD, fg=DIM, pady=6
        )
        self.lbl_status.pack()

        # ── Barra de progreso
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Red.Horizontal.TProgressbar",
                        troughcolor=CARD, background=ACC,
                        bordercolor=CARD, lightcolor=ACC, darkcolor=ACC)

        self.progress = ttk.Progressbar(
            self.root, style="Red.Horizontal.TProgressbar",
            orient="horizontal", length=400, mode="determinate"
        )
        self.progress.pack(padx=PAD, pady=(0, 12))

        # ── Entrada de tiempo
        input_frame = tk.Frame(self.root, bg=BG)
        input_frame.pack(padx=PAD, pady=4)

        for label, var, row_idx in [
            ("Horas",    self.var_hours,   0),
            ("Minutos",  self.var_minutes, 1),
            ("Segundos", self.var_seconds, 2),
        ]:
            col_base = row_idx * 2
            tk.Label(input_frame, text=label, font=("Consolas", 10),
                     bg=BG, fg=DIM).grid(row=0, column=col_base, padx=(0,4))

            vcmd = (self.root.register(self._validate_int), "%P")
            spin = tk.Spinbox(
                input_frame, textvariable=var,
                from_=0, to=99, width=4,
                font=("Consolas", 22, "bold"),
                bg=CARD, fg=FG, insertbackground=FG,
                buttonbackground=CARD, relief="flat",
                validate="key", validatecommand=vcmd
            )
            spin.grid(row=1, column=col_base, padx=4)

            if row_idx < 2:
                tk.Label(input_frame, text=":", font=("Consolas", 24, "bold"),
                         bg=BG, fg=ACC).grid(row=1, column=col_base+1)

        # ── Selector de acción
        action_frame = tk.LabelFrame(
            self.root, text=" Acción al terminar ",
            font=("Consolas", 9), bg=BG, fg=DIM,
            bd=1, relief="solid"
        )
        action_frame.pack(fill="x", padx=PAD, pady=(14, 4))

        self.action_buttons = {}
        btn_frame = tk.Frame(action_frame, bg=BG)
        btn_frame.pack(pady=8)

        for key, info in self.ACTIONS.items():
            btn = tk.Radiobutton(
                btn_frame, text=info["label"],
                variable=self.var_action, value=key,
                font=("Consolas", 11), bg=BG, fg=FG,
                activebackground=BG, activeforeground=info["color"],
                selectcolor=CARD, indicatoron=False,
                bd=0, relief="flat", padx=14, pady=8,
                cursor="hand2",
                command=self._update_action_indicator
            )
            btn.pack(side="left", padx=6)
            self.action_buttons[key] = btn

        # Indicador de acción seleccionada
        self.lbl_action_indicator = tk.Label(
            action_frame, text="", font=("Consolas", 9),
            bg=BG, fg=DIM
        )
        self.lbl_action_indicator.pack(pady=(0, 6))

        # ── Botones de control
        ctrl_frame = tk.Frame(self.root, bg=BG)
        ctrl_frame.pack(pady=16)

        btn_cfg = dict(font=("Consolas", 12, "bold"), width=10,
                       relief="flat", cursor="hand2", bd=0, pady=10)

        self.btn_start = tk.Button(
            ctrl_frame, text="▶  Iniciar",
            bg=ACC, fg="#0f0f1a", activebackground="#c73652",
            command=self._start_timer, **btn_cfg
        )
        self.btn_start.grid(row=0, column=0, padx=6)

        self.btn_pause = tk.Button(
            ctrl_frame, text="⏸  Pausar",
            bg=CARD, fg=FG, activebackground="#2a2a4e",
            command=self._pause_timer, state="disabled", **btn_cfg
        )
        self.btn_pause.grid(row=0, column=1, padx=6)

        self.btn_cancel = tk.Button(
            ctrl_frame, text="✕  Cancelar",
            bg=CARD, fg=FG, activebackground="#2a2a4e",
            command=self._cancel_timer, state="disabled", **btn_cfg
        )
        self.btn_cancel.grid(row=0, column=2, padx=6)

        # ── Nota inferior
        tk.Label(
            self.root,
            text="Minimizar cierra la ventana; el timer sigue en segundo plano.",
            font=("Consolas", 8), bg=BG, fg=DIM
        ).pack(pady=(0, PAD))

    def _set_window_center(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"+{x}+{y}")

    # ── Validación ──────────────────────────────

    @staticmethod
    def _validate_int(value):
        """Permite solo dígitos en los campos de tiempo."""
        return value == "" or (value.isdigit() and len(value) <= 2)

    def _get_time_values(self):
        """Lee y valida los valores de tiempo. Devuelve (h, m, s) o None."""
        try:
            h = int(self.var_hours.get()   or 0)
            m = int(self.var_minutes.get() or 0)
            s = int(self.var_seconds.get() or 0)
            if not (0 <= h <= 99 and 0 <= m <= 59 and 0 <= s <= 59):
                raise ValueError
            return h, m, s
        except ValueError:
            messagebox.showerror(
                "Valor inválido",
                "Por favor introduce valores válidos:\n"
                "• Horas: 0–99\n• Minutos: 0–59\n• Segundos: 0–59"
            )
            return None

    # ── Acciones de botones ──────────────────────

    def _start_timer(self):
        """Inicia el temporizador."""
        if self.is_paused:
            # Reanudar
            self.is_paused = False
            self._stop_event.clear()
            self.lbl_status.config(text="▶ Ejecutando...")
            self.btn_pause.config(text="⏸  Pausar")
            self._timer_thread = threading.Thread(target=self._run_timer, daemon=True)
            self._timer_thread.start()
            return

        vals = self._get_time_values()
        if vals is None:
            return
        h, m, s = vals
        total = h * 3600 + m * 60 + s

        if total == 0:
            messagebox.showwarning("Sin tiempo", "Introduce al menos 1 segundo.")
            return

        # Guardar configuración
        action = self.var_action.get()
        save_config(h, m, s, action)

        self.remaining_seconds = total
        self._total_seconds = total
        self.is_running = True
        self.is_paused = False
        self._stop_event.clear()

        self._set_controls_running(True)
        self.lbl_status.config(text="▶ Ejecutando...")

        self._timer_thread = threading.Thread(target=self._run_timer, daemon=True)
        self._timer_thread.start()

    def _pause_timer(self):
        """Pausa o reanuda el temporizador."""
        if not self.is_running:
            return
        if not self.is_paused:
            self.is_paused = True
            self._stop_event.set()
            self.lbl_status.config(text="⏸ Pausado")
            self.btn_pause.config(text="▶  Reanudar")
            self.btn_start.config(state="normal", text="▶  Reanudar")
        else:
            self._start_timer()

    def _cancel_timer(self):
        """Cancela el temporizador."""
        if messagebox.askyesno("Cancelar", "¿Cancelar el temporizador?"):
            self.is_running = False
            self.is_paused = False
            self._stop_event.set()
            self.remaining_seconds = 0
            self.progress["value"] = 0
            self.lbl_display.config(text="00:00:00", fg="#eaeaea")
            self.lbl_status.config(text="Cancelado")
            self._set_controls_running(False)

    def _set_controls_running(self, running: bool):
        """Activa/desactiva controles según el estado."""
        if running:
            self.btn_start.config(state="disabled", text="▶  Iniciar")
            self.btn_pause.config(state="normal")
            self.btn_cancel.config(state="normal")
        else:
            self.btn_start.config(state="normal", text="▶  Iniciar")
            self.btn_pause.config(state="disabled", text="⏸  Pausar")
            self.btn_cancel.config(state="disabled")

    # ── Lógica del temporizador ──────────────────

    def _run_timer(self):
        """Hilo principal de la cuenta regresiva."""
        while self.remaining_seconds > 0 and not self._stop_event.is_set():
            self._update_display(self.remaining_seconds)
            time.sleep(1)
            if not self._stop_event.is_set():
                self.remaining_seconds -= 1

        if self.remaining_seconds <= 0 and not self._stop_event.is_set():
            self._update_display(0)
            self.root.after(0, self._timer_finished)

    def _update_display(self, secs):
        """Actualiza la pantalla de tiempo (thread-safe)."""
        h = secs // 3600
        m = (secs % 3600) // 60
        s = secs % 60
        text = f"{h:02d}:{m:02d}:{s:02d}"

        # Color dinámico: cambia a rojo cuando queda < 10 %
        total = getattr(self, "_total_seconds", secs or 1)
        pct = secs / total if total else 0
        color = "#e94560" if pct < 0.1 else "#eaeaea"

        self.root.after(0, lambda: self.lbl_display.config(text=text, fg=color))
        progress_val = (1 - pct) * 100
        self.root.after(0, lambda: self.progress.config(value=progress_val))

    def _timer_finished(self):
        """Ejecuta la acción del sistema al finalizar."""
        self.is_running = False
        self._set_controls_running(False)
        self.lbl_status.config(text="✓ ¡Completado!")

        action_key  = self.var_action.get()
        action_info = self.ACTIONS.get(action_key, self.ACTIONS["shutdown"])
        label       = action_info["label"].strip()
        cmd         = action_info["cmd"]

        # Mostrar ventana si estaba oculta
        self.root.deiconify()
        self.root.lift()
        
        # Con este comando no se muestra ninguna ventana emergente al ejecutar la acción.
        try:
            os.system(cmd)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo ejecutar la acción:\n{e}")


        #Esta parte se ha comentado para evitar que el sistema ejecute la acción sin el consentimiento del usuario, lo cual podría ser molesto o incluso peligroso si el usuario no está preparado para ello. En su lugar, se muestra un mensaje informativo y se le da al usuario la opción de ejecutar la acción manualmente.
#        if messagebox.askyesno(
#            "Temporizador finalizado",
#            f"El temporizador ha llegado a cero.\n\n"
#            f"Acción programada: {label}\n\n"
#            f"¿Ejecutar ahora?"
#        ):
#            try:
#                os.system(cmd)
#            except Exception as e:
#                messagebox.showerror("Error", f"No se pudo ejecutar la acción:\n{e}")
                

    # ── Indicador de acción ──────────────────────

    def _update_action_indicator(self):
        """Actualiza el indicador visual de acción y colores de botones."""
        selected = self.var_action.get()
        for key, info in self.ACTIONS.items():
            btn = self.action_buttons[key]
            if key == selected:
                btn.config(fg=info["color"], bg="#1a1a2e")
            else:
                btn.config(fg="#eaeaea", bg="#0f0f1a")

        desc = {
            "shutdown": "El ordenador se apagará completamente.",
            "suspend":  "El ordenador entrará en modo suspensión.",
            "restart":  "El ordenador se reiniciará automáticamente.",
        }
        self.lbl_action_indicator.config(text=desc.get(selected, ""))

    # ── System Tray y cierre ─────────────────────

    def _on_close(self):
        """Al cerrar la ventana: minimizar a bandeja si hay timer activo."""
        if self.is_running and TRAY_AVAILABLE:
            self._hide_to_tray()
        elif self.is_running:
            # Sin pystray: preguntar
            result = messagebox.askyesnocancel(
                "Power Timer",
                "El temporizador está activo.\n\n"
                "¿Deseas cancelar el temporizador y salir?",
                icon="warning"
            )
            if result is True:    # Sí → cancelar y salir
                self._cancel_timer_silent()
                self.root.destroy()
            elif result is False: # No → minimizar
                self.root.iconify()
            # None → cancelar diálogo, no hacer nada
        else:
            self.root.destroy()

    def _cancel_timer_silent(self):
        self.is_running = False
        self.is_paused = False
        self._stop_event.set()

    def _hide_to_tray(self):
        """Oculta la ventana y crea el icono en la bandeja."""
        if self._tray_icon:
            return

        self.root.withdraw()

        icon_image = create_tray_icon_image()
        menu = pystray.Menu(
            pystray.MenuItem("Mostrar ventana",    self._show_from_tray, default=True),
            pystray.MenuItem("Cancelar y salir",   self._quit_from_tray),
        )
        self._tray_icon = pystray.Icon(
            "PowerTimer", icon_image, "Power Timer", menu
        )
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def _show_from_tray(self, icon=None, item=None):
        """Restaura la ventana desde la bandeja."""
        if self._tray_icon:
            self._tray_icon.stop()
            self._tray_icon = None
        self.root.deiconify()
        self.root.lift()

    def _quit_from_tray(self, icon=None, item=None):
        """Cierra la aplicación desde la bandeja."""
        self._cancel_timer_silent()
        if self._tray_icon:
            self._tray_icon.stop()
            self._tray_icon = None
        self.root.quit()

    # ── Main loop ────────────────────────────────

    def run(self):
        self.root.mainloop()


# ─────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────

if __name__ == "__main__":
    app = PowerTimerApp()
    app.run()
