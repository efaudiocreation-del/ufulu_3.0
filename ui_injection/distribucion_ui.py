# distribucion_ui.py - Modulo de inyeccion de UI de Distribucion
# Edicion de metadatos y exportacion de audio

import os
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from ui.lateral_panel import RackGroupBox
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_console_css, get_serigraphy_css
from utils.ufulu_style import MonochromeScreen


class _ChasisDistribucion(QWidget):
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


def inject_distribucion_ui(cls):
    """Inyecta init_distribucion_ui en la clase MainApp."""

    def init_distribucion_ui(self):
        if not hasattr(self, 'tab_distribucion'):
            self.tab_distribucion = QWidget()
            self.tabs.insertTab(6, self.tab_distribucion, "Distribucion")

        self._scroll_dist = QScrollArea()
        self._scroll_dist.setWidgetResizable(True)
        self._scroll_dist.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        chasis = _ChasisDistribucion()
        self._scroll_dist.setWidget(chasis)
        ly = QVBoxLayout(chasis)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)
        ly_main = QVBoxLayout(self.tab_distribucion)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_dist)

        # ── CSS reutilizables ──
        _css_ser = f"color:#0F0F0F; background:transparent; border:1px solid #000000; padding:1px 6px; {get_serigraphy_css('10px')}"
        _css_entry = f"""
            QLineEdit {{
                background: #0a1410; color: #00ff41;
                border: 1px solid #1a1d20; border-radius: 2px;
                padding: 6px 10px; {get_console_css('12px')}
            }}
        """
        _css_info = f"color:#00ff41; background:transparent; {get_console_css('10px')}"

        # ══════════════════════════════════════════════════════
        #  MODULO CARGA
        # ══════════════════════════════════════════════════════
        mod_c = RackGroupBox("CARGA DE AUDIO")
        c_ly = QHBoxLayout(mod_c)
        c_ly.setContentsMargins(10, 10, 10, 10)
        c_ly.setSpacing(15)

        col_btn = QVBoxLayout()
        col_btn.setSpacing(8)
        btn_c = PlasticLedButton("CARGAR", led_color="#4488FF", size="large")
        btn_c.clicked.connect(self._cargar_audio_dist)
        col_btn.addWidget(btn_c)
        c_ly.addLayout(col_btn)

        self.lbl_info_dist = QLabel("Sin archivo cargado")
        self.lbl_info_dist.setStyleSheet(_css_info)
        scr_info = MonochromeScreen(scanlines=True, titulo="INFO")
        scr_info.setWidget(self.lbl_info_dist)
        c_ly.addWidget(scr_info, 1)

        ly.addWidget(mod_c)

        # ══════════════════════════════════════════════════════
        #  MODULO METADATOS + PORTADA
        # ══════════════════════════════════════════════════════
        mod_meta = RackGroupBox("METADATOS")
        meta_row = QHBoxLayout(mod_meta)
        meta_row.setContentsMargins(10, 10, 10, 10)
        meta_row.setSpacing(15)

        # ── Columna tags (grid 8×2) ──
        tag_grid = QGridLayout()
        tag_grid.setVerticalSpacing(6)
        tag_grid.setHorizontalSpacing(12)
        tag_grid.setColumnStretch(1, 1)

        labels = [("TITULO", "in_titulo"), ("ARTISTA", "in_artista"),
                  ("ALBUM", "in_album"), ("GENERO", "in_genero"),
                  ("ANO", "in_ano"), ("PISTA", "in_pista"),
                  ("BPM", "in_bpm"), ("COMENTARIO", "in_comentario")]
        for row, (texto, attr) in enumerate(labels):
            lbl = QLabel(texto)
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl.setStyleSheet(_css_ser)
            tag_grid.addWidget(lbl, row, 0)
            entry = QLineEdit()
            entry.setStyleSheet(_css_entry)
            setattr(self, attr, entry)
            tag_grid.addWidget(entry, row, 1)

        meta_row.addLayout(tag_grid, 1)

        # ── Columna portada ──
        port_col = QVBoxLayout()
        port_col.setSpacing(8)

        lbl_p = QLabel("PORTADA")
        lbl_p.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_p.setStyleSheet(_css_ser)
        port_col.addWidget(lbl_p)

        self._visor_portada = QLabel()
        self._visor_portada.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._visor_portada.setMinimumSize(120, 120)
        self._visor_portada.setStyleSheet("background: #0a1410; border: 1px solid #1a1d20;")
        scr_port = MonochromeScreen(scanlines=True, titulo="COVER")
        scr_port.setWidget(self._visor_portada)
        port_col.addWidget(scr_port, 1)

        btn_port = PlasticLedButton("SELECCIONAR", led_color="#FFAA44", size="small")
        btn_port.clicked.connect(lambda: self._seleccionar_portada())
        port_col.addWidget(btn_port)

        meta_row.addLayout(port_col)

        ly.addWidget(mod_meta)

        # ══════════════════════════════════════════════════════
        #  MODULO EXPORTAR
        # ══════════════════════════════════════════════════════
        mod_exp = RackGroupBox("EXPORTAR")
        e_ly = QVBoxLayout(mod_exp)
        e_ly.setContentsMargins(10, 10, 10, 10)
        e_ly.setSpacing(10)

        self.lbl_estado_dist = QLabel("Configura los metadatos y exporta")
        self.lbl_estado_dist.setStyleSheet(_css_info)
        e_ly.addWidget(self.lbl_estado_dist)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        formatos = [("WAV", "#44FF44"), ("FLAC", "#44CCAA"), ("MP3", "#44AAAA")]
        for texto, color in formatos:
            b = PlasticLedButton(f"EXPORTAR {texto}", led_color=color, size="large")
            b.clicked.connect(lambda checked, f=texto: self._exportar_con_dialogo(f))
            btns.addWidget(b)
        e_ly.addLayout(btns)
        ly.addWidget(mod_exp)

    cls.init_distribucion_ui = init_distribucion_ui

    def _seleccionar_portada(self):
        ruta = QFileDialog.getOpenFileName(self, "Portada", "", "Imagenes (*.jpg *.jpeg *.png)")[0]
        if not ruta:
            return
        self._ruta_portada = ruta
        if hasattr(self, '_visor_portada'):
            pix = QPixmap(ruta)
            if not pix.isNull():
                scaled = pix.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
                self._visor_portada.setPixmap(scaled)
            else:
                self._visor_portada.setText(os.path.basename(ruta))

    cls._seleccionar_portada = _seleccionar_portada

    def _exportar_con_dialogo(self, fmt):
        if self.audio_actual is None:
            QMessageBox.warning(self, "EXPORTAR", "Carga un audio primero.")
            return
        nombre = getattr(self, 'in_titulo', None)
        sug = (nombre.text().strip() or "sesion") if nombre else "sesion"
        if fmt == "WAV":
            ext, filtro = ".wav", "WAV (*.wav)"
        elif fmt == "FLAC":
            ext, filtro = ".flac", "FLAC (*.flac)"
        else:
            ext, filtro = ".mp3", "MP3 (*.mp3)"

        # Carpeta por defecto desde Config
        carpeta = getattr(self, '_cfg_output_folder', '') or ""
        if carpeta:
            ruta_def = os.path.join(carpeta, sug + ext)
        else:
            ruta_def = sug + ext

        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar", ruta_def, filtro)
        if ruta:
            self._exportar_audio(ruta, fmt)

    cls._exportar_con_dialogo = _exportar_con_dialogo
