# taller_ui.py - M\u00f3dulo de inyecci\u00f3n de UI del Taller
# Contiene init_coleccion_ui y todos los m\u00e9todos relacionados con el Taller

import os,threading
from PyQt6.QtWidgets import QFrame
import numpy as np
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
import core.tag_manager as tag_manager
from widgets.ufulu_widgets import PlasticLedButton
from core.audio_engine import EngineUfulu
from widgets.rodec import RodecKnob
import core.genre_excitacion as genre_excitacion
from core.genre_definitions import ESTILOS_UFULU
import utils.ufulu_style
from utils.ufulu_style import MonochromeScreen, CrtTableDelegate
from utils.ufulu_fonts import get_console_font, get_console_css, get_serigraphy_css
from ui.lateral_panel import RackGroupBox
from core.audio_engine import HiloRefinarFunciones


# --- SUBCLASE DE QTableWidget PARA DIFERENCIAR DOBLE CLICK IZQUIERDO Y DERECHO ---
class TablaTaller(QTableWidget):

    #QTableWidget personalizada que distingue doble click izquierdo vs derecho.

    # Doble click IZQUIERDO: carga el tema en el Banco de Trabajo (waveform)
    # Doble click DERECHO: carga el tema en el Reproductor de Audio

    senal_cargar_banco = pyqtSignal(int, int)
    senal_cargar_reproductor = pyqtSignal(int, int)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._crt_setup()

    def _crt_setup(self):
        """Configura la tabla para aspecto CRT."""
        # Fondo oscuro solido (sin delegate - Qt pinta nativo)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAutoFillBackground(False)

        # Altura de fila
        self.verticalHeader().setDefaultSectionSize(22)
        self.verticalHeader().hide()

        # Header CRT
        hdr = self.horizontalHeader()
        hdr.setDefaultSectionSize(90)
        hdr.setHighlightSections(False)
        hdr.setStyleSheet(f"""
            QHeaderView::section {{
                background: #0c1e0c;
                color: #a0f0a0;
                {get_console_css("9px")}
                font-weight: bold;
                border: none;
                border-right: 1px solid #1a3a1a;
                border-bottom: 1px solid #2a5a2a;
                padding: 2px 6px;
            }}
            QHeaderView::section:hover {{
                background: #143014;
            }}
        """)

        # Estilo CRT para tabla y scrollbars
        self.setStyleSheet("""
            QTableWidget {
                background: #081408;
                color: #8fdf9a;
                gridline-color: #163216;
                border: none;
                outline: none;
                font-family: "Workbench", monospace;
                font-size: 12px;
            }
            QTableWidget::item {
                background: #081408;
                color: #8fdf9a;
                padding: 2px 4px;
            }
            QTableWidget::item:selected {
                background: #102810;
                color: #a0f0a0;
            }
            QScrollBar:vertical {
                background: #081408;
                width: 8px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background: #1a4a2a;
                min-height: 16px;
                border-radius: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background: #2a6a3a;
            }
            QScrollBar::add-line, QScrollBar::sub-line {
                height: 0;
            }
            QScrollBar:horizontal {
                background: #081408;
                height: 8px;
                border: none;
            }
            QScrollBar::handle:horizontal {
                background: #1a4a2a;
                min-width: 16px;
                border-radius: 2px;
            }
            QScrollBar::add-line, QScrollBar::sub-line {
                width: 0;
            }
        """)

    def mouseDoubleClickEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        if index.isValid():
            row = index.row()
            col = index.column()
            if event.button() == Qt.MouseButton.LeftButton:
                self.senal_cargar_banco.emit(row, col)
            elif event.button() == Qt.MouseButton.RightButton:
                self.senal_cargar_reproductor.emit(row, col)        # No llamamos a super() para evitar que doubleClicked se emita dos veces

# --- CHASIS CON TEXTURA METALICA (misma que RackGroupBox) ---
class ChasisTaller(QWidget):
    """Widget con textura metálica para el fondo del Taller."""

    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


# ═══════════════════════════════════════════════════════════════
# RIEL ANALÓGICO CON MARCADORES METÁLICOS
# ═══════════════════════════════════════════════════════════════
# Inspirado en bloques de edición de cinta (Studer/Nagra).
# Dos carriles metálicos (superior e inferior) con una guía ranurada
# donde se deslizan 3 marcadores metálicos planos tipo aguja.
# ═══════════════════════════════════════════════════════════════

# Metales de cada marcador (acabados distintos)
_METALES = [
    {"nombre": "latón",    "base": QColor(180, 150, 90),  "brillo": QColor(220, 200, 140), "sombra": QColor(100, 75, 35)},
    {"nombre": "níquel",   "base": QColor(160, 165, 170), "brillo": QColor(210, 215, 220), "sombra": QColor(90, 95, 100)},
    {"nombre": "gunmetal", "base": QColor(70, 75, 82),    "brillo": QColor(120, 125, 135), "sombra": QColor(35, 38, 44)},
]


class _RielFisico(QWidget):
    """Un carril metálico horizontal con ranura central y 3 marcadores deslizantes.

    El carril es una barra de acero cepillado con una guía oscura en el centro.
    Los marcadores son piezas metálicas planas que se deslizan DENTRO de la guía.
    """

    MARCADOR_ANCHO = 10       # Ancho del marcador metálico
    MARCADOR_ALTO  = 15       # Alto total del marcador (incluyendo punta)
    RIEL_ALTO      = 18       # Alto total del carril
    RANURA_ALTO    = 6        # Alto de la guía/ranura donde encaja el marcador

    def __init__(self, es_superior=True, parent=None):
        """
        Args:
            es_superior: True = carril superior (marcadores apuntan hacia abajo)
                         False = carril inferior (marcadores apuntan hacia arriba)
        """
        super().__init__(parent)
        self._es_superior = es_superior
        self._dials = []          # [RodecKnob, RodecKnob, RodecKnob]
        self.setFixedHeight(self.RIEL_ALTO)
        self.setMinimumWidth(200)

    def set_dials(self, dials):
        """Conecta los 3 knobs. Sus valores mueven los marcadores."""
        self._dials = dials[:3] if len(dials) >= 3 else dials
        for d in self._dials:
            d.valueChanged.connect(self.update)

    def _valor_normalizado(self, dial):
        """0.0 (inicio) a 1.0 (final) según el rango del knob."""
        if dial.maximum() <= dial.minimum():
            return 0.0
        return dial.value() / dial.maximum()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # ── 1. FONDO DEL RIEL: acero cepillado ──
        grad_riel = QLinearGradient(0, 0, 0, h)
        grad_riel.setColorAt(0.0, QColor(145, 148, 155))
        grad_riel.setColorAt(0.15, QColor(170, 173, 180))
        grad_riel.setColorAt(0.30, QColor(155, 158, 165))
        grad_riel.setColorAt(0.45, QColor(180, 183, 190))
        grad_riel.setColorAt(0.55, QColor(160, 163, 170))
        grad_riel.setColorAt(0.70, QColor(175, 178, 185))
        grad_riel.setColorAt(0.85, QColor(140, 143, 150))
        grad_riel.setColorAt(1.0, QColor(120, 123, 130))
        p.fillRect(0, 0, w, h, grad_riel)

        # ── 2. BISELES (bordes 3D) ──
        p.setPen(QPen(QColor(200, 203, 210), 1))
        p.drawLine(0, 0, w, 0)             # Borde superior (luz)
        p.setPen(QPen(QColor(90, 93, 100), 1))
        p.drawLine(0, 1, w, 1)             # Sombra fina bajo borde
        p.setPen(QPen(QColor(80, 83, 90), 1))
        p.drawLine(0, h - 1, w, h - 1)    # Borde inferior (sombra)
        p.setPen(QPen(QColor(190, 193, 200), 1))
        p.drawLine(0, h - 2, w, h - 2)    # Luz sobre borde inferior

        # ── 3. RANURA CENTRAL (guía oscura) ──
        ranura_y = (h - self.RANURA_ALTO) // 2
        grad_ranura = QLinearGradient(0, ranura_y, 0, ranura_y + self.RANURA_ALTO)
        grad_ranura.setColorAt(0.0, QColor(25, 28, 33))
        grad_ranura.setColorAt(0.3, QColor(40, 43, 48))
        grad_ranura.setColorAt(0.5, QColor(20, 22, 28))
        grad_ranura.setColorAt(0.7, QColor(35, 38, 43))
        grad_ranura.setColorAt(1.0, QColor(22, 25, 30))
        p.fillRect(0, ranura_y, w, self.RANURA_ALTO, grad_ranura)

        # Bordes internos de la ranura (efecto de canal)
        p.setPen(QPen(QColor(15, 17, 22), 1))
        p.drawLine(0, ranura_y, w, ranura_y)
        p.drawLine(0, ranura_y + self.RANURA_ALTO - 1, w, ranura_y + self.RANURA_ALTO - 1)

        # ── 4. MARCAS DE MEDICIÓN (tick marks en la ranura) ──
        p.setPen(QPen(QColor(80, 83, 88, 120), 0.5))
        num_ticks = max(2, w // 20)
        for i in range(num_ticks + 1):
            tx = int(4 + i * (w - 8) / num_ticks)
            if self._es_superior:
                p.drawLine(tx, ranura_y + 2, tx, ranura_y + 5)
            else:
                p.drawLine(tx, ranura_y + self.RANURA_ALTO - 3, tx, ranura_y + self.RANURA_ALTO - 6)

        # ── 5. TORNILLOS EN LOS EXTREMOS ──
        for sx in [8, w - 8]:
            # Cabeza del tornillo (círculo con hendidura)
            torn_y = h // 2
            p.setPen(QPen(QColor(50, 53, 60), 0.8))
            grad_torn = QRadialGradient(sx - 1, torn_y - 1, 3)
            grad_torn.setColorAt(0.0, QColor(160, 163, 170))
            grad_torn.setColorAt(0.6, QColor(100, 103, 110))
            grad_torn.setColorAt(1.0, QColor(50, 53, 60))
            p.setBrush(QBrush(grad_torn))
            p.drawEllipse(QPointF(sx, torn_y), 2.5, 2.5)
            # Hendidura del tornillo
            p.setPen(QPen(QColor(30, 33, 40), 0.6))
            p.drawLine(int(sx - 1.5), torn_y, int(sx + 1.5), torn_y)

        # ── 6. MARCADORES METÁLICOS ──
        if not self._dials:
            p.end()
            return

        margen_lateral = 10  # Margen para que los marcadores no se salgan
        rango_w = w - 2 * margen_lateral

        for i, dial in enumerate(self._dials):
            if i >= 3:
                break
            perc = self._valor_normalizado(dial)
            cx = int(margen_lateral + perc * rango_w)

            metal = _METALES[i]
            self._pintar_marcador(p, cx, ranura_y, w, metal, self._es_superior, i + 1)

        p.end()

    def _pintar_marcador(self, p, cx, ranura_y, w_v, metal, es_superior, numero):
        """Pinta UN marcador metálico en la posición cx."""

        mw = self.MARCADOR_ANCHO      # 10
        mh = self.MARCADOR_ALTO       # 15
        rh = self.RANURA_ALTO         # 6
        cuerpo_h = mh - 4             # Alto del cuerpo rectangular (sin la punta) → 11

        base = metal["base"]
        brillo = metal["brillo"]
        sombra = metal["sombra"]

        x1 = cx - mw // 2
        x2 = cx + mw // 2

        if es_superior:
            # Marcador apunta hacia ABAJO (▼ dentro del carril superior)
            cuerpo_top = ranura_y - (cuerpo_h - rh)
            cuerpo_bot = ranura_y + rh

            # Sombra proyectada
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 60))
            p.drawRect(x1 + 1, cuerpo_top + 1, mw, cuerpo_h + 1)

            # Cuerpo metálico
            grad_cuerpo = QLinearGradient(x1, 0, x2, 0)
            grad_cuerpo.setColorAt(0.0, sombra)
            grad_cuerpo.setColorAt(0.3, brillo)
            grad_cuerpo.setColorAt(0.5, base)
            grad_cuerpo.setColorAt(0.7, brillo)
            grad_cuerpo.setColorAt(1.0, sombra)
            p.setBrush(QBrush(grad_cuerpo))
            p.setPen(QPen(sombra.darker(130), 0.6))
            p.drawRoundedRect(x1, cuerpo_top, mw, cuerpo_h, 2, 2)

            # Punta triangular hacia abajo
            punta_y = cuerpo_bot
            grad_punta = QLinearGradient(0, punta_y - 4, 0, punta_y + 3)
            grad_punta.setColorAt(0.0, base)
            grad_punta.setColorAt(1.0, brillo)
            p.setBrush(QBrush(grad_punta))
            p.setPen(QPen(sombra, 0.5))
            tri = QPolygonF([
                QPointF(cx, punta_y + 3),
                QPointF(x1 + 2, punta_y - 4),
                QPointF(x2 - 2, punta_y - 4),
            ])
            p.drawPolygon(tri)

            # Número grabado
            p.setPen(QColor(20, 18, 15))
            font = QFont("Segoe UI", 6, QFont.Weight.Bold)
            p.setFont(font)
            p.drawText(x1, cuerpo_top + 1, mw, cuerpo_h - 2,
                       Qt.AlignmentFlag.AlignCenter, str(numero))

            # Reflejo especular
            p.setPen(QPen(QColor(255, 255, 255, 60), 0.5))
            p.drawLine(x1 + 2, cuerpo_top + 2, x2 - 2, cuerpo_top + 2)

        else:
            # Marcador apunta hacia ARRIBA (▲ dentro del carril inferior)
            cuerpo_top = ranura_y
            cuerpo_bot = ranura_y + rh + (cuerpo_h - rh)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 60))
            p.drawRect(x1 + 1, cuerpo_top + 1, mw, cuerpo_h + 1)

            grad_cuerpo = QLinearGradient(x1, 0, x2, 0)
            grad_cuerpo.setColorAt(0.0, sombra)
            grad_cuerpo.setColorAt(0.3, brillo)
            grad_cuerpo.setColorAt(0.5, base)
            grad_cuerpo.setColorAt(0.7, brillo)
            grad_cuerpo.setColorAt(1.0, sombra)
            p.setBrush(QBrush(grad_cuerpo))
            p.setPen(QPen(sombra.darker(130), 0.6))
            p.drawRoundedRect(x1, cuerpo_top, mw, cuerpo_h, 2, 2)

            # Punta triangular hacia arriba
            punta_y = cuerpo_top
            grad_punta = QLinearGradient(0, punta_y - 3, 0, punta_y + 4)
            grad_punta.setColorAt(0.0, brillo)
            grad_punta.setColorAt(1.0, base)
            p.setBrush(QBrush(grad_punta))
            p.setPen(QPen(sombra, 0.5))
            tri = QPolygonF([
                QPointF(cx, punta_y - 3),
                QPointF(x1 + 2, punta_y + 4),
                QPointF(x2 - 2, punta_y + 4),
            ])
            p.drawPolygon(tri)

            p.setPen(QColor(20, 18, 15))
            font = QFont("Segoe UI", 6, QFont.Weight.Bold)
            p.setFont(font)
            p.drawText(x1, cuerpo_top + 1, mw, cuerpo_h - 2,
                       Qt.AlignmentFlag.AlignCenter, str(numero))

            p.setPen(QPen(QColor(255, 255, 255, 60), 0.5))
            p.drawLine(x1 + 2, cuerpo_top + 2, x2 - 2, cuerpo_top + 2)


class VisorConRieles(QWidget):
    """Contenedor: carril superior + MonochromeScreen WAV + carril inferior.
    Pinta líneas verticales metálicas que conectan cada par de marcadores
    (superior ↔ inferior) atravesando el visor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.riel_sup = _RielFisico(es_superior=True)
        self.riel_inf = _RielFisico(es_superior=False)
        self._dials = []

        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 0, 0, 0)
        ly.setSpacing(0)
        ly.addWidget(self.riel_sup)
        # MonochromeScreen se inserta aquí con set_screen()
        ly.addWidget(self.riel_inf)

    def set_screen(self, screen_widget):
        """Inserta el MonochromeScreen WAV entre los dos rieles."""
        self.layout().insertWidget(1, screen_widget)

    def set_dials(self, dials):
        """Conecta los knobs a los marcadores de ambos rieles."""
        self._dials = dials[:3] if len(dials) >= 3 else dials
        self.riel_sup.set_dials(dials)
        self.riel_inf.set_dials(dials)
        # Redibujar líneas cuando los knobs se mueven
        for d in self._dials:
            d.valueChanged.connect(self.update)

    def _valor_normalizado(self, dial):
        if dial.maximum() <= dial.minimum():
            return 0.0
        return dial.value() / dial.maximum()

    def paintEvent(self, event):
        """Pinta las líneas verticales de conexión entre marcadores."""
        super().paintEvent(event)

        if not self._dials or len(self._dials) < 1:
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        y_top = self.riel_sup.height()      # Borde inferior del carril superior
        y_bot = y_top + self.riel_sup.height()  # Esto no es correcto... 
        # Necesito calcular correctamente: el carril superior termina en su altura,
        # y el inferior empieza en self.height() - self.riel_inf.height()

        # Posiciones Y de las puntas de los marcadores
        riel_h = _RielFisico.RIEL_ALTO   # 18
        ran_h = _RielFisico.RANURA_ALTO  # 6
        ran_y = (riel_h - ran_h) // 2    # 6
        y_sup_punta = ran_y + ran_h      # 12 — punta del marcador superior (▼)
        y_inf_punta = self.height() - riel_h + (ran_y - 3)  # punta del marcador inferior (▲)

        margen = 10
        rango_w = w - 2 * margen

        for i, dial in enumerate(self._dials):
            if i >= 3:
                break
            perc = self._valor_normalizado(dial)
            cx = int(margen + perc * rango_w)

            metal = _METALES[i]
            base = metal["base"]
            brillo = metal["brillo"]
            sombra = metal["sombra"]

            # Línea metálica de 2px con gradiente (brillo arriba, sombra abajo)
            grad = QLinearGradient(0, y_sup_punta, 0, y_inf_punta)
            grad.setColorAt(0.0, brillo)
            grad.setColorAt(0.3, base)
            grad.setColorAt(0.7, base)
            grad.setColorAt(1.0, sombra)

            p.setPen(QPen(QBrush(grad), 2))
            p.drawLine(cx, y_sup_punta, cx, y_inf_punta)

            # Pequeño destello especular al inicio (arriba)
            p.setPen(QPen(QColor(255, 255, 255, 70), 1))
            p.drawLine(cx, y_sup_punta, cx, y_sup_punta + 3)

        p.end()


#a partir de aqui se inyecta.

def inject_taller_ui(cls):
    #Inyecta los métodos del Taller en la clase MainApp.

    # =====================================================
    # MODULO 1: EL TALLER
    # =====================================================
    def init_coleccion_ui(self):
        # Cargar MAPA UFULU (generado por _sincronizar_coleccion)
        try:
            import json
            from core.data_paths import get_data_dir
            ruta_mapa = os.path.join(get_data_dir(), "mapa_ufulu.json")
            if os.path.exists(ruta_mapa):
                with open(ruta_mapa, "r", encoding="utf-8") as f:
                    self._mapa_ufulu = json.load(f)
            else:
                self._mapa_ufulu = {}
        except Exception as e:
            print(f"[TALLER] Error cargando mapa UFULU: {e}")
            self._mapa_ufulu = {}

        # Scroll area para taller
        self._scroll_taller = QScrollArea()
        self._scroll_taller.setWidgetResizable(True)
        self._scroll_taller.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content_taller = ChasisTaller()
        self._scroll_taller.setWidget(scroll_content_taller)
        ly = QVBoxLayout(scroll_content_taller)
        ly.setContentsMargins(15, 15, 15, 15)

        ly_main = QVBoxLayout(self.tab_col)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_taller)
        ly.setSpacing(15)

                # --- PANEL DE ACCIONES MASIVAS ---
        btns_top = QHBoxLayout()
        btns_top.setSpacing(8)

        self.btn_ia_carpeta = PlasticLedButton("A.E.M.", led_color="#4488FF", size="large")
        self.btn_ia_carpeta.setObjectName("btn_aem_carpeta")
        self.btn_ia_carpeta.setToolTip("Clasificar estilo UFULU de los temas con código UF en la carpeta activa")
        self.btn_ia_carpeta.setStyleSheet(self.btn_ia_carpeta.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_ia_carpeta.clicked.connect(self._analizar_carpeta_activa)
        self.btn_organizar = PlasticLedButton("Organizar", led_color="#FFAA44", size="large")
        self.btn_organizar.setObjectName("btn_organizar")
        self.btn_organizar.setToolTip("Mover archivos de la carpeta activa a sus carpetas de estilo UFULU")
        self.btn_organizar.setStyleSheet(self.btn_organizar.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_organizar.clicked.connect(self._organizar_por_estilo)
        self.btn_save_all = PlasticLedButton("Grabar", led_color="#44FF44", size="large")
        self.btn_save_all.setObjectName("btn_grabar_tags")
        self.btn_save_all.setToolTip("Guardar tags ID3 de los temas seleccionados en la tabla")
        self.btn_save_all.setStyleSheet(self.btn_save_all.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_sel_all = PlasticLedButton("AFL", led_color="#FF8800", size="large")
        self.btn_sel_all.setObjectName("btn_afl_carpeta")
        self.btn_sel_all.setToolTip("Análisis de Función Literaria sobre los temas de la carpeta activa")
        self.btn_sel_all.setStyleSheet(self.btn_sel_all.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_save_all.clicked.connect(self.save_selected)
        self.btn_sel_all.clicked.connect(self.lanzar_afl_carpeta)

        btns_top.addWidget(self.btn_ia_carpeta)
        btns_top.addWidget(self.btn_organizar)
        btns_top.addWidget(self.btn_sel_all)
        btns_top.addWidget(self.btn_save_all)

                # Los botones ya tienen su tamaño fijo (large = 100x50)

        ly.addLayout(btns_top)

                        # --- TABLA DE TEMAS ---
        grp_tabla = RackGroupBox("CONTENIDO")
        ly_tabla = QVBoxLayout(grp_tabla)
        ly_tabla.setContentsMargins(4, 4, 4, 4)
        self.tabla = TablaTaller(0, 8)
        self.tabla.setHorizontalHeaderLabels([
            "", "NOMBRE TEMA", "BPM TAG", "BPM UFULU",
            "FUNCI\u00d3N", "ILUMINACI\u00d3N", "ESTILO", "ESTADO"
        ])

        self.tabla.setSortingEnabled(True)
        self.tabla.setItemDelegate(CrtTableDelegate(self.tabla))
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tabla.setColumnWidth(0, 40)
        # Doble click izquierdo -> Banco de Trabajo (waveform)
        self.tabla.senal_cargar_banco.connect(self.load_q_to_workbench)
        # Doble click derecho -> Reproductor de Audio
        self.tabla.senal_cargar_reproductor.connect(self.load_q_to_player)
                # Envolver tabla en pantalla monocromo verde
        self._screen_tabla_taller = MonochromeScreen(scanlines=True, titulo="TBL")
        self._screen_tabla_taller.setWidget(self.tabla)
        self._screen_tabla_taller.setToolTip("Doble clic izquierdo: cargar en Banco de Trabajo | Doble clic derecho: cargar en Reproductor")
        self._screen_tabla_taller.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        ly_tabla.addWidget(self._screen_tabla_taller)
        ly.addWidget(grp_tabla)

        # El bloque VU METER + CONSOLA + LEDs + VU Meter + Boton detener
        # ha sido eliminado de aqui porque ahora esta en arbol_suministro.py
        # como parte del panel lateral ArbolSuministro.

        self.grp_q = RackGroupBox("BANCO DE TRABAJO")
        ly_q = QVBoxLayout(self.grp_q)
        ly_q.setContentsMargins(4, 4, 4, 4)

        # --- VISOR DE WAVEFORM CON RIELES ANALÓGICOS ---
        self.scroll_onda = QScrollArea()
        self.scroll_onda.setWidgetResizable(True)
        self.scroll_onda.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_onda.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_onda.setStyleSheet("QScrollArea { border: none; background: #0A1A0E; }")
        self.view_onda = QLabel()
        from utils.scale_manager import scale
        _min_w = max(300, scale.size_px(30, 'w'))
        _min_h = max(120, scale.size_px(15, 'h'))
        self.view_onda.setMinimumSize(_min_w, _min_h)
        self.view_onda.setStyleSheet("background: #0A1A0E; border: none;")
        self.view_onda.mousePressEvent = self.on_waveform_click
        # Reajustar tamaño mínimo al redimensionar
        def _ajustar_visor():
            self.view_onda.setMinimumSize(
                max(300, scale.size_px(30, 'w')),
                max(120, scale.size_px(15, 'h'))
            )
        scale.scale_changed.connect(_ajustar_visor)
        self.scroll_onda.setWidget(self.view_onda)
        self._screen_onda_taller = MonochromeScreen(scanlines=True, titulo="WAV")
        self._screen_onda_taller.setWidget(self.scroll_onda)
        self._screen_onda_taller.setToolTip("Clic izquierdo: colocar CUE armado | Shift+Clic: previsualizar audio")
        self._screen_onda_taller.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        # Envolver en rieles analógicos (carriles + marcadores metálicos)
        self._visor_riel = VisorConRieles()
        self._visor_riel.set_screen(self._screen_onda_taller)
        ly_q.addWidget(self._visor_riel)
        grp_ctrls = RackGroupBox("HERRAMIENTAS")
        ly_ctrls = QVBoxLayout(grp_ctrls)
        ly_ctrls.setContentsMargins(10, 4, 10, 4)
        ctrls_ly = QHBoxLayout()
        ctrls_ly.setSpacing(15)

        estilo_grupo = """
            QFrame {
                border: 1px solid #1a1a1a;
                border-radius: 2px;
                background: transparent;
            }
        """
        estilo_titulo = f"""
            QLabel {{
                font-weight: bold;
                color: #141414;
                background: transparent;
                padding: 0px;
                {get_serigraphy_css("9px")}
            }}
        """

        # ---- GRUPO ZOOM ----
        grp_zoom = QFrame()
        grp_zoom.setStyleSheet(estilo_grupo)
        ly_zoom_out = QVBoxLayout(grp_zoom)
        ly_zoom_out.setContentsMargins(4, 2, 4, 2)
        ly_zoom_out.setSpacing(1)
        lbl_zoom = QLabel("ZOOM")
        lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_zoom.setStyleSheet(estilo_titulo)
        ly_zoom_out.addWidget(lbl_zoom)
        ly_zoom = QHBoxLayout()
        ly_zoom.setSpacing(1)
        for z in [1, 2, 4]:
            b = PlasticLedButton(f"{z}X", led_color="#FFFFFF", size="xsmall")
            b.setObjectName(f"btn_zoom_{z}x")
            b.setToolTip(f"Zoom {z}X — ampliar waveform")
            b.setStyleSheet(b.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
            b.clicked.connect(lambda chk, v=z: self.change_zoom(v))
            ly_zoom.addWidget(b)
        ly_zoom_out.addLayout(ly_zoom)
        ctrls_ly.addWidget(grp_zoom)

        # ---- GRUPO CUE ----
        grp_cue = QFrame()
        grp_cue.setStyleSheet(estilo_grupo)
        ly_cue_out = QVBoxLayout(grp_cue)
        ly_cue_out.setContentsMargins(4, 2, 4, 2)
        ly_cue_out.setSpacing(1)
        lbl_cue = QLabel("CUE")
        lbl_cue.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_cue.setStyleSheet(estilo_titulo)
        ly_cue_out.addWidget(lbl_cue)
        ly_cue = QHBoxLayout()
        ly_cue.setSpacing(1)
        self.cue_btns = []
        for i in range(1, 9):
            color_cue = utils.ufulu_style.CUE_COLORS[i - 1]
            b = PlasticLedButton(f"M{i}", led_color=color_cue, size="xsmall")
            b.setObjectName(f"btn_cue_{i}")
            b.setToolTip(f"CUE M{i} — clic para armar/desarmar, clic en waveform para colocar")
            b.setStyleSheet(b.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
            b.clicked.connect(lambda chk, n=i: self.asignar_cue_logic(n))
            ly_cue.addWidget(b)
            self.cue_btns.append(b)
        ly_cue_out.addLayout(ly_cue)
        ctrls_ly.addWidget(grp_cue)

        # ---- GRUPO VISTAS ----
        grp_vistas = QFrame()
        grp_vistas.setStyleSheet(estilo_grupo)
        ly_vistas_out = QVBoxLayout(grp_vistas)
        ly_vistas_out.setContentsMargins(4, 2, 4, 2)
        ly_vistas_out.setSpacing(1)
        lbl_vistas = QLabel("VISTAS")
        lbl_vistas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_vistas.setStyleSheet(estilo_titulo)
        ly_vistas_out.addWidget(lbl_vistas)
        ly_vistas = QHBoxLayout()
        ly_vistas.setSpacing(2)
        self.btn_rms = PlasticLedButton("RMS", led_color="#FFFFFF", size="small")
        self.btn_rms.setObjectName("btn_rms")
        self.btn_rms.setCheckable(True)
        self.btn_rms.setToolTip("Mostrar perfil de presión sonora (RMS) sobre la waveform")
        self.btn_rms.setStyleSheet(self.btn_rms.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_stab = PlasticLedButton("DENSIDAD", led_color="#FFFFFF", size="small")
        self.btn_stab.setObjectName("btn_densidad")
        self.btn_stab.setCheckable(True)
        self.btn_stab.setToolTip("Mostrar densidad rítmica sobre la waveform")
        self.btn_stab.setStyleSheet(self.btn_stab.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_rms.clicked.connect(self.refresh_visuals)
        self.btn_stab.clicked.connect(self.refresh_visuals)
        ly_vistas.addWidget(self.btn_rms)
        ly_vistas.addWidget(self.btn_stab)
        ly_vistas_out.addLayout(ly_vistas)
        ctrls_ly.addWidget(grp_vistas)

        # --- ¡ESTA LÍNEA ES LA CLAVE! ---
        ly_ctrls.addLayout(ctrls_ly)
        ly_q.addWidget(grp_ctrls)
        ly_q.addWidget(grp_ctrls)

        knobs_ly = QHBoxLayout()
        self.dials = []
        for i in range(3):
            v_box = QVBoxLayout()
            d = RodecKnob(style="red")
            d.setObjectName(f"knob_muestreo_{i}")
            d.setRange(0, 60000 * 4)
            sondas = ["Sonda A — punto de muestreo inicial", "Sonda B — punto de muestreo central", "Sonda C — punto de muestreo final"]
            d.setToolTip(sondas[i])
            d.setStyleSheet(d.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
            from utils.scale_manager import scale
            _knob_size = max(40, min(120, scale.size_px(5.0, 'min')))
            d.setFixedSize(_knob_size, _knob_size)
            # Reajustar al redimensionar
            def _ajustar_knobs():
                ns = max(40, min(120, scale.size_px(5.0, 'min')))
                for dd, lb in self.dials:
                    dd.setFixedSize(ns, ns)
            scale.scale_changed.connect(_ajustar_knobs)
            d.wheelEvent = lambda e, dial=d: dial.setValue(
                max(dial.minimum(), min(dial.maximum(),
                    dial.value() + (int(1000 / self.current_zoom) if e.angleDelta().y() > 0 else -int(1000 / self.current_zoom)))))
            d.valueChanged.connect(self.refresh_visuals)
            l = QLabel("00:00:00")
            l.setObjectName("timeLabel")
            v_box.addWidget(l, 0, Qt.AlignmentFlag.AlignCenter)
            v_box.addWidget(d)
            knobs_ly.addLayout(v_box)
            self.dials.append((d, l))

        # ── Conectar knobs a los rieles (marcadores metálicos) ──
        self._visor_riel.set_dials([d for d, _ in self.dials])

        # ── Posiciones iniciales: 25%, 50%, 75% del carril (puntos de sondeo forense) ──
        for i, (d, _) in enumerate(self.dials):
            d.setValue(int(15000 * (i + 1)))  # 15000, 30000, 45000

        self.btn_re = PlasticLedButton("BPM UFULU", led_color="#FF44FF", size="large")
        self.btn_re.setObjectName("btn_bpm_ufulu")
        self.btn_re.setToolTip("Recalcular BPM desde los 3 puntos de sondeo del carril")
        self.btn_re.setStyleSheet(self.btn_re.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_inj = PlasticLedButton("Inyectar", led_color="#44FF44", size="large")
        self.btn_inj.setObjectName("btn_inyectar")
        self.btn_inj.setToolTip("Inyectar metadatos del Banco de Trabajo en los tags ID3 del archivo")
        self.btn_inj.setStyleSheet(self.btn_inj.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_re.clicked.connect(self.run_triangulation)
        self.btn_inj.clicked.connect(self.inject_current)
        knobs_ly.addSpacing(30)
        knobs_ly.addWidget(self.btn_re)
        knobs_ly.addWidget(self.btn_inj)
        self.btn_ia_tema = PlasticLedButton("A.E.M.", led_color="#4488FF", size="large")
        self.btn_ia_tema.setObjectName("btn_aem_tema")
        self.btn_ia_tema.setToolTip("Clasificar estilo UFULU del tema cargado en el Banco de Trabajo")
        self.btn_ia_tema.setStyleSheet(self.btn_ia_tema.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_ia_tema.clicked.connect(lambda: self._ejecutar_analisis_por_uf(self.current_codigo_uf) if self.current_codigo_uf else QMessageBox.warning(self, "ANALIZAR", "Carga un tema en el Taller primero."))
        knobs_ly.addWidget(self.btn_ia_tema)
        ly_q.addLayout(knobs_ly)

        ly.addWidget(self.grp_q)
        # NOTA: La barra de progreso ha sido eliminada. Todo el progreso
        # de analisis (AFC, AEM, AFL) se muestra ahora en el VU meter
        # del panel lateral (ui/lateral_panel.py).
    cls.init_coleccion_ui = init_coleccion_ui
    # ------------------------------------------------------------
    # LÓGICA DE SUMINISTRO Y TALLER
    # ------------------------------------------------------------
    def on_folder_open(self, dato):
        if isinstance(dato, str):
            p = dato
        else:
            if hasattr(self, 'model'):
                p = self.model.filePath(dato)
            else:
                p = str(dato)
        if os.path.isdir(p):
            self.current_folder_path = p
            self.tabla.setSortingEnabled(False)
            self.tabla.setRowCount(0)
            self.todos_los_uf = []
            archivos = [os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(('.mp3', '.flac', '.wav'))]
            if not archivos: return

            archivos_en_bd = []
            archivos_pendientes = []

            for a in archivos:
                codigo_uf = ""
                try:
                    tags = tag_manager.leer_tags_completos(a)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo tags para {a}: {e}")
                    codigo_uf = ""

                if not codigo_uf:
                    # Sin UF en tags -> nuevo, hay que analizar
                    archivos_pendientes.append(a)
                else:
                    # Tiene UF en tags -> ver si ya esta en BD o en cache
                    meta = self.cache_metadatos.get(codigo_uf)
                    if meta:
                        archivos_en_bd.append(meta)
                    elif self.db.track_exists(codigo_uf):
                        # Esta en BD pero no en cache, cargar desde BD
                        row = self.db.get_track_by_uf(codigo_uf)
                        if row:
                            meta_bd = {
                                "nombre": str(row[0]) if row[0] else os.path.splitext(os.path.basename(a))[0],
                                "bpm": str(row[1]) if row[1] else "0",
                                "funcion": str(row[2]) if row[2] else "-",
                                "iluminacion": str(row[3]) if row[3] else "NOCHE",
                                "estilo": str(row[4]) if row[4] else "*",
                                "energia": str(row[5]) if row[5] else "5",
                                "key_camelot": str(row[6]) if row[6] else "-",
                                "confidence": str(row[7]) if row[7] else "0",
                                "genero_tag": str(row[8]) if row[8] else "",
                                "codigo_uf": codigo_uf,
                                "duracion": "",
                            }
                            self.cache_metadatos[codigo_uf] = meta_bd
                            archivos_en_bd.append(meta_bd)
                        else:
                            archivos_pendientes.append(a)
                    else:
                        # Tiene UF pero no esta en BD -> re-analizar
                        archivos_pendientes.append(a)
            for meta in archivos_en_bd:
                # meta ahora es dict de cache
                bpm_val = meta.get("bpm", "0") if isinstance(meta, dict) else (meta[1] if len(meta) > 1 else "0")
                self.add_f_table(meta, "BD", bpm_val)
            self.tabla.viewport().update()

            if archivos_pendientes:
                self.log_console(f"[A.F.] Analizando {len(archivos_pendientes)} temas nuevos...")
                self.tree.led_af.set_state("blink")
                self._conteo_forense = [0, len(archivos_pendientes)]
                if hasattr(self.tree, 'set_contador'):
                    self.tree.set_contador(0, len(archivos_pendientes))
                self.w = EngineUfulu(archivos_pendientes, num_workers=self._cfg_workers, ventana_sondeo=self._cfg_ventana, resolucion_adn=self._cfg_resolucion)
                self.w.resultado.connect(self.add_f_to_db)
                self.w.progreso.connect(lambda v: (self._on_progreso_forense(v, len(archivos_pendientes))))
                self.w.finished.connect(self._forense_finalizado)
                self.w.start()
            else:
                self.tree.led_af.set_state("off")

            if hasattr(self, 'model'):
                self.model.layoutChanged.emit()

    cls.on_folder_open = on_folder_open

    def _on_progreso_forense(self, actual, total):
        valor = actual / max(total, 1)
        self.log_console(f"[A.F.] {actual}/{total}")
        if hasattr(self, 'tree') and hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(actual, total)
        if actual >= total:
            self.tree.led_af.set_state("off")
        QApplication.processEvents()  # Forzar pintado UI en tiempo real

    cls._on_progreso_forense = _on_progreso_forense

    def _buscar_duplicado_acustico(self, feat_nuevo):
        """Busca en la caché un track con features muy similares (mismo audio, distinto UF).
        Retorna el código UF del duplicado si similitud coseno > 0.95, o None."""
        if not feat_nuevo or len(feat_nuevo) != 512:
            return None
        import numpy as np
        feat_a = np.array(feat_nuevo, dtype=np.float32)
        norma_a = np.linalg.norm(feat_a)
        if norma_a < 1e-10:
            return None
        mejor_sim = 0.0
        mejor_uf = None
        for codigo_uf, meta_cache in self.cache_metadatos.items():
            if not codigo_uf or not codigo_uf.startswith("UF-"):
                continue
            try:
                adn_existente = self.db.get_adn(codigo_uf)
                feat_b = adn_existente.get("feat_excitacion", []) if isinstance(adn_existente, dict) else []
                if not feat_b or len(feat_b) != 512:
                    continue
                feat_b_arr = np.array(feat_b, dtype=np.float32)
                norma_b = np.linalg.norm(feat_b_arr)
                if norma_b < 1e-10:
                    continue
                sim = float(np.dot(feat_a, feat_b_arr) / (norma_a * norma_b))
                if sim > mejor_sim:
                    mejor_sim = sim
                    mejor_uf = codigo_uf
            except Exception as e:
                print(f"[TALLER] Error comparando duplicado acústico para UF {codigo_uf}: {e}")
        if mejor_sim > 0.95 and mejor_uf:
            return mejor_uf
        return None

    cls._buscar_duplicado_acustico = _buscar_duplicado_acustico

    def _sincronizar_coleccion(self, progress_callback=None):
        """Sincroniza BD <-> archivos físicos después de cargar la caché.
        Fase 1: Índice completo de todos los archivos (UF + tags).
        Fase 2: Cruce caché ↔ índice por UF (menor a mayor).
        Fase 3: Archivos sin UF vs BD para detectar reincidencias.
        Fase 4: Guardar MAPA UFULU en Documents/UFULU/data/.
        Retorna (total_ok, total_huerfanos, total_sin_uf, total_dup)."""
        import json
        import core.tag_manager as tm
        from core.data_paths import get_data_dir

        total_ok = 0
        total_huerfanos = 0
        total_sin_uf = 0
        total_dup = 0
        carpeta = self.carpeta_raiz
        if not carpeta or not os.path.isdir(carpeta):
            return (0, 0, 0, 0)

        # ═══════════════════════════════════════════════════════
        # FASE 1: Índice completo de archivos físicos
        # ═══════════════════════════════════════════════════════
        indice_fisico = {}
        archivos_sin_uf = []

        for raiz, _, archs in os.walk(carpeta):
            for a in archs:
                if not a.lower().endswith(('.mp3', '.flac', '.wav', '.aiff')):
                    continue
                path_completo = os.path.join(raiz, a)
                try:
                    tags = tm.leer_tags_completos(path_completo)
                    uf = tags[5] if len(tags) > 5 and tags[5] and str(tags[5]).startswith("UF-") else ""
                except Exception as e:
                    print(f"[SINCRO] Error leyendo tags para {path_completo}: {e}")
                    tags = ["", "", "", "", "", "", ""]
                    uf = ""

                entrada = {
                    "nombre": a,
                    "uf": uf,
                    "tags": list(tags) if tags else [],
                }
                indice_fisico[path_completo] = entrada
                if not uf:
                    archivos_sin_uf.append(path_completo)
                    total_sin_uf += 1

        # ═══════════════════════════════════════════════════════
        # FASE 2: Cruce caché ↔ índice — recorrer UF de menor a mayor
        # ═══════════════════════════════════════════════════════
        c = self.db._conn.cursor()
        todos_los_uf = sorted(
            [k for k in self.cache_metadatos.keys() if k and k.startswith("UF-")],
            key=lambda x: int(x.replace("UF-", "")) if x.replace("UF-", "").isdigit() else 999999
        )

        path_a_uf = {}
        for path_fisico, datos in indice_fisico.items():
            if datos["uf"]:
                path_a_uf[path_fisico] = datos["uf"]

        ufs_a_eliminar = set()

        for uf in todos_los_uf:
            paths_con_este_uf = [p for p, d in indice_fisico.items() if d["uf"] == uf]

            if len(paths_con_este_uf) == 0:
                try:
                    c.execute("DELETE FROM tracks WHERE notas=?", (uf,))
                    del self.cache_metadatos[uf]
                    total_huerfanos += 1
                except Exception as e:
                    print(f"[SINCRO] Error eliminando track huérfano {uf}: {e}")
                continue

            if len(paths_con_este_uf) == 1:
                path_unico = paths_con_este_uf[0]
                if path_unico in path_a_uf and path_a_uf[path_unico] != uf:
                    uf_anterior = path_a_uf[path_unico]
                    try:
                        uf_int_actual = int(uf.replace("UF-", ""))
                        uf_int_anterior = int(uf_anterior.replace("UF-", ""))
                    except ValueError:
                        uf_int_actual, uf_int_anterior = 0, 0

                    if uf_int_actual > uf_int_anterior:
                        ufs_a_eliminar.add(uf)
                        total_dup += 1
                continue

            # len > 1: mismo UF en varios paths → archivo duplicado físicamente
            paths_ordenados = sorted(paths_con_este_uf, key=lambda p: os.path.getmtime(p))
            for p_dup in paths_ordenados[1:]:
                try:
                    os.remove(p_dup)
                    del indice_fisico[p_dup]
                    if p_dup in path_a_uf:
                        del path_a_uf[p_dup]
                    total_dup += 1
                except Exception as e:
                    print(f"[SINCRO] Error eliminando duplicado físico {p_dup}: {e}")

        for uf in ufs_a_eliminar:
            try:
                c.execute("DELETE FROM tracks WHERE notas=?", (uf,))
                if uf in self.cache_metadatos:
                    del self.cache_metadatos[uf]
            except Exception as e:
                print(f"[SINCRO] Error eliminando UF duplicado {uf}: {e}")

        self.db._conn.commit()
        total_ok = len(self.cache_metadatos)

        # ═══════════════════════════════════════════════════════
        # FASE 2.5: Eliminar duplicados lógicos (mismo filename+bpm+funcion+estilo, distinto UF)
        # Conserva solo el registro más antiguo (menor rowid) de cada grupo.
        # ═══════════════════════════════════════════════════════
        try:
            c.execute("""
                DELETE FROM tracks WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM tracks
                    WHERE notas LIKE 'UF-%'
                    GROUP BY filename, bpm, funcion, estilo
                )
            """)
            eliminados = c.rowcount
            if eliminados > 0:
                self.db._conn.commit()
                # Refrescar cache eliminando los UF que ya no existen en BD
                ufs_vivos = {row["notas"] for row in c.execute("SELECT notas FROM tracks WHERE notas LIKE 'UF-%'")}
                ufs_a_borrar = [uf for uf in self.cache_metadatos if uf not in ufs_vivos]
                for uf in ufs_a_borrar:
                    del self.cache_metadatos[uf]
                total_dup += eliminados
                print(f"[SINCRO] Fase 2.5: {eliminados} registros duplicados eliminados (mismo track, distinto UF)")
                print(f"[SINCRO] Cache limpia: {len(ufs_a_borrar)} UF obsoletos removidos")
        except Exception as e:
            print(f"[SINCRO] Fase 2.5 error: {e}")
            self.db._conn.rollback()

        # ═══════════════════════════════════════════════════════
        # FASE 3: Archivos sin UF → comparar con caché/BD
        # ═══════════════════════════════════════════════════════
        pendientes = []
        for path_sin_uf in archivos_sin_uf:
            datos = indice_fisico.get(path_sin_uf)
            if not datos:
                continue
            tags_archivo = datos.get("tags", [])
            nombre_tags = tags_archivo[0] if len(tags_archivo) > 0 else ""
            bpm_tags = str(tags_archivo[1]) if len(tags_archivo) > 1 else ""
            funcion_tags = tags_archivo[2] if len(tags_archivo) > 2 else ""
            estilo_tags = tags_archivo[4] if len(tags_archivo) > 4 else ""

            encontrado = False
            for uf_cache, meta in self.cache_metadatos.items():
                if not uf_cache or not uf_cache.startswith("UF-"):
                    continue
                nombre_cache = str(meta.get("nombre", ""))
                bpm_cache = str(meta.get("bpm", ""))
                if nombre_tags and bpm_tags and nombre_cache and bpm_cache:
                    if nombre_tags.lower() == nombre_cache.lower() and bpm_tags == bpm_cache:
                        try:
                            uf_existente = uf_cache
                            tm.escribir_tags_ufulu(
                                path_sin_uf,
                                bpm=bpm_tags or bpm_cache,
                                funcion=funcion_tags or str(meta.get("funcion", "-")),
                                luz=str(meta.get("iluminacion", "NOCHE")),
                                estilo=estilo_tags or str(meta.get("estilo", "*")),
                                cues=None,
                                codigo_uf=uf_existente
                            )
                            datos["uf"] = uf_existente
                            indice_fisico[path_sin_uf]["uf"] = uf_existente
                            encontrado = True
                        except Exception as e:
                            print(f"[SINCRO] Error escribiendo tags UFULU en {path_sin_uf}: {e}")
                        break
            if not encontrado:
                pendientes.append(path_sin_uf)

        # ═══════════════════════════════════════════════════════
        # FASE 4: Guardar MAPA UFULU
        # ═══════════════════════════════════════════════════════
        try:
            mapa_ufulu = {}
            for path_fisico, datos in indice_fisico.items():
                uf = datos.get("uf", "")
                if uf:
                    mapa_ufulu[uf] = {
                        "path": path_fisico,
                        "nombre": datos.get("nombre", ""),
                        "tags": datos.get("tags", []),
                    }
            ruta_mapa = os.path.join(get_data_dir(), "mapa_ufulu.json")
            with open(ruta_mapa, "w", encoding="utf-8") as f:
                json.dump(mapa_ufulu, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[SINCRO] Error guardando MAPA UFULU: {e}")

        if progress_callback:
            progress_callback(total_ok, total_huerfanos, total_sin_uf, total_dup)

        return (total_ok, total_huerfanos, total_sin_uf, total_dup)

    cls._sincronizar_coleccion = _sincronizar_coleccion

    def add_f_to_db(self, meta, adn, bpm_ufulu):
        # Guardar en BD generando UF automáticamente
        genero_tag = meta[4] if len(meta) > 4 else ""
        if genero_tag in ("*", "GENERO DESCONOCIDO", ""):
            try:
                tags_tmp = self.tag_manager.leer_tags_completos()
                genero_tag = tags_tmp[4] if len(tags_tmp) > 4 and tags_tmp[4] else genero_tag
            except Exception as e:
                print(f"[TALLER] Error leyendo genero_tag para {meta}: {e}")

        codigo_uf = self.db.save_full_track(meta, adn, genero_tag=genero_tag)
        
        if codigo_uf:
            # Actualizar cache incrementalmente usando el UF como clave
            duracion = adn.get("duracion_seg", "") if isinstance(adn, dict) else ""
            self.cache_metadatos[codigo_uf] = {
                "nombre": str(meta[0]) if len(meta) > 0 else "",
                "bpm": str(meta[1]) if len(meta) > 1 else "0",
                "funcion": str(meta[2]) if len(meta) > 2 else "-",
                "iluminacion": str(meta[3]) if len(meta) > 3 else "NOCHE",
                "estilo": str(genero_tag) if genero_tag and genero_tag not in ("*", "GENERO DESCONOCIDO") else str(meta[4]) if len(meta) > 4 else "*",
                "energia": str(meta[6]) if len(meta) > 6 else "5",
                "key_camelot": str(meta[7]) if len(meta) > 7 else "-",
                "confidence": str(meta[8]) if len(meta) > 8 else "0",
                "genero_tag": str(genero_tag) if genero_tag else "",
                "codigo_uf": codigo_uf,
                "duracion": duracion,
            }
            print(f"[DEBUG] meta len={len(meta)}, meta[9]={meta[9] if len(meta)>9 else 'NO'}")
            print(f"[TAGS] Recibido codigo_uf={codigo_uf}, meta[9]={meta[9] if len(meta)>9 else 'VACIO'}")
                        # GRABAR UF EN TAGS DEL ARCHIVO FÍSICO
            ruta_fisica = str(meta[9]) if len(meta) > 9 and str(meta[9]) and os.path.exists(str(meta[9])) else ""
            if ruta_fisica:
                try:
                    import core.tag_manager as tm
                    tm.escribir_tags_ufulu(
                        ruta_fisica,
                        bpm=str(meta[1]) if len(meta) > 1 else "0",
                        funcion=str(meta[2]) if len(meta) > 2 else "-",
                        luz=str(meta[3]) if len(meta) > 3 else "NOCHE",
                        estilo=str(genero_tag) if genero_tag and genero_tag not in ("*", "GENERO DESCONOCIDO") else str(meta[4]) if len(meta) > 4 else "*",
                        cues=None,
                        codigo_uf=codigo_uf
                    )
                    print(f"[TAGS] UF {codigo_uf} grabado en {os.path.basename(ruta_fisica)}")
                except Exception as e:
                    print(f"[A.F.] Error grabando tags en {os.path.basename(ruta_fisica)}: {e}")
        self.add_f_table(meta, "NUEVO", bpm_ufulu)
        if hasattr(self, '_conteo_forense') and self._conteo_forense:
            self._conteo_forense[0] += 1
            if self._conteo_forense[0] >= self._conteo_forense[1]:
                self.tree.led_af.set_state("off")
                self.log_console("[A.F.] Analisis forense completado")
        # NOTA: ya NO se hace auto-clasificación AEM aquí.
        # El usuario debe pulsar A.E.M. manualmente para asignar género UFULU.
    cls.add_f_to_db = add_f_to_db
    def add_f_table(self, meta, origen, bpm_calculado=None):
        # No bloquear señales: Qt necesita procesar eventos para aplicar
        # los estilos CSS (color #8fdf9a) a los QTableWidgetItem recién creados.
        # Bloquear señales causaba texto invisible en todas las filas menos la primera.
        # Normalizar: EngineUfulu emite lista [nombre,bpm,funcion,luz,estilo,codigo_uf,energia,key,conf,ruta]
        # La BD/cache devuelve tupla (filename,bpm,funcion,color,estilo,energia,key,conf,genero_tag)
        if isinstance(meta, dict):
            nombre_tema = meta.get("nombre", "")
            bt = meta.get("bpm", "0")
            bu = bpm_calculado if bpm_calculado else bt
            funcion = meta.get("funcion", "-")
            iluminacion = meta.get("iluminacion", "NOCHE")
            estilo = meta.get("estilo", "*")
            genero_tag = meta.get("genero_tag", "")
            codigo_uf = meta.get("codigo_uf", "")
        else:
            nombre_tema = meta[0] if len(meta) > 0 else ""
            bt = meta[1] if len(meta) > 1 else "0"
            bu = bpm_calculado if bpm_calculado else bt
            funcion = meta[2] if len(meta) > 2 else "-"
            iluminacion = meta[3] if len(meta) > 3 else "NOCHE"
            estilo = meta[4] if len(meta) > 4 else "*"
            # EngineUfulu emite: [5]=codigo_uf (empieza con "UF-"), [9]=ruta
            # BD get_tracks_in_folder_by_name(): [8]=genero_tag, [9]=notas(UF)
            codigo_uf = str(meta[5]) if len(meta) > 5 and str(meta[5]).startswith("UF-") else ""
            genero_tag = str(meta[8]) if len(meta) > 8 else ""
            # Si no encontró UF en [5], buscar en [9] (formato BD)
            if not codigo_uf and len(meta) > 9 and str(meta[9]).startswith("UF-"):
                codigo_uf = str(meta[9])

        # Sanitizar titulo: filtrar valores basura como "[]" o tags vacios
        titulo_limpio = str(nombre_tema).strip()
        VALORES_BASURA = ("", "[]", "unknown", "desconocido", "sin titulo", "sin título")
        if titulo_limpio.lower() in VALORES_BASURA or len(titulo_limpio) <= 2:
            titulo_limpio = ""
        if not titulo_limpio and codigo_uf:
            titulo_limpio = codigo_uf
        nombre_tema = titulo_limpio if titulo_limpio else f"(sin titulo)"

        # Mostrar genero_tag si no hay estilo UFULU asignado (AEM no corrido)
        estilo_mostrar = estilo if estilo and estilo not in ("*", "GENERO DESCONOCIDO", "") else (genero_tag if genero_tag else estilo)

        r = self.tabla.rowCount()
        self.tabla.insertRow(r)
        self.todos_los_uf.append(codigo_uf)
        
        # ── Crear todos los items con referencias persistentes (anti-GC) ──
        chk_item = QTableWidgetItem()
        chk_item.setFlags(
            Qt.ItemFlag.ItemIsUserCheckable |
            Qt.ItemFlag.ItemIsEnabled |
            Qt.ItemFlag.ItemIsSelectable
        )
        chk_item.setCheckState(Qt.CheckState.Checked)

        item_nombre  = QTableWidgetItem(str(nombre_tema))
        item_bt      = QTableWidgetItem(str(bt))
        item_bu      = QTableWidgetItem(str(bu))
        item_funcion = QTableWidgetItem(str(funcion))
        item_ilum    = QTableWidgetItem(str(iluminacion))
        item_estilo  = QTableWidgetItem(str(estilo_mostrar))
        estado       = "OK" if origen == "BD" else "NUEVO"
        item_estado  = QTableWidgetItem(estado)

        # Ancla anti-GC: mantener referencias en una lista persistente
        if not hasattr(self, '_tabla_items_anchor'):
            self._tabla_items_anchor = []
        self._tabla_items_anchor.extend([
            chk_item, item_nombre, item_bt, item_bu,
            item_funcion, item_ilum, item_estilo, item_estado
        ])
        # Limpiar ancla cada 50 filas para no acumular en memoria
        if len(self._tabla_items_anchor) > 400:
            self._tabla_items_anchor.clear()

        fuente = get_console_font(10, bold=False)

        self.tabla.setItem(r, 0, chk_item)
        self.tabla.setItem(r, 1, item_nombre)
        self.tabla.setItem(r, 2, item_bt)
        self.tabla.setItem(r, 3, item_bu)
        self.tabla.setItem(r, 4, item_funcion)
        self.tabla.setItem(r, 5, item_ilum)
        self.tabla.setItem(r, 6, item_estilo)
        self.tabla.setItem(r, 7, item_estado)

        # Reforzar texto explícitamente (evita celdas vacías por CSS/Qt bug)
        self.tabla.item(r, 1).setText(str(nombre_tema))
        self.tabla.item(r, 2).setText(str(bt))
        self.tabla.item(r, 3).setText(str(bu))
        self.tabla.item(r, 4).setText(str(funcion))
        self.tabla.item(r, 5).setText(str(iluminacion))
        self.tabla.item(r, 6).setText(str(estilo_mostrar))
        self.tabla.item(r, 7).setText(estado)

        for col in range(1, 8):
            item = self.tabla.item(r, col)
            if item:
                item.setFont(fuente)
                item.setForeground(QColor("#8fdf9a"))
        self.tabla.update()
        QApplication.processEvents()

    cls.add_f_table = add_f_table
    # ============================================================
    # MÉTODOS ADICIONALES DEL TALLER (Banco de Trabajo, Cues, etc.)
    # ============================================================

    def load_q_to_workbench(self, row, col):
        #Doble click IZQUIERDO: carga el tema en el Banco de Trabajo y dibuja la waveform.
        self.tabla.selectRow(row)
        # Obtener código UF de la fila
        codigo_uf = self.todos_los_uf[row] if row < len(self.todos_los_uf) else ""
        if not codigo_uf:
            QMessageBox.warning(self, "TALLER", "Esta fila no tiene código UFULU.")
            return
        # Resolver ruta física
        p = self._resolver_ruta_por_uf(codigo_uf)
        if not p or not os.path.exists(p):
            self.log_console(f"[TALLER] Archivo no encontrado para UF: {codigo_uf}")
            QMessageBox.warning(self, "TALLER", f"Archivo no encontrado para {codigo_uf}.")
            return

        self.current_codigo_uf = codigo_uf
        self.current_path = p

        # Cargar ADN desde BD (NO del archivo)
        self.adn_actual = self.db.get_adn(codigo_uf)
        self.track_duration = self._obtener_duracion(codigo_uf)

        # Actualizar display de semilla si está disponible
        if hasattr(self, '_actualizar_display_semilla'):
            self._actualizar_display_semilla()

        # Cues desde los metadatos en caché o BD
        self.cue_times = {i: None for i in range(1, 9)}
        try:
            meta = self.cache_metadatos.get(codigo_uf, {})
            cues_str = meta.get("cues", "") if isinstance(meta, dict) else ""
            if cues_str:
                import json
                cues_parsed = json.loads(cues_str) if isinstance(cues_str, str) else cues_str
                if isinstance(cues_parsed, dict):
                    for k, v in cues_parsed.items():
                        self.cue_times[int(k)] = float(v) if v is not None else None
        except Exception as e:
            print(f"[TALLER] Error cargando cues para {codigo_uf}: {e}")

        # Ajustar knobs a la duracion real del tema
        for d, lb in self.dials:
            max_ms = int(self.track_duration * 1000 * self.current_zoom)
            d.setRange(0, max_ms)
            d.setValue(0)
        self.refresh_visuals()
        self.log_console(f"[TALLER] Tema cargado en Banco de Trabajo: {os.path.basename(p)}")

    cls.load_q_to_workbench = load_q_to_workbench

    def load_q_to_player(self, row, col):
        # Doble click DERECHO: carga el tema en el Reproductor de Audio (ReproductorRetro).
        self.tabla.selectRow(row)
        # Obtener código UF de la fila
        codigo_uf = self.todos_los_uf[row] if row < len(self.todos_los_uf) else ""
        if not codigo_uf:
            QMessageBox.warning(self, "TALLER", "Esta fila no tiene código UFULU.")
            return
        # Resolver ruta física
        p = self._resolver_ruta_por_uf(codigo_uf)
        if not p or not os.path.exists(p):
            self.log_console(f"[TALLER] Archivo no encontrado para UF: {codigo_uf}")
            QMessageBox.warning(self, "TALLER", f"Archivo no encontrado para {codigo_uf}.")
            return
        self.current_codigo_uf = codigo_uf
        self.current_path = p
        self.adn_actual = self.db.get_adn(codigo_uf)
        self.track_duration = self._obtener_duracion(codigo_uf)
        self._cur_player.setSource(QUrl.fromLocalFile(p))
        self.reproductor.cargar_tema(p)
        if hasattr(self, '_actualizar_display_semilla'):
            self._actualizar_display_semilla()
        self.log_console(f"[TALLER] Tema cargado en Reproductor: {os.path.basename(p)}")

    cls.load_q_to_player = load_q_to_player

    def run_triangulation(self):
        if not self.current_codigo_uf: return
        try:
            v_pts = [float(dial.value() / 60000.0 * self.track_duration) for dial, lb in self.dials]
            # Resolver ruta física desde el UF
            ruta = self._resolver_ruta_por_uf(self.current_codigo_uf)
            if not ruta:
                return
            self.w = EngineUfulu([ruta], pt_a=v_pts[0], pt_b=v_pts[1], pt_c=v_pts[2], num_workers=self._cfg_workers, ventana_sondeo=self._cfg_ventana, resolucion_adn=self._cfg_resolucion)
            self.w.resultado.connect(lambda m, a: self.tabla.setItem(self.tabla.currentRow(), 3, QTableWidgetItem(str(m[1]))))
            self.w.start()
        except Exception as e:
            print(f"Error en Triangulacion: {e}")

    cls.run_triangulation = run_triangulation

    def inject_current(self):
        if not self.current_codigo_uf:
            QMessageBox.warning(self, "INYECTAR", "No hay un tema cargado en el Banco de Trabajo.")
            return
        row = self.tabla.currentRow()
        if row < 0: return
        bpm = self.tabla.item(row, 3).text()
        fnc = self.tabla.item(row, 4).text()
        luz = self.tabla.item(row, 5).text()
        estilo = self.tabla.item(row, 6).text()
        
        codigo_uf = self.current_codigo_uf
        if not codigo_uf:
            try:
                tags_tmp = tag_manager.leer_tags_completos(self.current_path)
                codigo_uf = tags_tmp[5] if len(tags_tmp) > 5 and tags_tmp[5] and tags_tmp[5].startswith("UF-") else ""
            except Exception as e:
                print(f"[TALLER] Error obteniendo UF desde tags para {self.current_path}: {e}")
        if not codigo_uf:
            codigo_uf = self.db._proximo_uf()
        
        try:
            ok = tag_manager.escribir_tags_ufulu(self.current_path, bpm, fnc, luz=luz, estilo=estilo, cues=self.cue_times, codigo_uf=codigo_uf)
        except Exception as e:
            print(f"[TALLER] Error escribiendo tags para {self.current_path}: {e}")
            ok = False

        if ok:
            QMessageBox.information(self, "RODEC SYSTEM", "ADN FIJADO CON EXITO EN EL SUMINISTRO.")
        else:
            QMessageBox.warning(self, "RODEC SYSTEM", f"No se pudieron escribir los tags para:\n{self.current_path}")

    cls.inject_current = inject_current

    def lanzar_afl_carpeta(self):
        if not self.current_folder_path or not os.path.isdir(self.current_folder_path):
            QMessageBox.warning(self, "A.F.L.",
                "No hay una carpeta activa. Selecciona una carpeta en el Suministro de Audio primero.")
            return
        archivos = [
            os.path.join(self.current_folder_path, f)
            for f in os.listdir(self.current_folder_path)
            if f.lower().endswith(('.mp3', '.flac', '.wav'))
        ]
        if not archivos:
            QMessageBox.warning(self, "A.F.L.",
                f"No se encontraron archivos de audio en:\n{self.current_folder_path}")
            return
        codigos_uf = []
        for a in archivos:
            codigo_uf = ""
            try:
                tags = tag_manager.leer_tags_completos(a)
                codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
            except Exception as e:
                print(f"[TALLER] Error leyendo tags para {a}: {e}")
            if codigo_uf and codigo_uf in self.cache_metadatos:
                codigos_uf.append(codigo_uf)
        if not codigos_uf:
            QMessageBox.warning(self, "A.F.L.",
                "Ningún archivo de esta carpeta ha sido analizado aún.\n"
                "Primero ejecuta el análisis forense (BPM, energía) desde el Suministro.")
            return
        if hasattr(self.tree, 'led_afl'):
            self.tree.led_afl.set_state("blink")
        if hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(0, len(codigos_uf))
        self.hilo_refinar = HiloRefinarFunciones(self.db, codigos_uf=codigos_uf)
        self.hilo_refinar.progreso.connect(lambda a, t: self.tree.set_contador(a, t) if hasattr(self, 'tree') and hasattr(self.tree, 'set_contador') else None)
        self.hilo_refinar.finalizado.connect(self._refinar_finalizado_auto)
        self.hilo_refinar.start()

    cls.lanzar_afl_carpeta = lanzar_afl_carpeta

    def save_selected(self):
        confirm = QMessageBox.question(self, "SISTEMA RODEC", "SOBRESCRIBIR TAGS Y ACTUALIZAR MALETA CON EL ANALISIS DE UFULU?")
        if confirm != QMessageBox.StandardButton.Yes: return
        exitos = 0; fallos = 0
        for r in range(self.tabla.rowCount()):
            item = self.tabla.item(r, 0)
            if not item or item.checkState() != Qt.CheckState.Checked: continue
            try:
                path_tema_bd = self.todos_los_temas[r]
                bpm_ufulu = self.tabla.item(r, 3).text().strip() if self.tabla.item(r, 3) else "0"
                func_ufulu = self.tabla.item(r, 4).text().strip() if self.tabla.item(r, 4) else "-"
                luz_ufulu = self.tabla.item(r, 5).text().strip() if self.tabla.item(r, 5) else "-"
                estilo_ufulu = self.tabla.item(r, 6).text().strip() if self.tabla.item(r, 6) else "-"

                path_real = path_tema_bd
                if not os.path.exists(path_real):
                    fallos += 1
                    continue

                codigo_uf = ""
                try:
                    tags_tmp = tag_manager.leer_tags_completos(path_real)
                    codigo_uf = tags_tmp[5] if len(tags_tmp) > 5 and tags_tmp[5] and tags_tmp[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo UF desde tags para {path_real}: {e}")
                if not codigo_uf:
                    codigo_uf = self.db._proximo_uf()
                try:
                    ok = tag_manager.escribir_tags_ufulu(path_real, bpm_ufulu, func_ufulu, luz=luz_ufulu, estilo=estilo_ufulu, cues=self.cue_times, codigo_uf=codigo_uf)
                except Exception as e:
                    print(f"[TALLER] Error escribiendo tags para {path_real}: {e}")
                    ok = False
                if ok:
                    adn_pre = self.db.get_adn(codigo_uf)
                    meta_update = [os.path.basename(path_real), bpm_ufulu, func_ufulu, luz_ufulu, estilo_ufulu, codigo_uf]
                    self.db.save_full_track(meta_update, adn_pre)
                    self.db._conn.commit()
                    exitos += 1
                else:
                    fallos += 1
            except Exception as e:
                print(f"[SAVE_SELECTED] error fila {r}: {e}")
                fallos += 1
        self.refrescar_maleta_tabla()
        QMessageBox.information(self, "SELLADO", f"PROCESO COMPLETADO:\n{exitos} exitos / {fallos} Fallos.")

    cls.save_selected = save_selected

    def _detener_analisis(self):
        if hasattr(self, 'w') and self.w:
            self.w._detener = True
            self.log_console("[SISTEMA] Señal de detencion enviada al analisis forense")
        if hasattr(self.tree, 'led_af'):
            self.tree.led_af.set_state("off")
        if hasattr(self, '_hilo_aem') and self._hilo_aem and self._hilo_aem.is_alive():
            self._hilo_aem.join(timeout=2.0)
            self.log_console("[SISTEMA] Analisis AEM detenido por usuario")
        if hasattr(self.tree, 'led_aem'):
            self.tree.led_aem.set_state("off")
        if hasattr(self.tree, 'led_afl'):
            self.tree.led_afl.set_state("off")
        self._restaurar_botones_ia()
        self.log_console("[SISTEMA] Analisis detenido")

    cls._detener_analisis = _detener_analisis


    def auto_segmentar_handler(self):
        if not self.current_codigo_uf or not self.adn_actual:
            QMessageBox.warning(self, "AUTO-SEGMENTAR", "Carga primero un tema."); return
        rms_v = self.adn_actual.get("rms", [])
        if not rms_v or self.track_duration <= 0:
            QMessageBox.warning(self, "AUTO-SEGMENTAR", "RMS insuficiente."); return
        import importlib
        seg_mod = importlib.import_module('detectar_segmentos')
        seg = seg_mod.detectar_segmentos_estructurales(rms_v, self.adn_actual.get("beat", []), self.track_duration)
        if not seg:
            QMessageBox.information(self, "AUTO-SEGMENTAR", "No se detecto estructura."); return
        mapa = {"INTRO":1, "BUILD":2, "DROP":3, "BREAK":4, "OUTRO":5}
        cambios = []
        if not isinstance(self.cue_times, dict):
            try:
                self.cue_times = {i+1: (None if v is None else float(v)) for i, v in enumerate(self.cue_times)}
            except Exception as e:
                print(f"[TALLER] Error normalizando cues: {e}")
                self.cue_times = {i: None for i in range(1, 9)}
        for nombre, t in seg.items():
            if nombre in mapa and t is not None:
                try:
                    self.cue_times[mapa[nombre]] = float(t)
                except Exception as e:
                    print(f"[TALLER] Error aplicando cue {mapa[nombre]}: {e}")
                    self.cue_times[mapa[nombre]] = None
                cambios.append(f"M{mapa[nombre]}={nombre} ({int(t//60):02d}:{int(t%60):02d})")
        self.refresh_visuals()
        for i, b in enumerate(self.cue_btns):
            idx = i + 1
            if self.cue_times.get(idx) is not None:
                b.setStyleSheet(f"background:{utils.ufulu_style.CUE_COLORS[i]}; color:black;")
        QMessageBox.information(self, "AUTO-SEGMENTAR", "Segmentos aplicados como CUEs:\n\n" + "\n".join(cambios))

    cls.auto_segmentar_handler = auto_segmentar_handler

    def _analizar_carpeta_activa(self):
        if not self.current_folder_path or not os.path.isdir(self.current_folder_path):
            QMessageBox.warning(self, "ANALIZAR CARPETA",
                "No hay una carpeta activa. Selecciona una carpeta en el Suministro de Audio primero.")
            return
        archivos = [
            os.path.join(self.current_folder_path, f)
            for f in os.listdir(self.current_folder_path)
            if f.lower().endswith(('.mp3', '.flac', '.wav'))
        ]
        if not archivos:
            QMessageBox.warning(self, "ANALIZAR CARPETA",
                f"No se encontraron archivos de audio en:\n{self.current_folder_path}")
            return
        codigos_uf = []
        for a in archivos:
            codigo_uf = ""
            try:
                tags = tag_manager.leer_tags_completos(a)
                codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
            except Exception as e:
                print(f"[TALLER] Error leyendo tags para {a}: {e}")
            if codigo_uf and codigo_uf in self.cache_metadatos:
                codigos_uf.append(codigo_uf)
        if not codigos_uf:
            QMessageBox.warning(self, "ANALIZAR CARPETA",
                "Ningun archivo de esta carpeta ha sido analizado aun.\n"
                "Primero ejecuta el analisis forense (BPM, energia, etc.) desde el Suministro.")
            return
        rutas_con_uf = [a for a in archivos if os.path.basename(a) in [os.path.basename(t) for t in archivos]]
        self._ejecutar_analisis_rutas(archivos)

    cls._analizar_carpeta_activa = _analizar_carpeta_activa

    def _recargar_tabla_taller(self):
        if not self.current_folder_path:
            return
        try:
            filas = self.db.get_tracks_in_folder_by_name(self.current_folder_path)
            
            if not filas:
                return
            self.tabla.setRowCount(0)
            self.todos_los_temas.clear()
            for meta in filas:
                if meta:
                    self.add_f_table(meta, "BD", meta[1] if isinstance(meta, (list, tuple)) else meta.get("bpm", ""))
            self.tabla.viewport().update()
        except Exception as e:
            print(f"[TALLER] Error recargando tabla: {e}")

    cls._recargar_tabla_taller = _recargar_tabla_taller

    def _organizar_por_estilo(self, usar_toda_coleccion=False):
        #Mueve archivos a sus carpetas de estilo correspondientes.
        #Si usar_toda_coleccion=True, toma todos los tracks de la BD y los recoloca
        #desde su ubicación actual hacia la carpeta de estilo correcta en la raíz.
        #Si es False, solo los archivos de la carpeta activa del Suministro.
        from core.genre_definitions import ESTILOS_UFULU
        
        raiz_coleccion = self.db.get_default_path()
        if not raiz_coleccion or not os.path.isdir(raiz_coleccion):
            QMessageBox.warning(self, "ORGANIZAR",
                "No hay una ruta de colección configurada.\n"
                "Ve a Ajustes y configura la ruta de la maleta.")
            return
        
        if usar_toda_coleccion:
            # USAR CAChe
            if not self._cache_cargado or not self.cache_metadatos:
                QMessageBox.warning(self, "ORGANIZAR",
                    "La caché no está cargada. Ve a Inicio > Cargar colección primero.")
                return

            # Construir índice UF -> ruta UNA SOLA VEZ
            import core.tag_manager as tm
            indice_rutas = {}
            for raiz, _, archs in os.walk(raiz_coleccion):
                for a in archs:
                    if a.lower().endswith(('.mp3', '.flac', '.wav')):
                        path_candidato = os.path.join(raiz, a)
                        try:
                            tags_tmp = tm.leer_tags_completos(path_candidato)
                            if len(tags_tmp) > 5 and str(tags_tmp[5]).startswith("UF-"):
                                indice_rutas[str(tags_tmp[5])] = path_candidato
                        except Exception as e:
                            print(f"[TALLER] Error leyendo tags al organizar {path_candidato}: {e}")

            archivos_a_mover = []
            for codigo_uf, meta in self.cache_metadatos.items():
                estilo = str(meta.get("estilo", "")).strip()
                if not estilo or estilo in ("*", "GENERO DESCONOCIDO", "REVISAR"):
                    continue
                ruta_real = indice_rutas.get(codigo_uf)
                if not ruta_real or not os.path.exists(ruta_real):
                    continue
                archivos_a_mover.append((ruta_real, estilo))
            
            if not archivos_a_mover:
                QMessageBox.warning(self, "ORGANIZAR",
                    "No se encontraron archivos en la caché que existan en disco.")
                return
            
            confirm = QMessageBox.question(self, "REORGANIZAR COLECCIÓN",
                f"Reorganizar TODOS los {len(archivos_a_mover)} archivos de la BD\n"
                f"a sus carpetas de estilo en:\n{raiz_coleccion}?\n\n"
                "Los archivos se moverán desde su ubicación actual\n"
                "a la carpeta de estilo correspondiente.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if confirm != QMessageBox.StandardButton.Yes:
                return
        else:
            if not self.current_folder_path or not os.path.isdir(self.current_folder_path):
                QMessageBox.warning(self, "ORGANIZAR",
                    "Selecciona una carpeta en el Suministro de Audio primero.")
                return
            archivos = [
                os.path.join(self.current_folder_path, f)
                for f in os.listdir(self.current_folder_path)
                if f.lower().endswith(('.mp3', '.flac', '.wav'))
            ]
            if not archivos:
                QMessageBox.warning(self, "ORGANIZAR",
                    f"No hay archivos de audio en:\n{self.current_folder_path}")
                return
            
            archivos_a_mover = []
            for ruta in archivos:
                codigo_uf = ""
                try:
                    tags = tag_manager.leer_tags_completos(ruta)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo tags para {ruta}: {e}")
                if not codigo_uf:
                    continue
                meta_estilo = self.cache_metadatos.get(codigo_uf)
                if not meta_estilo:
                    row = self.db.get_track_by_uf(codigo_uf)
                    if row:
                        meta_estilo = {"estilo": str(row[4]) if len(row) > 4 else ""}
                if not meta_estilo:
                    continue
                estilo = str(meta_estilo.get("estilo", "")).strip()
                if estilo:
                    archivos_a_mover.append((ruta, estilo))
            
            if not archivos_a_mover:
                QMessageBox.warning(self, "ORGANIZAR",
                    "Ningún archivo de esta carpeta tiene estilo asignado en la BD.\n"
                    "Primero analiza los archivos con A.E.M.")
                return
            
            confirm = QMessageBox.question(self, "ORGANIZAR POR ESTILO",
                f"Mover {len(archivos_a_mover)} archivos de:\n{self.current_folder_path}\n\na sus carpetas de estilo en:\n{raiz_coleccion}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if confirm != QMessageBox.StandardButton.Yes:
                return

        # ========== INICIO SPLASH ==========
        from widgets.ufulu_widgets import SplashForense
        from PyQt6.QtWidgets import QApplication
        total_archivos = len(archivos_a_mover)
        splash = SplashForense(total_archivos, self,
            titulo="REORGANIZAR COLECCIÓN",
            descripcion="MOVIENDO ARCHIVOS A CARPETA DE ESTILO...")
        splash.show()
        QApplication.processEvents()

        movidos = 0; errores = 0; sin_estilo = 0
        c = self.db._conn.cursor()

        for i, (ruta, estilo) in enumerate(archivos_a_mover):
            splash.update_prog(i + 1, total_archivos)
            QApplication.processEvents()
            
            carpeta_destino = None
            for e in ESTILOS_UFULU:
                if e.lower() == estilo.lower() or estilo.lower() in e.lower() or e.lower() in estilo.lower():
                    carpeta_destino = os.path.join(raiz_coleccion, e)
                    break
            
            if not carpeta_destino or not os.path.isdir(carpeta_destino):
                sin_estilo += 1
                continue
            destino = os.path.join(carpeta_destino, os.path.basename(ruta))
            if os.path.normpath(os.path.dirname(ruta)) == os.path.normpath(carpeta_destino):
                movidos += 1
                continue
            
            try:
                if os.path.exists(destino):
                    os.remove(destino)
                os.rename(ruta, destino)
                movidos += 1
            except Exception as e:
                print(f"[ORGANIZAR] Error con {os.path.basename(ruta)}: {e}")
                errores += 1

        splash.close()

        self.db._conn.commit()
        if hasattr(self, 'model'):
            self.model.layoutChanged.emit()
        
        # Actualizar vistas
        if hasattr(self, '_recargar_tabla_taller'):
            self._recargar_tabla_taller()
        if hasattr(self, 'refrescar_maleta_tabla'):
            self.refrescar_maleta_tabla()
        
        msg = f"ORGANIZACIÓN COMPLETADA:\nOK Movidos: {movidos}\nSin estilo: {sin_estilo}\nErrores: {errores}"
        QMessageBox.information(self, "ORGANIZAR POR ESTILO", msg)

    cls._organizar_por_estilo = _organizar_por_estilo

    def _analisis_forense_completo(self):
        pool = self.db.get_inventory_existentes()
        if not pool:
            QMessageBox.warning(self, "A.F.C.", "No hay temas en la maleta."); return
        rutas_validas = []
        for pista in pool:
            codigo_uf = str(pista[8]) if len(pista) > 8 and str(pista[8]).startswith("UF-") else ""
            if not codigo_uf:
                continue
            ruta = self._resolver_ruta_por_uf(codigo_uf)
            if ruta and os.path.exists(ruta):
                rutas_validas.append(ruta)
        if not rutas_validas:
            QMessageBox.warning(self, "A.F.C.", "Ningun archivo encontrado en disco."); return
        respuesta = QMessageBox.question(self, "A.F.C.",
            f"Re-analizar {len(rutas_validas)} archivos?\n"
            "Se recalculara BPM, energia, ADN visual y se sobrescribiran los datos existentes.")
        if respuesta != QMessageBox.StandardButton.Yes: return
        self.log_console(f"[A.F.C.] Analizando {len(rutas_validas)} archivos...")
        self.tree.led_af.set_state("blink")
        self.w = EngineUfulu(rutas_validas, num_workers=self._cfg_workers, ventana_sondeo=self._cfg_ventana, resolucion_adn=self._cfg_resolucion)
        self.w.resultado.connect(self.add_f_to_db)
        self.w.progreso.connect(lambda v: self._on_progreso_forense(v, len(rutas_validas)))
        self.w.finished.connect(self._forense_finalizado)
        self.w.start()

    cls._analisis_forense_completo = _analisis_forense_completo
    def _analisis_aem_completo(self):
        pool = self.db.get_inventory_existentes()
        if not pool:
            QMessageBox.warning(self, "A.E.M.", "No hay temas en la maleta."); return
        codigos_uf = []
        for pista in pool:
            codigo_uf = str(pista[8]) if len(pista) > 8 and str(pista[8]).startswith("UF-") else ""
            if codigo_uf:
                codigos_uf.append(codigo_uf)
        if not codigos_uf:
            QMessageBox.warning(self, "A.E.M.", "Ningun tema con c\u00f3digo UF en la maleta."); return
        self._ejecutar_analisis(codigos_uf)

    cls._analisis_aem_completo = _analisis_aem_completo

    def _analisis_funcion_literaria(self):
        pool = self.db.get_inventory_existentes()
        if not pool:
            QMessageBox.warning(self, "A.F.L.", "No hay temas en la maleta."); return
        if hasattr(self.tree, 'led_afl'):
            self.tree.led_afl.set_state("blink")
        self._refinar_funciones_automatico()

    cls._analisis_funcion_literaria = _analisis_funcion_literaria

    def _refinar_funciones_automatico(self):
        if hasattr(self.tree, 'led_afl'):
            self.tree.led_afl.set_state("blink")
        self.hilo_refinar = HiloRefinarFunciones(self.db)
        self.hilo_refinar.progreso.connect(lambda a, t: self.tree.set_contador(a, t) if hasattr(self, 'tree') and hasattr(self.tree, 'set_contador') else None)
        self.hilo_refinar.finalizado.connect(self._refinar_finalizado_auto)
        self.hilo_refinar.start()

    cls._refinar_funciones_automatico = _refinar_funciones_automatico

    def _refinar_finalizado_auto(self):
        # Después de AFL la función puede haber cambiado, por lo que
        # debemos recargar desde la base de datos y evitar usar cache_metadatos obsoleta.
        if hasattr(self, '_cache_cargado'):
            self._cache_cargado = False
        self.refrescar_maleta_tabla()
        self._recargar_tabla_taller()
        if hasattr(self.tree, 'led_afl'):
            self.tree.led_afl.set_state("off")

    cls._refinar_finalizado_auto = _refinar_finalizado_auto

    def _forense_finalizado(self):
        """Se ejecuta cuando el hilo EngineUfulu termina completamente (finished)."""
        self.tree.led_af.set_state("off")
        self.tabla.setSortingEnabled(True)
        self.log_console("[A.F.] Analisis forense finalizado")
        QApplication.processEvents()

    def _ejecutar_analisis(self, codigos_uf):
        if not codigos_uf:
            return
        # Protección anti-reentrada: no lanzar si ya hay uno corriendo
        if hasattr(self, '_hilo_aem') and self._hilo_aem and self._hilo_aem.is_alive():
            self.log_console("[AEM] Ya hay un análisis en curso. Espera a que termine.")
            return
        import threading
        import core.genre_excitacion as genre_excitacion
        self._preparar_analisis_ui()
        self.tree.led_aem.set_state("blink")
        if hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(0, len(codigos_uf))
        self.log_console(f"[AEM] Iniciando analisis de {len(codigos_uf)} temas...")

        def reportar_progreso(actual, total):
            self.analisis_progreso.emit(actual, total)

        def ejecutar():
            try:
                generos = genre_excitacion.analizar_archivos_excitacion(
                    codigos_uf=codigos_uf,
                    cache_metadatos=self.cache_metadatos,
                    db=self.db,
                    progress_callback=reportar_progreso
                )
                self.analisis_completado.emit(generos)
            except RuntimeError as e:
                self.log_console(f"[AEM] Error: {e}")
                if hasattr(self.tree, 'led_aem'):
                    self.tree.led_aem.set_state("off")
                QMessageBox.warning(self, "A.E.M.", str(e))
            except Exception as e:
                self.analisis_completado.emit({uf: f"Error: {e}" for uf in codigos_uf})

        hilo = threading.Thread(target=ejecutar, daemon=True)
        self._hilo_aem = hilo
        hilo.start()

    def _ejecutar_analisis_por_uf(self, codigo_uf):
        """Analiza estilo de un tema por su c\u00f3digo UF."""
        if not codigo_uf:
            return
        self._ejecutar_analisis([codigo_uf])

    def _ejecutar_analisis_rutas(self, rutas):
        if not rutas:
            return
        # Protección anti-reentrada: no lanzar si ya hay uno corriendo
        if hasattr(self, '_hilo_aem') and self._hilo_aem and self._hilo_aem.is_alive():
            self.log_console("[AEM] Ya hay un análisis en curso. Espera a que termine.")
            return
        import threading
        import core.genre_excitacion as genre_excitacion
        self._preparar_analisis_ui()
        self.tree.led_aem.set_state("blink")
        if hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(0, len(rutas))
        self.log_console(f"[AEM] Iniciando analisis de {len(rutas)} temas... (ruta física)")

        def reportar_progreso(actual, total):
            self.analisis_progreso.emit(actual, total)

        def ejecutar():
            try:
                generos = genre_excitacion.analizar_archivos_excitacion(
                    rutas=rutas,
                    progress_callback=reportar_progreso,
                    num_workers=self._cfg_workers,
                    db=self.db
                )
                self.analisis_completado.emit(generos)
            except RuntimeError as e:
                self.log_console(f"[AEM] Error: {e}")
                if hasattr(self.tree, 'led_aem'):
                    self.tree.led_aem.set_state("off")
                QMessageBox.warning(self, "A.E.M.", str(e))
            except Exception as e:
                self.analisis_completado.emit({ruta: f"Error: {e}" for ruta in rutas})

        hilo = threading.Thread(target=ejecutar, daemon=True)
        self._hilo_aem = hilo
        hilo.start()

    cls._ejecutar_analisis = _ejecutar_analisis
    cls._ejecutar_analisis_rutas = _ejecutar_analisis_rutas
    cls._ejecutar_analisis_por_uf = _ejecutar_analisis_por_uf
    cls._forense_finalizado = _forense_finalizado

    # ============================================================
    # VISOR DE WAVEFORM EN BANCO DE TRABAJO
    # ============================================================

    def _obtener_duracion(self, codigo_uf):
        """Duración desde ADN (duracion_seg), caché o BD. No lee archivos."""
        if self.adn_actual and isinstance(self.adn_actual, dict):
            dur_adn = self.adn_actual.get("duracion_seg")
            if dur_adn:
                try:
                    return float(dur_adn)
                except (ValueError, TypeError) as e:
                    print(f"[TALLER] Error convirtiendo duración desde ADN para {codigo_uf}: {e}")
        meta = self.cache_metadatos.get(codigo_uf, {})
        if isinstance(meta, dict):
            dur = meta.get("duracion", "")
            if dur:
                try:
                    return float(dur)
                except (ValueError, TypeError) as e:
                    print(f"[TALLER] Error convirtiendo duración desde caché para {codigo_uf}: {e}")
        try:
            c = self.db._conn.cursor()
            row = c.execute(
                "SELECT duracion FROM tracks WHERE notas=?",
                (codigo_uf,)
            ).fetchone()
            if row and row["duracion"]:
                return float(row["duracion"])
        except Exception as e:
            print(f"[TALLER] Error leyendo duración desde BD para {codigo_uf}: {e}")
        return 180.0

    cls._obtener_duracion = _obtener_duracion

    def refresh_visuals(self):
        """Dibuja la waveform en el visor usando decimación numpy (instantáneo)."""
        if not self.adn_actual:
            if self.current_codigo_uf:
                self.adn_actual = self.db.get_adn(self.current_codigo_uf)
            if not self.adn_actual:
                return

        viewport = self.scroll_onda.viewport()
        w_v = max(viewport.width(), 100)
        h_v = max(viewport.height(), 100)
        w_total = int(w_v * self.current_zoom)
        if w_total <= 0 or h_v <= 0:
            return

        onda = self.adn_actual.get("onda", [])
        rms_d = self.adn_actual.get("rms", [])
        beat_d = self.adn_actual.get("beat", [])

        pix = QPixmap(w_total, h_v)
        pix.fill(QColor("#0A1A0E"))
        p = QPainter(pix)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            centro = h_v // 2
            # Usar todo el alto del visor (no solo la mitad)
            half_h = h_v - 6

            if not onda or len(onda) == 0:
                p.setPen(QPen(QColor("#1A4A2A"), 1))
                p.drawLine(0, centro, w_total, centro)
                self.view_onda.setPixmap(pix)
                self.view_onda.setFixedWidth(w_total)
                self.view_onda.setFixedHeight(h_v)
                p.end()
                return

            # ─── DECIMACIÓN DE ONDA POR BUCKETS (numpy vectorizado) ───
            n_onda = len(onda)
            bucket_width = w_total
            arr_onda = np.array(onda, dtype=np.float32)

            # División en buckets: cada bucket cubre ~n_onda/bucket_width muestras
            indices = np.linspace(0, n_onda - 1, bucket_width + 1, dtype=np.int32)
            max_vals = np.zeros(bucket_width, dtype=np.float32)
            min_vals = np.zeros(bucket_width, dtype=np.float32)

            for i in range(bucket_width):
                start = indices[i]
                end = max(indices[i + 1], start + 1)
                chunk = arr_onda[start:end]
                max_vals[i] = float(np.max(chunk))
                min_vals[i] = float(np.min(chunk))

            # ─── ONDA: mapear rango real de max_vals → todo el alto del visor ───
            margin = 3
            usable_h = h_v - 2 * margin
            half_h = usable_h // 2
            vmax = float(np.max(max_vals))
            vmin = float(np.min(max_vals))
            vrange = max(1e-6, vmax - vmin)

            p.setPen(QPen(QColor("#8FDF9A"), 1))
            for x in range(bucket_width):
                val = max_vals[x]
                amp = int(((val - vmin) / vrange) * half_h)
                amp = max(1, min(half_h, amp))
                y_top = max(margin, centro - amp)
                y_bot = min(h_v - margin, centro + amp)
                p.drawLine(x, y_top, x, y_bot)

            # ─── RMS / PERFIL DE PRESIÓN SONORA (btn_rms) ───
            if self.btn_rms.isChecked() and len(rms_d) > 1:
                n_rms = len(rms_d)
                rms_arr = np.array(rms_d, dtype=np.float32)
                rms_indices = np.linspace(0, n_rms - 1, bucket_width, dtype=np.int32)
                rms_dec = rms_arr[rms_indices]
                rms_vmax = float(np.max(rms_dec))
                rms_vmin = float(np.min(rms_dec))
                rms_range = max(1e-6, rms_vmax - rms_vmin)

                rms_px = half_h

                # Curva superior + inferior (simétrica)
                poly_sup = QPolygonF()
                poly_inf = QPolygonF()
                for x in range(bucket_width):
                    amp = int(((float(rms_dec[x]) - rms_vmin) / rms_range) * rms_px)
                    poly_sup.append(QPointF(x, centro - amp))
                    poly_inf.append(QPointF(x, centro + amp))

                p.setPen(QPen(QColor("#B8FFB8"), 2))
                p.drawPolyline(poly_sup)
                p.drawPolyline(poly_inf)

                # Relleno simétrico arriba y abajo del centro
                for x in range(bucket_width - 1):
                    amp1 = int(((float(rms_dec[x]) - rms_vmin) / rms_range) * rms_px)
                    amp2 = int(((float(rms_dec[x + 1]) - rms_vmin) / rms_range) * rms_px)
                    amp_max = max(amp1, amp2)
                    alpha = int(10 + min(amp_max / max(rms_px, 1), 1.0) * 50)
                    color_fill = QColor(100, 180, 100, alpha)
                    # Mitad superior
                    p.fillRect(x, centro - amp_max, 2, amp_max, color_fill)
                    # Mitad inferior (simétrica)
                    p.fillRect(x, centro, 2, amp_max, color_fill)

            # ─── DENSIDAD RÍTMICA (btn_stab) ───
            if self.btn_stab.isChecked() and len(beat_d) > 0:
                n_beat = len(beat_d)
                beat_arr = np.array(beat_d, dtype=np.float32)
                beat_indices = np.linspace(0, n_beat - 1, bucket_width, dtype=np.int32)
                beat_dec = beat_arr[beat_indices]

                # Calcular densidad local: beats en ventana deslizante de ~2s
                ventana_beats = max(1, int(bucket_width * 2.0 / max(self.track_duration, 1.0)))
                densidad_local = np.zeros(bucket_width, dtype=np.float32)
                for x in range(bucket_width):
                    start = max(0, x - ventana_beats // 2)
                    end = min(bucket_width, x + ventana_beats // 2 + 1)
                    densidad_local[x] = float(np.sum(beat_dec[start:end])) / (end - start)

                # Normalizar al máximo local
                d_max = float(np.max(densidad_local)) if np.max(densidad_local) > 0 else 1.0

                # Barras verticales de densidad: ocupan TODO el alto del visor
                for x in range(bucket_width):
                    d = densidad_local[x] / d_max
                    # Baja densidad = verde muy oscuro/tenue, alta = verde brillante/intenso
                    g = int(25 + d * 200)  # 25..225
                    alpha = int(15 + d * 140)  # 15..155
                    color = QColor(0, g, 15, alpha)
                    p.setPen(QPen(color, 1))
                    # Línea vertical de arriba a abajo con margen
                    p.drawLine(x, margin, x, h_v - margin)

            # ─── MARCADORES DE KNOBS ───
            for i, (dial, lb) in enumerate(self.dials):
                try:
                    max_val = dial.maximum()
                    if max_val <= 0:
                        continue
                    perc = dial.value() / max_val
                    kx = int(perc * w_total)
                    p.setOpacity(0.3)
                    p.fillRect(kx - 1, 0, 2, h_v, QColor("#A6FF9E"))
                    p.setOpacity(1.0)
                    tv = perc * self.track_duration
                    mins = int(tv // 60)
                    secs = int(tv % 60)
                    cs = int((tv % 1) * 100)
                    lb.setText(f"{mins:02d}:{secs:02d}:{cs:02d}")
                except Exception as e:
                    print(f"[TALLER] Error actualizando marcadores de visualización: {e}")

            # ─── MARCADORES DE CUES ───
            for n_cue, t_cue in self.cue_times.items():
                if t_cue is not None and self.track_duration > 0:
                    xc = int((t_cue / self.track_duration) * w_total)
                    xc = max(0, min(w_total - 1, xc))
                    color_cue = QColor(utils.ufulu_style.CUE_COLORS[n_cue - 1])
                    p.setPen(QPen(color_cue, 2))
                    p.drawLine(xc, 6, xc, h_v - 6)
                    # Indicador triangular superior
                    p.setBrush(color_cue)
                    p.setPen(Qt.PenStyle.NoPen)
                    tri = QPolygonF([
                        QPointF(xc - 4, 4),
                        QPointF(xc + 4, 4),
                        QPointF(xc, 10)
                    ])
                    p.drawPolygon(tri)

        finally:
            p.end()

        self.view_onda.setPixmap(pix)
        self.view_onda.setFixedWidth(w_total)
        self.view_onda.setFixedHeight(h_v)

    cls.refresh_visuals = refresh_visuals

    def change_zoom(self, v):
        self.current_zoom = v
        self.scroll_onda.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn if v > 1 else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        # Ajustar rango de knobs al nuevo zoom
        for d, lb in self.dials:
            max_ms = int(self.track_duration * 1000 * v)
            d.setRange(0, max_ms)
        self.refresh_visuals()

    cls.change_zoom = change_zoom

    def asignar_cue_logic(self, n):
        if self.cue_times.get(n) is not None:
            self.cue_times[n] = None
            self.armed_cue = None
        else:
            self.armed_cue = n
        for i, b in enumerate(self.cue_btns):
            idx = i + 1
            if self.armed_cue == idx:
                b.setStyleSheet("background:#8b0000; color:white; border: 1px solid white;")
            elif self.cue_times.get(idx) is not None:
                b.setStyleSheet(
                    f"background:{utils.ufulu_style.CUE_COLORS[i]}; color:black;"
                )
            else:
                b.setStyleSheet("")
        self.refresh_visuals()

    cls.asignar_cue_logic = asignar_cue_logic

    def on_waveform_click(self, event):
        x = event.position().x()
        ancho = self.view_onda.width()
        if ancho <= 0 or self.track_duration <= 0:
            return
        tiempo = (x / ancho) * self.track_duration
        tiempo = max(0.0, min(self.track_duration, tiempo))

        # Click izquierdo: si hay CUE armado, asignarlo aquí
        if event.button() == Qt.MouseButton.LeftButton and self.armed_cue:
            self.cue_times[self.armed_cue] = tiempo
            self.armed_cue = None
            self.refresh_visuals()
            # Actualizar estilos de botones CUE
            for i, b in enumerate(self.cue_btns):
                idx = i + 1
                if self.cue_times.get(idx) is not None:
                    b.setStyleSheet(
                        f"background:{utils.ufulu_style.CUE_COLORS[i]}; color:black;"
                    )
                else:
                    b.setStyleSheet("")
            return

        # Click derecho o Shift+Click izquierdo: preview desde esta posición
        if event.button() == Qt.MouseButton.RightButton or (
            event.button() == Qt.MouseButton.LeftButton
            and QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            ruta = (
                self._resolver_ruta_por_uf(self.current_codigo_uf)
                if self.current_codigo_uf else ""
            )
            if ruta and self.reproductor.obtener_tema_actual() != ruta:
                self.reproductor.cargar_tema(ruta)
            self._cur_player.setPosition(int(tiempo * 1000))
            self._cur_player.play()

    cls.on_waveform_click = on_waveform_click


