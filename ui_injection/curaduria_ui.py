# curaduria_ui.py - Modulo de inyeccion de UI de Curaduria
# Sigue el patron de taller_ui.py: inyecta init_curaduria_ui(cls)

import os
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from utils.ufulu_style import MonochromeScreen, CrtTableDelegate
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_console_css, get_serigraphy_css
from ui.lateral_panel import RackGroupBox
from core.genre_definitions import ESTILOS_UFULU
from utils.ufulu_style import CUE_COLORS


# ===================================================================
# PerillaKnob: perilla de 2 posiciones con spritesheet
# ===================================================================
class _PerillaKnob(QWidget):
    valueChanged = pyqtSignal(int)
    _PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "perilla.png")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._valor = 0
        self._frames = []
        self._cargar_sprites()
        self._apply_scale()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = max(32, scale.size_px(3.5, 'min'))
        except ImportError:
            s = 48
        self.setFixedSize(s, s)

    def _cargar_sprites(self):
        pix = QPixmap(self._PATH)
        if pix.isNull():
            return
        fh = pix.height() // 2
        fw = pix.width()
        self._frames = [pix.copy(0, 0, fw, fh), pix.copy(0, fh, fw, fh)]

    def setValor(self, v):
        v = 0 if v <= 0 else 1
        if v != self._valor:
            self._valor = v
            self.valueChanged.emit(v)
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setValor(1 - self._valor)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.setValor(0)
        elif delta < 0:
            self.setValor(1)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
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


# ===================================================================
# Chasis con textura metalica
# ===================================================================
class ChasisCuraduria(QWidget):
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


def inject_curaduria_ui(cls):
    """Inyecta init_curaduria_ui en la clase MainApp."""

    def init_curaduria_ui(self):
        self._scroll_cur = QScrollArea()
        self._scroll_cur.setWidgetResizable(True)
        self._scroll_cur.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content_cur = ChasisCuraduria()
        self._scroll_cur.setWidget(scroll_content_cur)
        ly = QVBoxLayout(scroll_content_cur)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)

        ly_main = QVBoxLayout(self.tab_cur)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_cur)

        _estilo_grp = """
            QFrame {
                border: 1px solid #141414;
                border-radius: 2px;
                background: transparent;
            }
        """

        # ===================================================================
        # MODULO 1: PERFILES DE SESION
        # ===================================================================
        self._mod_perfiles = RackGroupBox("PERFILES DE SESION")
        mod1_ly = QVBoxLayout(self._mod_perfiles)
        mod1_ly.setContentsMargins(10, 8, 10, 8)
        mod1_ly.setSpacing(8)

        perf_ly = QHBoxLayout()
        perf_ly.setSpacing(6)
        self.botones_perfil = []
        for i in range(1, 5):
            btn = PlasticLedButton(f"PERFIL {i}", led_color=CUE_COLORS[i % 8], size="small")
            from utils.scale_manager import scale
            btn.setFixedHeight(max(28, scale.size_px(3.0, 'h')))
            btn.setToolTip(f"Cargar perfil de sesión {i}")
            btn.setStyleSheet(btn.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
            btn.clicked.connect(lambda chk, n=i: self._cargar_perfil(n))
            perf_ly.addWidget(btn)
            self.botones_perfil.append(btn)
        # Reajustar altura al redimensionar
        def _ajustar_perfiles():
            for btn in self.botones_perfil:
                btn.setFixedHeight(max(28, scale.size_px(3.0, 'h')))
        scale.scale_changed.connect(_ajustar_perfiles)
        mod1_ly.addLayout(perf_ly)

        ly.addWidget(self._mod_perfiles)

        # ===================================================================
        self._mod_generador = RackGroupBox("GENERADOR DE PLAN DE VUELO")
        mod2_ly = QHBoxLayout(self._mod_generador)
        mod2_ly.setContentsMargins(10, 8, 10, 8)
        mod2_ly.setSpacing(0)

        def _sp():
            mod2_ly.addStretch(1)

        _sp()
        # ---- Perilla DURACION ----
        grp_dur = QFrame()
        grp_dur.setStyleSheet(_estilo_grp)
        dur_ly = QVBoxLayout(grp_dur)
        dur_ly.setContentsMargins(6, 3, 6, 3)
        dur_ly.setSpacing(1)
        lbl_dur_t = QLabel("60")
        lbl_dur_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_dur_t.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css('6px')}")
        dur_ly.addWidget(lbl_dur_t)
        self._per_dur = _PerillaKnob()
        self._per_dur.setToolTip("Duración del plan: 60 min / 120 min")
        dur_ly.addWidget(self._per_dur, 0, Qt.AlignmentFlag.AlignCenter)
        lbl_dur_b = QLabel("120")
        lbl_dur_b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_dur_b.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css('6px')}")
        dur_ly.addWidget(lbl_dur_b)
        _sp()
        mod2_ly.addWidget(grp_dur)

        _sp()
        # ---- Perilla DENSIDAD ----
        grp_den = QFrame()
        grp_den.setStyleSheet(_estilo_grp)
        den_ly = QVBoxLayout(grp_den)
        den_ly.setContentsMargins(6, 3, 6, 3)
        den_ly.setSpacing(1)
        lbl_den_t = QLabel("NORMAL")
        lbl_den_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_den_t.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css('6px')}")
        den_ly.addWidget(lbl_den_t)
        self._per_den = _PerillaKnob()
        self._per_den.setToolTip("Densidad de mezcla: Normal / Alta")
        den_ly.addWidget(self._per_den, 0, Qt.AlignmentFlag.AlignCenter)
        lbl_den_b = QLabel("ALTA")
        lbl_den_b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_den_b.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css('6px')}")
        den_ly.addWidget(lbl_den_b)
        _sp()
        mod2_ly.addWidget(grp_den)

        _sp()
        # ---- Boton GENERAR ----
        self.btn_gen = PlasticLedButton("GENERAR", led_color="#44FF44", size="small")
        self.btn_gen.setToolTip("Generar plan de vuelo con los parámetros actuales")
        self.btn_gen.setStyleSheet(self.btn_gen.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_gen.clicked.connect(self.run_curaduria_feedback)
        _sp()
        mod2_ly.addWidget(self.btn_gen)

        _sp()
        # ---- Boton EXPORTAR ----
        self.btn_exp_plan = PlasticLedButton("EXPORTAR", led_color="#44AAAA", size="small")
        self.btn_exp_plan.setToolTip("Exportar plan de vuelo a archivo de texto")
        self.btn_exp_plan.setStyleSheet(self.btn_exp_plan.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        self.btn_exp_plan.clicked.connect(self._exportar_plan_txt)
        _sp()
        mod2_ly.addWidget(self.btn_exp_plan)

        _sp()
        # ---- Boton SEMILLA ----
        self.chk_semilla = PlasticLedButton("SEMILLA", led_color="#FFAA44", size="small")
        self.chk_semilla.setCheckable(True)
        self.chk_semilla.setToolTip("Activar modo semilla: el plan parte de un tema seleccionado")
        self.chk_semilla.setStyleSheet(self.chk_semilla.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        _sp()
        mod2_ly.addWidget(self.chk_semilla)

        _sp()
        # ---- Display del tema semilla ----
        self._lbl_semilla = QLabel("SIN SEMILLA")
        self._lbl_semilla.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_semilla.setMinimumWidth(160)
        self._lbl_semilla.setToolTip("Tema semilla seleccionado para el plan de vuelo")
        self._lbl_semilla.setStyleSheet(f"""
            QLabel {{
                background: #0a1410; color: #3dff7a;
                border: 1px solid #1a1d20; border-radius: 2px;
                padding: 4px 8px; {get_console_css('9px')} font-weight:bold;
            }}
            QToolTip {{
                background: #FFFFFF;
                background-image: none;
                color: #000000;
                border: 1px solid #CCC;
                border-radius: 4px;
                padding: 3px 6px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
            }}
        """)
        _sp()
        mod2_ly.addWidget(self._lbl_semilla)

        _sp()
        ly.addWidget(self._mod_generador)
        # ---- Blink timer para semilla activa ----
        self._blink_semilla = False
        self._timer_semilla = QTimer(self)
        self._timer_semilla.timeout.connect(self._toggle_blink_semilla)
        self._timer_semilla.start(600)
        self.chk_semilla.toggled.connect(self._on_semilla_toggled)

        # ===================================================================
        # Widgets ocultos para compatibilidad
        # ===================================================================
        self.cb_luz = QComboBox()
        self.cb_luz.addItems(["AMBOS", "DIA", "NOCHE"])
        self.cb_luz.setCurrentText("DIA")
        self.cb_luz.setVisible(False)
        ly.addWidget(self.cb_luz)

        self.cb_mom = QComboBox()
        self.cb_mom.addItems(["WARM-UP (APERTURA)", "PEAK (CENIT)", "CLOSING (CIERRE)"])
        self.cb_mom.setCurrentText("WARM-UP (APERTURA)")
        self.cb_mom.setVisible(False)
        ly.addWidget(self.cb_mom)

        self.cb_estilo_cur = QComboBox()
        self.cb_estilo_cur.addItems(["TODOS"] + ESTILOS_UFULU)
        self.cb_estilo_cur.setCurrentText("TODOS")
        self.cb_estilo_cur.setVisible(False)
        ly.addWidget(self.cb_estilo_cur)

        self.cb_den = QComboBox()
        self.cb_den.addItems(["NORMAL", "RAPIDA", "LARGA"])
        self.cb_den.setVisible(False)
        ly.addWidget(self.cb_den)

        self.in_dur = QLineEdit("60")
        self.in_dur.setVisible(False)
        ly.addWidget(self.in_dur)

        # ===================================================================
        # MODULO 3: PLAN DE VUELO
        # ===================================================================
        self._mod_plan = RackGroupBox("PLAN DE VUELO")
        mod3_ly = QVBoxLayout(self._mod_plan)
        mod3_ly.setContentsMargins(4, 4, 4, 4)
        mod3_ly.setSpacing(4)

        self.tabla_cur = QTableWidget(0, 5)
        self.tabla_cur.setHorizontalHeaderLabels([
            "INICIO", "ACTO", "TRACK", "BPM / KEY", "MOTIVO TECNICO"
        ])
        self.tabla_cur.setSortingEnabled(False)
        self.tabla_cur.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_cur.doubleClicked.connect(self._cur_doble_click_tema)
        self.tabla_cur.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla_cur.customContextMenuRequested.connect(self._cur_menu_contextual)

        self.tabla_cur.setItemDelegate(CrtTableDelegate(self.tabla_cur))
        self.tabla_cur.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.tabla_cur.setAutoFillBackground(False)
        self.tabla_cur.setShowGrid(False)
        self.tabla_cur.verticalHeader().setDefaultSectionSize(max(16, scale.size_px(1.8, 'h')))
        self.tabla_cur.verticalHeader().hide()

        def _ajustar_filas_cur():
            self.tabla_cur.verticalHeader().setDefaultSectionSize(max(16, scale.size_px(1.8, 'h')))
        scale.scale_changed.connect(_ajustar_filas_cur)

        hdr = self.tabla_cur.horizontalHeader()
        hdr.setDefaultSectionSize(max(50, scale.size_px(5.5, 'w')))
        hdr.setHighlightSections(False)
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        _ccss8 = get_console_css('8px')
        hdr.setStyleSheet(f"""
            QHeaderView::section {{
                background: transparent;
                color: #a0f0a0;
                {_ccss8}
                font-weight: bold;
                border: none;
                border-right: 1px solid #1a3a1a;
                border-bottom: 1px solid #2a5a2a;
                padding: 2px 4px;
            }}
            QHeaderView::section:hover {{
                background: rgba(20, 48, 20, 80);
            }}
        """)

        self.tabla_cur.setStyleSheet("""
            QTableWidget {
                background: transparent;
                border: none;
                outline: none;
            }
            QTableWidget::item {
                background: transparent;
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

        self._screen_cur = MonochromeScreen(scanlines=True, titulo="VUELO")
        self._screen_cur.setWidget(self.tabla_cur)
        self._screen_cur.setToolTip("Doble clic: cargar tema en el Taller y Reproductor")
        self._screen_cur.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        mod3_ly.addWidget(self._screen_cur)

        ly.addWidget(self._mod_plan)

        # Sincronizar widgets ocultos con las perillas
        self._per_dur.valueChanged.connect(
            lambda v: self.in_dur.setText("60" if v == 0 else "120")
        )
        self._per_den.valueChanged.connect(
            lambda v: self.cb_den.setCurrentText("NORMAL" if v == 0 else "ALTA")
        )
        self.in_dur.setText("60")
        self.cb_den.setCurrentText("NORMAL")

        # Inicializar display de semilla
        self._actualizar_display_semilla()

    # ===================================================================
    # Metodos de soporte (se inyectan tambien)
    # ===================================================================

    def _toggle_blink_semilla(self):
        """Parpadeo del display y boton semilla cuando esta activo."""
        if not hasattr(self, 'chk_semilla') or not self.chk_semilla.isChecked():
            self._lbl_semilla.setStyleSheet(f"""
                QLabel {{
                    background: #0a1410; color: #3dff7a;
                    border: 1px solid #1a1d20; border-radius: 2px;
                    padding: 4px 8px; {get_console_css('9px')} font-weight:bold;
                }}
            """)
            return
        self._blink_semilla = not self._blink_semilla
        if self._blink_semilla:
            self._lbl_semilla.setStyleSheet(f"""
                QLabel {{
                    background: #0a1410; color: #0a3a1a;
                    border: 1px solid #3dff7a; border-radius: 2px;
                    padding: 4px 8px; {get_console_css('9px')} font-weight:bold;
                }}
            """)
        else:
            self._lbl_semilla.setStyleSheet(f"""
                QLabel {{
                    background: #0a1410; color: #3dff7a;
                    border: 1px solid #1a1d20; border-radius: 2px;
                    padding: 4px 8px; {get_console_css('9px')} font-weight:bold;
                }}
            """)

    def _on_semilla_toggled(self, checked):
        """Actualiza el display del tema semilla al activar/desactivar."""
        self._actualizar_display_semilla()

    def _actualizar_display_semilla(self):
        """Muestra el nombre del tema cargado como semilla."""
        try:
            if hasattr(self, 'chk_semilla') and self.chk_semilla.isChecked():
                if hasattr(self, 'current_codigo_uf') and self.current_codigo_uf:
                    nombre = self.current_codigo_uf
                    if hasattr(self, 'cache_metadatos') and self.current_codigo_uf in self.cache_metadatos:
                        nombre = self.cache_metadatos[self.current_codigo_uf].get("nombre", self.current_codigo_uf)
                    self._lbl_semilla.setText(nombre[:22])
                    return
                if hasattr(self, 'current_path') and self.current_path:
                    self._lbl_semilla.setText(os.path.basename(self.current_path)[:22])
                    return
            self._lbl_semilla.setText("SIN SEMILLA")
        except:
            self._lbl_semilla.setText("SIN SEMILLA")

    cls.init_curaduria_ui = init_curaduria_ui
    cls._toggle_blink_semilla = _toggle_blink_semilla
    cls._on_semilla_toggled = _on_semilla_toggled
    cls._actualizar_display_semilla = _actualizar_display_semilla