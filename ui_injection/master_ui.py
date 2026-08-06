# master_ui.py - Modulo de inyeccion de UI de Masterizacion
# TG12410 Mastering Console — 2 modulos: CONTROL + CONSOLA

import numpy as np
import threading
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from ui.lateral_panel import RackGroupBox
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_console_css, get_console_font, get_serigraphy_css
from utils.ufulu_style import MonochromeScreen
from utils.scale_manager import scale


class _ChasisMaster(QWidget):
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


# ============================================================
#  ANALIZADOR DE BANDAS — Estilo ecualizador analogico clasico
# ============================================================
class _BandAnalyzer(QWidget):
    """Visualizador de espectro por bandas estilo hardware analogico.
    - 10 bandas (31 Hz a 16 kHz)
    - Barras verticales con decay suave
    - Peak hold
    - Fondo oscuro con reticula dB y etiquetas de frecuencia"""

    BANDS = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
    BAND_LABELS = ["31", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = None
        self._sr = None
        self._pending_data = None
        self._pending_sr = None
        self._pending_lock = threading.Lock()
        self._levels = np.zeros(10)
        self._peaks = np.zeros(10)
        self._peak_hold = np.zeros(10)
        self._decay = 0.92
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)  # ~25 fps

    def set_data(self, data, sr=None):
        self._data = data
        if sr is not None:
            self._sr = sr
        if data is not None and self._sr is not None:
            self._compute_bands()

    def queue_data(self, data, sr=None):
        if data is None:
            return
        if data.ndim > 1 and data.shape[1] > 1:
            data = data.mean(axis=1)
        with self._pending_lock:
            self._pending_data = data.copy()
            if sr is not None:
                self._pending_sr = sr

    def _compute_bands(self):
        if self._data is None or self._sr is None:
            return
        data = self._data
        if len(data.shape) > 1:
            data = data.mean(axis=1)
        n = len(data)
        if n < 512:
            return
        # FFT con ventana Hanning
        window = np.hanning(min(n, 8192))
        segment = data[-min(n, 8192):] * window
        fft = np.abs(np.fft.rfft(segment))
        freqs = np.fft.rfftfreq(len(segment), 1.0 / self._sr)
        # Extraer energia por banda (filtro de octava aproximado)
        new_levels = np.zeros(10)
        for i in range(10):
            lo = self.BANDS[i] / 1.414
            hi = self.BANDS[i] * 1.414
            mask = (freqs >= lo) & (freqs < hi)
            if mask.any():
                band_mag = np.mean(fft[mask]) / len(segment)
                new_levels[i] = 20.0 * np.log10(np.maximum(band_mag, 1e-12))
        # Convertir dB a 0-1 en un rango fijo de -60 dB a 0 dB
        new_levels = (new_levels + 60.0) / 60.0
        new_levels = np.clip(new_levels, 0.0, 1.0)
        # Peak hold
        for i in range(10):
            if new_levels[i] > self._peaks[i]:
                self._peaks[i] = new_levels[i]
                self._peak_hold[i] = 40  # frames de hold

    def _tick(self):
        pending = None
        pending_sr = None
        with self._pending_lock:
            if self._pending_data is not None:
                pending = self._pending_data
                pending_sr = self._pending_sr or self._sr
                self._pending_data = None
                self._pending_sr = None
        if pending is not None and pending_sr is not None:
            self._data = pending
            self._sr = pending_sr
            self._compute_bands()

        for i in range(10):
            # Smooth decay
            self._levels[i] = max(self._levels[i] * self._decay,
                                   self._peaks[i])
            # Peak hold timer
            if self._peak_hold[i] > 0:
                self._peak_hold[i] -= 1
            else:
                self._peaks[i] *= 0.95
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 20 or h < 20:
            p.end(); return

        # Fondo
        p.fillRect(0, 0, w, h, QColor(5, 12, 5))

        n_bands = 10
        margin_l = 28
        margin_r = 6
        margin_t = 8
        margin_b = 18
        bw = (w - margin_l - margin_r) // n_bands
        usable_h = h - margin_t - margin_b

        # Lineas horizontales dB
        for db in range(0, -61, -10):
            y = int(margin_t + usable_h * (1.0 - abs(db) / 60.0))
            p.setPen(QPen(QColor(20, 50, 20), 1))
            p.drawLine(margin_l, y, w - margin_r, y)
            p.setPen(QPen(QColor(40, 100, 40)))
            p.setFont(get_console_font(size=6))
            p.drawText(2, y + 3, f"{db}")

        # Barras
        for i in range(n_bands):
            x = margin_l + i * bw + 1
            bar_w = max(2, bw - 3)
            bar_h = int(usable_h * self._levels[i])
            peak_y = int(margin_t + usable_h * (1.0 - self._peaks[i]))

            # Gradiente de color (verde oscuro → ambar → rojo)
            level = self._levels[i]
            if level < 0.6:
                r, g, b_val = 0, int(180 + level * 125), 0
            elif level < 0.85:
                t = (level - 0.6) / 0.25
                r, g, b_val = int(255 * t), int(255 * (1 - t)), 0
            else:
                r, g, b_val = 255, int(100 * (1 - (level - 0.85) / 0.15)), 0

            if bar_h > 0:
                grad = QLinearGradient(x, h - margin_b, x, h - margin_b - bar_h)
                grad.setColorAt(0, QColor(r, g, b_val))
                grad.setColorAt(0.7, QColor(r, g, b_val, 180))
                grad.setColorAt(1, QColor(min(255, r + 60), min(255, g + 80), b_val, 120))
                p.fillRect(x, h - margin_b - bar_h, bar_w, bar_h, QBrush(grad))

            # Peak dot
            p.setPen(QPen(QColor(255, 220, 80), 2))
            p.drawLine(max(margin_l, x), peak_y, min(w - margin_r, x + bar_w), peak_y)

        # Etiquetas de frecuencia
        p.setPen(QPen(QColor(60, 140, 60)))
        p.setFont(get_console_font(size=6))
        for i in range(n_bands):
            x = margin_l + i * bw
            label = self.BAND_LABELS[i]
            tw = p.fontMetrics().horizontalAdvance(label)
            p.drawText(x + (bw - tw) // 2, h - 2, label)

        p.end()


def inject_master_ui(cls):
    """Inyecta init_master_ui en la clase MainApp.
    Estructura: 2 modulos — CONTROL (botones + analizador) + CONSOLA (TG12410)."""

    def init_master_ui(self):
        if not hasattr(self, 'tab_master'):
            self.tab_master = QWidget()
            self.tabs.insertTab(5, self.tab_master, "Masterizacion")

        self._scroll_master = QScrollArea()
        self._scroll_master.setWidgetResizable(True)
        self._scroll_master.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }")

        chasis = _ChasisMaster()
        self._scroll_master.setWidget(chasis)
        ly = QVBoxLayout(chasis)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)

        ly_main = QVBoxLayout(self.tab_master)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_master)

        # ══════════════════════════════════════════════════════
        #  MODULO CONTROL — Botones + Analizador de bandas
        # ══════════════════════════════════════════════════════
        mod_ctrl = RackGroupBox("CONTROL")
        ctrl_ly = QHBoxLayout(mod_ctrl)
        ctrl_ly.setContentsMargins(10, 10, 10, 10)
        ctrl_ly.setSpacing(12)

        # ── Bloque izquierdo: Botones ──
        left_block = QVBoxLayout()
        left_block.addStretch()

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        # ── Botones: 3 filas × 2 columnas ──
        # Fila 0-1: CARGAR | RESTAURAR
        # Fila 2-3: APLICAR | UNDO
        # Fila 4-5: PREVIEW | EXPORTAR

        def _btn_row(lbl_text, btn_led, btn_connect, tip, row_label, col):
            lbl = QLabel(lbl_text)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                f"color:#000000; background:transparent; border:1px solid #000000; "
                f"padding:1px 4px; {get_serigraphy_css('9px')}"
            )
            grid.addWidget(lbl, row_label, col, Qt.AlignmentFlag.AlignCenter)
            btn = PlasticLedButton("", led_color=btn_led, size="large")
            btn.clicked.connect(btn_connect)
            btn.setToolTip(tip)
            grid.addWidget(btn, row_label + 1, col, Qt.AlignmentFlag.AlignCenter)

        _btn_row("CARGAR", "#4488FF", self._cargar_audio_master,
                 "CARGAR — Seleccionar archivo de audio para masterizar", 0, 0)
        _btn_row("EXPORTAR", "#44FF44", self._exportar_master,
                 "EXPORTAR — Procesa audio original con TG12410 y guarda WAV", 0, 1)

        grid.setRowMinimumHeight(2, 8)

        _btn_row("PLAY", "#00FFCC", self._play_master,
                 "PLAY — Reproduce audio actual a través de la cadena TG12410", 3, 0)
        _btn_row("STOP", "#FF4444", self._stop_master,
                 "STOP — Detiene la reproducción y rebobina al inicio", 3, 1)

        grid.setRowMinimumHeight(6, 8)

        _btn_row("PAUSE", "#FFAA44", self._pause_master,
                 "PAUSE — Pausa / reanuda la reproducción", 7, 0)
        _btn_row("REWIND", "#FF6644", self._rewind_master,
                 "REWIND — Rebobina el playhead al inicio del audio", 7, 1)

        grid.setRowMinimumHeight(10, 6)

        # DISTRIBUIR centrado abajo
        btn_dist = PlasticLedButton("DISTRIBUIR", led_color="#FF8800", size="large")
        btn_dist.clicked.connect(self._mandar_a_distribucion)
        btn_dist.setToolTip(
            "DISTRIBUIR — Procesa audio original con TG12410 y envía a Distribución")
        grid.addWidget(btn_dist, 11, 0, 1, 2, Qt.AlignmentFlag.AlignCenter)

        # PERFIL ACTUAL
        self.lbl_master_profile = QLabel("BÁSICO")
        self.lbl_master_profile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_master_profile.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css(chr(57)+chr(112)+chr(120))}")
        master_profile_screen = MonochromeScreen(scanlines=True, titulo="PERFIL")
        master_profile_screen.setWidget(self.lbl_master_profile)
        left_block.addWidget(master_profile_screen)

        self.lbl_master_status = QLabel("Sin audio")
        self.lbl_master_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_master_status.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css(chr(57)+chr(112)+chr(120))}")
        status_screen = MonochromeScreen(scanlines=True, titulo="INFO")
        status_screen.setWidget(self.lbl_master_status)
        left_block.addWidget(status_screen)

        # BOTÓN DE GUARDADO DE PERFIL
        save_row = QHBoxLayout()
        save_row.setSpacing(6)
        save_row.setContentsMargins(0, 0, 0, 0)
        save_row.addStretch()
        save_btn = PlasticLedButton("SAVE", led_color="#44FF44", size="xsmall")
        save_btn.clicked.connect(self._guardar_perfil_master)
        save_row.addWidget(save_btn)
        save_row.addStretch()
        left_block.addLayout(save_row)
        left_block.addLayout(grid)
        left_block.addStretch()
        ctrl_ly.addLayout(left_block, 1)

        # ── Bloque derecho: Analizador de bandas ──
        self._band_analyzer = _BandAnalyzer()
        self._band_analyzer.setMinimumHeight(scale.size_px(15.56, 'h'))
        self._band_analyzer.setMinimumWidth(scale.size_px(20.74, 'w'))
        scr = MonochromeScreen(scanlines=True, titulo="SPECTRUM")
        scr.setWidget(self._band_analyzer)
        ctrl_ly.addWidget(scr, 2)

        ly.addWidget(mod_ctrl)

        # ══════════════════════════════════════════════════════
        #  MODULO CONSOLA — TG12410 Mastering Console
        # ══════════════════════════════════════════════════════
        mod_cad = RackGroupBox("TG12410 MASTERING CONSOLE")
        cad_ly = QVBoxLayout(mod_cad)
        cad_ly.setContentsMargins(2, 2, 2, 2)
        self._cadena_master = None
        try:
            from widgets.tg_chain import TG12410MasteringConsole
            self._cadena_master = TG12410MasteringConsole()
            cad_ly.addWidget(self._cadena_master, 1)
            self._ensure_default_master_profiles()
            self._cargar_perfil_master(0)
        except Exception as e:
            msg = QLabel(
                "TG12410 Mastering Console no está disponible.\n"
                "Numba/llvmlite no se pudo cargar.\n"
                f"{type(e).__name__}: {e}"
            )
            msg.setWordWrap(True)
            msg.setStyleSheet("color:#FFCCCC; background:transparent;")
            cad_ly.addWidget(msg)
        ly.addWidget(mod_cad)

        scale.scale_changed.connect(self._resize_master)

    def _resize_master(self):
        if hasattr(self, '_band_analyzer'):
            self._band_analyzer.setMinimumWidth(scale.size_px(20.74, 'w'))
            self._band_analyzer.setMinimumHeight(scale.size_px(15.56, 'h'))

    cls._resize_master = _resize_master
    cls.init_master_ui = init_master_ui
    cls._actualizar_visor_master = lambda self: (
        self._band_analyzer.set_data(self.audio_actual, self.sr)
        if hasattr(self, '_band_analyzer') and self.audio_actual is not None else None
    )
