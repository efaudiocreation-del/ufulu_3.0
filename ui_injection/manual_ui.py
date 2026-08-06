# manual_ui.py - Pestaña Manual de UFULU SUIT
import os
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from ui.lateral_panel import RackGroupBox
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_style import MonochromeScreen
from utils.ufulu_fonts import get_serigraphy_css


class _ChasisManual(QWidget):
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


# ── Carga de textos desde archivos ────────────────────────────────
def _ruta_manual():
    import sys
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, "assets", "manual")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "manual")

SECCIONES = {
    "Sobre UFULU":    "sobre_ufulu.txt",
    "Taller":         "taller.txt",
    "Maleta":         "maleta.txt",
    "Curaduría":      "curaduria.txt",
    "DJ":             "dj.txt",
    "Montaje":        "montaje.txt",
    "Masterización":  "masterizacion.txt",
    "Distribución":   "distribucion.txt",
    "Laboratorio":    "laboratorio.txt",
    "Configuración":  "configuracion.txt",
    "Créditos":       "creditos.txt",
}

_cache_textos = {}

def _cargar_texto(nombre):
    if nombre in _cache_textos:
        return _cache_textos[nombre]
    ruta = os.path.join(_ruta_manual(), SECCIONES.get(nombre, ""))
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            texto = f.read()
    except FileNotFoundError:
        texto = f"(Archivo no encontrado: {SECCIONES.get(nombre, '')})"
    _cache_textos[nombre] = texto
    return texto


def inject_manual_ui(cls):
    def init_manual_ui(self):
        if not hasattr(self, 'tab_manual'):
            self.tab_manual = QWidget()
            self.tabs.insertTab(9, self.tab_manual, "Manual")

        ly_main = QVBoxLayout(self.tab_manual)
        ly_main.setContentsMargins(0, 0, 0, 0)

        chasis = _ChasisManual()
        ly_chasis = QHBoxLayout(chasis)
        ly_chasis.setContentsMargins(15, 15, 15, 15)
        ly_chasis.setSpacing(15)
        ly_main.addWidget(chasis)

        # ── COLUMNA IZQUIERDA: Botones ──────────────────────────
        mod_botones = RackGroupBox("MANUAL")
        ly_btns = QVBoxLayout(mod_botones)
        ly_btns.setContentsMargins(8, 20, 8, 8)
        ly_btns.setSpacing(4)
        ly_btns.setAlignment(Qt.AlignmentFlag.AlignCenter)

        nombres = [
            "Sobre UFULU", "Taller", "Maleta", "Curaduría", "DJ",
            "Montaje", "Masterización", "Distribución", "Laboratorio",
            "Configuración", "Créditos",
        ]

        self._btns_manual = []
        for nombre in nombres:
            # Label serigrafiado encima del botón
            lbl = QLabel(nombre.upper())
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(get_serigraphy_css() + "color: #000000; background: transparent; padding: 0;")
            lbl.setWordWrap(True)
            ly_btns.addWidget(lbl, alignment=Qt.AlignmentFlag.AlignCenter)

            # Botón grande sin texto interior
            btn = PlasticLedButton("", led_color="#4488FF", size="large")
            btn.setToolTip(f"Mostrar: {nombre}")
            btn.clicked.connect(lambda chk, n=nombre: self._lbl_manual.setText(_cargar_texto(n)))
            ly_btns.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)
            self._btns_manual.append(btn)

        ly_btns.addStretch()
        ly_chasis.addWidget(mod_botones)

        # ── COLUMNA DERECHA: Visor con scroll propio ────────────
        scroll_visor = QScrollArea()
        scroll_visor.setWidgetResizable(True)
        scroll_visor.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self._visor_manual = MonochromeScreen(scanlines=True, titulo="MANUAL UFULU")
        self._lbl_manual = QLabel(_cargar_texto("Sobre UFULU"))
        self._lbl_manual.setWordWrap(True)
        self._lbl_manual.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._visor_manual.setWidget(self._lbl_manual)
        # Reescribir estilo DESPUÉS de setWidget (que lo sobreescribe)
        self._lbl_manual.setStyleSheet("""
            color: #00ff41;
            background: transparent;
            font-family: "Workbench", monospace;
            font-size: 16px;
            padding: 20px;
        """)
        scroll_visor.setWidget(self._visor_manual)
        ly_chasis.addWidget(scroll_visor, 1)

    cls.init_manual_ui = init_manual_ui
