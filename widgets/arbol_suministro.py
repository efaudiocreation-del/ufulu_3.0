# arbol_suministro.py
# Panel lateral completo de UFULU SUIT:
# - Arbol de carpetas (solo nombres y conteo)
# - Logo UFULU
# - Medidores de avance (consola, LEDs, VU meter vertical, boton detener)
# - Reproductor Retro

import os
from PyQt6.QtWidgets import *
from PyQt6.QtCore import pyqtSignal, Qt, QSize, QUrl
from PyQt6.QtGui import QFont, QColor, QIcon, QPixmap, QImage
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from widgets.ufulu_widgets import VUMeter, StatusLed, LedCircle
from widgets.reproductor_retro import ReproductorRetro

EXTENSIONES_AUDIO = ('.mp3', '.flac', '.wav', '.aiff', '.webm', '.opus', '.ogg', '.m4a')


class ArbolSuministro(QWidget):
#Panel lateral completo: arbol de carpetas  monitoreo + reproductor.
#Emite doble_click_carpeta(str) con la ruta de la carpeta seleccionada.

    doble_click_carpeta = pyqtSignal(str)

    def __init__(self, ruta_raiz, db=None, parent=None):
        super().__init__(parent)
        self.ruta_raiz = ruta_raiz
        self.db = db

        # Layout principal vertical
        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 0, 0, 0)
        ly.setSpacing(2)

        # =========================================================
        # 1. ARBOL DE CARPETAS
        # =========================================================
        grupo_arbol = QGroupBox("SUMINISTRO DE AUDIO")
        grupo_arbol.setStyleSheet("""
            QGroupBox {
                font-size: 10px; font-weight: bold; color: #E0A83A;
                border: 1px solid #E0A83A; border-radius: 4px;
                margin-top: 12px; padding: 12px 4px 4px 4px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 8px;
            }
        """)
        ga_ly = QVBoxLayout(grupo_arbol)
        ga_ly.setContentsMargins(2, 2, 2, 2)
        ga_ly.setSpacing(2)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAnimated(True)
        self.tree.setIndentation(16)
        self.tree.setRootIsDecorated(True)
        self.tree.setStyleSheet("""
            QTreeWidget {
                background-color: #0a0a14;
                color: #e1e1e1;
                border: 1px solid #2a2a4a;
                font-size: 11px;
                outline: none;
            }
            QTreeWidget::item {
                padding: 3px 6px;
                border: none;
            }
            QTreeWidget::item:hover {
                background-color: #1a1a3e;
            }
            QTreeWidget::item:selected {
                background-color: #2a3a5e;
                color: #00ffcc;
            }
            QTreeWidget::branch:has-children:!has-siblings:closed,
            QTreeWidget::branch:closed:has-children:has-siblings {
                border-image: none;
                image: none;
            }
            QTreeWidget::branch:open:has-children:!has-siblings,
            QTreeWidget::branch:open:has-children:has-siblings {
                border-image: none;
                image: none;
            }
        """)
        self.tree.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.itemDoubleClicked.connect(self._on_item_doble_click)
        ga_ly.addWidget(self.tree, 1)  # Ocupa todo el espacio disponible verticalmente

        # Barra de conteo + refresh
        barra = QWidget()
        barra.setFixedHeight(24)
        barra_ly = QHBoxLayout(barra)
        barra_ly.setContentsMargins(4, 0, 4, 0)
        self.lbl_total = QLabel("\u2014")
        self.lbl_total.setStyleSheet("color:#8899a6; font-size:9px;")
        barra_ly.addWidget(self.lbl_total)
        barra_ly.addStretch()
        btn_refresh = QPushButton("\u21bb")
        btn_refresh.setObjectName("btn_refresh_arbol")          # <-- AÑADIDA
        btn_refresh.setFixedSize(22, 22)
        btn_refresh.setToolTip("Refrescar arbol")
        btn_refresh.setStyleSheet("""
            QPushButton {
                background: #1a1a2e; color: #00ffcc;
                border: 1px solid #2a3a5e; border-radius: 3px;
                font-size: 12px; font-weight: bold;
            }
            QPushButton:hover { background: #2a3a5e; }
        """)
        btn_refresh.clicked.connect(self.construir_arbol)
        barra_ly.addWidget(btn_refresh)

        ga_ly.addWidget(barra)
        ly.addWidget(grupo_arbol, 3)

        # =========================================================
        # 2. ANALIZADORES (3 columnas de avance)
        # =========================================================
        grupo_analizadores = QGroupBox("ANALIZADORES")
        grupo_analizadores.setStyleSheet("""
            QGroupBox {
                font-size: 10px; font-weight: bold; color: #E0A83A;
                border: 1px solid #E0A83A; border-radius: 4px;
                margin-top: 12px; padding: 12px 4px 4px 4px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 8px;
            }
        """)
        ga2_ly = QVBoxLayout(grupo_analizadores)
        ga2_ly.setContentsMargins(2, 2, 2, 2)
        ga2_ly.setSpacing(2)

        panel_leds = QWidget()
        panel_leds.setStyleSheet("background: transparent;")
        leds_ly = QHBoxLayout(panel_leds)
        leds_ly.setContentsMargins(4, 4, 4, 4)
        leds_ly.setSpacing(20)

        columnas_data = [
            ("A.F.", QColor("#00aaff")),
            ("A.E.M.", QColor("#ff8800")),
            ("A.F.L.", QColor("#aa00ff")),
        ]
        self.led_af = None
        self.led_aem = None
        self.led_afl = None
        self._led_bars = []  # lista de (widget, color_on, nivel)

        # Espaciador izquierdo para centrar
        leds_ly.addStretch()

        for sigla, color_base in columnas_data:
            columna = QVBoxLayout()
            columna.setSpacing(2)
            columna.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

            # LED superior (cabeza) - 22x22 (justo para el circulo de 20px)
            led_top = StatusLed(sigla, color_base.name())
            led_top.setFixedSize(22, 22)
            columna.addWidget(led_top, 0, Qt.AlignmentFlag.AlignHCenter)

            if sigla == "A.F.":
                self.led_af = led_top
            elif sigla == "A.E.M.":
                self.led_aem = led_top
            elif sigla == "A.F.L.":
                self.led_afl = led_top

            # Sigla
            lbl = QLabel(sigla)
            lbl.setStyleSheet("color:#E0A83A; font-size:8px; font-weight:bold; background: transparent;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            columna.addWidget(lbl)

                        # 19 LEDs como LedCircle (siempre circulos perfectos con QPainter)
            led_widgets_col = []
            for i in range(19):
                factor = 1.0 - (i / 20.0)
                r = int(color_base.red() * factor)
                g = int(color_base.green() * factor)
                b = int(color_base.blue() * factor)
                color_led = QColor(r, g, b)

                led_bar = LedCircle(color_led)
                led_bar.setToolTip(f"{sigla} - nivel {i+2}/20")
                led_bar._nivel = i + 2
                led_bar._idx_col = i
                led_bar._sigla = sigla
                columna.addWidget(led_bar, 0, Qt.AlignmentFlag.AlignHCenter)
                self._led_bars.append(led_bar)
                led_widgets_col.append(led_bar)

            # Guardar referencia de los LEDs de esta columna para redimension
            if not hasattr(self, '_led_cols'):
                self._led_cols = []
            self._led_cols.append(led_widgets_col)

            # Margen de 10px desde el ultimo LED hacia abajo
            columna.addSpacing(10)

            leds_ly.addLayout(columna)

        # Espaciador derecho para centrar
        leds_ly.addStretch()

        # Redimension dinamica: conectar resizeEvent al panel_leds
        def _redimensionar_leds():
            panel_height = panel_leds.height()
            if panel_height <= 0:
                return
            # Altura disponible para LEDs: descontar StatusLed (22) + label (~16) + spacing (10) + margenes
            altura_disponible = panel_height - 22 - 16 - 10 - 20
            if altura_disponible < 19 * 3:  # minimo 3px cada LED
                altura_disponible = 19 * 3
            # Limitar para que el LED mas grande no supere 22px
            altura_max = min(altura_disponible, 22 * 19)
            # Repartir proporcionalmente: el LED 0 (arriba) mas grande, el 18 (abajo) mas pequeno
            suma_pesos = sum(19 - i for i in range(19))  # 19+18+...+1 = 190
            for led_col in self._led_cols:
                for i, led_bar in enumerate(led_col):
                    peso = 19 - i
                    tam = max(2, min(22, int(altura_max * peso / suma_pesos)))
                    led_bar.setFixedSize(tam, tam)

        panel_leds.resizeEvent = lambda event: _redimensionar_leds()

        ga2_ly.addWidget(panel_leds, 0)
        ly.addWidget(grupo_analizadores, 2)

        # Metodo para actualizar nivel de una columna
        self._actualizar_columna = lambda col_idx, valor: self._set_columna(col_idx, valor)

        # =========================================================
        # 3. CONTROL (boton detener)
        # =========================================================
        grupo_control = QGroupBox("CONTROL")
        grupo_control.setStyleSheet("""
            QGroupBox {
                font-size: 10px; font-weight: bold; color: #E0A83A;
                border: 1px solid #E0A83A; border-radius: 4px;
                margin-top: 12px; padding: 12px 4px 4px 4px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 8px;
            }
        """)
        gc_ly = QVBoxLayout(grupo_control)
        gc_ly.setContentsMargins(2, 2, 2, 2)

        self.btn_detener = QPushButton("\u25a0  DETENER ANALISIS")
        self.btn_detener.setObjectName("btn_detener_analisis")  # <-- AÑADIDA
        self.btn_detener.setToolTip("Detener analisis en curso (A.F., A.E.M. o A.F.L.)")
        self.btn_detener.setFixedHeight(28)
        self.btn_detener.setStyleSheet("""
            QPushButton {
                background: #440000;
                color: #ff4444;
                font-size: 10px;
                font-weight: bold;
                border: 1px solid #662222;
                border-radius: 3px;
            }
            QPushButton:hover {
                background: #660000;
                color: #ff6666;
            }
        """)
        gc_ly.addWidget(self.btn_detener)
        ly.addWidget(grupo_control, 0)

        # =========================================================
        # 4. SISTEMA (consola LCD)
        # =========================================================
        grupo_sistema = QGroupBox("SISTEMA")
        grupo_sistema.setStyleSheet("""
            QGroupBox {
                font-size: 10px; font-weight: bold; color: #E0A83A;
                border: 1px solid #E0A83A; border-radius: 4px;
                margin-top: 12px; padding: 12px 4px 4px 4px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 8px;
            }
        """)
        gs_ly = QVBoxLayout(grupo_sistema)
        gs_ly.setContentsMargins(2, 2, 2, 2)

        self.console_log = QTextEdit()
        self.console_log.setReadOnly(True)
        self.console_log.setMaximumHeight(80)
        self.console_log.setStyleSheet("""
            QTextEdit {
                background-color: #001a00;
                color: #00ff41;
                font-family: "Consolas", "Courier New", monospace;
                font-size: 9px;
                border: 1px solid #003300;
                padding: 2px;
            }
        """)
        self.console_log.setPlainText("[SISTEMA LISTO]")
        gs_ly.addWidget(self.console_log, 1)
        ly.addWidget(grupo_sistema, 0)

        # =========================================================
        # 5. REPRODUCTOR
        # =========================================================
        grupo_reproductor = QGroupBox("REPRODUCTOR")
        grupo_reproductor.setStyleSheet("""
            QGroupBox {
                font-size: 10px; font-weight: bold; color: #E0A83A;
                border: 1px solid #E0A83A; border-radius: 4px;
                margin-top: 12px; padding: 12px 4px 4px 4px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 8px;
            }
        """)
        gr_ly = QVBoxLayout(grupo_reproductor)
        gr_ly.setContentsMargins(2, 2, 2, 2)

        self.reproductor = ReproductorRetro()
        gr_ly.addWidget(self.reproductor)
        ly.addWidget(grupo_reproductor, 0)

                # =========================================================
        # CONSTRUIR ARBOL AL INICIAR
        # =========================================================
        self.construir_arbol()

        # Inicializar LEDs en estado apagado
        for col_idx in range(3):
            self._set_columna(col_idx, 0.0)

    # ------------------------------------------------------------
    # ACTUALIZACION DE COLUMNAS DE AVANCE
    # ------------------------------------------------------------
    def _set_columna(self, col_idx, valor):
        """Actualiza el nivel (0.0 a 1.0) de una columna (0=AF, 1=AEM, 2=AFL).
        Los LEDs se encienden de abajo a arriba (ultimo indice primero)."""
        inicio = col_idx * 19
        fin = inicio + 19
        nivel_activado = int(valor * 19)

        for idx_interna, led_bar in enumerate(self._led_bars[inicio:fin]):
            # Se encienden los de abajo (idx_interna mas alta primero)
            led_bar.set_on((19 - idx_interna) <= nivel_activado)

    # ------------------------------------------------------------
    # CONSTRUCCION DEL ARBOL
    # ------------------------------------------------------------
    def _contar_audios(self, ruta):
        try:
            return sum(1 for f in os.listdir(ruta) if f.lower().endswith(EXTENSIONES_AUDIO))
        except (PermissionError, FileNotFoundError):
            return 0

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
            if nivel == 0:
                item = QTreeWidgetItem(self.tree)
            else:
                item = QTreeWidgetItem(padre)
            texto = f"  {nombre}  ({total})" if total > 0 else f"  {nombre}"
            item.setText(0, texto)
            item.setData(0, Qt.ItemDataRole.UserRole, ruta)
            item.setSizeHint(0, QSize(0, max(22, 18 + nivel * 2)))
            font = QFont("Segoe UI", 10 if nivel == 0 else 9)
            font.setBold(nivel == 0)
            item.setFont(0, font)
            if nivel == 0:
                item.setForeground(0, QColor("#E0A83A"))
            else:
                item.setForeground(0, QColor("#c0c8d4"))
            if nivel == 0:
                item.setExpanded(True)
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

    def construir_arbol(self):
        self.tree.clear()
        if not self.ruta_raiz or not os.path.isdir(self.ruta_raiz):
            item = QTreeWidgetItem(self.tree)
            item.setText(0, "  (ruta no encontrada)")
            item.setForeground(0, QColor("#ff4444"))
            self.lbl_total.setText("0 temas")
            return
        self._agregar_carpeta(None, self.ruta_raiz, nivel=0)
        total_global = self._contar_audios_recursivo(self.ruta_raiz)
        self.lbl_total.setText(f"{total_global} temas")

    # ------------------------------------------------------------
    # MANEJO DE EVENTOS
    # ------------------------------------------------------------
    def _on_item_doble_click(self, item, column):
        ruta = item.data(0, Qt.ItemDataRole.UserRole)
        if ruta and os.path.isdir(ruta):
            self.doble_click_carpeta.emit(ruta)

    # ------------------------------------------------------------
    # METODOS PUBLICOS PARA LOGS Y CONTROL
    # ------------------------------------------------------------
    def log_console(self, msg):
        if hasattr(self, 'console_log') and self.console_log:
            self.console_log.append(str(msg))
            doc = self.console_log.toPlainText().split("\n")
            if len(doc) > 20:
                self.console_log.setPlainText("\n".join(doc[-20:]))
            sb = self.console_log.verticalScrollBar()
            if sb:
                sb.setValue(sb.maximum())

    def obtener_ruta_seleccionada(self):
        items = self.tree.selectedItems()
        if items:
            return items[0].data(0, Qt.ItemDataRole.UserRole)
        return None

    def seleccionar_carpeta(self, ruta):
        def _buscar(item, ruta_buscar):
            for i in range(item.childCount()):
                child = item.child(i)
                if child.data(0, Qt.ItemDataRole.UserRole) == ruta_buscar:
                    self.tree.setCurrentItem(child)
                    self.tree.scrollToItem(child)
                    return True
                if _buscar(child, ruta_buscar):
                    return True
            return False
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) == ruta:
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item)
                return
            _buscar(item, ruta)