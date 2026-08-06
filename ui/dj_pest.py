#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
dj_pest.py — Pestana "Sala de Ensayo" (DJ) para UFULU SUIT
=============================================================
Reproduce fielmente el layout del Traktor Kontrol S2.

Proporciones:
  Deck A: 37% | Mixer: 26% | Deck B: 37%

Cada Deck:
  - Columna exterior (15%): FX1/FX2/FX3 + KEYLOCK + PITCH fader
  - Area principal (85%): Jog wheel (waveform) 65% altura,
    Transporte, Loops, Hot Cues, SHIFT

Mixer:
  - Browse (knob 1.5x) + LOAD A/B arriba
  - Canal A: GAIN/HI/MID/LOW/CUE/FADER
  - Centro: MASTER, VU, BPM, TAP
  - Canal B: espejo
  - Crossfader abajo
"""

import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSizePolicy
)
from PyQt6.QtCore import (
    Qt, QTimer, QRectF, pyqtSignal, QEvent
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QPainterPath,
    QLinearGradient, QRadialGradient
)

from widgets.ufulu_widgets import PlasticLedButton
from widgets.rodec import RodecKnob
from ui.lateral_panel import RackGroupBox
from utils.ufulu_style import MonochromeScreen
from utils.scale_manager import scale

# ═════════════════════════════════════════════════════════════════════════
#  PALETA DE COLORES UFULU
# ═════════════════════════════════════════════════════════════════════════

WAVE_BG      = QColor("#050a08")
WAVE_COLOR_A = QColor("#00cc44")  # verde waveform deck A
WAVE_COLOR_B = QColor("#00aa33")  # verde waveform deck B (ligeramente distinto)

LED_ROJO     = "#FF4444"
LED_NARANJA  = "#FF8800"
LED_AMBAR    = "#FFAA00"
LED_VERDE    = "#3CFF7A"
LED_AZUL     = "#4488FF"
LED_VIOLETA  = "#AA88FF"

GRIS_LABEL   = "#000000"   # serigrafia negra como toda la suit


# ═════════════════════════════════════════════════════════════════════════
#  _DJFader — Fader QPainter vertical/horizontal
# ═════════════════════════════════════════════════════════════════════════

class _DJFader(QWidget):
    """Fader arrastrable con via ranurada y marcas de graduacion."""
    valueChanged = pyqtSignal(float)

    def __init__(self, parent=None, orientation="vertical"):
        super().__init__(parent)
        self._orient = orientation
        self._value = 0.5
        self._dragging = False
        self._hovered = False
        self._ks = 20

        self._apply_scale()
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            if self._orient == "vertical":
                self.setFixedWidth(max(24, scale.size_px(3.0, 'w')))
                self.setMinimumHeight(max(40, scale.size_px(5.0, 'h')))
            else:
                self.setFixedHeight(max(20, scale.size_px(2.5, 'h')))
                self.setMinimumWidth(max(50, scale.size_px(6.0, 'w')))
        except ImportError:
            if self._orient == "vertical":
                self.setFixedWidth(38)
                self.setMinimumHeight(60)
            else:
                self.setFixedHeight(30)
                self.setMinimumWidth(80)
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")

    def value(self):
        return self._value

    def setValue(self, v):
        self._value = max(0.0, min(1.0, float(v)))
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._update_val(e)
            self.update()

    def mouseMoveEvent(self, e):
        if self._dragging:
            self._update_val(e)
            self.update()

    def mouseReleaseEvent(self, e):
        self._dragging = False
        self.update()

    def enterEvent(self, e):
        self._hovered = True
        self.update()

    def leaveEvent(self, e):
        self._hovered = False
        self._dragging = False
        self.update()

    def wheelEvent(self, e):
        d = 0.02 if e.angleDelta().y() > 0 else -0.02
        self.setValue(self._value + d)
        self.valueChanged.emit(self._value)

    def _update_val(self, e):
        pos = e.position().y() if self._orient == "vertical" else e.position().x()
        usable = (self.height() if self._orient == "vertical" else self.width()) - self._ks - 4
        if usable <= 0:
            return
        knob = pos - self._ks / 2.0
        if self._orient == "vertical":
            self._value = 1.0 - max(0.0, min(1.0, knob / usable))
        else:
            self._value = max(0.0, min(1.0, knob / usable))
        self.valueChanged.emit(self._value)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self._orient == "vertical":
            self._paint_v(p, w, h)
        else:
            self._paint_h(p, w, h)
        p.end()

    def _paint_v(self, p, w, h):
        ks = self._ks
        usable = h - ks - 4
        m = 2
        tx = w // 2 - 3
        tw = 6

        r = QRectF(tx, m + ks // 2, tw, h - ks - 4)
        grad = QLinearGradient(0, 0, tw, 0)
        grad.setColorAt(0, QColor("#1a1d20"))
        grad.setColorAt(0.5, QColor("#3a4048"))
        grad.setColorAt(1, QColor("#1a1d20"))
        p.setPen(QPen(QColor("#0a0a0a"), 1))
        p.setBrush(grad)
        p.drawRoundedRect(r, 2, 2)

        p.setPen(QPen(QColor("#5a626b"), 1))
        for i in range(11):
            y = int(m + ks // 2 + usable * i / 10.0)
            lw = 8 if i % 5 == 0 else 5
            p.drawLine(tx - lw, y, tx - 2, y)
            p.drawLine(tx + tw + 2, y, tx + tw + lw, y)

        ky = int(m + (1.0 - self._value) * usable)
        kr = QRectF(2, ky, w - 4, ks)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawRoundedRect(kr.adjusted(1, 1, 1, 1), 3, 3)

        kg = QLinearGradient(0, ky, 0, ky + ks)
        kg.setColorAt(0, QColor("#d0d4d8"))
        kg.setColorAt(0.3, QColor("#c0c4c8"))
        kg.setColorAt(0.5, QColor("#a8aeb5"))
        kg.setColorAt(0.7, QColor("#b8bcc0"))
        kg.setColorAt(1, QColor("#9098a0"))
        p.setPen(QPen(QColor("#3a4048"), 1))
        p.setBrush(kg)
        p.drawRoundedRect(kr, 3, 3)

        cy = ky + ks // 2
        p.setPen(QPen(QColor("#0a0a0a"), 2))
        p.drawLine(6, cy, w - 6, cy)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 35))
        p.drawRoundedRect(QRectF(4, ky + 1, w - 8, ks // 2 - 1), 2, 2)

        if self._hovered or self._dragging:
            p.setPen(QPen(QColor("#ffaa00"), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(kr, 3, 3)

    def _paint_h(self, p, w, h):
        ks = self._ks
        usable = w - ks - 4
        m = 2
        ty = h // 2 - 3
        th = 6

        r = QRectF(m + ks // 2, ty, w - ks - 4, th)
        grad = QLinearGradient(0, 0, 0, th)
        grad.setColorAt(0, QColor("#1a1d20"))
        grad.setColorAt(0.5, QColor("#3a4048"))
        grad.setColorAt(1, QColor("#1a1d20"))
        p.setPen(QPen(QColor("#0a0a0a"), 1))
        p.setBrush(grad)
        p.drawRoundedRect(r, 2, 2)

        p.setPen(QPen(QColor("#5a626b"), 1))
        for i in range(11):
            x = int(m + ks // 2 + usable * i / 10.0)
            lh = 6 if i % 5 == 0 else 4
            p.drawLine(x, ty - lh, x, ty - 2)
            p.drawLine(x, ty + th + 2, x, ty + th + lh)

        kx = int(m + self._value * usable)
        kr = QRectF(kx, 2, ks, h - 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawRoundedRect(kr.adjusted(1, 1, 1, 1), 3, 3)

        kg = QLinearGradient(kx, 0, kx + ks, 0)
        kg.setColorAt(0, QColor("#d0d4d8"))
        kg.setColorAt(0.3, QColor("#c0c4c8"))
        kg.setColorAt(0.5, QColor("#a8aeb5"))
        kg.setColorAt(0.7, QColor("#b8bcc0"))
        kg.setColorAt(1, QColor("#9098a0"))
        p.setPen(QPen(QColor("#3a4048"), 1))
        p.setBrush(kg)
        p.drawRoundedRect(kr, 3, 3)

        cx = kx + ks // 2
        p.setPen(QPen(QColor("#0a0a0a"), 2))
        p.drawLine(cx, 6, cx, h - 6)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 35))
        p.drawRoundedRect(QRectF(kx + 1, 4, ks // 2 - 1, h - 8), 2, 2)

        if self._hovered or self._dragging:
            p.setPen(QPen(QColor("#ffaa00"), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(kr, 3, 3)


# ═════════════════════════════════════════════════════════════════════════
#  _WaveStrip — Forma de onda (reemplaza el jog wheel del S2)
# ═════════════════════════════════════════════════════════════════════════

class _WaveStrip(QWidget):
    """Visualizador de forma de onda con playhead y beat flash."""

    def __init__(self, parent=None, wave_color=None):
        super().__init__(parent)
        self._color = wave_color or WAVE_COLOR_A
        self._data = None
        self._playhead = 0.0
        self._beat = 0.0
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._t = QTimer(self)
        self._t.timeout.connect(self._decay)
        self._t.start(30)

    def set_waveform(self, data):
        self._data = data
        self.update()

    def set_playhead(self, pos):
        self._playhead = max(0.0, min(1.0, pos))
        self.update()

    def beat(self):
        self._beat = 1.0
        self.update()

    def _decay(self):
        if self._beat > 0.005:
            self._beat *= 0.82
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            p.end()
            return

        mid = h // 2

        p.fillRect(0, 0, w, h, WAVE_BG)
        p.setPen(QPen(QColor("#0a2a15"), 1))
        p.drawRect(0, 0, w - 1, h - 1)

        p.setPen(QPen(QColor("#0a1a10"), 1, Qt.PenStyle.DotLine))
        p.drawLine(0, mid, w, mid)

        if self._data is not None and len(self._data) > 1:
            n = len(self._data)
            step = max(1, n // w)
            mx = max(np.max(np.abs(self._data)), 0.0001)

            up = QPainterPath()
            up.moveTo(0, mid)
            for x in range(w):
                seg = self._data[x * step: min((x + 1) * step, n)]
                v = np.max(seg) / mx
                up.lineTo(x, int(mid - v * (mid - 3)))
            up.lineTo(w - 1, mid)
            up.closeSubpath()
            c = self._color
            gu = QLinearGradient(0, 0, 0, mid)
            gu.setColorAt(0, QColor(c.red(), c.green(), c.blue(), 160))
            gu.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 20))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(gu)
            p.drawPath(up)

            dn = QPainterPath()
            dn.moveTo(0, mid)
            for x in range(w):
                seg = self._data[x * step: min((x + 1) * step, n)]
                v = np.min(seg) / mx
                dn.lineTo(x, int(mid - v * (mid - 3)))
            dn.lineTo(w - 1, mid)
            dn.closeSubpath()
            cd = c.darker(130)
            gd = QLinearGradient(0, mid, 0, h)
            gd.setColorAt(0, QColor(cd.red(), cd.green(), cd.blue(), 20))
            gd.setColorAt(1, QColor(cd.red(), cd.green(), cd.blue(), 140))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(gd)
            p.drawPath(dn)

            p.setPen(QPen(self._color, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            py = mid
            for x in range(w):
                seg = self._data[x * step: min((x + 1) * step, n)]
                v = np.max(seg) / mx
                ny = int(mid - v * (mid - 3))
                p.drawLine(x - 1, py, x, ny)
                py = ny

        px = int(self._playhead * (w - 1))
        p.setPen(QPen(QColor("#ffffff"), 1))
        p.drawLine(px, 2, px, h - 2)
        glow = QRadialGradient(px, mid, 14)
        glow.setColorAt(0, QColor(255, 255, 255, 50))
        glow.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawRect(px - 14, 0, 28, h)

        if self._beat > 0.005:
            p.fillRect(0, 0, w, h, QColor(255, 255, 255, int(self._beat * 70)))

        p.end()


# ═════════════════════════════════════════════════════════════════════════
#  _VUMeterDJ — VU estereo (barras + peak hold)
# ═════════════════════════════════════════════════════════════════════════

class _VUMeterDJ(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._vl = 0.0
        self._vr = 0.0
        self._pl = 0.0
        self._pr = 0.0
        self._apply_scale()
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            self.setFixedWidth(max(14, scale.size_px(1.8, 'w')))
        except ImportError:
            self.setFixedWidth(22)

    def set_levels(self, vl, vr, pl, pr):
        self._vl = max(0.0, min(1.0, vl))
        self._vr = max(0.0, min(1.0, vr))
        self._pl = max(0.0, min(1.0, pl))
        self._pr = max(0.0, min(1.0, pr))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            p.end()
            return

        mt = 4
        mb = 4
        uh = h - mt - mb
        bw = 6
        lx = 3
        rx = w - 3 - bw

        p.fillRect(0, 0, w, h, QColor("#050a08"))
        p.setPen(QPen(QColor("#0a1a10"), 1))
        p.drawRect(0, 0, w - 1, h - 1)

        self._ch(p, lx, mt, bw, uh, self._vl, self._pl)
        self._ch(p, rx, mt, bw, uh, self._vr, self._pr)

    def _ch(self, p, x, y0, bw, uh, level, peak):
        bh = int(uh * level)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0a1a0a"))
        p.drawRoundedRect(x, y0, bw, uh, 2, 2)
        if bh > 0:
            by = y0 + uh - bh
            grad = QLinearGradient(0, y0, 0, y0 + uh)
            grad.setColorAt(0, QColor("#00ff41"))
            grad.setColorAt(0.5, QColor("#00bb33"))
            grad.setColorAt(1, QColor("#006622"))
            p.setBrush(grad)
            p.drawRoundedRect(x, by, bw, bh, 2, 2)
        if peak > 0.005:
            py = int(y0 + uh * (1.0 - peak))
            p.setPen(QPen(QColor("#00ff41"), 1))
            p.drawLine(x, py, x + bw, py)


# ═════════════════════════════════════════════════════════════════════════
#  _mk_label — Helper: QLabel con serigrafia Gabriela centrado
# ═════════════════════════════════════════════════════════════════════════

def _mk_label(text, color=None):
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(
        f"color:{color or GRIS_LABEL}; background:transparent; "
        f"font-family:'Gabriela',serif; font-size:6px; font-weight:bold; "
        f"letter-spacing:1px;"
    )
    return lbl


# ═════════════════════════════════════════════════════════════════════════
#  _center_widget — Helper: centra un widget en un QHBoxLayout
# ═════════════════════════════════════════════════════════════════════════

def _center_widget(w):
    row = QHBoxLayout()
    row.addStretch()
    row.addWidget(w)
    row.addStretch()
    return row


# ═════════════════════════════════════════════════════════════════════════
#  _Oscilloscope — Osciloscopio estereo (sinusoides L/R)
# ═════════════════════════════════════════════════════════════════════════

class _Oscilloscope(QWidget):
    """Osciloscopio que dibuja dos sinusoides (canal L y R) en tiempo real."""

    def __init__(self, parent=None, color_a=None, color_b=None):
        super().__init__(parent)
        self._color_l = QColor("#00ff41")  # verde fosforo brillante
        self._color_r = QColor("#00aa33")  # verde mas tenue
        self._buffer_l = np.zeros(256)
        self._buffer_r = np.zeros(256)
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._t = QTimer(self)
        self._t.timeout.connect(self._decay)
        self._t.start(40)

    def feed(self, chunk):
        """Alimenta el osciloscopio con un chunk de audio stereo."""
        if chunk is None:
            return
        n = len(chunk)
        if n >= 256:
            self._buffer_l = chunk[-256:, 0] if chunk.ndim > 1 else chunk[-256:]
            self._buffer_r = chunk[-256:, 1] if chunk.ndim > 1 and chunk.shape[1] > 1 else chunk[-256:]
        else:
            self._buffer_l = np.roll(self._buffer_l, -n)
            self._buffer_l[-n:] = chunk[:, 0] if chunk.ndim > 1 else chunk
            if chunk.ndim > 1 and chunk.shape[1] > 1:
                self._buffer_r = np.roll(self._buffer_r, -n)
                self._buffer_r[-n:] = chunk[:, 1]
        self.update()

    def _decay(self):
        self._buffer_l *= 0.92
        self._buffer_r *= 0.92
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            p.end(); return

        mid = h // 2
        p.fillRect(0, 0, w, h, QColor("#050a08"))
        p.setPen(QPen(QColor("#0a1a10"), 1))
        p.drawRect(0, 0, w - 1, h - 1)
        p.setPen(QPen(QColor("#0a1a10"), 1, Qt.PenStyle.DotLine))
        p.drawLine(0, mid, w, mid)

        n = len(self._buffer_l)
        if n < 2:
            p.end(); return

        step = max(1, n / w)
        mx = max(np.max(np.abs(self._buffer_l)), np.max(np.abs(self._buffer_r)), 0.001)

        # Canal L
        p.setPen(QPen(self._color_l, 1))
        path_l = QPainterPath()
        first = True
        for x in range(w):
            i = min(int(x * step), n - 1)
            y = int(mid - (self._buffer_l[i] / mx) * (mid - 4))
            if first:
                path_l.moveTo(x, y); first = False
            else:
                path_l.lineTo(x, y)
        p.drawPath(path_l)

        # Canal R
        p.setPen(QPen(self._color_r, 1))
        path_r = QPainterPath()
        first = True
        for x in range(w):
            i = min(int(x * step), n - 1)
            y = int(mid - (self._buffer_r[i] / mx) * (mid - 4))
            if first:
                path_r.moveTo(x, y); first = False
            else:
                path_r.lineTo(x, y)
        p.drawPath(path_r)

        p.end()


# ═════════════════════════════════════════════════════════════════════════
#  _DeckPanel — Panel de deck S2 completo
# ═════════════════════════════════════════════════════════════════════════

class _DeckPanel(QWidget):
    """
    Layout fiel al deck del S2.
    Columna exterior (15%): FX1, FX2, FX3, KEYLOCK, PITCH fader (37% altura).
    Area principal (85%): Jog wheel (65% altura), info, transporte,
                          loops (encoder + botones), hot cues 1-4, SHIFT.
    """

    play_clicked   = pyqtSignal()
    stop_clicked   = pyqtSignal()
    cue_clicked    = pyqtSignal()
    sync_clicked   = pyqtSignal()
    rewind_clicked = pyqtSignal()
    hot_cue_jump   = pyqtSignal(str)
    hot_cue_set    = pyqtSignal(str)
    loop_clicked   = pyqtSignal(int)
    loop_double    = pyqtSignal()
    loop_half      = pyqtSignal()
    pitch_changed  = pyqtSignal(float)
    key_toggled    = pyqtSignal(bool)
    pitch_bend     = pyqtSignal(int)   # -1 o +1
    filter_changed = pyqtSignal(float, float)  # hpf, lpf
    master_clicked = pyqtSignal()

    def __init__(self, parent=None, label="A", wave_color=None):
        super().__init__(parent)
        self._label = label
        self._wcolor = wave_color or WAVE_COLOR_A
        self._build()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # ═══════════════════════════════════════════════════════
        #  COLUMNA EXTERIOR (stretch 15)
        #  FILTER + Pitch bend ◀▶ + PITCH fader + Modo + KEY
        # ═══════════════════════════════════════════════════════
        left = QVBoxLayout()
        left.setSpacing(0)

        left.addStretch(3)

        # FILTER (combinado HPF/LPF, knob mas grande)
        self._kn_filter = RodecKnob(style="white")
        self._kn_filter.setToolTip("Filtro HPF/LPF — girar para mezclar graves/agudos")
        def _sz_filter():
            s = max(30, scale.size_px(3.5, 'min'))
            self._kn_filter.setFixedSize(s, s)
        _sz_filter()
        scale.scale_changed.connect(_sz_filter)
        self._kn_filter.setRange(0, 100)
        self._kn_filter.setValue(50)
        self._kn_filter.valueChanged.connect(self._on_filter)
        left.addLayout(_center_widget(self._kn_filter))
        left.addWidget(_mk_label("FILTER"))

        left.addStretch(3)

        # Pitch bend ◀ / ▶
        pb_row = QHBoxLayout()
        pb_row.setSpacing(2)
        self.btn_bend_l = PlasticLedButton("\u25c0", led_color=LED_AMBAR, size="xsmall")
        self.btn_bend_l.setToolTip("Pitch bend — retroceder temporalmente")
        self.btn_bend_l.pressed.connect(lambda: self.pitch_bend.emit(-1))
        self.btn_bend_l.released.connect(lambda: self.pitch_bend.emit(0))
        pb_row.addWidget(self.btn_bend_l)
        self.btn_bend_r = PlasticLedButton("\u25b6", led_color=LED_AMBAR, size="xsmall")
        self.btn_bend_r.setToolTip("Pitch bend — avanzar temporalmente")
        self.btn_bend_r.pressed.connect(lambda: self.pitch_bend.emit(1))
        self.btn_bend_r.released.connect(lambda: self.pitch_bend.emit(0))
        pb_row.addWidget(self.btn_bend_r)
        left.addLayout(pb_row)

        left.addStretch(2)

        # PITCH fader (doble de largo)
        self._pitch_fader = _DJFader(orientation="vertical")
        self._pitch_fader.setToolTip("Pitch — ajustar velocidad de reproducción")
        self._pitch_fader.setValue(0.5)
        self._pitch_range = 0.16  # 16% por defecto
        self._pitch_fader.valueChanged.connect(self._on_pitch_val)
        left.addWidget(self._pitch_fader, 70)
        left.addWidget(_mk_label("PITCH"))

        left.addStretch(3)

        # Modo pitch: 8% / 16% / 50%
        self.btn_pitch_mode = PlasticLedButton("16%", led_color=LED_NARANJA, size="xsmall")
        self.btn_pitch_mode.setToolTip("Rango de pitch: 8% / 16% / 50%")
        self.btn_pitch_mode.clicked.connect(self._toggle_pitch_mode)
        left.addLayout(_center_widget(self.btn_pitch_mode))

        left.addStretch(5)

        # KEY LOCK
        self.btn_key = PlasticLedButton("KEY", led_color="#CC88FF", size="xsmall")
        self.btn_key.setCheckable(True)
        self.btn_key.setToolTip("Key Lock — mantener tonalidad al cambiar pitch")
        self.btn_key.clicked.connect(lambda ch: self.key_toggled.emit(ch))
        left.addLayout(_center_widget(self.btn_key))

        left.addStretch(10)

        root.addLayout(left, 15)

        # ═══════════════════════════════════════════════════════
        #  AREA PRINCIPAL (stretch 85)
        #  Cabecera, Jog wheel (65%), info, transporte,
        #  loops, hot cues, SHIFT
        # ═══════════════════════════════════════════════════════
        right = QVBoxLayout()
        right.setSpacing(0)

        # ── VISOR 3 ZONAS (MonochromeScreen): Osciloscopio 35% | Waveform 45% | Datos 20% ──
        visor_container = QWidget()
        visor_container.setStyleSheet("background:transparent;")
        visor_ly = QVBoxLayout(visor_container)
        visor_ly.setContentsMargins(4, 4, 4, 4)
        visor_ly.setSpacing(0)

        # Zona A: Osciloscopio (35%)
        self._osc = _Oscilloscope()
        self._osc.setToolTip("Osciloscopio — forma de onda en tiempo real")
        self._osc.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        visor_ly.addWidget(self._osc, 35)

        # Zona B: Waveform (45%)
        self.wave = _WaveStrip(wave_color=self._wcolor)
        self.wave.setToolTip("Waveform — vista general de la forma de onda del tema")
        self.wave.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        visor_ly.addWidget(self.wave, 45)

        # Zona C: Datos del track (20%)
        self._track_data = QWidget()
        self._track_data.setStyleSheet("background:#050a08;")
        self._track_data.setToolTip("Info del track — nombre, BPM, key camelot y tiempo")
        self._track_data.setStyleSheet("background:#050a08; QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        td_ly = QVBoxLayout(self._track_data)
        td_ly.setContentsMargins(4, 2, 4, 2)
        td_ly.setSpacing(1)

        self.lbl_track = QLabel("\u2014")
        self.lbl_track.setStyleSheet(
            "color:#00ff41; background:transparent; "
            "font-family:'Workbench',monospace; font-size:9px;"
        )
        self.lbl_track.setAlignment(Qt.AlignmentFlag.AlignCenter)
        td_ly.addWidget(self.lbl_track)

        td_info = QHBoxLayout()
        td_info.setSpacing(8)

        self.lbl_bpm = QLabel("130.0")
        self.lbl_bpm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_bpm.setStyleSheet(
            "color:#00cc44; background:transparent; "
            "font-family:'Workbench',monospace; font-size:11px; font-weight:bold;"
        )
        td_info.addWidget(self.lbl_bpm)

        self.lbl_key_disp = QLabel("\u2014")
        self.lbl_key_disp.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_key_disp.setStyleSheet(
            "color:#009933; background:transparent; "
            "font-family:'Workbench',monospace; font-size:9px;"
        )
        td_info.addWidget(self.lbl_key_disp)

        self.lbl_time = QLabel("0:00")
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_time.setStyleSheet(
            "color:#00bb33; background:transparent; "
            "font-family:'Workbench',monospace; font-size:10px;"
        )
        td_info.addWidget(self.lbl_time)

        td_ly.addLayout(td_info)
        visor_ly.addWidget(self._track_data, 20)

        visor = MonochromeScreen(scanlines=True, titulo="VISOR")
        visor.setWidget(visor_container)
        right.addWidget(visor, 65)

        right.addStretch(3)

        # TRANSPORTE: FLUX, ◀◀, ▶, ■, CUE, SYNC
        transp = QHBoxLayout()
        transp.setSpacing(3)

        self.btn_rew = PlasticLedButton("\u25c0\u25c0", led_color=LED_AMBAR, size="xsmall")
        self.btn_rew.setToolTip("Retroceder al inicio del tema")
        self.btn_rew.clicked.connect(self.rewind_clicked.emit)
        transp.addWidget(self.btn_rew)

        self.btn_play = PlasticLedButton("\u25b6", led_color=LED_VERDE, size="xsmall")
        self.btn_play.setToolTip("Reproducir / Pausar")
        self.btn_play.clicked.connect(self.play_clicked.emit)
        transp.addWidget(self.btn_play)

        self.btn_stop = PlasticLedButton("\u25a0", led_color=LED_ROJO, size="xsmall")
        self.btn_stop.setToolTip("Detener reproducción")
        self.btn_stop.clicked.connect(self.stop_clicked.emit)
        transp.addWidget(self.btn_stop)

        self.btn_cue = PlasticLedButton("CUE", led_color=LED_AMBAR, size="xsmall")
        self.btn_cue.setToolTip("Saltar al punto CUE")
        self.btn_cue.clicked.connect(self.cue_clicked.emit)
        transp.addWidget(self.btn_cue)

        self.btn_sync = PlasticLedButton("SYNC", led_color=LED_AZUL, size="xsmall")
        self.btn_sync.setToolTip("Sincronizar BPM con el deck maestro")
        self.btn_sync.clicked.connect(self.sync_clicked.emit)
        transp.addWidget(self.btn_sync)

        self.btn_master = PlasticLedButton("MSTR", led_color=LED_NARANJA, size="xsmall")
        self.btn_master.setToolTip("Establecer este deck como maestro")
        self.btn_master.clicked.connect(self.master_clicked.emit)
        transp.addWidget(self.btn_master)

        transp.addStretch()
        right.addLayout(transp)

        right.addStretch(2)

        # LOOPS: encoder knob + botones 1, 2, 4, 8, x2, /2
        loop_ly = QHBoxLayout()
        loop_ly.setSpacing(2)

        loop_ly.addWidget(_mk_label("LOOP"))

        loop_knob = RodecKnob(style="white")
        def _sz_loop_knob():
            s = max(22, scale.size_px(2.5, 'min'))
            loop_knob.setFixedSize(s, s)
        _sz_loop_knob()
        scale.scale_changed.connect(_sz_loop_knob)
        loop_knob.setToolTip("Tamaño del loop — girar para ajustar (1-32 beats)")
        loop_knob.setRange(1, 32)
        loop_knob.setValue(4)
        loop_knob.valueChanged.connect(lambda v: self.loop_clicked.emit(int(v)))
        loop_ly.addWidget(loop_knob)

        for b in [1, 2, 4, 8]:
            btn = PlasticLedButton(str(b), led_color=LED_VIOLETA, size="xsmall")
            btn.setToolTip(f"Loop de {b} beat(s)")
            btn.clicked.connect(lambda _, beats=b: self.loop_clicked.emit(beats))
            loop_ly.addWidget(btn)

        btn_x2 = PlasticLedButton("x2", led_color="#CC88FF", size="xsmall")
        btn_x2.setToolTip("Duplicar longitud del loop")
        btn_x2.clicked.connect(self.loop_double.emit)
        loop_ly.addWidget(btn_x2)

        btn_d2 = PlasticLedButton("/2", led_color="#AA66DD", size="xsmall")
        btn_d2.setToolTip("Reducir loop a la mitad")
        btn_d2.clicked.connect(self.loop_half.emit)
        loop_ly.addWidget(btn_d2)

        loop_ly.addStretch()
        right.addLayout(loop_ly)

        right.addStretch(2)

        # HOT CUES: 8 slots (A-H)
        cues_ly = QHBoxLayout()
        cues_ly.setSpacing(1)

        self._cue_btns = {}
        cue_slots = ["A", "B", "C", "D", "E", "F", "G", "H"]
        cue_colors = [
            "#FF4444", "#FF8800", "#FFCC00", "#44FF44",
            "#4488FF", "#AA44FF", "#FF44AA", "#44CCCC"
        ]

        for slot, col in zip(cue_slots, cue_colors):
            btn = PlasticLedButton(slot, led_color=col, size="xsmall")
            btn.setToolTip(f"Hot Cue {slot} — Click: saltar | Shift+Click: guardar")
            btn.installEventFilter(self)
            self._cue_btns[slot] = btn
            cues_ly.addWidget(btn)

        cues_ly.addStretch()
        right.addLayout(cues_ly)

        right.addStretch(1)

        right.addStretch(5)

        root.addLayout(right, 85)

    # ── Event filter: Shift+Click en hot cues ──────────────────────────

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            for slot, btn in self._cue_btns.items():
                if obj is btn:
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        self.hot_cue_set.emit(slot)
                    else:
                        self.hot_cue_jump.emit(slot)
                    return True
        return super().eventFilter(obj, event)

    # ── Actualizacion ──────────────────────────────────────────────────

    def update_info(self, track="", bpm=130.0, key="-", elapsed=0.0, total=0.0):
        self.lbl_track.setText(track[:28] if track else "\u2014")
        self.lbl_bpm.setText(f"{bpm:.1f}")
        self.lbl_key_disp.setText(str(key))
        self.lbl_time.setText(f"{int(elapsed // 60)}:{int(elapsed % 60):02d}")

    def feed_osc(self, chunk):
        """Alimenta el osciloscopio con audio en tiempo real."""
        self._osc.feed(chunk)

    def set_playing(self, playing):
        if playing:
            self.btn_play.setText("\u23f8")
            self.btn_play.set_led_color("#FFCC00")
        else:
            self.btn_play.setText("\u25b6")
            self.btn_play.set_led_color(LED_VERDE)

    def set_pitch(self, pitch):
        """Sincroniza el fader con el pitch real (usado al cargar track)."""
        half_range = self._pitch_range / 2.0
        lo = 1.0 - half_range
        hi = 1.0 + half_range
        val = (pitch - lo) / (hi - lo) if hi != lo else 0.5
        val = max(0.0, min(1.0, val))
        self._pitch_fader.blockSignals(True)
        self._pitch_fader.setValue(val)
        self._pitch_fader.blockSignals(False)

    def _on_pitch_val(self, v):
        """Convierte valor del fader (0-1) a pitch segun el rango activo."""
        half_range = self._pitch_range / 2.0
        lo = 1.0 - half_range
        hi = 1.0 + half_range
        pitch = lo + v * (hi - lo)
        self.pitch_changed.emit(pitch)

    def _toggle_pitch_mode(self):
        """Cicla el rango de pitch: 8% → 16% → 50%."""
        if self._pitch_range <= 0.09:
            self._pitch_range = 0.16
            self.btn_pitch_mode.setText("16%")
        elif self._pitch_range <= 0.17:
            self._pitch_range = 0.50
            self.btn_pitch_mode.setText("50%")
        else:
            self._pitch_range = 0.08
            self.btn_pitch_mode.setText("8%")
        # Recalcular pitch con el nuevo rango
        self._on_pitch_val(self._pitch_fader.value())

    def _on_filter(self, val):
        """Filtro combinado: centro=off, izq=LPF, der=HPF."""
        if val <= 50:
            lpf = 200 + (val / 50.0) * (20000 - 200)
            hpf = 0
        else:
            lpf = 20000
            hpf = 200 + ((val - 50) / 50.0) * (20000 - 200)
        self.filter_changed.emit(float(hpf), float(lpf))

    def set_key_lock(self, active):
        self.btn_key.setChecked(active)
        self.btn_key.set_led_color("#FF88FF" if active else "#CC88FF")


# ═════════════════════════════════════════════════════════════════════════
#  _MixerStrip — Canal de mezcla S2 (GAIN + HI + MID + LOW + CUE + FADER)
# ═════════════════════════════════════════════════════════════════════════

class _MixerStrip(QWidget):
    """
    Canal de mezcla S2.
    GAIN (Y=5%), HI (Y=13%), MID (Y=21%), LOW (Y=29%),
    CUE (Y=39%), FADER (Y=54%-91%).
    """

    volume_changed = pyqtSignal(float)
    eq_changed     = pyqtSignal(str, float)

    def __init__(self, parent=None, deck_id=0, label="A"):
        super().__init__(parent)
        self._did = deck_id
        self._label = label
        self._build()

    def _build(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(4, 2, 4, 2)
        ly.setSpacing(0)

        ly.addStretch(5)

        # GAIN
        self._kn_gain = RodecKnob(style="white")
        self._kn_gain.setToolTip("Ganancia de entrada del canal")
        def _sz_gain():
            s = max(26, scale.size_px(3.0, 'min'))
            self._kn_gain.setFixedSize(s, s)
        _sz_gain()
        scale.scale_changed.connect(_sz_gain)
        self._kn_gain.setRange(0, 100)
        self._kn_gain.setValue(80)
        self._kn_gain.valueChanged.connect(
            lambda v: self.volume_changed.emit(v / 100.0))
        ly.addLayout(_center_widget(self._kn_gain))
        ly.addWidget(_mk_label("GAIN"))

        ly.addStretch(8)

        # HI
        self._kn_hi = RodecKnob(style="cyan")
        self._kn_hi.setToolTip("Ecualizador — frecuencias altas")
        def _sz_hi():
            s = max(24, scale.size_px(2.8, 'min'))
            self._kn_hi.setFixedSize(s, s)
        _sz_hi()
        scale.scale_changed.connect(_sz_hi)
        self._kn_hi.setRange(50, 200)
        self._kn_hi.setValue(100)
        self._kn_hi.valueChanged.connect(
            lambda v: self.eq_changed.emit("high", v / 100.0))
        ly.addLayout(_center_widget(self._kn_hi))
        ly.addWidget(_mk_label("HI"))

        ly.addStretch(8)

        # MID
        self._kn_mid = RodecKnob(style="amber")
        self._kn_mid.setToolTip("Ecualizador — frecuencias medias")
        def _sz_mid():
            s = max(24, scale.size_px(2.8, 'min'))
            self._kn_mid.setFixedSize(s, s)
        _sz_mid()
        scale.scale_changed.connect(_sz_mid)
        self._kn_mid.setRange(50, 200)
        self._kn_mid.setValue(100)
        self._kn_mid.valueChanged.connect(
            lambda v: self.eq_changed.emit("mid", v / 100.0))
        ly.addLayout(_center_widget(self._kn_mid))
        ly.addWidget(_mk_label("MID"))

        ly.addStretch(8)

        # LOW
        self._kn_low = RodecKnob(style="red")
        self._kn_low.setToolTip("Ecualizador — frecuencias bajas")
        def _sz_low():
            s = max(24, scale.size_px(2.8, 'min'))
            self._kn_low.setFixedSize(s, s)
        _sz_low()
        scale.scale_changed.connect(_sz_low)
        self._kn_low.setRange(50, 200)
        self._kn_low.setValue(100)
        self._kn_low.valueChanged.connect(
            lambda v: self.eq_changed.emit("low", v / 100.0))
        ly.addLayout(_center_widget(self._kn_low))
        ly.addWidget(_mk_label("LOW"))

        ly.addStretch(10)

        # FADER (doble largo, ocupa espacio del CUE eliminado)
        self._fader = _DJFader(orientation="vertical")
        self._fader.setToolTip("Volumen del canal")
        self._fader.setValue(0.8)
        self._fader.valueChanged.connect(lambda v: self.volume_changed.emit(v))
        ly.addWidget(self._fader, 74)
        ly.addWidget(_mk_label("VOL"))

        ly.addStretch(5)

    # ── Setters ────────────────────────────────────────────────────────

    def set_volume(self, v):
        self._fader.blockSignals(True)
        self._fader.setValue(v)
        self._fader.blockSignals(False)

    def set_eq(self, lo, mid, hi):
        for kn, val in [(self._kn_low, lo), (self._kn_mid, mid),
                         (self._kn_hi, hi)]:
            kn.blockSignals(True)
            kn.setValue(int(val * 100))
            kn.blockSignals(False)


# ═════════════════════════════════════════════════════════════════════════
#  _CenterSection — Centro del mixer S2
# ═════════════════════════════════════════════════════════════════════════

class _CenterSection(QWidget):
    """
    Centro S2.
    BROWSE (Y=2%, knob 52px), LOAD A/B (Y=9%),
    MASTER (Y=17%), VU (Y=22%-58%),
    BPM (Y=61%), TAP (Y=65%),
    CROSSFADER (Y=80%-95%).
    """

    crossfader_changed = pyqtSignal(float)
    tap_clicked        = pyqtSignal()
    load_a_clicked     = pyqtSignal()
    load_b_clicked     = pyqtSignal()
    browse_left        = pyqtSignal()
    browse_right       = pyqtSignal()
    master_changed     = pyqtSignal(float)
    bpm_wheel          = pyqtSignal(int)   # +1 subir, -1 bajar

    def __init__(self, parent=None):
        super().__init__(parent)
        self._browse_prev = 50
        self._build()

    def _build(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(4, 2, 4, 2)
        ly.setSpacing(0)

        ly.addStretch(2)

        # BROWSE (knob 1.5x mas grande)
        self._kn_browse = RodecKnob(style="white")
        self._kn_browse.setToolTip("Navegar por la playlist — girar para mover")
        def _sz_browse():
            s = max(36, scale.size_px(4.0, 'min'))
            self._kn_browse.setFixedSize(s, s)
        _sz_browse()
        scale.scale_changed.connect(_sz_browse)
        self._kn_browse.setRange(0, 100)
        self._kn_browse.setValue(50)
        self._kn_browse.valueChanged.connect(self._on_browse)
        ly.addLayout(_center_widget(self._kn_browse))
        ly.addWidget(_mk_label("BROWSE"))

        ly.addStretch(5)

        # LOAD A / LOAD B
        load_ly = QHBoxLayout()
        load_ly.setSpacing(4)

        self.btn_load_a = PlasticLedButton("LOAD A", led_color="#FF6644", size="xsmall")
        self.btn_load_a.setToolTip("Cargar pista seleccionada en Deck A")
        self.btn_load_a.clicked.connect(self.load_a_clicked.emit)
        load_ly.addWidget(self.btn_load_a)

        self.btn_load_b = PlasticLedButton("LOAD B", led_color="#44AAFF", size="xsmall")
        self.btn_load_b.setToolTip("Cargar pista seleccionada en Deck B")
        self.btn_load_b.clicked.connect(self.load_b_clicked.emit)
        load_ly.addWidget(self.btn_load_b)

        ly.addLayout(load_ly)

        ly.addStretch(8)

        # MASTER VOLUME
        self._kn_master = RodecKnob(style="white")
        self._kn_master.setToolTip("Volumen general de salida")
        def _sz_master():
            s = max(26, scale.size_px(3.0, 'min'))
            self._kn_master.setFixedSize(s, s)
        _sz_master()
        scale.scale_changed.connect(_sz_master)
        self._kn_master.setRange(0, 100)
        self._kn_master.setValue(80)
        self._kn_master.valueChanged.connect(
            lambda v: self.master_changed.emit(v / 100.0))
        ly.addLayout(_center_widget(self._kn_master))
        ly.addWidget(_mk_label("MASTER"))

        ly.addStretch(5)

        # VU METER
        self.vu = _VUMeterDJ()
        self.vu.setToolTip("Vúmetro de nivel de salida general")
        ly.addLayout(_center_widget(self.vu))
        def _sz_vu():
            self.vu.setFixedHeight(max(60, scale.size_px(10.0, 'h')))
        _sz_vu()
        scale.scale_changed.connect(_sz_vu)

        ly.addStretch(3)

        # BPM (visor monocromo, rueda para ajustar)
        self.lbl_bpm = QLabel("130.0")
        self.lbl_bpm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bpm_screen = MonochromeScreen(scanlines=False, titulo="")
        bpm_screen.setWidget(self.lbl_bpm)
        bpm_screen.setToolTip("BPM maestro — usar rueda del ratón para ajustar")
        bpm_screen.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        def _sz_bpm():
            w = max(50, scale.size_px(6.0, 'w'))
            h = max(22, scale.size_px(3.1, 'h'))
            bpm_screen.setFixedSize(w, h)
            self.lbl_bpm.setMinimumSize(w - 10, h - 6)
        _sz_bpm()
        scale.scale_changed.connect(_sz_bpm)
        bpm_screen.wheelEvent = lambda e: self.bpm_wheel.emit(
            1 if e.angleDelta().y() > 0 else -1)
        self.lbl_bpm.setStyleSheet(
            "color:#00ff41; background:transparent; "
            "font-family:'Workbench',monospace; font-size:14px; font-weight:bold;"
            "padding-bottom: 3px;"
        )
        ly.addLayout(_center_widget(bpm_screen))
        ly.addWidget(_mk_label("BPM"))

        ly.addStretch(2)

        # TAP
        self.btn_tap = PlasticLedButton("TAP", led_color=LED_AMBAR, size="xsmall")
        self.btn_tap.setToolTip("TAP tempo — marcar pulsaciones para calcular BPM")
        self.btn_tap.clicked.connect(self.tap_clicked.emit)
        ly.addLayout(_center_widget(self.btn_tap))

        ly.addStretch(10)


    def _on_browse(self, val):
        if val > self._browse_prev:
            self.browse_right.emit()
        elif val < self._browse_prev:
            self.browse_left.emit()
        self._browse_prev = val
        if val <= 5 or val >= 95:
            self._kn_browse.blockSignals(True)
            self._kn_browse.setValue(50)
            self._browse_prev = 50
            self._kn_browse.blockSignals(False)


# ═════════════════════════════════════════════════════════════════════════
#  DJDeckWidget — Layout S2 completo
# ═════════════════════════════════════════════════════════════════════════

class DJDeckWidget(QWidget):
    """
    Layout S2: Deck A (37%) | Mixer (26%) | Deck B (37%).
    Mixer interno: Canal A (1) | Centro (2) | Canal B (1).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._engine = None
        self._build()

    def _build(self):
        main = QHBoxLayout(self)
        main.setContentsMargins(4, 4, 4, 4)
        main.setSpacing(6)

        # -- Deck A (37%) --
        mod_a = RackGroupBox("DECK A")
        mod_a_ly = QVBoxLayout(mod_a)
        mod_a_ly.setContentsMargins(6, 18, 6, 6)
        self.deck_a = _DeckPanel(label="A", wave_color=WAVE_COLOR_A)
        mod_a_ly.addWidget(self.deck_a)
        main.addWidget(mod_a, 37)

        # -- Mixer (26%) --
        mod_mix = RackGroupBox("MEZCLADOR")
        mix_outer = QVBoxLayout(mod_mix)
        mix_outer.setContentsMargins(6, 18, 6, 6)
        mix_outer.setSpacing(4)

        # Columnas del mixer
        mixer_cols = QHBoxLayout()
        mixer_cols.setSpacing(4)

        self.mixer_a = _MixerStrip(deck_id=0, label="A")
        mixer_cols.addWidget(self.mixer_a, 1)

        self.center = _CenterSection()
        mixer_cols.addWidget(self.center, 2)

        self.mixer_b = _MixerStrip(deck_id=1, label="B")
        mixer_cols.addWidget(self.mixer_b, 1)

        mix_outer.addLayout(mixer_cols, 1)

        # Crossfader (90% ancho del modulo)
        xf_container = QHBoxLayout()
        xf_container.addStretch(5)
        xfade_box = QHBoxLayout()
        xfade_box.setSpacing(2)
        la = QLabel("A")
        la.setStyleSheet("color:#000000; background:transparent; font-weight:bold; font-size:10px;")
        xfade_box.addWidget(la)
        self._xfade_widget = _DJFader(orientation="horizontal")
        self._xfade_widget.setToolTip("Crossfader — mezcla entre Deck A y Deck B")
        self._xfade_widget.setValue(0.5)
        self._xfade_widget.setMinimumHeight(30)
        self._xfade_widget.valueChanged.connect(
            lambda v: self.center.crossfader_changed.emit((v - 0.5) * 2.0))
        xfade_box.addWidget(self._xfade_widget, 1)
        lb = QLabel("B")
        lb.setStyleSheet("color:#000000; background:transparent; font-weight:bold; font-size:10px;")
        xfade_box.addWidget(lb)
        xf_container.addLayout(xfade_box, 90)
        xf_container.addStretch(5)
        mix_outer.addLayout(xf_container)

        main.addWidget(mod_mix, 26)

        # -- Deck B (37%) --
        mod_b = RackGroupBox("DECK B")
        mod_b_ly = QVBoxLayout(mod_b)
        mod_b_ly.setContentsMargins(6, 18, 6, 6)
        self.deck_b = _DeckPanel(label="B", wave_color=WAVE_COLOR_B)
        mod_b_ly.addWidget(self.deck_b)
        main.addWidget(mod_b, 37)

    # ── Conexion al DJEngine ──────────────────────────────────────────

    def connect_engine(self, engine):
        self._engine = engine
        if engine is None:
            return

        # --- Deck A ---
        da = self.deck_a
        da.play_clicked.connect(lambda: self._toggle_play(0))
        da.stop_clicked.connect(lambda: engine.stop_deck(0))
        da.cue_clicked.connect(lambda: engine.cue_deck(0))
        da.sync_clicked.connect(lambda: engine.sync_deck_to_master(0))
        da.rewind_clicked.connect(lambda: setattr(engine.deck_a, 'current_frame', 0))
        da.hot_cue_jump.connect(lambda s: engine.jump_hot_cue(0, s))
        da.hot_cue_set.connect(lambda s: engine.set_hot_cue(0, s))
        da.loop_clicked.connect(lambda b: engine.set_loop(0, b))
        da.loop_double.connect(lambda: self._loop_x2(0))
        da.loop_half.connect(lambda: self._loop_d2(0))
        da.pitch_changed.connect(lambda p: engine.deck_a.set_pitch(p))
        da.key_toggled.connect(lambda on: setattr(engine.deck_a, 'key_lock', on))
        da.pitch_bend.connect(lambda d: engine.pitch_bend(0, d, 0.03))
        da.filter_changed.connect(lambda hpf, lpf: self._set_filter(0, hpf, lpf))
        da.master_clicked.connect(lambda: engine.set_master_bpm(engine.deck_a.bpm_current))

        # --- Deck B ---
        db = self.deck_b
        db.play_clicked.connect(lambda: self._toggle_play(1))
        db.stop_clicked.connect(lambda: engine.stop_deck(1))
        db.cue_clicked.connect(lambda: engine.cue_deck(1))
        db.sync_clicked.connect(lambda: engine.sync_deck_to_master(1))
        db.rewind_clicked.connect(lambda: setattr(engine.deck_b, 'current_frame', 0))
        db.hot_cue_jump.connect(lambda s: engine.jump_hot_cue(1, s))
        db.hot_cue_set.connect(lambda s: engine.set_hot_cue(1, s))
        db.loop_clicked.connect(lambda b: engine.set_loop(1, b))
        db.loop_double.connect(lambda: self._loop_x2(1))
        db.loop_half.connect(lambda: self._loop_d2(1))
        db.pitch_changed.connect(lambda p: engine.deck_b.set_pitch(p))
        db.key_toggled.connect(lambda on: setattr(engine.deck_b, 'key_lock', on))
        db.pitch_bend.connect(lambda d: engine.pitch_bend(1, d, 0.03))
        db.filter_changed.connect(lambda hpf, lpf: self._set_filter(1, hpf, lpf))
        db.master_clicked.connect(lambda: engine.set_master_bpm(engine.deck_b.bpm_current))

        # --- Mixer A ---
        ma = self.mixer_a
        ma.volume_changed.connect(lambda v: setattr(engine.deck_a, 'volume', v))
        ma.eq_changed.connect(lambda band, val: self._set_eq(0, band, val))

        # --- Mixer B ---
        mb = self.mixer_b
        mb.volume_changed.connect(lambda v: setattr(engine.deck_b, 'volume', v))
        mb.eq_changed.connect(lambda band, val: self._set_eq(1, band, val))

        # --- Centro ---
        self.center.crossfader_changed.connect(
            lambda v: setattr(engine, 'crossfader', v))
        self.center.tap_clicked.connect(lambda: engine.tap_bpm())
        self.center.load_a_clicked.connect(lambda: engine.cue_deck(0))
        self.center.load_b_clicked.connect(lambda: engine.cue_deck(1))
        self.center.master_changed.connect(lambda v: setattr(engine, 'master_volume', v))
        self.center.bpm_wheel.connect(
            lambda d: engine.set_master_bpm(engine._master_bpm + d * 0.5))
        # browse se emite hacia arriba — el injection lo captura

        # --- Engine -> UI ---
        engine.frame_actualizado.connect(self._on_frame)
        engine.deck_cargo.connect(self._on_loaded)
        engine.deck_stop.connect(self._on_stopped)
        engine.vu_actualizado.connect(self._on_vu)
        engine.beat_actualizado.connect(self._on_beat)
        engine.audio_chunk.connect(self._on_audio)
        engine.master_bpm_changed.connect(self._on_master_bpm)

    # ── Helpers ───────────────────────────────────────────────────────

    def _toggle_play(self, did):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        if d.playing:
            e.pause_deck(did)
        else:
            e.play_deck(did)

    def _loop_x2(self, did):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        if d.loop_active:
            e.set_loop(did, d.loop_beats * 2)

    def _loop_d2(self, did):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        if d.loop_active and d.loop_beats > 1:
            e.set_loop(did, max(1, d.loop_beats // 2))

    def _set_eq(self, did, band, val):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        if band == "low":
            d.eq_low = val
        elif band == "mid":
            d.eq_mid = val
        elif band == "high":
            d.eq_high = val

    def _set_filter(self, did, hpf, lpf):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        d.hpf = hpf
        d.lpf = lpf

    # ── Callbacks ─────────────────────────────────────────────────────

    def _on_frame(self, did, frame):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        panel = self.deck_a if did == 0 else self.deck_b
        if d.loaded:
            panel.wave.set_playhead(d.get_progress())
            panel.update_info(
                track=d.track_name,
                bpm=d.bpm_current,
                elapsed=d.get_position_seconds(),
                total=d.duracion)
            panel.set_playing(d.playing and not d.paused)

    def _on_loaded(self, did):
        e = self._engine
        if e is None:
            return
        d = e.deck_a if did == 0 else e.deck_b
        panel = self.deck_a if did == 0 else self.deck_b
        mixer = self.mixer_a if did == 0 else self.mixer_b
        if d.audio_data is not None:
            data = d.audio_data
            if data.ndim > 1:
                data = data[:, 0]
            step = max(1, len(data) // 800)
            panel.wave.set_waveform(data[::step][:800])
            panel.wave.set_playhead(0.0)
            panel.update_info(
                track=d.track_name,
                bpm=d.bpm_current,
                elapsed=0.0,
                total=d.duracion)
            panel.set_playing(False)
            panel.set_pitch(d.pitch)
            panel.set_key_lock(d.key_lock)
            mixer.set_volume(d.volume)
            mixer.set_eq(d.eq_low, d.eq_mid, d.eq_high)

    def _on_stopped(self, did):
        panel = self.deck_a if did == 0 else self.deck_b
        panel.set_playing(False)
        panel.wave.set_playhead(0.0)

    def _on_vu(self, vl, vr, pl, pr):
        self.center.vu.set_levels(vl, vr, pl, pr)

    def _on_beat(self, did, dist):
        if dist < 0.1:
            panel = self.deck_a if did == 0 else self.deck_b
            panel.wave.beat()

    def _on_audio(self, did, chunk):
        panel = self.deck_a if did == 0 else self.deck_b
        panel.feed_osc(chunk)

    def _on_master_bpm(self, bpm):
        self.center.lbl_bpm.setText(f"{bpm:.1f}")
