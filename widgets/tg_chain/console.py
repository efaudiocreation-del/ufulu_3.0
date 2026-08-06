# console.py
# UFULU SUIT v0.4.1 — TG12410 Mastering Console (UI)
# =====================================================================
# Interfaz de usuario del TG12410 Mastering Console.
# 5 modulos hardware en linea: INPUT, FILTER, LIMITER, TONE, OUTPUT.
# =====================================================================

import numpy as np
from scipy.signal import lfilter

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QButtonGroup
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient

from ui.lateral_panel import RackGroupBox
from widgets.rodec import RodecKnob, RodecKnobSelector, RodecFader
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_serigraphy_font
from utils.scale_manager import scale

from .dsp_core import SR, Q_BESSEL
from .dsp_core import bq_lpf, bq_hpf, bq_peak
from .dsp_core import diode_bridge_gain
from .dsp_input import console_input_stage
from .dsp_output import output_stage
from .dsp_tape import tape_process
from .dsp_limiter import LIMITER_MODES, RECOVERY_STEPS
from .dsp_tone import TONE_FREQS, SHAPE_NAMES, spreader_process, tone_band


# ═══════════════════════════════════════════════════════════════
#  HELPERS UI
# ═══════════════════════════════════════════════════════════════

def _knob(parent, minv, maxv, default, label, color="amber", size=42, desc=""):
    w = QWidget(parent); ly = QVBoxLayout(w)
    ly.setSpacing(1); ly.setContentsMargins(2, 0, 2, 0)
    ly.setAlignment(Qt.AlignmentFlag.AlignCenter)
    k = RodecKnob(style=color); k.setFixedSize(size, size)
    k.setMinimum(int(minv * 10)); k.setMaximum(int(maxv * 10))
    k.setValue(int(default * 10))
    if desc: k.setToolTip(desc)
    ly.addWidget(k, 0, Qt.AlignmentFlag.AlignCenter)
    lbl = QLabel(label); lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet("color:#A8AEB5;background:transparent;font-size:6px;font-weight:bold;")
    lbl.setFont(get_serigraphy_font(pct_h=0.35, bold=True))
    ly.addWidget(lbl)
    return w, k


def _selector(parent, items, default_idx, label, color="amber", size=64, desc=""):
    sel = RodecKnobSelector(items=items, style=color, size=size)
    sel.setCurrentIndex(default_idx)
    if desc: sel.setToolTip(desc)
    w = QWidget(parent); ly = QVBoxLayout(w)
    ly.setSpacing(1); ly.setContentsMargins(2, 0, 2, 0)
    ly.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ly.addWidget(sel, 0, Qt.AlignmentFlag.AlignCenter)
    lbl = QLabel(label); lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet("color:#A8AEB5;background:transparent;font-size:6px;font-weight:bold;")
    lbl.setFont(get_serigraphy_font(pct_h=0.35, bold=True))
    ly.addWidget(lbl)
    return w, sel


def _button(parent, label, color="#FF4444", desc=""):
    pb = PlasticLedButton(label, led_color=color, size="xsmall")
    pb.setCheckable(True); pb.setChecked(False)
    if desc: pb.setToolTip(desc)
    return pb


def _power_btn(parent, label="PWR"):
    pb = PlasticLedButton(label, led_color="#3CFF7A", size="xsmall")
    pb.setCheckable(True); pb.setChecked(True)
    return pb


# ═══════════════════════════════════════════════════════════════
#  TG12410 MASTERING CONSOLE
# ═══════════════════════════════════════════════════════════════

class TG12410MasteringConsole(QWidget):
    parametro_cambiado = pyqtSignal()

    MODOS = ["ST", "DUO", "MS"]
    TAPE_ITEMS = ["NAB/IEC 7.5", "15", "FLAT", "15", "7.5 IEC/NAB"]
    PHASE_ITEMS = ["L+90", "STEREO", "R+90"]
    LPF_ITEMS = ["8k", "10k", "12k", "15k", "20k", "HIGH"]
    PRES_F_ITEMS = ["0.6k", "0.8k", "1.2k", "1.8k", "2.8k", "4.2k", "6.5k", "10k"]
    PRES_G_STEPS = [-6, -4, -2, 0, 2, 4, 6]
    HPF_ITEMS = ["LOW", "40", "63", "80", "110"]
    RATIO_ITEMS = ["1", "50", "100"]
    SPREAD_ITEMS = ["-5", "-4", "-3", "-2", "-1", "0",
                    "+1", "+2", "+3", "+4", "+5"]

    def __init__(self, parent=None, fs=SR):
        super().__init__(parent)
        self.fs = fs
        self._scale_knobs = []      # (knob, pct_min)
        self._scale_selectors = []  # (selector, pct_min)
        self._scale_rects = []      # (widget, pct_w, pct_h, is_min_size)
        self._build_ui()

    # ═══════════════════════════════════════════════════════════
    #  CONSTRUCCION UI
    # ═══════════════════════════════════════════════════════════

    def _build_ui(self):
        main_ly = QHBoxLayout(self)
        main_ly.setContentsMargins(4, 4, 4, 4); main_ly.setSpacing(2)
        main_ly.addWidget(self._mod_input(), 1)
        main_ly.addWidget(self._mod_filter(), 1)
        main_ly.addWidget(self._mod_limiter(), 1)
        main_ly.addWidget(self._mod_tone(), 1)
        main_ly.addWidget(self._mod_output(), 1)

        scale.scale_changed.connect(self._apply_scale)

    def _apply_scale(self):
        for k, pct in self._scale_knobs:
            sz = scale.size_px(pct, 'min')
            k.setFixedSize(sz, sz)
        for s, pct in self._scale_selectors:
            sz = scale.size_px(pct, 'min')
            s._knob.setFixedSize(sz, sz)
            s._knob_size = sz
        for w, pw, ph, is_min in self._scale_rects:
            if is_min:
                w.setMinimumWidth(scale.size_px(pw, 'w'))
                w.setMinimumHeight(scale.size_px(ph, 'h'))
            else:
                w.setFixedWidth(scale.size_px(pw, 'w'))
                w.setFixedHeight(scale.size_px(ph, 'h'))

    # ── MODULO 1: INPUT ──

    def _mod_input(self):
        m = RackGroupBox("INPUT")
        m.set_title_tooltip(
            "INPUT — Etapa de entrada: ganancia ±24 dB, ecualización de cinta "
            "NAB/IEC, inversión de polo, balance L/R y rotación de fase. "
            "Incluye saturación console input stage.")
        ly = QVBoxLayout(m)
        ly.setContentsMargins(4, 14, 4, 4); ly.setSpacing(4)

        r0 = QHBoxLayout(); r0.setSpacing(2)
        self._on1 = _power_btn(m, "ON"); r0.addWidget(self._on1)
        self._on1.setToolTip("ON/OFF — Activar o desactivar el módulo INPUT")
        r0.addStretch()
        modo_tips = {"ST": "STEREO — Procesamiento L/R independiente",
                      "DUO": "DUAL MONO — Procesamiento L y R por separado",
                      "MS": "MID-SIDE — Procesamiento Mid/Side (suma/diferencia)"}
        self._modo1 = []
        for lbl in self.MODOS:
            b = _button(m, lbl, "#4488FF", modo_tips.get(lbl, "")); r0.addWidget(b)
            self._modo1.append(b)
        _bg1 = QButtonGroup(m); _bg1.setExclusive(True)
        for i, b in enumerate(self._modo1):
            _bg1.addButton(b, i)
        self._modo1[0].setChecked(True)
        ly.addLayout(r0)

        r1 = QHBoxLayout(); r1.setSpacing(4)
        w, self._k_input = _knob(m, -24, 24, 0, "GAIN", "white",
                                  scale.size_px(4.22, 'min'),
                                  "Input gain -24..+24 dB")
        self._scale_knobs.append((self._k_input, 4.22))
        r1.addWidget(w)
        w, self._sel_tape = _selector(m, self.TAPE_ITEMS, 0, "TAPE EQ", "red",
                                       scale.size_px(5.78, 'min'),
                                       "NAB/IEC 7.5 / 15 / FLAT / 15 / 7.5 IEC/NAB")
        self._scale_selectors.append((self._sel_tape, 5.78))
        r1.addWidget(w); r1.addStretch(); ly.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(4)
        r2.addStretch()
        self._btn_pole = _button(m, "POLE L", "#FF4444",
                                  "POLE L — Invertir polaridad del canal izquierdo (fase 180°)")
        r2.addWidget(self._btn_pole)
        self._btn_transpose = _button(m, "TRANSPOSE", "#FF4444",
                                       "TRANSPOSE — Intercambiar canales L/R al activar POLE L")
        r2.addWidget(self._btn_transpose)
        r2.addStretch(); ly.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(4)
        r3.addStretch()
        w, self._k_bal = _knob(m, -5, 5, 0, "BAL", "amber",
                                scale.size_px(4.22, 'min'),
                                "Balance -5 L..0..+5 R")
        self._scale_knobs.append((self._k_bal, 4.22))
        r3.addWidget(w); r3.addStretch(); ly.addLayout(r3)

        r4 = QHBoxLayout(); r4.setSpacing(4)
        r4.addStretch()
        w, self._sel_phase = _selector(m, self.PHASE_ITEMS, 1, "PHASE", "red",
                                        scale.size_px(5.78, 'min'),
                                        "L+90 / STEREO / R+90")
        self._scale_selectors.append((self._sel_phase, 5.78))
        r4.addWidget(w); r4.addStretch(); ly.addLayout(r4)

        for c in [self._on1] + self._modo1:
            c.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._k_input.valueChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_tape.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._btn_pole.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._btn_transpose.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._k_bal.valueChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_phase.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        return m

    # ── MODULO 2: FILTER ──

    def _mod_filter(self):
        m = RackGroupBox("FILTER")
        m.set_title_tooltip(
            "FILTER — Etapa de filtrado: low-pass 8k–20k, presencia paramétrica "
            "0.6k–10k ±6 dB y high-pass 40–110 Hz. Filtros Bessel de alta calidad.")
        ly = QVBoxLayout(m)
        ly.setContentsMargins(4, 14, 4, 4); ly.setSpacing(4)

        r0 = QHBoxLayout(); r0.setSpacing(2)
        self._on2 = _power_btn(m, "ON"); r0.addWidget(self._on2)
        self._on2.setToolTip("ON/OFF — Activar o desactivar el módulo FILTER")
        r0.addStretch()
        modo_tips = {"ST": "STEREO — Procesamiento L/R independiente",
                      "DUO": "DUAL MONO — Procesamiento L y R por separado",
                      "MS": "MID-SIDE — Procesamiento Mid/Side (suma/diferencia)"}
        self._modo2 = []
        for lbl in self.MODOS:
            b = _button(m, lbl, "#4488FF", modo_tips.get(lbl, "")); r0.addWidget(b)
            self._modo2.append(b)
        _bg2 = QButtonGroup(m); _bg2.setExclusive(True)
        for i, b in enumerate(self._modo2):
            _bg2.addButton(b, i)
        self._modo2[0].setChecked(True)
        ly.addLayout(r0)

        r1 = QHBoxLayout(); r1.setSpacing(4)
        r1.addStretch()
        w, self._sel_lpf = _selector(m, self.LPF_ITEMS, 5, "LOW PASS", "amber",
                                      scale.size_px(4.89, 'min'),
                                      "Filtro paso-bajo: 8k / 10k / 12k / 15k / 20k / "
                                      "HIGH (sin filtro)")
        self._scale_selectors.append((self._sel_lpf, 4.89))
        r1.addWidget(w); r1.addStretch(); ly.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(4)
        r2.addStretch()
        w, self._sel_pres_f = _selector(m, self.PRES_F_ITEMS, 2, "PRESENCE", "white",
                                         scale.size_px(4.89, 'min'),
                                         "Frecuencia central de presencia: "
                                         "0.6k / 0.8k / 1.2k / 1.8k / 2.8k / 4.2k / 6.5k / 10k")
        self._scale_selectors.append((self._sel_pres_f, 4.89))
        r2.addWidget(w); r2.addStretch(); ly.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(4)
        r3.addStretch()
        pg = [f"{g:+d}" for g in self.PRES_G_STEPS]
        w, self._sel_pres_g = _selector(m, pg, 3, "PRES dB", "amber",
                                         scale.size_px(4.89, 'min'),
                                         "Ganancia de presencia: -6 / -4 / -2 / 0 / "
                                         "+2 / +4 / +6 dB")
        self._scale_selectors.append((self._sel_pres_g, 4.89))
        r3.addWidget(w); r3.addStretch(); ly.addLayout(r3)

        r4 = QHBoxLayout(); r4.setSpacing(4)
        r4.addStretch()
        w, self._sel_hpf = _selector(m, self.HPF_ITEMS, 0, "HIGH PASS", "amber",
                                      scale.size_px(4.89, 'min'),
                                      "Filtro paso-alto: LOW (20 Hz) / 40 / 63 / 80 / 110 Hz")
        self._scale_selectors.append((self._sel_hpf, 4.89))
        r4.addWidget(w); r4.addStretch(); ly.addLayout(r4)

        for c in [self._on2] + self._modo2:
            c.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._sel_lpf.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_pres_f.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_pres_g.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_hpf.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        return m

    # ── MODULO 3: LIMITER ──

    def _mod_limiter(self):
        m = RackGroupBox("LIMITER")
        m.set_title_tooltip(
            "LIMITER — Limitador estilo TG1: 3 modos (ORIGINAL/MODERN/LIMIT), "
            "6 pasos de recovery, makeup ±12 dB, ratio 1:1 a 100:1, filtros "
            "sidechain, mix dry/wet y medidor GR.")
        ly = QVBoxLayout(m)
        ly.setContentsMargins(4, 14, 4, 4); ly.setSpacing(4)

        r0 = QHBoxLayout(); r0.setSpacing(2)
        self._on3 = _power_btn(m, "ON"); r0.addWidget(self._on3)
        self._on3.setToolTip("ON/OFF — Activar o desactivar el módulo LIMITER")
        r0.addStretch()
        modo_tips = {"ST": "STEREO — Procesamiento L/R independiente",
                      "DUO": "DUAL MONO — Procesamiento L y R por separado",
                      "MS": "MID-SIDE — Procesamiento Mid/Side (suma/diferencia)"}
        self._modo3 = []
        for lbl in self.MODOS:
            b = _button(m, lbl, "#4488FF", modo_tips.get(lbl, "")); r0.addWidget(b)
            self._modo3.append(b)
        _bg3 = QButtonGroup(m); _bg3.setExclusive(True)
        for i, b in enumerate(self._modo3):
            _bg3.addButton(b, i)
        self._modo3[0].setChecked(True)
        ly.addLayout(r0)

        r1 = QHBoxLayout(); r1.setSpacing(4)
        w, self._sel_mode = _selector(m, LIMITER_MODES, 0, "MODE", "red",
                                       scale.size_px(5.78, 'min'),
                                       "Modo del limitador: ORIGINAL (TG1 clásico) / "
                                       "MODERN (respuesta rápida) / LIMIT (brickwall)")
        self._scale_selectors.append((self._sel_mode, 5.78))
        r1.addWidget(w)
        w, self._sel_recovery = _selector(m, ["1", "2", "3", "4", "5", "6"], 2,
                                           "RECOVERY", "amber",
                                           scale.size_px(4.89, 'min'),
                                           "Velocidad de recuperación: 1 (más rápido) "
                                           "a 6 (más lento)")
        self._scale_selectors.append((self._sel_recovery, 4.89))
        r1.addWidget(w); r1.addStretch(); ly.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(4)
        w, self._k_makeup = _knob(m, -12, 12, 0, "MAKE UP", "amber",
                                   scale.size_px(4.22, 'min'),
                                   "Ganancia de compensación post-limitador: -12 a +12 dB")
        self._scale_knobs.append((self._k_makeup, 4.22))
        r2.addWidget(w)
        w, self._sel_ratio = _selector(m, self.RATIO_ITEMS, 1, "RATIO", "amber",
                                        scale.size_px(4.89, 'min'),
                                        "Ratio de compresión: 1 (1:1) / 50 (50:1) / "
                                        "100 (100:1)")
        self._scale_selectors.append((self._sel_ratio, 4.89))
        r2.addWidget(w); r2.addStretch(); ly.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(2)
        self._btn_sc = _button(m, "SC FILTERS", "#FF4444",
                                "SC FILTERS — Activar filtros sidechain (HPF en la "
                                "detección del limitador)")
        r3.addWidget(self._btn_sc)
        w, self._k_mix = _knob(m, 0, 100, 100, "MIX", "blue",
                                scale.size_px(4.22, 'min'),
                                "Mezcla dry/wet: 0% seco a 100% limitado")
        self._scale_knobs.append((self._k_mix, 4.22))
        r3.addWidget(w)
        self._gr_meter = _GRMeter()
        self._gr_meter.setFixedHeight(scale.size_px(3.11, 'h'))
        self._scale_rects.append((self._gr_meter, 3.70, 3.11, False))
        self._gr_meter.setToolTip(
            "GR — Gain Reduction: reducción de ganancia aplicada por el "
            "limitador (0 a -20 dB)")
        r3.addWidget(self._gr_meter, 1); ly.addLayout(r3)

        for c in [self._on3] + self._modo3:
            c.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._sel_mode.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_recovery.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._k_makeup.valueChanged.connect(lambda: self.parametro_cambiado.emit())
        self._sel_ratio.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        self._btn_sc.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._k_mix.valueChanged.connect(lambda: self.parametro_cambiado.emit())
        return m

    # ── MODULO 4: TONE ──

    def _mod_tone(self):
        m = RackGroupBox("TONE")
        m.set_title_tooltip(
            "TONE — Ecualizador paramétrico de 4 bandas: HI (agudos), "
            "HI-MID (medios-altos), LO-MID (medios-bajos), LO (graves). "
            "Cada banda: frecuencia, ganancia ±10 dB y tipo de filtro.")
        ly = QVBoxLayout(m)
        ly.setContentsMargins(4, 14, 4, 4); ly.setSpacing(2)

        r0 = QHBoxLayout(); r0.setSpacing(2)
        self._on4 = _power_btn(m, "ON"); r0.addWidget(self._on4)
        self._on4.setToolTip("ON/OFF — Activar o desactivar el módulo TONE")
        r0.addStretch()
        modo_tips = {"ST": "STEREO — Procesamiento L/R independiente",
                      "DUO": "DUAL MONO — Procesamiento L y R por separado",
                      "MS": "MID-SIDE — Procesamiento Mid/Side (suma/diferencia)"}
        self._modo4 = []
        for lbl in self.MODOS:
            b = _button(m, lbl, "#4488FF", modo_tips.get(lbl, "")); r0.addWidget(b)
            self._modo4.append(b)
        _bg4 = QButtonGroup(m); _bg4.setExclusive(True)
        for i, b in enumerate(self._modo4):
            _bg4.addButton(b, i)
        self._modo4[0].setChecked(True)
        ly.addLayout(r0)

        band_names = ["HI", "HI-MID", "LO-MID", "LO"]
        band_tips = ["HI — Activar/desactivar banda de agudos",
                      "HI-MID — Activar/desactivar banda de medios-altos",
                      "LO-MID — Activar/desactivar banda de medios-bajos",
                      "LO — Activar/desactivar banda de graves"]
        self._tb_active = []; self._tb_freq = []
        self._tb_gain = []; self._tb_shape = []

        for bi, name in enumerate(band_names):
            row = QHBoxLayout(); row.setSpacing(1)
            pwr = _power_btn(m, name); row.addWidget(pwr)
            pwr.setToolTip(band_tips[bi])
            self._tb_active.append(pwr)
            freqs = TONE_FREQS[bi]
            fl = [f"{f:.0f}" if f >= 100 else f"{f:.2f}" if f < 10 else f"{f:.1f}"
                  for f in freqs]
            wf, sf = _selector(m, fl, 2, "", "white",
                                scale.size_px(4.67, 'min'),
                                f"Frecuencia central de la banda {name}")
            self._scale_selectors.append((sf, 4.67))
            row.addWidget(wf); self._tb_freq.append(sf)
            wg, kg = _knob(m, -10, 10, 0, "", "amber",
                            scale.size_px(4.44, 'min'),
                            f"Ganancia de la banda {name}: ±10 dB")
            self._scale_knobs.append((kg, 4.44))
            row.addWidget(wg); self._tb_gain.append(kg)
            ws, ss = _selector(m, SHAPE_NAMES, 2, "", "white",
                                scale.size_px(4.67, 'min'),
                                f"Tipo de filtro para la banda {name}")
            self._scale_selectors.append((ss, 4.67))
            row.addWidget(ws); self._tb_shape.append(ss)
            row.addStretch(); ly.addLayout(row)
            for c in [sf, kg, ss, pwr]:
                if hasattr(c, 'valueChanged'):
                    c.valueChanged.connect(lambda: self.parametro_cambiado.emit())
                elif hasattr(c, 'currentIndexChanged'):
                    c.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
                elif hasattr(c, 'clicked'):
                    c.clicked.connect(lambda: self.parametro_cambiado.emit())

        for c in [self._on4] + self._modo4:
            c.clicked.connect(lambda: self.parametro_cambiado.emit())
        return m

    # ── MODULO 5: OUTPUT ──

    def _mod_output(self):
        m = RackGroupBox("OUTPUT")
        m.set_title_tooltip(
            "OUTPUT — Etapa de salida: spreader estéreo -5 a +5, monitoring "
            "L/R/M/S/MONO, faders L/R con link y medidor de nivel.")
        ly = QVBoxLayout(m)
        ly.setContentsMargins(4, 14, 4, 4); ly.setSpacing(4)

        r1 = QHBoxLayout(); r1.setSpacing(4)
        r1.addStretch()
        w, self._sel_spread = _selector(m, self.SPREAD_ITEMS, 5, "SPREADER", "red",
                                         scale.size_px(5.78, 'min'),
                                         "Ensanchador estéreo: -5 (mono) a +5 (máxima "
                                         "separación), 0 = sin proceso")
        self._scale_selectors.append((self._sel_spread, 5.78))
        r1.addWidget(w); r1.addStretch(); ly.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(2)
        r2.addStretch()
        self._btn_mon_l = _button(m, "L", "#FF4444",
                                   "Monitor solo canal izquierdo")
        r2.addWidget(self._btn_mon_l)
        self._btn_stereo = _button(m, "STEREO", "#FF4444",
                                    "Monitor estéreo normal (L+R)")
        r2.addWidget(self._btn_stereo)
        self._btn_mon_r = _button(m, "R", "#FF4444",
                                   "Monitor solo canal derecho")
        r2.addWidget(self._btn_mon_r)
        _bg_mon = QButtonGroup(m); _bg_mon.setExclusive(True)
        _bg_mon.addButton(self._btn_mon_l, 0)
        _bg_mon.addButton(self._btn_stereo, 1)
        _bg_mon.addButton(self._btn_mon_r, 2)
        self._btn_stereo.setChecked(True)
        r2.addStretch(); ly.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(2)
        r3.addStretch()
        self._btn_mon_m = _button(m, "M", "#FF4444",
                                   "Monitor Mid (suma L+R, componente central)")
        r3.addWidget(self._btn_mon_m)
        self._btn_mono = _button(m, "MONO", "#FF4444",
                                  "Forzar salida mono (L+R mezclados)")
        r3.addWidget(self._btn_mono)
        self._btn_mon_s = _button(m, "S", "#FF4444",
                                   "Monitor Side (diferencia L-R, componente lateral)")
        r3.addWidget(self._btn_mon_s)
        r3.addStretch(); ly.addLayout(r3)

        r4 = QHBoxLayout(); r4.setSpacing(4)
        fbox = QVBoxLayout(); fbox.setSpacing(2)
        f_row = QHBoxLayout(); f_row.setSpacing(2)
        self._fader_l = RodecFader()
        self._fader_l.setMinimum(-240); self._fader_l.setMaximum(120)
        self._fader_l.setValue(0)
        self._fader_l.setFixedWidth(scale.size_px(2.22, 'w'))
        self._fader_l.setMinimumHeight(scale.size_px(11.11, 'h'))
        self._scale_rects.append((self._fader_l, 2.22, 11.11, False))
        self._fader_l.setToolTip("Fader L — Nivel de salida canal izquierdo: -24 a +12 dB")
        f_row.addWidget(self._fader_l)
        self._fader_r = RodecFader()
        self._fader_r.setMinimum(-240); self._fader_r.setMaximum(120)
        self._fader_r.setValue(0)
        self._fader_r.setFixedWidth(scale.size_px(2.22, 'w'))
        self._fader_r.setMinimumHeight(scale.size_px(11.11, 'h'))
        self._scale_rects.append((self._fader_r, 2.22, 11.11, False))
        self._fader_r.setToolTip("Fader R — Nivel de salida canal derecho: -24 a +12 dB")
        f_row.addWidget(self._fader_r)
        fbox.addLayout(f_row)
        self._btn_link = _power_btn(m, "LINK"); fbox.addWidget(self._btn_link)
        self._btn_link.setToolTip("LINK — Vincular faders L/R (al mover uno, el otro sigue)")
        r4.addLayout(fbox)
        self._out_meter = _OutputMeter()
        self._out_meter.setMinimumWidth(scale.size_px(4.44, 'w'))
        self._scale_rects.append((self._out_meter, 4.44, 0, True))
        self._out_meter.setToolTip("Medidor de salida L/R — Nivel en dBFS")
        r4.addWidget(self._out_meter, 1); ly.addLayout(r4)

        self._sel_spread.currentIndexChanged.connect(lambda: self.parametro_cambiado.emit())
        for b in [self._btn_mon_l, self._btn_stereo, self._btn_mon_r,
                  self._btn_mon_m, self._btn_mono, self._btn_mon_s, self._btn_link]:
            b.clicked.connect(lambda: self.parametro_cambiado.emit())
        self._fader_l.valueChanged.connect(lambda: self.parametro_cambiado.emit())
        self._fader_r.valueChanged.connect(lambda: self.parametro_cambiado.emit())

        # ── Fader linking: cuando LINK esta activo, mover uno mueve el otro ──
        def _sync_fader_l(v):
            if self._btn_link.isChecked():
                self._fader_r.blockSignals(True)
                self._fader_r.setValue(v)
                self._fader_r.blockSignals(False)

        def _sync_fader_r(v):
            if self._btn_link.isChecked():
                self._fader_l.blockSignals(True)
                self._fader_l.setValue(v)
                self._fader_l.blockSignals(False)

        self._fader_l.valueChanged.connect(_sync_fader_l)
        self._fader_r.valueChanged.connect(_sync_fader_r)
        return m

    # ═══════════════════════════════════════════════════════════
    #  PARAMETROS
    # ═══════════════════════════════════════════════════════════

    @staticmethod
    def _modo_idx(btns):
        for i, b in enumerate(btns):
            if b.isChecked():
                return i
        return 0

    def get_all_params(self):
        return {
            "on1": self._on1.isChecked(),
            "modo1": self._modo_idx(self._modo1),
            "input_db": self._k_input.value() / 10.0,
            "tape_eq": self._sel_tape.currentIndex(),
            "pole_l": self._btn_pole.isChecked(),
            "transpose": self._btn_transpose.isChecked(),
            "balance": self._k_bal.value() / 10.0,
            "phase": self._sel_phase.currentIndex(),
            "on2": self._on2.isChecked(),
            "modo2": self._modo_idx(self._modo2),
            "lpf": self._sel_lpf.currentIndex(),
            "presence_f": self._sel_pres_f.currentIndex(),
            "presence_g": self.PRES_G_STEPS[self._sel_pres_g.currentIndex()],
            "hpf": self._sel_hpf.currentIndex(),
            "on3": self._on3.isChecked(),
            "modo3": self._modo_idx(self._modo3),
            "limiter_mode": self._sel_mode.currentIndex(),
            "recovery": self._sel_recovery.currentIndex(),
            "makeup_db": self._k_makeup.value() / 10.0,
            "ratio_idx": self._sel_ratio.currentIndex(),
            "sc_filters": self._btn_sc.isChecked(),
            "mix_pct": self._k_mix.value() / 10.0,
            "on4": self._on4.isChecked(),
            "modo4": self._modo_idx(self._modo4),
            "tone_active": [p.isChecked() for p in self._tb_active],
            "tone_freq": [s.currentIndex() for s in self._tb_freq],
            "tone_gain": [k.value() / 10.0 for k in self._tb_gain],
            "tone_shape": [s.currentIndex() for s in self._tb_shape],
            "spreader": self._sel_spread.currentIndex(),
            "mon_l": self._btn_mon_l.isChecked(),
            "mon_r": self._btn_mon_r.isChecked(),
            "mon_m": self._btn_mon_m.isChecked(),
            "mon_s": self._btn_mon_s.isChecked(),
            "stereo": self._btn_stereo.isChecked(),
            "mono_out": self._btn_mono.isChecked(),
            "fader_l_db": self._fader_l.value() / 10.0,
            "fader_r_db": self._fader_r.value() / 10.0,
            "link": self._btn_link.isChecked(),
        }

    def set_params(self, p):
        self._on1.setChecked(p.get("on1", True))
        self._on2.setChecked(p.get("on2", True))
        self._on3.setChecked(p.get("on3", True))
        self._on4.setChecked(p.get("on4", True))
        for i, b in enumerate(self._modo1):
            b.setChecked(i == p.get("modo1", 0))
        for i, b in enumerate(self._modo2):
            b.setChecked(i == p.get("modo2", 0))
        for i, b in enumerate(self._modo3):
            b.setChecked(i == p.get("modo3", 0))
        for i, b in enumerate(self._modo4):
            b.setChecked(i == p.get("modo4", 0))
        self._k_input.setValue(int(p.get("input_db", 0) * 10))
        self._sel_tape.setCurrentIndex(p.get("tape_eq", 0))
        self._btn_pole.setChecked(p.get("pole_l", False))
        self._btn_transpose.setChecked(p.get("transpose", False))
        self._k_bal.setValue(int(p.get("balance", 0) * 10))
        self._sel_phase.setCurrentIndex(p.get("phase", 1))
        self._sel_lpf.setCurrentIndex(p.get("lpf", 5))
        self._sel_pres_f.setCurrentIndex(p.get("presence_f", 2))
        pg = p.get("presence_g", 0)
        try:
            self._sel_pres_g.setCurrentIndex(self.PRES_G_STEPS.index(pg))
        except ValueError:
            self._sel_pres_g.setCurrentIndex(3)
        self._sel_hpf.setCurrentIndex(p.get("hpf", 0))
        self._sel_mode.setCurrentIndex(p.get("limiter_mode", 0))
        self._sel_recovery.setCurrentIndex(p.get("recovery", 2))
        self._k_makeup.setValue(int(p.get("makeup_db", 0) * 10))
        self._sel_ratio.setCurrentIndex(p.get("ratio_idx", 1))
        self._btn_sc.setChecked(p.get("sc_filters", False))
        self._k_mix.setValue(int(p.get("mix_pct", 100) * 10))
        for i in range(4):
            self._tb_active[i].setChecked(p.get("tone_active", [True] * 4)[i])
            self._tb_freq[i].setCurrentIndex(p.get("tone_freq", [2] * 4)[i])
            self._tb_gain[i].setValue(int(p.get("tone_gain", [0] * 4)[i] * 10))
            self._tb_shape[i].setCurrentIndex(p.get("tone_shape", [2] * 4)[i])
        self._sel_spread.setCurrentIndex(p.get("spreader", 5))
        self._btn_mon_l.setChecked(p.get("mon_l", False))
        self._btn_mon_r.setChecked(p.get("mon_r", False))
        self._btn_mon_m.setChecked(p.get("mon_m", False))
        self._btn_mon_s.setChecked(p.get("mon_s", False))
        self._btn_stereo.setChecked(p.get("stereo", True))
        self._btn_mono.setChecked(p.get("mono_out", False))
        self._fader_l.setValue(int(p.get("fader_l_db", 0) * 10))
        self._fader_r.setValue(int(p.get("fader_r_db", 0) * 10))
        self._btn_link.setChecked(p.get("link", True))

    # ═══════════════════════════════════════════════════════════
    #  PROCESADO DE AUDIO
    # ═══════════════════════════════════════════════════════════

    @staticmethod
    def _apply_modo(audio, modo):
        if modo == 2:
            mid = (audio[0] + audio[1]) * 0.5
            side = (audio[0] - audio[1]) * 0.5
            audio[0] = mid; audio[1] = side
        return audio

    def reset_state(self):
        """Reinicia todo el estado DSP. Llamar al empezar una sesion."""
        self._st = {}

    def _zi_get(self, key, nch=2, order=2):
        if not hasattr(self, '_st'):
            self.reset_state()
        if key not in self._st:
            self._st[key] = [np.zeros(max(1, order)) for _ in range(nch)]
        return self._st[key]

    def _zi_set(self, key, zf_list):
        if not hasattr(self, '_st'):
            self.reset_state()
        self._st[key] = zf_list

    def _filter_block(self, b, a, block, key, ch):
        """Aplica lfilter con estado preservado entre bloques."""
        zi = self._zi_get(key)[ch]
        y, zf = lfilter(b, a, block, zi=zi)
        self._zi_get(key)[ch] = zf
        return y

    def process_block(self, audio, fs=None):
        """Procesa un bloque de audio en tiempo real, manteniendo estado DSP.

        Usar en el callback de audio del DJ deck.
        Llama a reset_state() al iniciar una sesion nueva.
        Los parametros se leen en vivo de los knobs.
        """
        if fs is None:
            fs = self.fs
        if audio.ndim == 1:
            audio = np.stack([audio, audio])
        p = self.get_all_params()

        # ── INPUT ──
        if p["on1"]:
            audio *= 10.0 ** (p["input_db"] / 20.0)
            for ch in range(2):
                audio[ch] = self._tape_block(audio[ch], p["tape_eq"], fs)
            if p["pole_l"]:
                b, a = bq_lpf(12000, Q_BESSEL * 0.55, fs)
                if p["transpose"]:
                    for ch in range(2):
                        audio[ch] = self._filter_block(b, a, audio[ch],
                                                        f"pole_{ch}", ch)
                else:
                    audio[0] = self._filter_block(b, a, audio[0], "pole_0", 0)
            bal = p["balance"] / 5.0
            if abs(bal) > 0.01:
                audio[0] *= min(1.0, 1.0 - bal) if bal > 0 else 1.0
                audio[1] *= min(1.0, 1.0 + bal) if bal < 0 else 1.0
            if p["phase"] == 0:
                audio[0] = -audio[0]
            elif p["phase"] == 2:
                audio[1] = -audio[1]
            # Console input stage
            txt = self._sel_tape.currentText()
            drive_in = 0.2 if "7.5" in txt else 0.1
            for ch in range(2):
                audio[ch] = console_input_stage(audio[ch], drive_in, fs)

        audio = self._apply_modo(audio, p["modo1"])

        # ── FILTER ──
        if p["on2"]:
            lpf_hz = [8000, 10000, 12000, 15000, 20000, 22000][p["lpf"]]
            if lpf_hz < 21000:
                b, a = bq_lpf(min(lpf_hz, fs * 0.45), Q_BESSEL, fs)
                for ch in range(2):
                    audio[ch] = self._filter_block(b, a, audio[ch],
                                                    f"lpf_{ch}", ch)
            pres_hz = [600, 800, 1200, 1800, 2800, 4200, 6500, 10000][p["presence_f"]]
            if abs(p["presence_g"]) > 0.1:
                b, a = bq_peak(pres_hz, p["presence_g"], Q_BESSEL * 1.4, fs)
                for ch in range(2):
                    audio[ch] = self._filter_block(b, a, audio[ch],
                                                    f"pres_{ch}", ch)
            hpf_hz = [20, 40, 63, 80, 110][p["hpf"]]
            if hpf_hz > 25:
                b, a = bq_hpf(hpf_hz, Q_BESSEL, fs)
                for ch in range(2):
                    audio[ch] = self._filter_block(b, a, audio[ch],
                                                    f"hpf_{ch}", ch)

        audio = self._apply_modo(audio, p["modo2"])

        # ── LIMITER ──
        gr_max = 0.0
        ratio_vals = [1, 50, 100]
        ratio_pct = ratio_vals[p["ratio_idx"]]
        if p["on3"] and p["mix_pct"] > 0.5:
            mix = p["mix_pct"] / 100.0
            dry = np.copy(audio) if mix < 0.99 else None
            for ch in range(2):
                wet, gr = self._tg1_limiter_block(
                    audio[ch], p["limiter_mode"], p["recovery"],
                    p["makeup_db"], ratio_pct, p["sc_filters"], ch, fs)
                audio[ch] = (dry[ch] * (1.0 - mix) + wet * mix
                             if dry is not None else wet)
                gr_max = max(gr_max, gr)
        self._gr_meter.set_value(max(0.0, min(1.0, gr_max / 20.0)))

        audio = self._apply_modo(audio, p["modo3"])

        # ── TONE ──
        if p["on4"]:
            for i in range(4):
                if p["tone_active"][i] and abs(p["tone_gain"][i]) > 0.05:
                    for ch in range(2):
                        audio[ch] = self._tone_band_block(
                            audio[ch], i, p["tone_freq"][i],
                            p["tone_gain"][i], p["tone_shape"][i], ch, fs)

        audio = self._apply_modo(audio, p["modo4"])

        # ── OUTPUT ──
        spread_idx = p["spreader"] - 5
        audio[0], audio[1] = spreader_process(audio[0], audio[1], spread_idx)
        if p["mon_l"] and not p["mon_r"]:
            audio[1] = audio[0] * 0.001
        elif p["mon_r"] and not p["mon_l"]:
            audio[0] = audio[1] * 0.001
        elif p["mon_m"]:
            mid = (audio[0] + audio[1]) * 0.5
            audio[0] = mid; audio[1] = mid
        elif p["mon_s"]:
            side = (audio[0] - audio[1]) * 0.5
            audio[0] = side; audio[1] = -side
        if p["mono_out"]:
            mono = (audio[0] + audio[1]) * 0.5
            audio[0] = mono; audio[1] = mono
        # Console output stage
        drive_out = 0.15 if p["link"] else 0.1
        for ch in range(2):
            audio[ch] = output_stage(audio[ch], drive_out, fs)
        gl = 10.0 ** (p["fader_l_db"] / 20.0)
        gr = 10.0 ** (p["fader_r_db"] / 20.0)
        if p["link"]:
            avg = (p["fader_l_db"] + p["fader_r_db"]) * 0.5
            gl = gr = 10.0 ** (avg / 20.0)
        audio[0] *= gl; audio[1] *= gr
        self._out_meter.set_levels(
            20.0 * np.log10(max(np.max(np.abs(audio[0])), 1e-10)),
            20.0 * np.log10(max(np.max(np.abs(audio[1])), 1e-10)))
        return audio

    # ── Tape process unificado ──

    def _tape_block(self, audio, mode_idx, fs=SR):
        return tape_process(audio, mode_idx, fs)

    # ── Limiter con estado por bloque ──

    def _tg1_limiter_block(self, audio, mode_idx, recovery_idx, makeup_db,
                           ratio_pct, sc_active, ch, fs=SR):
        out = np.zeros_like(audio); gr_max = 0.0
        overallscale = fs / 44100.0

        if mode_idx == 0:
            threshold = 1.0 - np.power(0.7, 3.0)
            adjSpd = 180.0 * overallscale
        elif mode_idx == 2:
            threshold = 1.0 - np.power(0.94, 3.0)
            adjSpd = 600.0 * overallscale
        else:
            threshold = 1.0 - np.power(0.82, 3.0)
            adjSpd = 350.0 * overallscale

        rec_s = RECOVERY_STEPS[recovery_idx]

        key_muC = f"lim_muC_{ch}"
        key_muS = f"lim_muS_{ch}"
        key_sc = f"lim_sc_{ch}"
        muComp = float(self._zi_get(key_muC, 1, 1)[0])
        if muComp is None or muComp == 0.0:
            muComp = threshold
        muSpd = float(self._zi_get(key_muS, 1, 1)[0])
        if muSpd is None or muSpd == 0.0:
            muSpd = adjSpd * rec_s / 0.5
        sc_prev = float(self._zi_get(key_sc, 1, 1)[0])
        if sc_prev is None:
            sc_prev = 0.0

        makeup_lin = 10.0 ** (makeup_db / 20.0)
        sc_coeff = np.exp(-(2.0 * np.pi) * 80.0 / fs) if sc_active else 0.0
        softness = 0.618033988749894848204586
        n = len(audio)

        for i in range(n):
            if sc_active:
                sc_hpf = audio[i] - sc_prev
                sc_prev += sc_coeff * sc_hpf
                sc_val = abs(sc_hpf)
            else:
                sc_val = abs(audio[i])

            inputAbs = sc_val * (muComp / threshold)
            if inputAbs > threshold:
                muComp *= muSpd
                if threshold / max(inputAbs, 1e-12) < threshold:
                    muComp += threshold * max(inputAbs, 1e-12)
                else:
                    muComp -= threshold / max(inputAbs, 1e-12)
                muComp /= muSpd
            else:
                muComp *= (muSpd * muSpd)
                muComp += ((1.1 + threshold) - max(inputAbs, 1e-12))
                muComp /= (muSpd * muSpd)
            muComp = max(min(muComp, 1.0), threshold)
            inputAbs *= (muComp * muComp)
            gr_db = 20.0 * np.log10(max(muComp, 1e-12))
            muSpd = max(min(
                ((muSpd * (muSpd - 1.0)) + inputAbs * adjSpd) / muSpd,
                adjSpd * 2.0), adjSpd)

            g = diode_bridge_gain(audio[i], max(gr_db * 0.04, 1e-9))
            wet_val = audio[i] * g * makeup_lin
            wet_val = (np.sin(np.clip(wet_val * softness * 2.0,
                                      -np.pi / 2, np.pi / 2))
                       / softness)

            wet_amt = min(ratio_pct / 100.0, 0.9)
            out[i] = audio[i] * (1.0 - wet_amt * 1.1) + wet_val * wet_amt
            gr_max = max(gr_max, abs(gr_db))

        self._st[key_muC] = [np.array([muComp])]
        self._st[key_muS] = [np.array([muSpd])]
        self._st[key_sc] = [np.array([sc_prev])]
        return out, gr_max

    # ── Tone band con estado ──

    def _tone_band_block(self, audio, band_idx, freq_step, gain_db,
                         shape_idx, ch, fs=SR):
        if abs(gain_db) < 0.1:
            return audio
        freq = TONE_FREQS[band_idx][freq_step]
        nonLin = abs(gain_db) * 0.015

        if shape_idx <= 1:
            q_val = Q_BESSEL * 0.8 - shape_idx * 0.1
        elif shape_idx == 4:
            q_val = Q_BESSEL * 5.0 + abs(gain_db) * 0.5
        elif shape_idx == 3:
            from .dsp_core import bq_highshelf as _hs, bq_lowshelf as _ls
            if band_idx <= 1:
                b, a = _hs(freq, gain_db, 0.7, fs)
            else:
                b, a = _ls(freq, gain_db, 0.7, fs)
            return self._filter_block(b, a, audio, f"tone_sh_{band_idx}_{ch}", ch)
        else:
            q_val = Q_BESSEL * 1.5 + abs(gain_db) * 0.08

        b, a = bq_peak(freq, gain_db, min(q_val, 6.0), fs)
        # Non-linear a0 modulation (BiquadNonLin)
        a0_mod = b[0] * (1.0 + np.mean(np.abs(audio)) * nonLin)
        a0_mod = max(-1.0, min(1.0, a0_mod))
        b_mod = np.copy(b); b_mod[0] = a0_mod
        y = self._filter_block(b_mod, a, audio, f"tone_{band_idx}_{ch}", ch)

        # Inductor saturation
        thd = abs(gain_db) * 0.0015
        if thd > 0.0003:
            y = y + thd * np.sin(np.clip(y * 2.5, -np.pi / 2, np.pi / 2))
        return y

    # ── Modo offline ──

    def process(self, audio, fs=None):
        self.reset_state()
        return self.process_block(audio, fs)


# ═══════════════════════════════════════════════════════════════
#  WIDGETS AUXILIARES
# ═══════════════════════════════════════════════════════════════

class _GRMeter(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._v = 0.0
        self.setFixedWidth(scale.size_px(3.70, 'w'))
        self.setStyleSheet("""
            QToolTip {
                background: #FFFFFF;
                background-image: none;
                color: #000000;
                border: 1px solid #CCC;
                border-radius: 4px;
                padding: 3px 6px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
            }
        """)

    def set_value(self, val):
        self._v = max(0.0, min(1.0, val)); self.update()

    def paintEvent(self, event):
        p = QPainter(self); w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0a0a0a"))
        for db in [0, -5, -10, -15, -20]:
            y = int(h * (1.0 - abs(db) / 20.0))
            p.setPen(QPen(QColor("#333"), 1)); p.drawLine(0, y, w, y)
        ny = int(h * (1.0 - self._v))
        p.setPen(QPen(QColor("#ff4444"), 2)); p.drawLine(10, h, 10, ny)
        p.setPen(QPen(QColor("#ff4444"), 1)); p.drawEllipse(8, ny - 2, 4, 4)
        p.end()


class _OutputMeter(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._l = -50.0; self._r = -50.0
        self.setStyleSheet("""
            QToolTip {
                background: #FFFFFF;
                background-image: none;
                color: #000000;
                border: 1px solid #CCC;
                border-radius: 4px;
                padding: 3px 6px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
            }
        """)

    def set_levels(self, dbl, dbr):
        self._l = max(-50.0, min(0.0, dbl))
        self._r = max(-50.0, min(0.0, dbr))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self); w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0a0a0a"))
        bw = (w - 16) // 2
        lh = int(h * (1.0 - abs(self._l) / 50.0))
        rh = int(h * (1.0 - abs(self._r) / 50.0))
        gl = QLinearGradient(0, 0, 0, h)
        gl.setColorAt(0, QColor("#f00"))
        gl.setColorAt(0.3, QColor("#fa0"))
        gl.setColorAt(1, QColor("#0f1"))
        gr = QLinearGradient(0, 0, 0, h)
        gr.setColorAt(0, QColor("#f00"))
        gr.setColorAt(0.3, QColor("#fa0"))
        gr.setColorAt(1, QColor("#0f1"))
        p.fillRect(2, h - lh, bw, lh, QBrush(gl))
        p.fillRect(bw + 6, h - rh, bw, rh, QBrush(gr))
        p.setPen(QPen(QColor("#666"), 1))
        p.drawText(4, 10, "L"); p.drawText(bw + 8, 10, "R")
        p.end()
