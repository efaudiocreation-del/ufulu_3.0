
# widgets_rodec.py
# UFULU SUIT v1.0 - WIDGETS HARDWARE-LIKE
# =====================================================
# RodecKnob          - potenciómetro analógico BX-9 (spritesheet)
# RodecKnobSelector  - selector rotatorio (drop-in QComboBox)
# RodecLCD           - display LCD verde fósforo
# RodecFader         - fader vertical estilo mezclador Rodec
# =====================================================

import os
from PyQt6.QtWidgets import QDial, QWidget, QLabel, QVBoxLayout, QSizePolicy, QSlider
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QRadialGradient, QLinearGradient,
    QFont, QPainterPath, QPixmap
)
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSignal, QSize
import math


# ============================================================
# SPRITESHEET DEL KNOB (potenciometro2.png: 50x5500px, frames de 50x50)
# ============================================================
_SPRITESHEET_FRAMES = None

def _cargar_spritesheet_knob():
    """Carga el spritesheet y recorta los frames (50x50 c/u). Cache global."""
    global _SPRITESHEET_FRAMES
    if _SPRITESHEET_FRAMES is not None:
        return _SPRITESHEET_FRAMES

    base = os.path.dirname(os.path.abspath(__file__))  # widgets/
    project_root = os.path.dirname(base)               # raíz del proyecto
    path = os.path.join(project_root, "assets", "potenciometro2.png").replace("\\", "/")

    sheet = QPixmap(path)
    if sheet.isNull():
        print(f"[RodecKnob] ERROR: no se pudo cargar {path}")
        _SPRITESHEET_FRAMES = []
        return []

    frame_w = 50
    frame_h = 50
    sheet_h = sheet.height()
    num_frames = sheet_h // frame_h  # 5500/50 = 110
    frames = []
    for i in range(num_frames):
        frame = sheet.copy(0, i * frame_h, frame_w, frame_h)
        frames.append(frame)

    _SPRITESHEET_FRAMES = frames
    print(f"[RodecKnob] Spritesheet cargado: {len(frames)} frames ({frame_w}x{frame_h})")
    return frames


# === Paleta hardware Rodec ===
PANEL_DARK   = QColor("#384048")
PANEL        = QColor("#485059")
PANEL_LIGHT  = QColor("#5a626b")
RING_SILVER  = QColor("#a8aeb5")
RING_DARK    = QColor("#1a1d20")
KNOB_BLACK   = QColor("#181a1c")
TEXT_WHITE   = QColor("#ecedee")
LCD_BG       = QColor("#0a1410")
LCD_FG       = QColor("#3dff7a")


# -------------------------------------------------------
# RodecKnob: potenciómetro con spritesheet fotorealista
# -------------------------------------------------------
class RodecKnob(QDial):
    """
    Knob con spritesheet fotorealista (potenciometro2.png).
    El spritesheet contiene frames (50x50 c/u) en tira vertical.
    Se visualiza el frame correspondiente a la posición actual.
    """

    def __init__(self, style: str = "red", parent=None):
        super().__init__(parent)
        self.setNotchesVisible(False)
        self.setWrapping(False)
        self._style = style
        self._needle_color, self._led_color = self._palette_for(style)
        # Precargar spritesheet (solo la primera vez)
        _cargar_spritesheet_knob()
        # Tooltip blanco (no hereda estilos del parent)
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

    def _palette_for(self, name: str):
        return {
            "red":    (QColor("#ff3333"), QColor("#ff3333")),
            "yellow": (QColor("#ffd100"), QColor("#ffd100")),
            "amber":  (QColor("#ffc000"), QColor("#ffc000")),
            "cyan":   (QColor("#00ffcc"), QColor("#00ffcc")),
            "green":  (QColor("#00ff66"), QColor("#00ff66")),
            "white":  (QColor("#f0f0f0"), QColor("#a0a8b0")),
        }.get(name, (QColor("#ff3333"), QColor("#ff3333")))

    def paintEvent(self, _):
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        r = side / 2.0 - 3

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # 1) Zócalo profundo (sombra circular)
        p.setBrush(QBrush(RING_DARK))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r, r)

        # 2) Frame del spritesheet según valor actual
        frames = _SPRITESHEET_FRAMES
        if frames:
            v_min, v_max = self.minimum(), self.maximum()
            rng = max(1, v_max - v_min)
            frac = (self.value() - v_min) / rng
            idx = max(0, min(len(frames) - 1, int(frac * (len(frames) - 1))))
            frame = frames[idx]
            # Escalar para que encaje en el círculo interior
            escala = (r * 2 * 0.82) / max(frame.width(), frame.height())
            ancho_dst = int(frame.width() * escala)
            alto_dst = int(frame.height() * escala)
            scaled = frame.scaled(
                ancho_dst, alto_dst,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            x_dst = int(cx - scaled.width() / 2)
            y_dst = int(cy - scaled.height() / 2)
            p.drawPixmap(x_dst, y_dst, scaled)

        p.end()


# -------------------------------------------------------
# RodecKnobSelector — drop-in replacement de QComboBox
# -------------------------------------------------------
class RodecKnobSelector(QWidget):
    """
    Selector rotatorio de N posiciones discretas.
    Compatible con la API de QComboBox usada en main.py:
        - addItems(lista)
        - currentText() / currentIndex()
        - setCurrentText(txt) / setCurrentIndex(i)
        - currentTextChanged (señal)
    Visualmente: knob hardware + LCD verde fósforo con la etiqueta.
    """
    currentTextChanged = pyqtSignal(str)
    currentIndexChanged = pyqtSignal(int)

    def __init__(self, items=None, style: str = "amber", parent=None,
                 size: int = 64):
        super().__init__(parent)
        self._items = list(items) if items else []
        self._knob_size = size

        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 0, 0, 0)
        ly.setSpacing(3)

        self._knob = RodecKnob(style=style)
        self._knob.setFixedSize(size, size)
        self._knob.setRange(0, max(0, len(self._items) - 1))
        self._knob.setSingleStep(1)
        self._knob.setPageStep(1)
        self._knob.setWrapping(False)
        self._knob.setNotchesVisible(False)
        self._knob.setTracking(True)

        # Bloquear arrastre táctil, solo rueda
        self._knob.mousePressEvent = lambda e: None
        self._knob.mouseMoveEvent = lambda e: None
        self._knob.mouseReleaseEvent = lambda e: None
        self._knob.wheelEvent = lambda e: (self._knob.setValue(self._knob.value() + (1 if e.angleDelta().y() > 0 else -1)) or e.accept())
        self._knob.valueChanged.connect(self._on_changed)
        self._lcd = QLabel(self._items[0] if self._items else "—")
        self._lcd.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lcd.setObjectName("lcdSmall")
        self._lcd.setStyleSheet(
            "background:#0a1410; color:#3dff7a; "
            "border:1px solid #1a1d20; border-radius:2px; "
            "padding:3px 6px; font-family:Consolas; "
            "font-size:9px; font-weight:bold; letter-spacing:1px;"
        )
        self._lcd.setMinimumWidth(size + 20)

        ly.addWidget(self._knob, 0, Qt.AlignmentFlag.AlignHCenter)
        ly.addWidget(self._lcd)

        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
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

    # ---- API drop-in QComboBox ----

    def addItems(self, items):
        self._items = list(items) if items else []
        self._knob.setRange(0, max(0, len(self._items) - 1))
        if self._items:
            self._lcd.setText(self._items[0])

    def currentText(self) -> str:
        if not self._items:
            return ""
        i = max(0, min(len(self._items) - 1, int(self._knob.value())))
        return self._items[i]

    def currentIndex(self) -> int:
        return int(self._knob.value())

    def setCurrentText(self, text: str):
        if text in self._items:
            self.setCurrentIndex(self._items.index(text))

    def setCurrentIndex(self, idx: int):
        idx = max(0, min(len(self._items) - 1, int(idx)))
        self._knob.setValue(idx)

    # ---- internos ----

    def _on_changed(self, v: int):
        if not self._items:
            return
        v = max(0, min(len(self._items) - 1, int(v)))
        txt = self._items[v]
        self._lcd.setText(txt)
        self.currentIndexChanged.emit(v)
        self.currentTextChanged.emit(txt)


# -------------------------------------------------------
# RodecLCD — display informativo verde fósforo
# -------------------------------------------------------
class RodecLCD(QLabel):
    """Pantalla LCD verde tipo display Rodec (lecturas: BPM, KEY, etc)."""
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "background:#0a1410; color:#3dff7a; "
            "border:1px solid #1a1d20; border-radius:2px; "
            "padding:4px 10px; font-family:Consolas; "
            "font-size:11px; font-weight:bold; letter-spacing:2px;"
        )


# -------------------------------------------------------
# RodecFader — fader vertical estilo mezclador Rodec
# -------------------------------------------------------
class RodecFader(QSlider):
    """Fader vertical con marcas de graduación y estética Rodec BX-9."""
    def __init__(self, minimum=0, maximum=100, style="amber", parent=None):
        super().__init__(Qt.Orientation.Vertical, parent)
        self.setRange(minimum, maximum)
        self.setSingleStep(1)
        self.setPageStep(1)
        self.setFixedWidth(30)
        self.setMinimumHeight(100)
        self._color = {
            "amber": QColor("#E0A83A"),
            "green": QColor("#3CFF7A"),
            "red":   QColor("#D94B3D"),
            "cyan":  QColor("#00ffcc"),
            "white": QColor("#CCCCCC"),
        }.get(style, QColor("#E0A83A"))
        self.valueChanged.connect(self.update)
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

    def paintEvent(self, event):
        # Llamar al paintEvent base para preservar el comportamiento nativo del slider
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        track_w, track_x = 4, w // 2 - 2
        handle_w, handle_h = 18, 12
        handle_x = w // 2 - handle_w // 2
        val_range = self.maximum() - self.minimum() or 1
        val_ratio = (self.value() - self.minimum()) / val_range
        handle_y = int((1 - val_ratio) * (h - handle_h))

        # Marcas de graduación
        p.setPen(QPen(QColor("#8E98A3"), 1))
        step = max(1, val_range // 10)
        for i in range(self.minimum(), self.maximum() + 1, step):
            y = int((1 - (i - self.minimum()) / val_range) * (h - 2)) + 1
            p.drawLine(track_x + track_w + 2, y, track_x + track_w + 6, y)
            p.drawLine(track_x - 6, y, track_x - 2, y)

        # Ranura (track)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1a1d20"))
        p.drawRect(track_x, 0, track_w, h)

        # Handle (knob negro alargado)
        gradient = QLinearGradient(handle_x, handle_y, handle_x + handle_w, handle_y + handle_h)
        gradient.setColorAt(0, QColor("#2a2d30"))
        gradient.setColorAt(0.5, QColor("#181a1c"))
        gradient.setColorAt(1, QColor("#0a0c0e"))
        p.setBrush(QBrush(gradient))
        p.setPen(QPen(QColor("#D6D2C4"), 1))
        p.drawRoundedRect(handle_x, handle_y, handle_w, handle_h, 3, 3)

        # Indicador de color central
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._color))
        p.drawRect(handle_x + 6, handle_y + 4, handle_w - 12, handle_h - 8)

        p.end()


# -------------------------------------------------------
# FaderSprite — fader vertical con spritesheet fotorealista (200 pasos)
# -------------------------------------------------------
class FaderSprite(QWidget):
    """Fader vertical con spritesheet fader.png (200 frames, 24x128 c/u).
    valueChanged(int): 0 (abajo) a 199 (arriba)."""
    valueChanged = pyqtSignal(int)

    _PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "fader.png")
    _FRAMES = 200
    _FW = 24
    _FH = 128

    def __init__(self, parent=None):
        super().__init__(parent)
        self._valor = 100
        self._frames = []
        self._cargar_sprites()
        self.setFixedSize(self._FW + 4, self._FH + 4)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _cargar_sprites(self):
        pix = QPixmap(self._PATH)
        if pix.isNull():
            return
        for i in range(self._FRAMES):
            self._frames.append(pix.copy(i * self._FW, 0, self._FW, self._FH))

    def valor(self):
        return self._valor

    def setValor(self, v):
        v = max(0, min(self._FRAMES - 1, int(v)))
        if v != self._valor:
            self._valor = v
            self.valueChanged.emit(v)
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._mover_desde_y(event.position().y())

    def mouseMoveEvent(self, event):
        self._mover_desde_y(event.position().y())

    def _mover_desde_y(self, y):
        h = self.height()
        frac = 1.0 - (y / h)
        frac = max(0.0, min(1.0, frac))
        self.setValor(int(frac * (self._FRAMES - 1)))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        step = max(1, self._FRAMES // 50)
        self.setValor(self._valor + (step if delta > 0 else -step))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if self._frames:
            frame = self._frames[self._valor]
            scaled = frame.scaled(w - 4, h - 4, Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
            x = (w - scaled.width()) // 2
            y = (h - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
        p.setPen(QPen(QColor(10, 10, 10, 100), 1))
        p.drawLine(0, 0, w - 1, 0)
        p.drawLine(0, 0, 0, h - 1)
        p.setPen(QPen(QColor(80, 85, 75, 80), 1))
        p.drawLine(0, h - 1, w - 1, h - 1)
        p.drawLine(w - 1, 0, w - 1, h - 1)
        p.end()


# -------------------------------------------------------
# XFSprite — crossfader horizontal con spritesheet (100 pasos)
# -------------------------------------------------------
class XFSprite(QWidget):
    """Crossfader horizontal con spritesheet XF.png (100 frames, 128x32 c/u).
    valueChanged(int): -100 (todo A) a +100 (todo B), centro=0."""
    valueChanged = pyqtSignal(int)

    _PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "XF.png")
    _FRAMES = 100
    _FW = 128
    _FH = 32

    def __init__(self, parent=None):
        super().__init__(parent)
        self._valor = 0
        self._frames = []
        self._cargar_sprites()
        self.setMinimumSize(self._FW + 4, self._FH + 4)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _cargar_sprites(self):
        pix = QPixmap(self._PATH)
        if pix.isNull():
            return
        for i in range(self._FRAMES):
            self._frames.append(pix.copy(0, i * self._FH, self._FW, self._FH))

    def valor(self):
        return self._valor

    def setValor(self, v):
        v = max(-100, min(100, int(v)))
        if v != self._valor:
            self._valor = v
            self.valueChanged.emit(v)
            self.update()

    def _frame_idx(self):
        return int((self._valor + 100) / 200.0 * (self._FRAMES - 1))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._mover_desde_x(event.position().x())

    def mouseMoveEvent(self, event):
        self._mover_desde_x(event.position().x())

    def _mover_desde_x(self, x):
        w = self.width()
        frac = x / w
        frac = max(0.0, min(1.0, frac))
        self.setValor(int((frac - 0.5) * 200))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        self.setValor(self._valor + (2 if delta > 0 else -2))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if self._frames:
            idx = self._frame_idx()
            frame = self._frames[idx]
            scaled = frame.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(0, 0, scaled)
        p.end()