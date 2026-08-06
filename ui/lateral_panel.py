"""
lateral_panel.py - Panel lateral completo de UFULU SUIT
========================================================
Reemplaza al antiguo ArbolSuministro como sidebar fijo.

Contiene (de arriba a abajo), cada uno en su modulo de rack:
1. ARBOL DE SUMINISTRO  -> navegador de carpetas + refresh
2. SISTEMA              -> Detener analisis + Salir + Selector 10 pasos + LCD consola
3. ANALIZADORES         -> 3 LEDs (AFC, AEM, AFL) + Vumetro de aguja
4. ALTAVOCES            -> 2 altavoces animados con spritesheets
5. REPRODUCTOR          -> ReproductorRetro existente

Todos los elementos visuales usan spritesheets de assets/Modulo_lateral.
Cada seccion es un modulo de rack analogico con textura y tornillos.
"""

import os
import math
from PyQt6.QtWidgets import *
from PyQt6.QtCore import pyqtSignal, Qt, QSize, QTimer, QPointF, QRectF
from PyQt6.QtGui import QColor, QPixmap, QPainter, QPen, QBrush, QPainterPath, QRadialGradient, QFontMetrics
from widgets.reproductor_retro import ReproductorRetro
from widgets.ufulu_widgets import ContadorDoble
from utils.ufulu_style import MonochromeScreen
from utils.ufulu_fonts import get_serigraphy_font, get_console_font


EXTENSIONES_AUDIO = ('.mp3', '.flac', '.wav', '.aiff', '.webm', '.opus', '.ogg', '.m4a')
ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', 'Modulo_lateral')

# --- NOMBRES DE LAS 10 PESTANAS ---
TABS_10 = [
    "Atelier", "Maleta", "Curadur\u00eda", "Sala de ensayos",
    "Montaje", "Mastering", "Distribuci\u00f3n", "Laboratorio",
    "Sala de maquinas", "Manual",
]


# =====================================================================
# CLASE: Spritesheet
# =====================================================================
class Spritesheet:
    """Carga un PNG y lo divide en frames, recortando margenes vacios.

    Parametros:
        recortar: Si True (default), recorta bordes transparentes de cada frame.
                  Usar False para sprites que deben mantener tamano uniforme (ej. LEDs).
    """

    def __init__(self, filename, num_frames, orientacion='vertical', recortar=True):
        self._frames = []
        ruta = os.path.join(ASSETS_DIR, filename)
        pix = QPixmap(ruta) if os.path.exists(ruta) else QPixmap()

        if pix.isNull():
            pix = QPixmap(32, 32)
            pix.fill(QColor(40, 40, 60))

        w, h = pix.width(), pix.height()
        nf = max(1, num_frames)

        if orientacion == 'vertical':
            fh = h // nf
            for i in range(nf):
                self._frames.append(pix.copy(0, i * fh, w, fh))
        else:
            fw = w // nf
            for i in range(nf):
                self._frames.append(pix.copy(i * fw, 0, fw, h))

        # Recortar margenes transparentes de cada frame (solo si se solicita)
        if recortar:
            self._frames = [self._recortar(f) for f in self._frames]

    @staticmethod
    def _recortar(foto):
        """Recorta bordes transparentes de un QPixmap."""
        img = foto.toImage()
        w, h = img.width(), img.height()
        if w < 4 or h < 4:
            return foto
        min_x, min_y = w, h
        max_x, max_y = 0, 0
        for y in range(h):
            for x in range(w):
                if img.pixelColor(x, y).alpha() > 10:
                    if x < min_x: min_x = x
                    if y < min_y: min_y = y
                    if x > max_x: max_x = x
                    if y > max_y: max_y = y
        if max_x > min_x and max_y > min_y:
            return foto.copy(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)
        return foto

    def frame(self, idx):
        if 0 <= idx < len(self._frames):
            return self._frames[idx]
        return self._frames[0] if self._frames else QPixmap()

    def frame_count(self):
        return len(self._frames)


# =====================================================================
# CLASE: RackGroupBox
# =====================================================================
class RackGroupBox(QGroupBox):
    """Modulo de rack analogico con textura, tornillos, serigrafia."""

    _textura = None
    _screws = None

    @classmethod
    def _cargar_assets(cls):
        if cls._textura is None:
            tex_path = os.path.join(ASSETS_DIR, 'textura_1.png')
            cls._textura = QPixmap(tex_path) if os.path.exists(tex_path) else QPixmap(1, 1)
            cls._screws = Spritesheet('screw.png', 10, 'vertical')

    def __init__(self, title="", parent=None):
        super().__init__(parent)
        self.setTitle(title)
        self._cargar_assets()
        self._extra_paint = None
        self._title_tooltip = ""
        self.setMouseTracking(True)
        self.setStyleSheet("""
            QGroupBox {
                background: transparent;
                border: none;
                margin: 0px;
                padding: 20px 8px 8px 8px;
                font-size: 9px;
                font-weight: bold;
                color: transparent;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 6px;
                color: transparent;
            }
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

    def set_extra_paint(self, callback):
        """Registra un callback(painter, w, h) para serigrafia extra sobre la placa."""
        self._extra_paint = callback

    def set_title_tooltip(self, text):
        """Tooltip que solo aparece al pasar el ratón sobre el título pintado."""
        self._title_tooltip = text

    def _hit_title(self, pos):
        """Devuelve True si la posición está sobre el área del título."""
        title = self.title()
        if not title or not self._title_tooltip:
            return False
        w = self.width()
        _serifont = get_serigraphy_font(pct_h=0.55, bold=True)
        fm = QFontMetrics(_serifont)
        tw = fm.horizontalAdvance(title)
        hg = tw // 2 + 14
        cx = w // 2
        to = 10
        # Área del título: rectángulo centrado en x, y de 0 a to+4
        title_left = cx - hg
        title_right = cx + hg
        title_top = 0
        title_bottom = to + 6
        return (title_left <= pos.x() <= title_right and
                title_top <= pos.y() <= title_bottom)

    def mouseMoveEvent(self, event):
        if self._hit_title(event.pos()):
            self.setToolTip(self._title_tooltip)
        else:
            self.setToolTip("")
        super().mouseMoveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # 1. FONDO: textura metalica
        if self._textura and not self._textura.isNull():
            p.drawPixmap(0, 0, w, h, self._textura)

                # 2. LINEAS NEGRO MATE (se dibujan ANTES que los tornillos)
        title = self.title()
        # Usar la fuente de serigrafia para medir (Syncopate es mas ancha que la default)
        _serifont = get_serigraphy_font(pct_h=0.55, bold=True)
        p.setFont(_serifont)
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(title) if title else 0
        to = 10          # y de la linea superior
        cx = w // 2       # centro horizontal
        hg = tw // 2 + 14  # mitad del hueco para el titulo (con margen)
        lw = 8            # margen lateral para lineas verticales
        s = 14            # tamano tornillo
        m = 2             # margen tornillo

        p.setPen(QPen(QColor(10, 10, 10), 2))   # negro mate solido
        p.setBrush(Qt.BrushStyle.NoBrush)
        cr = 6

        if title:
            path = QPainterPath()
            # Empieza en borde derecho del hueco, traza en sentido horario
            path.moveTo(cx + hg, to)
            path.lineTo(w - lw - cr, to)
            path.quadTo(w - lw, to, w - lw, to + cr)   # esquina sup-der
            path.lineTo(w - lw, h - lw - cr)
            path.quadTo(w - lw, h - lw, w - lw - cr, h - lw)  # esquina inf-der
            path.lineTo(lw + cr, h - lw)
            path.quadTo(lw, h - lw, lw, h - lw - cr)  # esquina inf-izq
            path.lineTo(lw, to + cr)
            path.quadTo(lw, to, lw + cr, to)           # esquina sup-izq
            path.lineTo(cx - hg, to)
            p.drawPath(path)
        else:
            p.drawRoundedRect(lw, to, w - 2 * lw, h - to - lw, cr, cr)

        # 3. TORNILLOS (se dibujan DESPUES de las lineas, quedan por encima)
        if self._screws and self._screws.frame_count() > 0:
            esquinas = [(m, m), (w - s - m, m), (m, h - s - m), (w - s - m, h - s - m)]
            for i, (sx, sy) in enumerate(esquinas):
                tornillo = self._screws.frame(i * 3 % self._screws.frame_count())
                if not tornillo.isNull():
                    p.drawPixmap(sx, sy, s, s, tornillo)

        # 4. TITULO: serigrafia negra cortando la linea superior
        if title:
            p.setPen(QColor(15, 15, 15))  # negro mate solido
            p.setFont(get_serigraphy_font(pct_h=0.55, bold=True))
            p.drawText(0, 2, w, to + 4, Qt.AlignmentFlag.AlignCenter, title)

                # 5. SERIGRAFIA EXTRA "UFULU SUIT" en modulo de altavoces
        if title == "ALTAVOCES":
            p.setPen(QColor(15, 15, 15))
            p.setFont(get_serigraphy_font(pct_h=0.50, bold=True))
            p.drawText(0, h - 28, w, 16, Qt.AlignmentFlag.AlignCenter, "UFULU SUIT")

        # 6. EXTRA PAINT (serigrafia de widgets hijos sobre la placa)
        if self._extra_paint is not None:
            p.save()
            self._extra_paint(p, w, h)
            p.restore()

        p.end()


# =====================================================================
# CLASE: LedRack
# =====================================================================
class LedRack(QWidget):
    """LED con spritesheet. Estados: 'off', 'blink', 'on'.

    Usa spritesheets SIN recortar (recortar=False) para que todos los
    frames tengan las mismas dimensiones y se escalen uniformemente.
    """

    def __init__(self, label, sheet, parent=None):
        super().__init__(parent)
        self._sheet = sheet
        self._state = "off"
        self._blink_on = False
        self._num = sheet.frame_count()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._toggle)
        self._apply_scale()
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = scale.size_px(4.0, 'min')
        except ImportError:
            s = 42
        self.setFixedSize(max(12, s), max(12, s))
        self.update()

    def set_state(self, state):
        if state == self._state:
            return
        self._state = state
        if state == "blink":
            self._blink_on = False
            self._timer.start(500)
        else:
            self._timer.stop()
        self.update()

    def _toggle(self):
        self._blink_on = not self._blink_on
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._state == "on":
            idx = self._num - 1
        elif self._state == "blink":
            idx = (1 if self._blink_on else 0) if self._num >= 3 else (1 if self._blink_on else 0)
        else:
            idx = 0

        pix = self._sheet.frame(idx)
        if not pix.isNull():
            s = pix.scaled(self.width(), self.height(),
                           Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
            x = (self.width() - s.width()) // 2
            y = (self.height() - s.height()) // 2
            p.drawPixmap(x, y, s)
        p.end()


# =====================================================================
# CLASE: KnobSelector
# =====================================================================
class KnobSelector(QWidget):
    """Selector rotatorio de 10 posiciones. Solo dibuja el sprite del knob.
    La serigrafia (lineas + nombres) la pinta el RackGroupBox padre mediante paint_serigraphy().
    """

    tab_selected = pyqtSignal(int)

    # Datos de serigrafia compartidos (accesibles desde el padre)
    NPOS = 10
    NOMBRES = TABS_10
    ANGLES = [42.0, 72.3, 103.3, 133.5, 163.7, 194.6, 224.4, 256.4, 288.4, 319.9]
    LINEA_RADIAL = 14
    LINEA_SEP = 4
    H_EXT = 45

    def __init__(self, sheet, parent=None):
        super().__init__(parent)
        self._sheet = sheet
        self._nframes_sprite = sheet.frame_count()
        self._indice = 0
        self._apply_scale()
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = scale.size_px(11.0, 'min')
        except ImportError:
            s = 120
        self.setMinimumSize(max(60, s), max(60, s))
        self.update()

    @property
    def indice(self):
        return self._indice

    @staticmethod
    def paint_serigraphy(p, cx, cy, knob_rad):
        """Dibuja lineas radiales cortas + nombres sobre la placa metalica."""
        p.setPen(QPen(QColor(15, 15, 15), 2))
        font = get_serigraphy_font(pct_h=0.50, bold=True)
        p.setFont(font)
        fm = p.fontMetrics()

        r_int = knob_rad + KnobSelector.LINEA_SEP
        r_ext = r_int + KnobSelector.LINEA_RADIAL

        for i in range(KnobSelector.NPOS):
            user_deg = KnobSelector.ANGLES[i]
            qt_deg = user_deg + 90
            if qt_deg >= 360:
                qt_deg -= 360
            rad = math.radians(qt_deg)

            x1 = cx + r_int * math.cos(rad)
            y1 = cy + r_int * math.sin(rad)
            x2 = cx + r_ext * math.cos(rad)
            y2 = cy + r_ext * math.sin(rad)

            # Linea radial
            p.drawLine(int(x1), int(y1), int(x2), int(y2))

            # Texto alineado con la linea
            cos_v = math.cos(rad)
            if cos_v < 0:  # izquierda
                txt_w = fm.horizontalAdvance(KnobSelector.NOMBRES[i])
                p.drawText(int(x2 - txt_w), int(y2 - fm.ascent()),
                           txt_w, fm.height(),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           KnobSelector.NOMBRES[i])
            else:  # derecha
                p.drawText(int(x2), int(y2 - fm.ascent()),
                           KnobSelector.H_EXT * 2, fm.height(),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           KnobSelector.NOMBRES[i])

    def seleccionar(self, idx):
        if 0 <= idx < self.NPOS:
            self._indice = idx
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2

        knob_rad = min(w, h) * 0.50 * 0.5
        if knob_rad < 15:
            knob_rad = 15

        # --- SPRITE DEL KNOB centrado ---
        if self._nframes_sprite > 0:
            frame_idx = min(self._indice, self._nframes_sprite - 1)
            pix = self._sheet.frame(frame_idx)
            if not pix.isNull():
                diam = int(knob_rad * 2)
                scaled = pix.scaled(diam, diam,
                                    Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
                sx = int((w - scaled.width()) / 2)
                sy = int((h - scaled.height()) / 2)
                p.drawPixmap(sx, sy, scaled)

        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._indice < self.NPOS - 1:
                self._indice += 1
                self.update()
                self.tab_selected.emit(self._indice)
        elif event.button() == Qt.MouseButton.RightButton:
            if self._indice > 0:
                self._indice -= 1
                self.update()
                self.tab_selected.emit(self._indice)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            if self._indice < self.NPOS - 1:
                self._indice += 1
                self.update()
                self.tab_selected.emit(self._indice)
        else:
            if self._indice > 0:
                self._indice -= 1
                self.update()
                self.tab_selected.emit(self._indice)


# =====================================================================
# CLASE: AltavozAnimado
# =====================================================================
class ParlanteWoofer(QWidget):
    """Altavoz de graves (woofer) pintado con QPainter — realista.
    Cono, suspensión, dust cap, marco metálico y tornillos.
    Anima el cono cuando recibe señal de audio."""

    def __init__(self, label="", parent=None):
        super().__init__(parent)
        self._label = label
        self._sonando = False
        self._fase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._avanzar_fase)
        self._apply_scale()
        self.setToolTip(f"Woofer {label}")
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = scale.size_px(8.4, 'min')
        except ImportError:
            s = 60
        self.setMinimumSize(max(36, s), max(36, s))

    def set_sonando(self, activo):
        if activo == self._sonando:
            return
        self._sonando = activo
        if activo:
            self._fase = 0.0
            self._timer.start(30)
        else:
            self._timer.stop()
            self._fase = 0.0
        self.update()

    def _avanzar_fase(self):
        self._fase += 0.25
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) / 2 - 4

        # Amplitud de vibración (0.0 → 0.035 del radio)
        vibra = math.sin(self._fase) * r * 0.035 if self._sonando else 0.0

        # ── 1. Marco metálico exterior (gunmetal) ──
        grad_marco = QRadialGradient(cx, cy, r * 1.05)
        grad_marco.setColorAt(0.82, QColor(55, 58, 65))
        grad_marco.setColorAt(0.88, QColor(80, 84, 92))
        grad_marco.setColorAt(0.94, QColor(45, 48, 55))
        grad_marco.setColorAt(1.0, QColor(30, 32, 38))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_marco))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # ── 2. Borde interno del marco (bisel) ──
        grad_bisel = QRadialGradient(cx, cy, r * 0.88)
        grad_bisel.setColorAt(0.84, QColor(35, 37, 42))
        grad_bisel.setColorAt(0.88, QColor(50, 53, 60))
        p.setBrush(QBrush(grad_bisel))
        p.drawEllipse(QPointF(cx, cy), r * 0.88, r * 0.88)

        # ── 3. Suspenión (anillo de goma) ──
        r_susp = r * 0.85
        grad_susp = QRadialGradient(cx, cy, r_susp)
        grad_susp.setColorAt(0.82, QColor(48, 50, 55))
        grad_susp.setColorAt(0.86, QColor(65, 68, 75))
        grad_susp.setColorAt(0.90, QColor(40, 42, 48))
        p.setBrush(QBrush(grad_susp))
        p.drawEllipse(QPointF(cx, cy), r_susp, r_susp)

        # ── 4. Cono (con vibración radial) ──
        r_cono = r * 0.78 + vibra
        grad_cono = QRadialGradient(cx, cy, r_cono * 1.2)
        grad_cono.setColorAt(0.0, QColor(58, 60, 68))
        grad_cono.setColorAt(0.35, QColor(48, 50, 58))
        grad_cono.setColorAt(0.65, QColor(38, 40, 46))
        grad_cono.setColorAt(0.85, QColor(28, 30, 35))
        grad_cono.setColorAt(1.0, QColor(22, 24, 30))
        p.setPen(QPen(QColor(20, 22, 28), 1))
        p.setBrush(QBrush(grad_cono))
        p.drawEllipse(QPointF(cx, cy), r_cono, r_cono)

        # ── 5. Anillos concéntricos del cono (rigidizadores) ──
        p.setPen(QPen(QColor(25, 27, 33, 120), 0.6))
        for i in range(1, 5):
            rr = r_cono * (0.25 + i * 0.15)
            if rr < r_cono * 0.9:
                p.drawEllipse(QPointF(cx, cy), rr, rr)

        # ── 6. Dust cap (cúpula central) ──
        r_dust = r_cono * 0.28 + vibra * 0.7
        grad_dust = QRadialGradient(cx - r_dust * 0.25, cy - r_dust * 0.3, r_dust * 1.1)
        grad_dust.setColorAt(0.0, QColor(140, 142, 150))
        grad_dust.setColorAt(0.35, QColor(80, 83, 92))
        grad_dust.setColorAt(0.7, QColor(50, 52, 60))
        grad_dust.setColorAt(1.0, QColor(35, 37, 44))
        p.setPen(QPen(QColor(30, 32, 38), 0.8))
        p.setBrush(QBrush(grad_dust))
        p.drawEllipse(QPointF(cx, cy), r_dust, r_dust)

        # ── 7. Tornillos del marco (4 esquinas a 45°) ──
        angulos = [45, 135, 225, 315]
        r_torn = r * 0.91
        for ang in angulos:
            rad = math.radians(ang)
            tx = cx + r_torn * math.cos(rad)
            ty = cy - r_torn * math.sin(rad)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(35, 37, 42))
            p.drawEllipse(QPointF(tx, ty), r * 0.06, r * 0.06)
            # Brillo del tornillo
            p.setBrush(QColor(70, 73, 80))
            p.drawEllipse(QPointF(tx - r * 0.015, ty - r * 0.015), r * 0.025, r * 0.025)

        # ── 8. Etiqueta de canal ──
        if self._label:
            p.setPen(QColor(15, 15, 15))
            font = get_serigraphy_font(pct_h=0.45, bold=True)
            p.setFont(font)
            p.drawText(QRectF(0, h - 22, w, 16), Qt.AlignmentFlag.AlignCenter, self._label)

        p.end()


class ParlanteTweeter(QWidget):
    """Tweeter de agudos pintado con QPainter — realista.
    Pequeño dome metálico con marco y suspensión.
    Anima el dome cuando recibe señal."""

    def __init__(self, label="", parent=None):
        super().__init__(parent)
        self._label = label
        self._sonando = False
        self._fase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._avanzar_fase)
        self._apply_scale()
        self.setToolTip(f"Tweeter {label}")
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = scale.size_px(4.2, 'min')
        except ImportError:
            s = 30
        self.setMinimumSize(max(18, s), max(18, s))

    def set_sonando(self, activo):
        if activo == self._sonando:
            return
        self._sonando = activo
        if activo:
            self._fase = 0.0
            self._timer.start(40)
        else:
            self._timer.stop()
            self._fase = 0.0
        self.update()

    def _avanzar_fase(self):
        self._fase += 0.35
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) / 2 - 3

        # Amplitud sutil
        vibra = math.sin(self._fase) * r * 0.025 if self._sonando else 0.0

        # ── 1. Marco ──
        grad_marco = QRadialGradient(cx, cy, r)
        grad_marco.setColorAt(0.82, QColor(55, 58, 65))
        grad_marco.setColorAt(0.90, QColor(80, 84, 92))
        grad_marco.setColorAt(1.0, QColor(35, 38, 45))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_marco))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # ── 2. Suspenión fina ──
        p.setBrush(QColor(45, 48, 55))
        p.drawEllipse(QPointF(cx, cy), r * 0.82, r * 0.82)

        # ── 3. Dome metálico (plateado) ──
        r_dome = r * 0.72 + vibra
        grad_dome = QRadialGradient(cx - r_dome * 0.3, cy - r_dome * 0.35, r_dome * 1.2)
        grad_dome.setColorAt(0.0, QColor(210, 210, 218))
        grad_dome.setColorAt(0.2, QColor(175, 177, 185))
        grad_dome.setColorAt(0.5, QColor(120, 123, 135))
        grad_dome.setColorAt(0.8, QColor(70, 72, 82))
        grad_dome.setColorAt(1.0, QColor(45, 48, 58))
        p.setPen(QPen(QColor(40, 42, 50), 0.8))
        p.setBrush(QBrush(grad_dome))
        p.drawEllipse(QPointF(cx, cy), r_dome, r_dome)

        # ── 4. Especular highlight ──
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 80))
        p.drawEllipse(QPointF(cx - r_dome * 0.25, cy - r_dome * 0.3), r_dome * 0.25, r_dome * 0.2)

        # ── 5. Rejilla protectora (3 líneas) ──
        p.setPen(QPen(QColor(60, 62, 70, 150), 0.5))
        for dy in [-r * 0.25, 0, r * 0.25]:
            p.drawLine(QPointF(cx - r * 0.6, cy + dy), QPointF(cx + r * 0.6, cy + dy))

        # ── 6. Etiqueta ──
        if self._label:
            p.setPen(QColor(15, 15, 15))
            font = get_serigraphy_font(pct_h=0.40, bold=True)
            p.setFont(font)
            p.drawText(QRectF(0, h - 18, w, 13), Qt.AlignmentFlag.AlignCenter, self._label)

        p.end()


# =====================================================================
# CLASE: BotonRack
# =====================================================================
class BotonRack(QPushButton):
    """Boton con spritesheet de 2 frames (normal/presionado).

    Parametros:
        sheet: Spritesheet con 2 frames (normal, presionado).
        texto: texto opcional centrado sobre el sprite.
        parent: widget padre.
        color_texto: color del texto serigrafiado (por defecto blanco).
    """

    def __init__(self, sheet, texto="", parent=None, color_texto=None):
        super().__init__(parent)
        self._sheet = sheet
        self._color_texto = color_texto  # None = usar default
        self.setText(texto)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pressed.connect(self._on_press)
        self.released.connect(self._on_release)
        self._presionado = False

    def _on_press(self):
        self._presionado = True
        self.update()

    def _on_release(self):
        self._presionado = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()

        idx = 1 if self._presionado else 0
        pix = self._sheet.frame(idx)
        if not pix.isNull():
            # Escalar manteniendo proporcion y centrar
            scaled = pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            x = (w - scaled.width()) // 2
            y = (h - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)

        if self.text():
            if self._color_texto is not None:
                p.setPen(self._color_texto)
            else:
                p.setPen(QColor(200, 200, 200, 230))
            # Calcular tamano de fuente que quepa en el boton
            # Margenes proporcionales: el texto ocupa ~65% del ancho y ~55% del alto
            texto = self.text()
            max_w = int(w * 0.65)
            max_h = int(h * 0.55)
            tam = 10
            for tam in range(10, 4, -1):
                font = get_serigraphy_font(tam, bold=True)
                p.setFont(font)
                fm = p.fontMetrics()
                if fm.horizontalAdvance(texto) <= max_w and fm.height() <= max_h:
                    break
            p.drawText(0, 0, w, h, Qt.AlignmentFlag.AlignCenter, texto)
        p.end()


# =====================================================================
# CLASE: LateralPanel
# =====================================================================
class LateralPanel(QWidget):
    """Panel lateral izquierdo fijo de UFULU SUIT.
    Layout en rack analogico con spritesheets de assets/Modulo_lateral."""

    _textura_chasis = None

    doble_click_carpeta = pyqtSignal(str)
    detener_analisis_clicked = pyqtSignal()
    salir_clicked = pyqtSignal()
    tab_selected = pyqtSignal(int)

    @classmethod
    def _cargar_textura_chasis(cls):
        if cls._textura_chasis is None:
            tex_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', 'textura_2.png')
            cls._textura_chasis = QPixmap(tex_path) if os.path.exists(tex_path) else QPixmap(1, 1)

    def __init__(self, ruta_raiz, db=None, parent=None):
        super().__init__(parent)
        self._cargar_textura_chasis()
        self.ruta_raiz = ruta_raiz
        self.db = db

        self._ss_led_azul = Spritesheet('led_azul.png', 3, 'vertical', recortar=False)
        self._ss_led_naranja = Spritesheet('led_naranja.png', 3, 'vertical', recortar=False)
        self._ss_led_verde = Spritesheet('led_verde.png', 2, 'vertical', recortar=False)
        self._ss_parar = Spritesheet('parar_analisis.png', 2, 'vertical')
        self._ss_red_button = Spritesheet('Red_Button.png', 2, 'vertical')
        self._ss_selector = Spritesheet('Selector.png', 10, 'vertical')


        main_ly = QVBoxLayout(self)
        main_ly.setContentsMargins(2, 2, 2, 2)
        main_ly.setSpacing(4)

        # --- 1. ARBOL DE SUMINISTRO ---
        self._mod_arbol = RackGroupBox("SUMINISTRO DE AUDIO")
        ma_ly = QVBoxLayout(self._mod_arbol)
        ma_ly.setContentsMargins(4, 4, 4, 4)
        ma_ly.setSpacing(2)

        # Pantalla monocromo verde para el arbol
        self._screen_arbol = MonochromeScreen(scanlines=True, titulo="NAV")

        self._arbol = QTreeWidget()
        self._arbol.setHeaderHidden(True)
        self._arbol.setAnimated(True)
        self._arbol.setIndentation(12)
        self._arbol.setRootIsDecorated(True)
        self._arbol.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._arbol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._arbol.itemDoubleClicked.connect(self._on_item_doble_click)

        self._screen_arbol.setWidget(self._arbol)
        # El tooltip va en el MonochromeScreen, no en el árbol (hereda mal el estilo CRT)
        self._screen_arbol.setToolTip("Doble clic para cargar carpeta en la Maleta")
        self._screen_arbol.setStyleSheet(
            "QToolTip { background: #FFFFFF; background-image: none; color: #000000;"
            " border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px;"
            " font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        ma_ly.addWidget(self._screen_arbol, 1)

        barra = QWidget()
        barra.setFixedHeight(20)
        barra_ly = QHBoxLayout(barra)
        barra_ly.setContentsMargins(4, 0, 4, 0)
        self.lbl_total = QLabel("--")
        self.lbl_total.setStyleSheet("color:rgba(180,180,180,200); font-size:8px; QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.lbl_total.setToolTip("Total de archivos de audio en la colección")
        barra_ly.addWidget(self.lbl_total)
        barra_ly.addStretch()
        btn_refresh = QPushButton("R")
        btn_refresh.setObjectName("btn_refresh_arbol")
        btn_refresh.setFixedSize(18, 18)
        btn_refresh.setToolTip("Refrescar arbol")
        btn_refresh.setStyleSheet("""
            QPushButton {
                background: rgba(0,0,0,100); color: rgba(200,200,200,220);
                border: 1px solid rgba(180,180,180,80); border-radius: 3px;
                font-size: 11px;
            }
            QPushButton:hover { background: rgba(200,200,200,40); }
            QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }
        """)
        btn_refresh.clicked.connect(self.construir_arbol)
        barra_ly.addWidget(btn_refresh)
        ma_ly.addWidget(barra)

        main_ly.addWidget(self._mod_arbol, 3)

        # --- 2. SISTEMA ---
        self._mod_sistema = RackGroupBox("SISTEMA")
        ms_ly = QVBoxLayout(self._mod_sistema)
        ms_ly.setContentsMargins(0, 4, 4, 4)
        ms_ly.setSpacing(3)

         # Envoltura: alinea botones a la izquierda con 15px de margen
        self._btn_wrapper = QWidget()
        self._btn_wrapper.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._btn_wrapper.setStyleSheet("background: transparent; border: none;")
        btn_wrap_ly = QHBoxLayout(self._btn_wrapper)
        btn_wrap_ly.setContentsMargins(0, 0, 10, 0)
        btn_wrap_ly.setSpacing(20)
        self.btn_detener = BotonRack(self._ss_parar, "DETENER", color_texto=QColor(255, 255, 255, 230))
        self.btn_detener.clicked.connect(self.detener_analisis_clicked.emit)
        self.btn_detener.setToolTip("Detener todos los análisis en curso")
        self.btn_detener.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        btn_wrap_ly.addWidget(self.btn_detener)
        btn_wrap_ly.addStretch()
        self.btn_salir = BotonRack(self._ss_red_button, "SALIR", color_texto=QColor(255, 255, 255, 230))
        self.btn_salir.clicked.connect(self.salir_clicked.emit)
        self.btn_salir.setToolTip("Cerrar UFULU SUIT")
        self.btn_salir.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        btn_wrap_ly.addWidget(self.btn_salir)
        self._apply_scale_buttons()
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale_buttons)
        except ImportError:
            pass
        ms_ly.addWidget(self._btn_wrapper)

        self.selector = KnobSelector(self._ss_selector)
        self.selector.tab_selected.connect(self._on_selector_cambiado)
        self.selector.setToolTip("Gira para cambiar de pestaña")
        ms_ly.addWidget(self.selector, 0, Qt.AlignmentFlag.AlignCenter)

        # Registrar serigrafia del selector sobre la placa metalica del rack
        def _pintar_selector_serigrafia(p, gw, gh):
            sr = self.selector.geometry()
            scx = sr.x() + sr.width() / 2
            scy = sr.y() + sr.height() / 2
            sknob_r = min(sr.width(), sr.height()) * 0.50 * 0.5
            KnobSelector.paint_serigraphy(p, scx, scy, max(sknob_r, 15))
        self._mod_sistema.set_extra_paint(_pintar_selector_serigrafia)

        main_ly.addWidget(self._mod_sistema, 0)

        # --- 3. ANALIZADORES ---
        self._mod_analiz = RackGroupBox("ANALIZADORES")
        ma2_ly = QVBoxLayout(self._mod_analiz)
        ma2_ly.setContentsMargins(4, 4, 4, 4)
        ma2_ly.setSpacing(2)

        leds_w = QWidget()
        leds_w.setStyleSheet("background:transparent;")
        leds_ly = QHBoxLayout(leds_w)
        leds_ly.setContentsMargins(4, 2, 4, 2)
        leds_ly.setSpacing(8)

        col_afc = QVBoxLayout()
        col_afc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.led_af = LedRack("A.F.C.", self._ss_led_azul)
        self.led_af.setToolTip("Análisis Forense de Colección")
        self.led_af.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        col_afc.addWidget(self.led_af, 0, Qt.AlignmentFlag.AlignCenter)
        l_afc = QLabel("AFC")
        l_afc.setFont(get_serigraphy_font(pct_h=0.55, bold=True))
        l_afc.setStyleSheet("color:#141414; letter-spacing: 2px;")
        l_afc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col_afc.addWidget(l_afc)
        leds_ly.addLayout(col_afc)

        col_aem = QVBoxLayout()
        col_aem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.led_aem = LedRack("A.E.M.", self._ss_led_naranja)
        self.led_aem.setToolTip("Análisis Espectral de Mezcla")
        self.led_aem.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        col_aem.addWidget(self.led_aem, 0, Qt.AlignmentFlag.AlignCenter)
        l_aem = QLabel("AEM")
        l_aem.setFont(get_serigraphy_font(pct_h=0.55, bold=True))
        l_aem.setStyleSheet("color:#141414; letter-spacing: 2px;")
        l_aem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col_aem.addWidget(l_aem)
        leds_ly.addLayout(col_aem)

        col_afl = QVBoxLayout()
        col_afl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.led_afl = LedRack("A.F.L.", self._ss_led_verde)
        self.led_afl.setToolTip("Análisis Forense de Loudness")
        self.led_afl.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        col_afl.addWidget(self.led_afl, 0, Qt.AlignmentFlag.AlignCenter)
        l_afl = QLabel("AFL")
        l_afl.setFont(get_serigraphy_font(pct_h=0.55, bold=True))
        l_afl.setStyleSheet("color:#141414; letter-spacing: 2px;")
        l_afl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col_afl.addWidget(l_afl)
        leds_ly.addLayout(col_afl)

        ma2_ly.addWidget(leds_w)
        self.contador = ContadorDoble()
        self.contador.setToolTip("Contador de temas analizados / total")
        ma2_ly.addWidget(self.contador, 1)

        main_ly.addWidget(self._mod_analiz, 0)

        # --- 4. ALTAVOCES ---
        self._mod_altav = RackGroupBox("ALTAVOCES")
        galt_ly = QHBoxLayout(self._mod_altav)
        galt_ly.setContentsMargins(1, 2, 1, 2)
        galt_ly.setSpacing(3)

        # Layout horizontal: Woofer L | Tweeter L | Tweeter R | Woofer R
        self.woofer_l = ParlanteWoofer("L")
        self.tweeter_l = ParlanteTweeter("")
        self.tweeter_l.setToolTip("Tweeter — Canal L")
        self.tweeter_r = ParlanteTweeter("")
        self.tweeter_r.setToolTip("Tweeter — Canal R")
        self.woofer_r = ParlanteWoofer("R")

        galt_ly.addWidget(self.woofer_l, 3)
        galt_ly.addWidget(self.tweeter_l, 1, Qt.AlignmentFlag.AlignTop)
        galt_ly.addWidget(self.tweeter_r, 1, Qt.AlignmentFlag.AlignTop)
        galt_ly.addWidget(self.woofer_r, 3)

        main_ly.addWidget(self._mod_altav, 1)

        # --- 5. REPRODUCTOR ---
        self._mod_reprod = RackGroupBox("REPRODUCTOR")
        gr_ly = QVBoxLayout(self._mod_reprod)
        gr_ly.setContentsMargins(4, 4, 4, 4)
        gr_ly.setSpacing(2)

        self.reproductor = ReproductorRetro()
        self.reproductor.setToolTip("Reproductor de audio para preescucha")
        gr_ly.addWidget(self.reproductor)

        main_ly.addWidget(self._mod_reprod, 0)

        # --- INICIALIZAR ---
        self.construir_arbol()
        self.reproductor.reproduciendo.connect(self._on_reproduciendo)
        self.contador.set_progreso(0, 0)


    # --- METODOS PUBLICOS ---

    def construir_arbol(self):
        self._arbol.clear()
        if not self.ruta_raiz or not os.path.isdir(self.ruta_raiz):
            item = QTreeWidgetItem(self._arbol)
            item.setText(0, "  (ruta no encontrada)")
            item.setForeground(0, QColor("#ff4444"))
            self.lbl_total.setText("0 temas")
            return
        self._agregar_carpeta(None, self.ruta_raiz, nivel=0)
        total = self._contar_audios_recursivo(self.ruta_raiz)
        self.lbl_total.setText(f"{total} temas")

    def set_contador(self, actual, total):
        self.contador.set_progreso(actual, total)

    # --- EVENTOS ---

    def _on_item_doble_click(self, item, column):
        ruta = item.data(0, Qt.ItemDataRole.UserRole)
        if ruta and os.path.isdir(ruta):
            self.doble_click_carpeta.emit(ruta)

    def _on_selector_cambiado(self, idx):
        self.tab_selected.emit(idx)

    def _on_reproduciendo(self, activo):
        self.woofer_l.set_sonando(activo)
        self.tweeter_l.set_sonando(activo)
        self.woofer_r.set_sonando(activo)
        self.tweeter_r.set_sonando(activo)

    def _on_tab_widget_changed(self, idx):
        if hasattr(self, 'selector'):
            self.selector.seleccionar(idx)

    def paintEvent(self, event):
        """Pinta textura_2.png como fondo del chasis del panel lateral."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if self._textura_chasis and not self._textura_chasis.isNull():
            p.drawPixmap(0, 0, w, h, self._textura_chasis)
        else:
            p.fillRect(0, 0, w, h, QColor(8, 20, 8))
        p.end()

    def _apply_scale_buttons(self):
        """Reajusta los tamaños de los botones DETENER y SALIR según el viewport."""
        try:
            from utils.scale_manager import scale
            # btn_detener: ~13.9% del min(w,h) de ancho x ~4.3% del alto
            det_w = scale.size_px(13.9, 'min')
            det_h = scale.size_px(4.3, 'h')
            self.btn_detener.setFixedSize(max(80, det_w), max(28, det_h))
            # btn_salir: cuadrado ~5.2% del min(w,h)
            sal_s = scale.size_px(5.2, 'min')
            self.btn_salir.setFixedSize(max(32, sal_s), max(32, sal_s))
        except ImportError:
            self.btn_detener.setFixedSize(150, 46)
            self.btn_salir.setFixedSize(56, 56)

    # --- METODOS PRIVADOS ---

    def _contar_audios_recursivo(self, ruta):
        total = 0
        try:
            for root, dirs, files in os.walk(ruta):
                for f in files:
                    if f.lower().endswith(EXTENSIONES_AUDIO):
                        total += 1
        except (PermissionError, FileNotFoundError):
            pass
        return total

    def _agregar_carpeta(self, padre, ruta, nivel=0):
        try:
            nombre = os.path.basename(ruta) or ruta
            total = self._contar_audios_recursivo(ruta)
            if total == 0 and nivel > 0:
                return
            item = QTreeWidgetItem(self._arbol) if nivel == 0 else QTreeWidgetItem(padre)
            texto = f"  {nombre}  ({total})" if total > 0 else f"  {nombre}"
            item.setText(0, texto)
            item.setData(0, Qt.ItemDataRole.UserRole, ruta)
            item.setSizeHint(0, QSize(0, max(18, 14 + nivel * 2)))
            font = get_console_font(pct_h=0.60 if nivel == 0 else 0.52, bold=(nivel==0))
            item.setFont(0, font)
            if nivel == 0:
                item.setForeground(0, QColor("#44FF88"))
                item.setExpanded(True)
            else:
                item.setForeground(0, QColor("#00cc66"))
            try:
                entradas = sorted(
                    [os.path.join(ruta, e) for e in os.listdir(ruta)],
                    key=lambda x: (not os.path.isdir(x), os.path.basename(x).lower())
                )
                for entrada in entradas:
                    if os.path.isdir(entrada):
                        self._agregar_carpeta(item, entrada, nivel + 1)
            except (PermissionError, FileNotFoundError):
                pass
        except Exception as e:
            print(f"[ARBOL] Error en {ruta}: {e}")
