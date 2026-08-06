#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
maleta_pest.py - Mixin para la pestana "Mi Maleta" con estilo CRT monocromo.
"""
import os
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from utils.ufulu_style import MonochromeScreen, CrtTableDelegate
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_console_font, get_console_css, get_serigraphy_css
from ui.lateral_panel import RackGroupBox


class ChasisMaleta(QWidget):
    """Widget con textura metálica para el fondo de la Maleta."""
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


class _CrtMarquee(QWidget):
    """Display tipo panel insertado en metal con texto rodante.
    Sin fondo propio — deja ver la textura metalica del RackGroupBox.
    Simula un hueco rebajado con sombra interior (inset)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._texto = ""
        self._offset = 0
        self._font = get_console_font(9, bold=True)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._avanzar)
        self._timer.start(25)
        # Fondo transparente para que se vea la textura metalica
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAutoFillBackground(False)

    def setTexto(self, texto):
        self._texto = texto
        self._offset = 0
        self.update()

    def _avanzar(self):
        self._offset -= 2
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if w < 4 or h < 4:
            p.end()
            return

        # Sombra interior (inset) para que parezca un hueco en el metal
        # Linea oscura arriba/izquierda
        p.setPen(QPen(QColor(10, 10, 10, 160), 1))
        p.drawLine(0, 0, w - 1, 0)            # top
        p.drawLine(0, 0, 0, h - 1)            # left
        # Linea clara abajo/derecha (reflejo del borde del hueco)
        p.setPen(QPen(QColor(80, 85, 75, 100), 1))
        p.drawLine(0, h - 1, w - 1, h - 1)    # bottom
        p.drawLine(w - 1, 0, w - 1, h - 1)    # right

        # Texto ticker (con padding de 4px para no tocar bordes)
        if not self._texto:
            p.end()
            return

        p.setFont(self._font)
        p.setPen(QColor("#00ff41"))

        fm = p.fontMetrics()
        ancho_texto = fm.horizontalAdvance(self._texto)
        if ancho_texto < 1:
            p.end()
            return

        gap = 40
        ciclo = ancho_texto + gap

        if self._offset < -ciclo:
            self._offset += ciclo

        x = self._offset % ciclo
        if x > 0:
            x -= ciclo

        # Area de dibujo con padding 4px
        pad = 4
        while x < w - pad:
            if x + ancho_texto > pad:
                p.drawText(int(x), int(0), int(ancho_texto), int(h),
                           Qt.AlignmentFlag.AlignVCenter, self._texto)
            x += ciclo

        p.end()


class MaletaPestMixin:
    """Mixin que implementa init_maleta_ui, refrescar_maleta_tabla, filtrar_maleta."""

    def init_maleta_ui(self):
        self._scroll_maleta = QScrollArea()
        self._scroll_maleta.setWidgetResizable(True)
        self._scroll_maleta.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content_maleta = ChasisMaleta()
        self._scroll_maleta.setWidget(scroll_content_maleta)
        ly = QVBoxLayout(scroll_content_maleta)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)

        ly_main = QVBoxLayout(self.tab_maleta)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_maleta)

        # Estilos para sub-grupos dentro de los modulos
        _estilo_grupo = """
            QFrame {
                border: 1px solid #141414;
                border-radius: 2px;
                background: transparent;
            }
        """
        _estilo_titulo = f"""
            QLabel {{
                font-weight: bold;
                color: #0F0F0F;
                background: transparent;
                padding: 0px;
                {get_serigraphy_css("8px")}
            }}
        """

        # ===================================================================
        # MODULO 1: BUSQUEDA
        # ===================================================================
        self._mod_busqueda = RackGroupBox("BUSQUEDA")
        mod1_ly = QVBoxLayout(self._mod_busqueda)
        mod1_ly.setContentsMargins(10, 8, 10, 8)

        # Pantalla monocromo para la consola de busqueda
        self._screen_busqueda = MonochromeScreen(scanlines=True, titulo="BUS")

        search_w = QWidget()
        search_w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        search_w.setAutoFillBackground(False)
        search_ly = QHBoxLayout(search_w)
        search_ly.setContentsMargins(4, 2, 4, 2)
        search_ly.setSpacing(8)

        prompt_lbl = QLabel(">")
        prompt_lbl.setStyleSheet(f"color: #00ff41; {get_console_css('13px')} font-weight: bold; background: transparent;")
        prompt_lbl.setFixedWidth(12)

        self.in_busq = QLineEdit()
        self.in_busq.setObjectName("buscadorMaleta")
        self.in_busq.setPlaceholderText("_")
        self.in_busq.setToolTip("Escribe para filtrar por nombre, estilo, función o código UF")
        self.in_busq.textChanged.connect(self.filtrar_maleta)
        _ccss = get_console_css('12px')
        self.in_busq.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                color: #00ff41;
                {_ccss}
                font-weight: bold;
                border: none;
                padding: 4px 2px;
                letter-spacing: 1px;
                selection-background-color: #163016;
                selection-color: #a0ffa0;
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

        self._blink_visible = True
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._toggle_blink)
        self._blink_timer.start(530)

        search_ly.addWidget(prompt_lbl)
        search_ly.addWidget(self.in_busq, 1)

        search_ly.addSpacing(10)

        self._screen_busqueda.setWidget(search_w)
        mod1_ly.addWidget(self._screen_busqueda)
        ly.addWidget(self._mod_busqueda)

                                                # ===================================================================
        # MODULO 2: FILTROS Y ANALISIS (izquierda) + GRUPO DERECHO (vacío)
        # ===================================================================
        mod2_wrapper = QWidget()
        mod2_wrapper.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        mod2_wrapper.setStyleSheet("background: transparent;")
        mod2_wrapper_ly = QHBoxLayout(mod2_wrapper)
        mod2_wrapper_ly.setContentsMargins(0, 0, 0, 0)
        mod2_wrapper_ly.setSpacing(15)

        self._mod_botones = RackGroupBox("FILTROS Y ANALISIS")
        mod2_ly = QHBoxLayout(self._mod_botones)
        mod2_ly.setContentsMargins(10, 8, 10, 8)
        mod2_ly.setSpacing(15)

        # ---- GRUPO FILTROS ----
        grp_filtros = QFrame()
        grp_filtros.setStyleSheet(_estilo_grupo)
        gf_ly = QVBoxLayout(grp_filtros)
        gf_ly.setContentsMargins(6, 2, 6, 6)
        gf_ly.setSpacing(4)
        lbl_f = QLabel("FILTROS")
        lbl_f.setStyleSheet(_estilo_titulo)
        lbl_f.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gf_ly.addWidget(lbl_f)
        gf_btns = QHBoxLayout()
        gf_btns.setSpacing(4)

        self.chk_top10 = PlasticLedButton("Top 10", led_color="#44FF44", size="xsmall")
        self.chk_top10.setCheckable(True)
        self.chk_top10.setToolTip("Mostrar solo los 10 temas con mayor energía")
        self.chk_top10.clicked.connect(lambda: self.refrescar_maleta_tabla())
        gf_btns.addWidget(self.chk_top10)
        self.chk_outliers = PlasticLedButton("Outliers", led_color="#FFAA44", size="xsmall")
        self.chk_outliers.setCheckable(True)
        self.chk_outliers.setToolTip("Mostrar solo temas con valores atípicos (outliers)")
        self.chk_outliers.clicked.connect(lambda: self.refrescar_maleta_tabla())
        gf_btns.addWidget(self.chk_outliers)
        self.btn_revisar = PlasticLedButton("Revisar", led_color="#FF4444", size="xsmall")
        self.btn_revisar.setCheckable(True)
        self.btn_revisar.setToolTip("Mostrar solo temas marcados como REVISAR")
        self.btn_revisar.clicked.connect(lambda: self.refrescar_maleta_tabla())
        gf_btns.addWidget(self.btn_revisar)
        gf_ly.addLayout(gf_btns)
        mod2_ly.addWidget(grp_filtros)

        # ---- GRUPO ANALISIS ----
        grp_analisis = QFrame()
        grp_analisis.setStyleSheet(_estilo_grupo)
        ga_ly = QVBoxLayout(grp_analisis)
        ga_ly.setContentsMargins(6, 2, 6, 6)
        ga_ly.setSpacing(4)
        lbl_a = QLabel("ANALISIS")
        lbl_a.setStyleSheet(_estilo_titulo)
        lbl_a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ga_ly.addWidget(lbl_a)
        ga_btns = QHBoxLayout()
        ga_btns.setSpacing(4)

        self.btn_afc = PlasticLedButton("AFC", led_color="#44FF44", size="xsmall")
        self.btn_afc.setToolTip("Análisis Forense Completo")
        self.btn_afc.clicked.connect(self._analisis_forense_completo)
        ga_btns.addWidget(self.btn_afc)
        self.btn_aem = PlasticLedButton("AEM", led_color="#4488FF", size="xsmall")
        self.btn_aem.setToolTip("Análisis Espectral Multicapa")
        self.btn_aem.clicked.connect(self._analisis_aem_completo)
        ga_btns.addWidget(self.btn_aem)
        self.btn_afl = PlasticLedButton("AFL", led_color="#FFAA44", size="xsmall")
        self.btn_afl.setToolTip("Análisis de Función Literaria")
        self.btn_afl.clicked.connect(self._analisis_funcion_literaria)
        ga_btns.addWidget(self.btn_afl)
        ga_ly.addLayout(ga_btns)
        mod2_ly.addWidget(grp_analisis)

        # ---- GRUPO GESTION ----
        grp_gestion = QFrame()
        grp_gestion.setStyleSheet(_estilo_grupo)
        gg_ly = QVBoxLayout(grp_gestion)
        gg_ly.setContentsMargins(6, 2, 6, 6)
        gg_ly.setSpacing(4)
        lbl_g = QLabel("GESTION")
        lbl_g.setStyleSheet(_estilo_titulo)
        lbl_g.setAlignment(Qt.AlignmentFlag.AlignCenter)
        gg_ly.addWidget(lbl_g)
        gg_btns = QHBoxLayout()
        gg_btns.setSpacing(4)

        self.btn_inject_tags = PlasticLedButton("BD>Tags", led_color="#FF44FF", size="xsmall")
        self.btn_inject_tags.setToolTip("Inyectar datos de la base de datos en los tags ID3 de los archivos")
        self.btn_inject_tags.clicked.connect(self._inyectar_bd_a_tags)
        gg_btns.addWidget(self.btn_inject_tags)
        self.btn_reorg_coleccion = PlasticLedButton("REORG", led_color="#FFFF44", size="xsmall")
        self.btn_reorg_coleccion.setToolTip("Reorganizar archivos en carpetas por estilo UFULU")
        self.btn_reorg_coleccion.clicked.connect(lambda: self._organizar_por_estilo(usar_toda_coleccion=True))
        gg_btns.addWidget(self.btn_reorg_coleccion)
        gg_ly.addLayout(gg_btns)
        mod2_ly.addWidget(grp_gestion)

        mod2_wrapper_ly.addWidget(self._mod_botones)

        # ---- GRUPO DERECHO: ESTADISTICAS (ticker continuo CRT) ----
        self._mod_derecho = RackGroupBox("ESTADISTICAS")
        ly_est = QVBoxLayout(self._mod_derecho)
        ly_est.setContentsMargins(4, 4, 4, 4)
        ly_est.setSpacing(4)

        self._ticker_est = _CrtMarquee()
        from utils.scale_manager import scale
        self._ticker_est.setFixedHeight(max(20, scale.size_px(2.5, 'h')))
        # Reajustar al redimensionar
        def _ajustar_ticker():
            self._ticker_est.setFixedHeight(max(20, scale.size_px(2.5, 'h')))
        scale.scale_changed.connect(_ajustar_ticker)
        # Envolver en pantalla CRT monocromo verde
        self._screen_est = MonochromeScreen(scanlines=True, titulo="STATS")
        self._screen_est.setWidget(self._ticker_est)
        ly_est.addWidget(self._screen_est)

        # Calcular stats tras 600ms
        QTimer.singleShot(600, self._calcular_ticker)

        mod2_wrapper_ly.addWidget(self._mod_derecho, 1)

        ly.addWidget(mod2_wrapper)

                # ===================================================================
        # MODULO 3: COLECCION (tabla con todas las columnas)
        # ===================================================================
        self._mod_tabla = RackGroupBox("COLECCION")
        mod3_ly = QVBoxLayout(self._mod_tabla)
        mod3_ly.setContentsMargins(4, 4, 4, 4)
        mod3_ly.setSpacing(4)

        # Cabecera con contador
        hdr_tabla = QHBoxLayout()
        hdr_tabla.setContentsMargins(4, 0, 4, 0)
        lbl_t = QLabel("CATALOGO")
        lbl_t.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css('8px')}")
        hdr_tabla.addWidget(lbl_t)
        hdr_tabla.addStretch()
        self.lbl_count_maleta = QLabel("--")
        self.lbl_count_maleta.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css('9px')} font-weight:bold; QToolTip {{ background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }}")
        self.lbl_count_maleta.setToolTip("Total de temas en la colección")
        hdr_tabla.addWidget(self.lbl_count_maleta)
        mod3_ly.addLayout(hdr_tabla)

        self.tabla_maleta = QTableWidget(0, 9)
        self.tabla_maleta.setHorizontalHeaderLabels([
            "TEMA", "BPM", "FUNCION", "ILUMINACION", "ESTILO",
            "ENERGIA", "KEY", "CONFIANZA", "UF"
        ])
        self.tabla_maleta.setSortingEnabled(True)
        self.tabla_maleta.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_maleta.doubleClicked.connect(self.cargar_desde_maleta_al_taller)
        self.tabla_maleta.doubleClicked.connect(self._maleta_reproductor)

        self.tabla_maleta.setItemDelegate(CrtTableDelegate(self.tabla_maleta))
        self.tabla_maleta.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.tabla_maleta.setAutoFillBackground(False)
        self.tabla_maleta.setShowGrid(False)
        self.tabla_maleta.verticalHeader().setDefaultSectionSize(max(16, scale.size_px(1.8, 'h')))
        self.tabla_maleta.verticalHeader().hide()

        def _ajustar_filas_tabla():
            self.tabla_maleta.verticalHeader().setDefaultSectionSize(max(16, scale.size_px(1.8, 'h')))
        scale.scale_changed.connect(_ajustar_filas_tabla)

        hdr = self.tabla_maleta.horizontalHeader()
        hdr.setDefaultSectionSize(max(50, scale.size_px(5.5, 'w')))
        hdr.setHighlightSections(False)
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)   # TEMA
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)   # ESTILO
        hdr.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)   # UF
        _ccss9b = get_console_css('8px')
        hdr.setStyleSheet(f"""
            QHeaderView::section {{
                background: transparent;
                color: #a0f0a0;
                {_ccss9b}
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

        self.tabla_maleta.setStyleSheet("""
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

        self._screen_maleta = MonochromeScreen(scanlines=True, titulo="MAL")
        self._screen_maleta.setWidget(self.tabla_maleta)
        self._screen_maleta.setToolTip("Doble clic: cargar tema en el Taller y en el Reproductor")
        self._screen_maleta.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        mod3_ly.addWidget(self._screen_maleta)
        ly.addWidget(self._mod_tabla)

                # ===================================================================
    # BLINK: cursor parpadeante en el campo de busqueda
    # ===================================================================
    def _toggle_blink(self):
        """Alterna el placeholder entre '_' y ' ' para simular cursor parpadeante."""
        self._blink_visible = not self._blink_visible
        if not self.in_busq.text():
            self.in_busq.setPlaceholderText("_" if self._blink_visible else " ")

            # ===================================================================
    # REPRODUCTOR DESDE MALETA
    # ===================================================================
    def _maleta_reproductor(self, index):
        try:
            item = self.tabla_maleta.item(index.row(), 8)
            if not item:
                return
            codigo_uf = item.text().strip()
            if not codigo_uf or not codigo_uf.startswith("UF-"):
                return

            import core.tag_manager as tm
            for raiz, dirs, archs in os.walk(self.carpeta_raiz):
                for a in archs:
                    if a.lower().endswith(('.mp3', '.flac', '.wav')):
                        path_candidato = os.path.join(raiz, a)
                        try:
                            tags_candidato = tm.leer_tags_completos(path_candidato)
                            if len(tags_candidato) > 5 and str(tags_candidato[5]) == codigo_uf:
                                self.reproductor.cargar_tema(path_candidato)
                                return
                        except:
                            pass
        except Exception as e:
            print(f"[MALETA] Error cargando: {e}")

    # ===================================================================
    # REFRESCAR TABLA
    # ===================================================================
    def refrescar_maleta_tabla(self):
        try:
            if self._cache_cargado and self.cache_metadatos:
                items = list(self.cache_metadatos.values())
            else:
                items_raw = self.db.get_inventory_existentes()
                items = []
                for p in items_raw:
                    if len(p) >= 9:
                        items.append({
                                    "nombre": str(p[0]), "bpm": str(p[1]),
                                    "funcion": str(p[2]), "iluminacion": str(p[3]),
                                    "estilo": str(p[4]), "energia": str(p[5]),
                                    "key_camelot": str(p[6]) if len(p) > 6 else "-",
                                    "confidence": str(p[7]) if len(p) > 7 else "",
                                    "codigo_uf": str(p[8]),
                                })
                        if not items:
                            self.tabla_maleta.setRowCount(0)
                            self.lbl_count_maleta.setText("0 TEMAS")
                            return

            self.tabla_maleta.setSortingEnabled(False)
            self.tabla_maleta.blockSignals(True)
            self.tabla_maleta.setRowCount(0)
            self.tabla_maleta.clearContents()
            self.tabla_maleta.setRowCount(len(items))

            for fila, pista in enumerate(items):
                nombre = pista.get("nombre", "")
                bpm = pista.get("bpm", "")
                funcion = pista.get("funcion", "")
                iluminacion = pista.get("iluminacion", "")
                estilo = pista.get("estilo", "")
                energia = pista.get("energia", "")
                key_cam = pista.get("key_camelot", "-")
                confianza = pista.get("confidence", "")
                Numero_ufulu = pista.get("codigo_uf", "")
                valores = [
                    str(nombre), str(bpm),
                    str(funcion).replace("-", chr(8212)),
                    str(iluminacion),
                    str(estilo),
                    str(energia), str(key_cam), str(confianza),
                    str(Numero_ufulu)
                ]
                for col, texto in enumerate(valores):
                    item = QTableWidgetItem(texto)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.tabla_maleta.setItem(fila, col, item)

            # Filtros combinados
            from core.genre_definitions import ESTILOS_UFULU
            if self.chk_top10.isChecked() or self.chk_outliers.isChecked() or self.btn_revisar.isChecked():
                estilo_a_filas = {}
                for fila, pista in enumerate(items):
                    est = str(pista.get("estilo", ""))
                    estilo_a_filas.setdefault(est, []).append(fila)
                filas_visibles = set()
                if self.chk_top10.isChecked():
                    for estilo in ESTILOS_UFULU:
                        if estilo in estilo_a_filas:
                            filas_visibles.update(estilo_a_filas[estilo][:10])
                if self.chk_outliers.isChecked():
                    for estilo, filas in estilo_a_filas.items():
                        if estilo.upper() == "REVISAR":
                            filas_visibles.update(filas)
                if self.btn_revisar.isChecked():
                    for fila, pista in enumerate(items):
                        est = str(pista.get("estilo", "")).strip()
                        if not est or est.upper() in ("", "REVISAR", "DESCONOCIDO", "UNKNOWN", "*", "GENERO DESCONOCIDO"):
                            filas_visibles.add(fila)
                        elif est not in ESTILOS_UFULU:
                            filas_visibles.add(fila)
                for fila in range(self.tabla_maleta.rowCount()):
                    self.tabla_maleta.setRowHidden(fila, fila not in filas_visibles)
                visibles = sum(1 for f in range(self.tabla_maleta.rowCount()) if not self.tabla_maleta.isRowHidden(f))
                self.lbl_count_maleta.setText(f"{visibles}/{len(items)} TEMAS")
            else:
                for i in range(self.tabla_maleta.rowCount()):
                    self.tabla_maleta.setRowHidden(i, False)
                self.lbl_count_maleta.setText(f"{len(items)} TEMAS")

            self.tabla_maleta.resizeColumnsToContents()
            # Ajustar columnas stretch al ancho disponible
            total_w = self.tabla_maleta.viewport().width()
            used = sum(self.tabla_maleta.columnWidth(c) for c in range(self.tabla_maleta.columnCount()))
            if total_w > used:
                extra = (total_w - used) // 3
                for c in [0, 4, 8]:
                    self.tabla_maleta.setColumnWidth(c, self.tabla_maleta.columnWidth(c) + extra)

        except Exception as e:
            print(f"Error refrescando maleta: {e}")
        finally:
            self.tabla_maleta.blockSignals(False)
            self.tabla_maleta.setSortingEnabled(True)
            self.tabla_maleta.viewport().update()

    # ===================================================================
    # FILTRAR (busqueda incremental)
    # ===================================================================
    def filtrar_maleta(self, texto):
        t = texto.upper()
        primer_visible = None
        for i in range(self.tabla_maleta.rowCount()):
            match = False
            for j in range(self.tabla_maleta.columnCount()):
                item = self.tabla_maleta.item(i, j)
                if item is not None and t in item.text().upper():
                    match = True
                    break
            self.tabla_maleta.setRowHidden(i, not match)
            if match and primer_visible is None:
                primer_visible = i
        # Restaurar placeholder parpadeante si el campo esta vacio
        if not texto:
            self._blink_visible = True
            self.in_busq.setPlaceholderText("_")
        if primer_visible is not None and t:
            self.tabla_maleta.scrollToItem(self.tabla_maleta.item(primer_visible, 0))

    def cargar_desde_maleta_al_taller(self, index):
        try:
            item = self.tabla_maleta.item(index.row(), 8)
            if not item:
                return
            codigo_uf = item.text().strip()
            if not codigo_uf or not codigo_uf.startswith("UF-"):
                QMessageBox.warning(self, "MALETA", "Este tema no tiene numero UFULU asignado.")
                return
            
            # Buscar archivo físico que contenga este código UF
            import core.tag_manager as tm
            pool = self.db.get_inventory_existentes()
            archivo_real = ""
            for p in pool:
                if len(p) > 8 and str(p[8]) == codigo_uf:
                    # Buscar el archivo por nombre en las carpetas de estilos
                    for raiz, dirs, archs in os.walk(self.carpeta_raiz):
                        for a in archs:
                            if a.lower().endswith(('.mp3', '.flac', '.wav')):
                                path_candidato = os.path.join(raiz, a)
                                try:
                                    tags_candidato = tm.leer_tags_completos(path_candidato)
                                    if len(tags_candidato) > 5 and str(tags_candidato[5]) == codigo_uf:
                                        archivo_real = path_candidato
                                        break
                                except:
                                    pass
                        if archivo_real:
                            break
                    if archivo_real:
                        break
            
            if not archivo_real or not os.path.exists(archivo_real):
                QMessageBox.warning(self, "MALETA", "Archivo fisico no encontrado en disco.")
                return

            self.current_codigo_uf = codigo_uf
            self.current_path = archivo_real
            self.adn_actual = self.db.get_adn(codigo_uf)
            try:
                import librosa
                self.track_duration = librosa.get_duration(path=archivo_real)
            except Exception:
                self.track_duration = 180.0
            self.tabs.setCurrentIndex(0)
            if hasattr(self, '_actualizar_display_semilla'):
                self._actualizar_display_semilla()
            self.refresh_visuals()
        except Exception as e:
            print(f"Error carga desde maleta: {e}")

                # ===================================================================
    # TICKER DE ESTADISTICAS (scroll continuo)
    # ===================================================================
    def _calcular_ticker(self):
        """Calcula estadísticas y construye el texto largo del ticker."""
        try:
            items_raw = self.db.get_inventory_existentes()
            total = len(items_raw)

            funciones = {}
            estilos = {}
            iluminaciones = {}
            energias = {}

            for p in items_raw:
                if len(p) >= 9:
                    fn  = str(p[2]) if len(p) > 2 else ""
                    est = str(p[4]) if len(p) > 4 else ""
                    ilu = str(p[3]) if len(p) > 3 else ""
                    eng = str(p[5]) if len(p) > 5 else ""
                    if fn:  funciones[fn]  = funciones.get(fn, 0) + 1
                    if est: estilos[est]   = estilos.get(est, 0) + 1
                    if ilu: iluminaciones[ilu] = iluminaciones.get(ilu, 0) + 1
                    if eng: energias[eng]  = energias.get(eng, 0) + 1

            partes = []

            # Total
            partes.append(f"TOTAL: {total} TEMAS")

            # Funciones (top 4)
            top_fn = sorted(funciones.items(), key=lambda x: -x[1])[:4]
            if top_fn:
                frags = " | ".join([f"{k}: {v}" for k, v in top_fn])
                partes.append(f"FUNCIONES: {frags}")

            # Estilos (top 4)
            top_est = sorted(estilos.items(), key=lambda x: -x[1])[:4]
            if top_est:
                frags = " | ".join([f"{k}: {v}" for k, v in top_est])
                partes.append(f"ESTILOS: {frags}")

            # Iluminación
            if iluminaciones:
                frags = " | ".join([f"{k}: {v}" for k, v in sorted(iluminaciones.items())])
                partes.append(f"ILUMINACION: {frags}")

            # Energía (top 3)
            top_eng = sorted(energias.items(), key=lambda x: -x[1])[:3]
            if top_eng:
                frags = " | ".join([f"{k}: {v}" for k, v in top_eng])
                partes.append(f"ENERGIA: {frags}")

            texto_completo = "  ●  ".join(partes)
            self._ticker_est.setTexto(texto_completo)
        except Exception as e:
            self._ticker_est.setTexto(f"SIN DATOS  ●  ERROR: {e}")
