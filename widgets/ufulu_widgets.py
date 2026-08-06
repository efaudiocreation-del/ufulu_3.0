# widgets_ufulu.py
# UFULU SUIT v1.0 - WIDGETS DE FLUJO
# =====================================================
# SplashWelcome  -> diálogo inicial (selección de raíz)
# SplashForense  -> diálogo de progreso del análisis
# RatingWidget   -> 5 estrellas para histórico de sesión
# VUMeter        -> Medidor de nivel estilo consola
# =====================================================

import os, random
from PyQt6.QtWidgets import ( 
    QDialog, QListWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFileDialog, QProgressBar, QWidget, QMessageBox,
    QGroupBox, QInputDialog, QApplication, QTextEdit, QSizePolicy, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSize, QRectF, QPointF
from PyQt6.QtGui import QFont, QPixmap, QColor, QPalette, QPainter, QPen, QBrush, QRadialGradient, QLinearGradient, QPainterPath, QTextCursor
from utils.ufulu_fonts import get_console_font, get_serigraphy_font, get_button_font
from utils.ufulu_style import MonochromeScreen

# Importar el sistema de traducción
from utils.i18n import _, get_i18n, set_idioma


# -------------------------------------------------------
# SplashWelcome: pantalla de arranque CRT (estilo UFULU SUIT)
# -------------------------------------------------------
class SplashWelcome(QDialog):
    """
    Pantalla de bienvenida con 4 módulos en rack analógico:
    1. LOGO + Nombre y versión
    2. Proverbio africano aleatorio
    3. Consola monocromo CRT (estado de carga)
    4. Selector de carpeta + botones

    Al pulsar LANZAR, la misma ventana muestra el progreso
    de carga sin transformarse. Al terminar, cierra y abre MainApp.
    """

    _textura_chasis = None
    _textura_modulo = None
    _screw_pix = None
    _proverbios = None

    ASSETS_DIR = None

    @classmethod
    def _cargar_assets(cls):
        if cls._textura_chasis is None:
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            cls.ASSETS_DIR = os.path.join(base, 'assets')
            # Textura del chasis exterior
            tex_chasis = os.path.join(cls.ASSETS_DIR, 'textura_2.png')
            cls._textura_chasis = QPixmap(tex_chasis) if os.path.exists(tex_chasis) else QPixmap(1, 1)
            # Textura de aluminio cepillado para los módulos internos
            tex_modulo = os.path.join(cls.ASSETS_DIR, 'Modulo_lateral', 'textura_1.png')
            cls._textura_modulo = QPixmap(tex_modulo) if os.path.exists(tex_modulo) else cls._textura_chasis
            screw_path = os.path.join(cls.ASSETS_DIR, 'screw.png')
            cls._screw_pix = QPixmap(screw_path) if os.path.exists(screw_path) else None

    @classmethod
    def _cargar_proverbios(cls):
        """Carga la lista de proverbios desde assets/proverbios.txt (365 proverbios)."""
        if cls._proverbios is not None:
            return cls._proverbios
        cls._proverbios = []
        if cls.ASSETS_DIR is None:
            base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            cls.ASSETS_DIR = os.path.join(base, 'assets')
        path = os.path.join(cls.ASSETS_DIR, 'proverbios.txt')
        if not os.path.exists(path):
            cls._proverbios = ["La sabiduría es como un árbol de baobab: una sola persona no puede abrazarla."]
            return cls._proverbios
        try:
            with open(path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # Solo líneas que empiezan con número + ". "
                    if line and line[0].isdigit() and '. ' in line[:6]:
                        # Extraer el texto después del número
                        parts = line.split('. ', 1)
                        if len(parts) == 2 and parts[1].strip():
                            cls._proverbios.append(parts[1].strip())
        except Exception:
            cls._proverbios = ["La sabiduría es como un árbol de baobab: una sola persona no puede abrazarla."]
        if not cls._proverbios:
            cls._proverbios = ["La sabiduría es como un árbol de baobab: una sola persona no puede abrazarla."]
        return cls._proverbios

    def __init__(self, default_path: str = "", parent=None, db_master=None):
        super().__init__(parent)
        self._cargar_assets()
        self.selected_path = default_path or ""
        self.db_master = db_master
        self._main_window = None
        self._cargando = False
        self.setWindowTitle(_("app_name"))
        self.setFixedSize(640, 600)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setAutoFillBackground(True)
        pal = self.palette()
        pal.setColor(self.backgroundRole(), QColor(40, 42, 48))
        self.setPalette(pal)
        self._drag_pos = None
        self._spinner_idx = 0
        self._spinner_timer = QTimer(self)
        self._spinner_timer.timeout.connect(self._tick_spinner)
        self._spinner_chars = ["\u25d0", "\u25d3", "\u25d1", "\u25d2"]  # ◐◓◑◒

        # ── Layout principal con márgenes para el chasis metálico ──
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(6)

        # ════════════════════════════════════════════════
        # MÓDULO 1: LOGO + NOMBRE APP + VERSIÓN
        # ════════════════════════════════════════════════
        mod1 = self._crear_modulo("")
        mod1_ly = QHBoxLayout(mod1)
        mod1_ly.setContentsMargins(8, 8, 8, 8)
        mod1_ly.setSpacing(12)

        # Logo2 a la izquierda
        logo_path = os.path.join(self.ASSETS_DIR, 'LOGO.png')
        if os.path.exists(logo_path):
            logo_pix = QPixmap(logo_path)
            if not logo_pix.isNull():
                logo_pix = logo_pix.scaled(80, 80, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
                lbl_logo = QLabel()
                lbl_logo.setPixmap(logo_pix)
                lbl_logo.setStyleSheet("background: transparent;")
                lbl_logo.setFixedSize(80, 80)
                mod1_ly.addWidget(lbl_logo)

        # Nombre + Versión — centrados en el módulo
        mod1_ly.addStretch()
        txt_col = QVBoxLayout()
        txt_col.setSpacing(2)
        txt_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_nombre = QLabel("UFULU SUIT")
        lbl_nombre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_nombre.setStyleSheet("color: #0F0F0F; background: transparent;")
        lbl_nombre.setFont(get_serigraphy_font(26, bold=True))
        txt_col.addWidget(lbl_nombre)

        lbl_version = QLabel("v. 0.4.2")
        lbl_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_version.setStyleSheet("color: #3F566B; background: transparent; letter-spacing: 2px;")
        lbl_version.setFont(get_serigraphy_font(9, bold=False))
        txt_col.addWidget(lbl_version)

        lbl_subtitle = QLabel(_("app_subtitle"))
        lbl_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_subtitle.setStyleSheet("color: #5A6B7A; background: transparent; letter-spacing: 1px;")
        lbl_subtitle.setFont(get_serigraphy_font(7, bold=False))
        txt_col.addWidget(lbl_subtitle)

        mod1_ly.addLayout(txt_col)
        mod1_ly.addStretch()
        outer.addWidget(mod1)

        # ════════════════════════════════════════════════
        # MÓDULO 2: PROVERBIO AFRICANO ALEATORIO
        # ════════════════════════════════════════════════
        mod2 = self._crear_modulo("")
        mod2_ly = QVBoxLayout(mod2)
        mod2_ly.setContentsMargins(12, 12, 12, 12)

        self._cargar_proverbios()
        proverbio = random.choice(self._proverbios)

        self._lbl_proverbio = QLabel(f'"{proverbio}"')
        self._lbl_proverbio.setWordWrap(True)
        self._lbl_proverbio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_proverbio.setStyleSheet("color: #0F0F0F; background: transparent;")
        self._lbl_proverbio.setFont(get_serigraphy_font(9, bold=False))
        self._lbl_proverbio.setMaximumHeight(80)
        mod2_ly.addWidget(self._lbl_proverbio)

        lbl_attr = QLabel("— Proverbio africano tradicional")
        lbl_attr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_attr.setStyleSheet("color: #5A6B7A; background: transparent;")
        lbl_attr.setFont(get_serigraphy_font(6, bold=False))
        mod2_ly.addWidget(lbl_attr)

        outer.addWidget(mod2)

        # ════════════════════════════════════════════════
        # MÓDULO 3: CONSOLA MONOCROMO CRT
        # ════════════════════════════════════════════════
        mod3 = self._crear_modulo("")
        mod3_ly = QVBoxLayout(mod3)
        mod3_ly.setContentsMargins(20, 20, 20, 20)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFrameShape(QFrame.Shape.NoFrame)
        self.console.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.console.setAutoFillBackground(False)
        self.console.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.console.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.console.setStyleSheet(
            "background: #0a1a0a; color: #00ff41; "
            "border: 1px solid #003300; "
            "font-family: 'Workbench', monospace; font-size: 10px; "
            "padding: 6px;"
        )
        self.console.setMinimumHeight(80)
        self.console.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._screen_console = MonochromeScreen(scanlines=True, titulo="CONSOLA")
        self._screen_console.setWidget(self.console)
        mod3_ly.addWidget(self._screen_console, 1)
        outer.addWidget(mod3)

        # ════════════════════════════════════════════════
        # MÓDULO 4: SELECCIÓN DE CARPETA + BOTONES
        # ════════════════════════════════════════════════
        mod4 = self._crear_modulo("")
        mod4_ly = QVBoxLayout(mod4)
        mod4_ly.setContentsMargins(10, 10, 10, 10)
        mod4_ly.setSpacing(8)

        # Etiqueta de selección
        lbl_ruta = QLabel(_("splash_select_crate"))
        lbl_ruta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_ruta.setStyleSheet("color: #0F0F0F; background: transparent; letter-spacing: 2px;")
        lbl_ruta.setFont(get_serigraphy_font(8, bold=True))
        mod4_ly.addWidget(lbl_ruta)

        # Input + botón examinar
        ruta_ly = QHBoxLayout()
        ruta_ly.setSpacing(8)
        self.in_ruta = QLineEdit(self.selected_path)
        self.in_ruta.setStyleSheet(
            "background: #0a1a0a; color: #00ff41; border: 1px solid #003300; "
            "padding: 8px; font-family: \"Workbench\", monospace; font-size: 12px;"
        )
        self.in_ruta.setFont(get_console_font(12, bold=False))

        self._btn_browse = PlasticLedButton(_("splash_browse"), led_color="#E0A83A", size="small")
        self._btn_browse.clicked.connect(self._examinar)
        self._btn_browse.setFixedWidth(100)

        ruta_ly.addWidget(self.in_ruta)
        ruta_ly.addWidget(self._btn_browse)
        mod4_ly.addLayout(ruta_ly)

        # Botonera inferior
        botones = QHBoxLayout()
        botones.setSpacing(8)

        self._btn_idioma = PlasticLedButton(
            f"{get_i18n().IDIOMAS_DISPONIBLES[get_i18n().lang]}",
            led_color="#3F566B", size="small"
        )
        self._btn_idioma.clicked.connect(self._cambiar_idioma)
        self._btn_idioma.setFixedWidth(150)
        botones.addWidget(self._btn_idioma)

        botones.addStretch()

        self._btn_cancel = PlasticLedButton(_("amg_close"), led_color="#FF4444", size="small")
        self._btn_cancel.clicked.connect(QApplication.quit)
        self._btn_cancel.setFixedWidth(110)
        botones.addWidget(self._btn_cancel)

        self._btn_ok = PlasticLedButton(_("splash_launch"), led_color="#3CFF7A", size="large")
        self._btn_ok.clicked.connect(self._aceptar)
        self._btn_ok.setFixedWidth(180)
        botones.addWidget(self._btn_ok)

        mod4_ly.addLayout(botones)
        outer.addWidget(mod4)

        # ── Guardar referencias ──
        self._refs = {
            "lbl_ruta": lbl_ruta,
            "btn_browse": self._btn_browse,
            "btn_ok": self._btn_ok,
            "btn_cancel": self._btn_cancel,
            "btn_idioma": self._btn_idioma,
            "mod1": mod1,
            "mod2": mod2,
            "mod3": mod3,
            "mod4": mod4,
        }

        # ── Mensaje inicial en consola ──
        if self.selected_path:
            self._escribir_linea("BIENVENIDO A UFULU SUIT")
        else:
            self._escribir_linea("SELECCIONA CARPETA DE AUDIO")

    # ── Crear módulo con textura y tornillos ──
    def _crear_modulo(self, title=""):
        """Crea un widget con textura de aluminio cepillado, línea negra mate y tornillos."""
        w = _ModuloSplash(title, self._textura_modulo, self._screw_pix)
        return w

    # ── Consola ──
    def _escribir_linea(self, texto):
        """Añade una línea nueva a la consola."""
        self.console.append(texto)
        sb = self.console.verticalScrollBar()
        sb.setValue(sb.maximum())
        QApplication.processEvents()

    def _linea_proceso(self, nombre, estado):
        """Formatea una línea: 'NOMBRE............estado'"""
        padding = 40 - len(nombre)
        if padding < 1:
            padding = 1
        puntos = "." * padding
        return f"{nombre}{puntos}{estado}"

    def _reemplazar_ultima_linea(self, texto):
        """Reemplaza el contenido de la última línea de la consola."""
        cursor = self.console.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.movePosition(cursor.MoveOperation.StartOfLine, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertText(texto)
        sb = self.console.verticalScrollBar()
        sb.setValue(sb.maximum())
        QApplication.processEvents()

    # ── Idioma ──
    def _cambiar_idioma(self):
        langs = get_i18n().IDIOMAS_DISPONIBLES
        items = [f"{nom} ({cod})" for cod, nom in langs.items()]
        codigo, ok = QInputDialog.getItem(
            self, "Idioma / Language / Langue",
            "Selecciona tu idioma:",
            items, 0, False
        )
        if ok and codigo:
            cod_sel = codigo.split("(")[-1].replace(")", "").strip()
            set_idioma(cod_sel)
            self._btn_idioma.setText(langs.get(cod_sel, cod_sel))
            self._refrescar_textos()

    def _refrescar_textos(self):
        self.setWindowTitle(_("app_name"))
        self._refs["lbl_ruta"].setText(_("splash_select_crate"))
        self._btn_browse.setText(_("splash_browse"))
        self._btn_ok.setText(_("splash_launch"))
        self._btn_cancel.setText(_("amg_close"))

    # ── Selección de carpeta ──
    def _examinar(self):
        ini = self.in_ruta.text() or os.path.expanduser("~")
        ruta = QFileDialog.getExistingDirectory(self, _("splash_select_crate"), ini)
        if ruta:
            self.in_ruta.setText(ruta)

    def _aceptar(self):
        if self._cargando:
            return
        ruta = self.in_ruta.text().strip()
        if not ruta or not os.path.isdir(ruta):
            QMessageBox.warning(self, _("app_name"), _("splash_select_crate"))
            return
        self.selected_path = ruta
        self._cargando = True

        # Deshabilitar botones (pero NO ocultarlos)
        self._btn_ok.setEnabled(False)
        self._btn_cancel.setEnabled(False)
        self._btn_browse.setEnabled(False)
        self._btn_idioma.setEnabled(False)
        self.in_ruta.setEnabled(False)

        # Limpiar consola y empezar carga
        self.console.clear()
        self._iniciar_carga()

    # ── Carga de la app ──
    def _iniciar_carga(self):
        """Ejecuta los pasos de carga mostrando progreso en la consola."""
        # Paso 1: Fuentes
        self._escribir_linea(self._linea_proceso("CARGANDO FUENTES", "..."))
        QApplication.processEvents()
        self._reemplazar_ultima_linea(self._linea_proceso("CARGANDO FUENTES", "OK"))

        # Paso 2: Entorno grafico
        self._escribir_linea(self._linea_proceso("PREPARANDO ENTORNO", "... "))
        self._iniciar_spinner()
        QApplication.processEvents()

        from app import MainApp
        if self.db_master:
            self.db_master.set_default_path(self.selected_path)
            self._main_window = MainApp(self.selected_path, self.db_master)
        else:
            from core.collection_manager import CollectionManager
            db_local = CollectionManager()
            db_local.set_default_path(self.selected_path)
            self._main_window = MainApp(self.selected_path, db_local)

        self._detener_spinner()
        screen_geo = QApplication.primaryScreen().availableGeometry()
        self._main_window.setMinimumSize(
            max(800, min(1200, screen_geo.width() - 100)),
            max(600, screen_geo.height() - 100)
        )
        QApplication.processEvents()
        self._reemplazar_ultima_linea(
            self._linea_proceso("PREPARANDO ENTORNO", "OK")
        )

        # Paso 4: Sincronizar BD <-> archivos (en segundo plano para no bloquear la UI)
        self._escribir_linea(self._linea_proceso("SINCRONIZANDO COLECCIÓN", "..."))
        QApplication.processEvents()
        self._sync_result = [None]
        self._sync_done = [False]

        def _hilo_sincro():
            try:
                if hasattr(self._main_window, '_sincronizar_coleccion'):
                    self._sync_result[0] = self._main_window._sincronizar_coleccion()
                else:
                    self._sync_result[0] = None
            except Exception as e:
                self._sync_result[0] = None
            finally:
                self._sync_done[0] = True

        import threading
        t = threading.Thread(target=_hilo_sincro, daemon=True)
        t.start()

        def _check_sync():
            if self._sync_done[0]:
                res = self._sync_result[0]
                if res and len(res) == 4:
                    ok, huerf, sin_uf, dup = res
                    self._reemplazar_ultima_linea(
                        self._linea_proceso("SINCRONIZANDO COLECCIÓN", f"OK:{ok} H:{huerf} N:{sin_uf} D:{dup}")
                    )
                else:
                    self._reemplazar_ultima_linea(
                        self._linea_proceso("SINCRONIZANDO COLECCIÓN", "completado")
                    )
                # Paso 5: Cargar caché de metadatos
                self._escribir_linea(self._linea_proceso("CARGANDO CACHÉ", "..."))
                QApplication.processEvents()
                pool_items = self._main_window.db.get_inventory_existentes()
                self._total_carga = len(pool_items)
                self._pool_carga = pool_items
                self._idx_carga = 0
                if self._total_carga == 0:
                    self._reemplazar_ultima_linea(
                        self._linea_proceso("CARGANDO CACHÉ", "OK (0 temas)")
                    )
                    self._escribir_linea("INICIANDO UFULU...")
                    QTimer.singleShot(800, self._finalizar_y_cerrar)
                else:
                    QTimer.singleShot(50, self._paso_carga)
            else:
                QTimer.singleShot(100, _check_sync)

        QTimer.singleShot(100, _check_sync)

    def _paso_carga(self):
        """Procesa un track de la cola de carga."""
        if self._idx_carga >= self._total_carga:
            self._main_window._cache_cargado = True
            self._main_window.refrescar_maleta_tabla()
            self._reemplazar_ultima_linea(
                self._linea_proceso("CARGANDO CACHÉ", f"{self._total_carga} temas OK")
            )
            self._escribir_linea("INICIANDO UFULU...")
            QTimer.singleShot(800, self._finalizar_y_cerrar)
            return

        pista = self._pool_carga[self._idx_carga]
        if len(pista) >= 9:
            nombre = str(pista[0])
            bpm = str(pista[1])
            funcion = str(pista[2])
            iluminacion = str(pista[3])
            estilo = str(pista[4])
            energia = str(pista[5]) if len(pista) > 5 else "5"
            key_camelot = str(pista[6]) if len(pista) > 6 else "-"
            confidence = str(pista[7]) if len(pista) > 7 else "0"
            codigo_uf = str(pista[8]) if len(pista) > 8 and str(pista[8]).startswith("UF-") else ""

            if codigo_uf:
                self._main_window.cache_metadatos[codigo_uf] = {
                    "nombre": nombre, "bpm": bpm,
                    "funcion": funcion, "iluminacion": iluminacion,
                    "estilo": estilo,
                    "energia": energia,
                    "key_camelot": key_camelot,
                    "confidence": confidence,
                    "codigo_uf": codigo_uf,
                    "duracion": "",
                }

        self._idx_carga += 1

        # Actualizar porcentaje en la misma línea
        if self._idx_carga % max(1, self._total_carga // 20) == 0 or self._idx_carga == self._total_carga:
            pct = int(self._idx_carga / max(self._total_carga, 1) * 100)
            self._reemplazar_ultima_linea(
                self._linea_proceso("CARGANDO CACHÉ", f"{pct:3d}%")
            )
            QApplication.processEvents()

        QTimer.singleShot(1, self._paso_carga)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            delta = event.globalPosition().toPoint() - self._drag_pos
            self.move(self.pos() + delta)
            self._drag_pos = event.globalPosition().toPoint()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _tick_spinner(self):
        """Avanza el caracter del spinner y actualiza la ultima linea."""
        self._spinner_idx = (self._spinner_idx + 1) % len(self._spinner_chars)
        cursor = self.console.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.movePosition(cursor.MoveOperation.StartOfLine, cursor.MoveMode.KeepAnchor)
        txt = cursor.selectedText()
        # Reemplazar ultimos 2 chars (el "...") por el spinner
        if txt.endswith("... "):
            txt = txt[:-4] + self._spinner_chars[self._spinner_idx] + " "
        elif txt.endswith("..."):
            txt = txt[:-3] + self._spinner_chars[self._spinner_idx]
        cursor.removeSelectedText()
        cursor.insertText(txt)
        self.console.setTextCursor(cursor)
        QApplication.processEvents()

    def _iniciar_spinner(self):
        """Arranca la animacion del spinner."""
        self._spinner_idx = 0
        self._spinner_timer.start(150)

    def _detener_spinner(self):
        """Detiene la animacion del spinner."""
        self._spinner_timer.stop()

    def _finalizar_y_cerrar(self):
        """Muestra MainApp y cierra el splash."""
        if self._main_window:
            self._main_window.showMaximized()
        self.close()

    # ── Chasis metálico exterior ──
    def paintEvent(self, event):
        """Pinta chasis metálico UFULU: textura_2, línea negra mate, tornillos en las 4 esquinas."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Fondo: textura metálica del chasis exterior (textura_2.jpg)
        if self._textura_chasis and not self._textura_chasis.isNull():
            p.drawPixmap(0, 0, w, h, self._textura_chasis)
        else:
            p.fillRect(0, 0, w, h, QColor(8, 20, 8))

        # Línea negra mate (borde de chasis)
        lw = 10
        cr = 8
        to = 8
        title = "UFULU SUIT"
        cx = w // 2
        _serifont = get_serigraphy_font(9, bold=True)
        p.setFont(_serifont)
        tw = p.fontMetrics().horizontalAdvance(title) if title else 0
        hg = tw // 2 + 16
        s = 14
        m = 3

        p.setPen(QPen(QColor(10, 10, 10), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)

        if title:
            path = QPainterPath()
            path.moveTo(cx + hg, to)
            path.lineTo(w - lw - cr, to)
            path.quadTo(w - lw, to, w - lw, to + cr)
            path.lineTo(w - lw, h - lw - cr)
            path.quadTo(w - lw, h - lw, w - lw - cr, h - lw)
            path.lineTo(lw + cr, h - lw)
            path.quadTo(lw, h - lw, lw, h - lw - cr)
            path.lineTo(lw, to + cr)
            path.quadTo(lw, to, lw + cr, to)
            path.lineTo(cx - hg, to)
            p.drawPath(path)
        else:
            p.drawRoundedRect(lw, to, w - 2 * lw, h - to - lw, cr, cr)

        # Título en el hueco
        if title:
            p.setPen(QColor(15, 15, 15))
            p.setFont(get_serigraphy_font(9, bold=True))
            p.drawText(0, 2, w, to + 4, Qt.AlignmentFlag.AlignCenter, title)

        # Tornillos en las 4 esquinas del chasis exterior
        if self._screw_pix and not self._screw_pix.isNull():
            screw_s = 14
            screw_m = 4
            # Recortar solo un tornillo (primeros 30x30 del sprite)
            screw_img = self._screw_pix.copy(0, 0, 30, 30)
            scaled_screw = screw_img.scaled(
                screw_s, screw_s,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            esquinas = [
                (screw_m, screw_m),
                (w - screw_s - screw_m, screw_m),
                (screw_m, h - screw_s - screw_m),
                (w - screw_s - screw_m, h - screw_s - screw_m)
            ]
            for sx, sy in esquinas:
                p.drawPixmap(sx, sy, scaled_screw)

        p.end()

# ── Widget auxiliar: módulo con textura y tornillos ──
class _ModuloSplash(QWidget):
    """Widget interno del splash con textura metálica, línea y tornillos."""

    def __init__(self, title, textura, screw_pix, parent=None):
        super().__init__(parent)
        self._title = title
        self._textura = textura
        self._screw_pix = screw_pix
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAutoFillBackground(False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Textura
        if self._textura and not self._textura.isNull():
            p.drawPixmap(0, 0, w, h, self._textura)
        else:
            p.fillRect(0, 0, w, h, QColor(20, 30, 20))

        # Línea negra mate fina (borde interior del módulo)
        p.setPen(QPen(QColor(10, 10, 10), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(2, 2, w - 5, h - 5, 4, 4)

        # Tornillos en las 4 esquinas del módulo
        if self._screw_pix and not self._screw_pix.isNull():
            screw = self._screw_pix.copy(0, 0, 30, 30)
            s = 10
            m = 1
            scaled_s = screw.scaled(s, s,
                                    Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation)
            for sx, sy in [(m, m), (w - s - m, m), (m, h - s - m), (w - s - m, h - s - m)]:
                p.drawPixmap(sx, sy, scaled_s)

        p.end()
        super().paintEvent(event)


# =====================================================
# PlasticLedButton: botón plástico blanco traslúcido con LED
# =====================================================
class PlasticLedButton(QPushButton):
    """
    Botón rectangular de plástico blanco semitranslúcido con LED interior.
    - Cuerpo de plástico blanco levemente translúcido
    - Ribete negro con relieve 3D (se adapta al tamaño)
    - LED de color que ilumina difusamente el interior
    - Texto negro centrado
    - Comportamiento push-and-release (no toggle)
    - Hover: LED parcialmente encendido
    - Pulse: LED totalmente encendido

    Tres tamaños:
        xsmall (35x40)
        small  (75x50) - por defecto
        large  (100x50)
    """

    def __init__(self, text="", led_color=None, parent=None, size="small", body_color=None):
        super().__init__(text, parent)
        self._led_color = QColor(led_color) if isinstance(led_color, str) else (led_color or QColor(255, 255, 255))
        self._body_color = QColor(body_color) if isinstance(body_color, str) else body_color
        self._led_on = False
        self._hovered = False
        self._pressed = False
        self._blink_timer = None

        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._size = size
        self._apply_scale()

        # Conectarse al ScaleManager para reajustar al redimensionar
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass

        # Quitar borde nativo del QPushButton + tooltips blancos
        self.setStyleSheet("""
            QPushButton { border: none; background: transparent; outline: none; }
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

    def _apply_scale(self):
        """Reajusta el tamaño del botón según el viewport actual."""
        try:
            from utils.scale_manager import scale
            s = scale
        except ImportError:
            s = None

        if self._size == "large":
            w = s.size_px(8.0, 'min') if s else 100
            h = s.size_px(4.0, 'h') if s else 50
        elif self._size == "xsmall":
            w = s.size_px(3.0, 'min') if s else 35
            h = s.size_px(3.5, 'h') if s else 40
        else:  # small
            w = s.size_px(6.0, 'min') if s else 75
            h = s.size_px(4.0, 'h') if s else 50
        self.setFixedSize(max(24, w), max(20, h))
        self.update()

    def set_led_color(self, color):
        """Cambia el color del LED."""
        self._led_color = QColor(color) if isinstance(color, str) else color
        self.update()

    def start_blink(self, interval=400):
        """Inicia parpadeo del LED."""
        if self._blink_timer is None:
            self._blink_timer = QTimer(self)
            self._blink_timer.timeout.connect(self._toggle_blink)
        self._led_on = True
        self.update()
        self._blink_timer.start(interval)

    def stop_blink(self):
        """Detiene parpadeo y apaga el LED."""
        if self._blink_timer:
            self._blink_timer.stop()
        self._led_on = False
        self.update()

    def _toggle_blink(self):
        self._led_on = not self._led_on
        self.update()

    def mousePressEvent(self, event):
        self._pressed = True
        self._led_on = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._pressed = False
        if not self.isChecked():
            self._led_on = False
        self.update()
        super().mouseReleaseEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._led_on = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Borde adaptable al tamaño del botón
        if self._size == "xsmall":
            border = 3
        elif self._size == "large":
            border = 10
        else:
            border = 6

        # ---- 1. Cuerpo principal (plástico traslúcido) ----
        body_rect = QRectF(0, 0, w - 1, h - 1)

        if self._body_color:
            r, g, b = self._body_color.red(), self._body_color.green(), self._body_color.blue()
        else:
            r, g, b = 245, 245, 240

        grad_plastico = QLinearGradient(0, 0, 0, h)
        grad_plastico.setColorAt(0.0, QColor(min(255, r), min(255, g), min(255, b), 220))
        grad_plastico.setColorAt(0.5, QColor(min(255, r - 10), min(255, g - 10), min(255, b - 10), 210))
        grad_plastico.setColorAt(1.0, QColor(min(255, r - 20), min(255, g - 20), min(255, b - 20), 200))
        p.setBrush(QBrush(grad_plastico))
        p.setPen(QPen(QColor(180, 180, 175), 1))
        p.drawRoundedRect(body_rect, 2, 2)

        # ---- 2. LED interno (glow difuso) ----
        cx, cy = w / 2, h / 2
        radio_glow = min(w, h) * 0.75
        led_c = self._led_color

        if self._led_on or self._pressed or (self.isChecked() and self._blink_timer is None):
            glow = QRadialGradient(cx, cy, radio_glow)
            glow.setColorAt(0.0, QColor(led_c.red(), led_c.green(), led_c.blue(), 220))
            glow.setColorAt(0.4, QColor(led_c.red(), led_c.green(), led_c.blue(), 140))
            glow.setColorAt(0.7, QColor(led_c.red(), led_c.green(), led_c.blue(), 80))
            glow.setColorAt(1.0, QColor(led_c.red(), led_c.green(), led_c.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(glow))
            p.drawRoundedRect(body_rect.adjusted(2, 2, -2, -2), 1, 1)

            p.setBrush(QColor(led_c.red(), led_c.green(), led_c.blue(), 140))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), radio_glow * 0.2, radio_glow * 0.2)

        elif self._hovered:
            glow = QRadialGradient(cx, cy, radio_glow)
            glow.setColorAt(0.0, QColor(led_c.red(), led_c.green(), led_c.blue(), 60))
            glow.setColorAt(0.4, QColor(led_c.red(), led_c.green(), led_c.blue(), 30))
            glow.setColorAt(0.7, QColor(led_c.red(), led_c.green(), led_c.blue(), 10))
            glow.setColorAt(1.0, QColor(led_c.red(), led_c.green(), led_c.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(glow))
            p.drawRoundedRect(body_rect.adjusted(2, 2, -2, -2), 1, 1)

            p.setBrush(QColor(led_c.red(), led_c.green(), led_c.blue(), 25))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), radio_glow * 0.2, radio_glow * 0.2)

        # ---- 3. Ribete negro con relieve 3D ----
        p.setPen(QPen(QColor(25, 25, 25), border))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(body_rect, 2, 2)

        # ---- 4. Texto negro centrado (tamano calculado dinamicamente) ----
        text = self.text()
        if text:
            p.setPen(QColor(20, 20, 20))
            if self._size == "xsmall":
                max_w = int(w * 0.85)
                max_h = int(h * 0.65)
            elif self._size == "large":
                max_w = int(w * 0.55)
                max_h = int(h * 0.55)
            else:
                max_w = int(w * 0.65)
                max_h = int(h * 0.55)
            for tam in range(12, 3, -1):
                font = get_button_font(tam, bold=True)
                p.setFont(font)
                fm = p.fontMetrics()
                if fm.horizontalAdvance(text) <= max_w and fm.height() <= max_h:
                    break
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, text)

        # ---- 5. Hover: brillo adicional ----
        if self._hovered and not self._led_on and not self._pressed:
            overlay = QColor(255, 255, 255, 30)
            p.fillRect(body_rect, overlay)

        p.end()

    def setChecked(self, checked):
        """Sobrescribir para mantener _led_on sincronizado."""
        super().setChecked(checked)
        self._led_on = checked
        self.update()

# -------------------------------------------------------
# SplashForense: progreso del análisis (THREAD-SAFE)
# -------------------------------------------------------
class SplashForense(QDialog):
    """
    Diálogo modal con barra de progreso, GENÉRICO para cualquier proceso pesado.
    Se actualiza vía update_prog(actual, total).
    Uso: splash = SplashForense(total, parent, titulo="MI PROCESO", descripcion="Haciendo X cosa...")
    """

    progreso_actualizado = pyqtSignal(int, int)

    def __init__(self, total_archivos: int, parent=None, titulo="PROCESANDO", descripcion="PROCESANDO..."):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setFixedSize(480, 180)
        self.setModal(True)
        self._auto_cerrar = False

        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#161616"))
        self.setPalette(pal)
        self.setAutoFillBackground(True)

        ly = QVBoxLayout(self)
        ly.setContentsMargins(25, 20, 25, 20)
        ly.setSpacing(12)

        self.lbl_estado = QLabel(descripcion)
        self.lbl_estado.setStyleSheet(
            "color:#00ffcc; font-weight:bold; letter-spacing:2px; font-size:12px;"
        )
        self.lbl_estado.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_progreso = QLabel(f"0 / {total_archivos}")
        self.lbl_progreso.setStyleSheet(
            "color:#7fdbff; font-size:10px; letter-spacing:2px;"
        )
        self.lbl_progreso.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.bar = QProgressBar()
        self.bar.setRange(0, max(1, total_archivos))
        self.bar.setValue(0)
        self.bar.setTextVisible(True)
        self.bar.setStyleSheet(
            "QProgressBar { background:#050505; color:#fff; "
            "border:1px solid #555; padding:1px; text-align:center; }"
            "QProgressBar::chunk { background: qlineargradient("
            "x1:0,y1:0,x2:1,y2:0, stop:0 #007a66, stop:1 #00ffcc); }"
        )

        sub = QLabel("UFULU SUIT · PROCESO EN CURSO")
        sub.setStyleSheet("color:#888; font-size:9px; letter-spacing:2px;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        ly.addWidget(self.lbl_estado)
        ly.addWidget(self.lbl_progreso)
        ly.addWidget(self.bar)
        ly.addWidget(sub)

        self.progreso_actualizado.connect(self._on_progreso_actualizado)

    def _on_progreso_actualizado(self, actual: int, total: int):
        self.bar.setMaximum(max(1, total))
        self.bar.setValue(actual)
        self.lbl_progreso.setText(f"{actual} / {total}")
        if actual >= total:
            self.lbl_progreso.setText("FINALIZADO")
            if not self._auto_cerrar:
                self._auto_cerrar = True
                QTimer.singleShot(700, self.accept)

    def update_prog(self, actual: int, total: int):
        self.progreso_actualizado.emit(actual, total)

class VUMeter(QWidget):
    """VU Meter estilo mesa de mezclas con LEDs."""
    def __init__(self, parent=None, num_leds=20):
        super().__init__(parent)
        self._valor = 0.0
        self._num_leds = num_leds
        self.setFixedHeight(360)
        self.setMinimumWidth(250)

    def setValue(self, valor):
        self._valor = max(0.0, min(1.0, float(valor)))
        self.update()

    def minimumSizeHint(self):
        return QSize(260, 36)

    def sizeHint(self):
        return QSize(400, 36)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        margin = 1
        spacing = 2
        num = self._num_leds
        total_spacing = spacing * (num - 1)

        # Dos filas: ocupar todo el alto con dos hileras
        filas = 2
        gap = 1
        led_h = (h - margin * 2 - gap * (filas - 1)) // filas
        led_w = max(5, (w - margin * 2 - total_spacing) // num)

        # Fondo
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 10, 10))
        p.drawRoundedRect(0, 0, w, h, 3, 3)

        # Borde
        p.setPen(QPen(QColor(80, 80, 80), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(0, 0, w-1, h-1, 3, 3)

        # LEDs - dos filas
        tg = 0.55
        ta = 0.78
        for fila in range(filas):
            y0 = margin + fila * (led_h + gap)
            valor_fila = self._valor
            for i in range(num):
                x = margin + i * (led_w + spacing)
                nivel = (i + 1) / num
                if nivel <= valor_fila:
                    if nivel <= tg:
                        color = QColor(0, 220, 0)
                    elif nivel <= ta:
                        color = QColor(255, 200, 0)
                    else:
                        color = QColor(255, 30, 30)
                else:
                    color = QColor(25, 25, 25)
                p.setBrush(color)
                p.setPen(QPen(QColor(5, 5, 5), 1))
                p.drawRoundedRect(x, y0, led_w, led_h, 1, 1)
        p.end()

# -------------------------------------------------------
# StatusLed · LED indicador de estado (A.F. / A.E.M.)
# -------------------------------------------------------
class StatusLed(QWidget):
    """
    LED de 3 estados:
      - 'off'    : gris apagado
      - 'blink'  : parpadea (animado)
      - 'on'     : fijo, un tono más claro
    """
    def __init__(self, label, color_on="#00aaff", parent=None):
        super().__init__(parent)
        self._color_off = QColor("#333333")
        self._color_on = QColor(color_on)
        self._color_blink = self._color_on.lighter(150)
        self._state = "off"
        self._blink_state = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._toggle_blink)
        self._apply_scale()
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._apply_scale)
        except ImportError:
            pass
        self.setToolTip(label)

    def _apply_scale(self):
        try:
            from utils.scale_manager import scale
            s = scale.size_px(2.5, "min")
        except ImportError:
            s = 30
        self.setFixedSize(max(16, s), max(16, s))
        self.update()

    def set_state(self, state):
        """
        'off', 'blink', 'on'
        """
        if state == self._state:
            return
        self._state = state
        if state == "blink":
            self._blink_state = True
            self._timer.start(500)
        else:
            self._timer.stop()
        self.update()

    def _toggle_blink(self):
        self._blink_state = not self._blink_state
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._state == "off":
            color = self._color_off
        elif self._state == "blink":
            color = self._color_blink if self._blink_state else self._color_off
        else:
            color = self._color_on.lighter(150)
        p.setBrush(color)
        p.setPen(QPen(color.darker(150), 1))
        p.drawEllipse(1, 1, 20, 20)
        p.end()


# -------------------------------------------------------
# LedCircle - LED circular con QPainter (nunca cuadrado)
# -------------------------------------------------------
class LedCircle(QWidget):
    """LED circular que se pinta con QPainter, con color on/off.
    Diseñado para barras de avance: se actualiza llamando a set_on()."""
    def __init__(self, color_on: QColor, parent=None):
        super().__init__(parent)
        self._color_on = color_on
        self._color_off = QColor(34, 34, 51)
        self._encendido = False
        self.setMinimumSize(4, 4)

    def set_on(self, encendido: bool):
        if encendido != self._encendido:
            self._encendido = encendido
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        lado = min(w, h) - 2
        if lado < 2:
            lado = 2
        x = (w - lado) / 2
        y = (h - lado) / 2
        color = self._color_on if self._encendido else self._color_off
        p.setBrush(color)
        p.setPen(QPen(color.darker(130), 1))
        p.drawEllipse(int(x), int(y), int(lado), int(lado))
        p.end()


# -------------------------------------------------------
# Dialogos modales
# -------------------------------------------------------
def about_v337(parent):
    QMessageBox.information(parent, _("about_title"), _("about_text"))

def abrir_dialogo_historico(parent, db):
    import json
    try:
        hist = db.listar_historial(getattr(parent, '_cfg_historial', 50))
    except Exception as e:
        QMessageBox.critical(parent, "HISTORICO", str(e)); return
    if not hist:
        QMessageBox.information(parent, "HISTORICO", "Sin sesiones registradas."); return
    msg = "ULTIMAS SESIONES:\n\n"
    for h in hist[:20]:
        stars = "*" * int(h.get("rating") or 0)
        msg += f"#{h['id']}  {h['timestamp']}  {stars}\n"
        try:
            p = json.loads(h.get("params") or "{}")
            msg += f"   {p.get('luz','-')} / {p.get('momento','-')} / {p.get('estilo','-')} / {p.get('duracion','-')} min\n"
        except:
            pass
        if h.get("notas_sesion"):
            msg += f"   (notas: {h['notas_sesion'][:90]})\n"
    QMessageBox.information(parent, "HISTORICO", msg)

def abrir_diagnostico_salud(parent, db):
    problemas = db.diagnosticar_salud_maleta()
    if not problemas:
        QMessageBox.information(parent, "SALUD", "Todos los temas en orden."); return
    msg = f"{len(problemas)} TEMAS CON PROBLEMAS:\n\n"
    for path, fn, probs in problemas[:30]:
        msg += f"- {fn[:40]}: {', '.join(probs)}\n"
    if len(problemas) > 30:
        msg += f"\n... y {len(problemas)-30} mas"
    QMessageBox.warning(parent, "SALUD MALETA", msg)

def abrir_dashboard_estadisticas(parent, db):
    s = db.get_stats()
    if s['total'] == 0:
        QMessageBox.information(parent, "STATS", "Sin datos."); return
    msg = f"TOTAL: {s['total']} TEMAS\n\n"
    msg += f"DIA: {s['luz_dist']['DIA']} | NOCHE: {s['luz_dist']['NOCHE']}\n\n"
    msg += "TOP 5 ESTILOS:\n"
    for est, c in s['estilo_dist'][:5]:
        msg += f"  - {est}: {c}\n"
    msg += "\nTOP 5 BUCKETS BPM:\n"
    for b, c in sorted(s['bpm_hist'].items(), key=lambda x: -x[1])[:5]:
        msg += f"  - {b}-{b+5} BPM: {c}\n"
    QMessageBox.information(parent, "ESTADISTICAS", msg)

def abrir_dialogo_templates(parent, db, setter_callback=None):
    try:
        templates = db.listar_templates()
    except Exception as e:
        QMessageBox.critical(parent, "PLANTILLAS", str(e))
        return
    dlg = QDialog(parent)
    dlg.setWindowTitle("PLANTILLAS DE SESION")
    dlg.resize(560, 380)
    ly = QVBoxLayout(dlg)
    lst = QListWidget()
    for t in templates:
        lst.addItem(f"{t['name']}  |  {t['luz']} / {t['momento']} / {t['estilo']} / {t['densidad']} / {t['duracion']} min")
    ly.addWidget(QLabel("PLANTILLAS GUARDADAS:"))
    ly.addWidget(lst)
    btns = QHBoxLayout()
    b_load = QPushButton("CARGAR EN CURADURIA")
    b_save = QPushButton("GUARDAR ACTUAL COMO...")
    b_del = QPushButton("BORRAR")
    b_close = QPushButton("CERRAR")
    for b in (b_load, b_save, b_del, b_close):
        btns.addWidget(b)
    ly.addLayout(btns)

    def cargar():
        row = lst.currentRow()
        if row < 0 or row >= len(templates):
            return
        t = templates[row]
        if setter_callback:
            setter_callback(t["luz"], t["momento"], t["estilo"], t["densidad"], str(t["duracion"]))
        dlg.accept()

    def guardar():
        name, ok = QInputDialog.getText(dlg, "NOMBRE PLANTILLA", "Nombre:")
        if not ok or not name.strip():
            return
        db.guardar_template(name.strip(), "", "", "", "", "")
        QMessageBox.information(dlg, "PLANTILLA", f"Plantilla '{name}' guardada.")
        dlg.accept()

    def borrar():
        row = lst.currentRow()
        if row < 0 or row >= len(templates):
            return
        db.borrar_template(templates[row]["name"])
        QMessageBox.information(dlg, "PLANTILLA", "Borrada.")
        dlg.accept()

    b_load.clicked.connect(cargar)
    b_save.clicked.connect(guardar)
    b_del.clicked.connect(borrar)
    b_close.clicked.connect(dlg.reject)
    dlg.exec()


class PantallaCarga(QDialog):
    """Dialog modal con barra de progreso, estilo CRT monocromo verde.
    Reutilizable para cualquier proceso pesado de carga."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("UFULU SUIT - CARGANDO")
        self.setFixedSize(520, 260)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

        ly = QVBoxLayout(self)
        ly.setContentsMargins(20, 20, 20, 20)
        ly.setSpacing(10)

        # --- TÍTULO (serigrafía Gabriela) ---
        lbl_titulo = QLabel("CARGANDO COLECCIÓN UFULU")
        lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titulo.setStyleSheet("color: #E0A83A; background: transparent;")
        lbl_titulo.setFont(get_serigraphy_font(16, bold=True))
        ly.addWidget(lbl_titulo)

        # --- PANTALLA CRT con info + barra ---
        self.lbl_info = QLabel("Preparando metadatos...")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_info.setStyleSheet("color: #00ff41; background: transparent;")
        self.lbl_info.setFont(get_console_font(12, bold=False))

        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        self.barra.setFixedHeight(18)
        self.barra.setTextVisible(True)
        self.barra.setStyleSheet("""
            QProgressBar {
                background: #0a1a0a; color: #00ff41;
                border: 1px solid #003300; padding: 1px; text-align: center;
                font-family: "Workbench", monospace; font-size: 10px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #003300, stop:1 #00ff41);
            }
        """)

        inner = QWidget()
        inner.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        inner.setAutoFillBackground(False)
        inner_ly = QVBoxLayout(inner)
        inner_ly.setContentsMargins(10, 10, 10, 10)
        inner_ly.addWidget(self.lbl_info)
        inner_ly.addWidget(self.barra)

        screen = MonochromeScreen(scanlines=True, titulo="PROGRESO")
        screen.setWidget(inner)
        ly.addWidget(screen, stretch=1)

        # --- SUBTÍTULO ---
        lbl_sub = QLabel("SISTEMA CENTRALIZADO DE METADATOS")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setStyleSheet("color: #7A6B3A; background: transparent;")
        lbl_sub.setFont(get_console_font(8, bold=False))
        ly.addWidget(lbl_sub)

    def actualizar(self, mensaje, pct=None):
        self.lbl_info.setText(mensaje)
        if pct is not None:
            self.barra.setRange(0, 100)
            self.barra.setValue(pct)

    def center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen:
            rect = screen.availableGeometry()
            self.move(
                rect.center().x() - self.width() // 2,
                rect.center().y() - self.height() // 2
            )

    def paintEvent(self, event):
        """Pinta fondo verde oscuro CRT para todo el diálogo."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        p.fillRect(0, 0, w, h, QColor(8, 20, 8))

        p.setPen(QPen(QColor(12, 35, 12), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(2, 2, w - 5, h - 5, 6, 6)

        gradient = QRadialGradient(w / 2, h / 2, max(w, h) * 0.7)
        gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
        gradient.setColorAt(0.6, QColor(0, 0, 0, 0))
        gradient.setColorAt(0.85, QColor(0, 0, 0, 60))
        gradient.setColorAt(1.0, QColor(0, 0, 0, 140))
        p.fillRect(3, 3, w - 6, h - 6, QBrush(gradient))

        p.end()
        super().paintEvent(event)


# -------------------------------------------------------
# SpritesheetKnob: potenciometro basado en spritesheet CRT
# -------------------------------------------------------
class SpritesheetKnob(QWidget):
    """
    Knob rotatorio basado en spritesheet (potenciometro2.png).

    Carga un spritesheet de frames (50x50 c/u) apilados verticalmente
    y muestra el frame correspondiente al valor actual.

    API compatible con QDial:
        setRange(min, max), minimum(), maximum()
        setValue(v), value()
        valueChanged(int)
        setFixedSize(w, h)  -- escala el sprite al tamaño del widget
    """

    valueChanged = pyqtSignal(int)

    _FRAME_W = 50
    _FRAME_H = 50

    def __init__(self, parent=None):
        super().__init__(parent)
        self._min = 0
        self._max = 99
        self._value = 0
        self._frames = []
        self._pixmap_escalado = None
        self._cache_size = None
        self._num_frames = 0

        # Cargar spritesheet
        self._cargar_spritesheet()

        # Tamaño por defecto
        self.setFixedSize(55, 55)

        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _cargar_spritesheet(self):
        """Divide el spritesheet en frames individuales (calcula dinamicamente)."""
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ruta = os.path.join(base, "assets", "potenciometro2.png").replace("\\", "/")
        if not os.path.exists(ruta):
            self._frames = []
            return

        sheet = QPixmap(ruta)
        if sheet.isNull():
            self._frames = []
            return

        fw = self._FRAME_W
        fh = self._FRAME_H
        sheet_h = sheet.height()
        self._num_frames = sheet_h // fh
        self._max = self._num_frames - 1
        self._frames = []
        for i in range(self._num_frames):
            frame = sheet.copy(0, i * fh, fw, fh)
            self._frames.append(frame)

    def setRange(self, min_val, max_val):
        """Establece el rango de valores."""
        self._min = min_val
        self._max = max_val
        if self._value < min_val:
            self.setValue(min_val)
        elif self._value > max_val:
            self.setValue(max_val)

    def minimum(self):
        return self._min

    def maximum(self):
        return self._max

    def setValue(self, value):
        """Establece el valor y emite valueChanged si cambia."""
        old = self._value
        self._value = max(self._min, min(self._max, value))
        if self._value != old:
            self.valueChanged.emit(self._value)
            self.update()

    def value(self):
        return self._value

    def _frame_index(self):
        """Calcula el índice de frame según el valor actual."""
        nf = max(1, self._num_frames)
        rango = max(1, self._max - self._min)
        proporcion = (self._value - self._min) / rango
        idx = int(proporcion * (nf - 1))
        return max(0, min(nf - 1, idx))

    def setFixedSize(self, w, h):
        """Redefine setFixedSize para invalidar caché de escalado."""
        self._cache_size = None
        self._pixmap_escalado = None
        super().setFixedSize(w, h)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w = self.width()
        h = self.height()

        if not self._frames:
            # Sin spritesheet: dibujar placeholder
            p.setPen(QPen(QColor(80, 80, 80), 1))
            p.setBrush(QColor(20, 20, 30))
            p.drawEllipse(2, 2, w - 4, h - 4)
            p.setPen(QColor(40, 200, 40))
            p.setFont(get_console_font(8, bold=True))
            p.drawText(event.rect(), Qt.AlignmentFlag.AlignCenter, f"{self._value}")
            p.end()
            return

        idx = self._frame_index()
        frame = self._frames[idx]

        # Escalar si el tamaño del widget difiere del frame original
        if frame.width() != w or frame.height() != h:
            if self._cache_size != (w, h) or self._pixmap_escalado is None:
                self._pixmap_escalado = frame.scaled(
                    w, h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self._cache_size = (w, h)
            pix = self._pixmap_escalado
        else:
            pix = frame

        # Centrar el sprite escalado
        x_off = (w - pix.width()) // 2
        y_off = (h - pix.height()) // 2
        p.drawPixmap(x_off, y_off, pix)

        p.end()

    def wheelEvent(self, event):
        """Rueda del ratón: mueve el valor en incrementos.
        Los usuarios pueden sobrescribir este método para comportamiento personalizado."""
        delta = event.angleDelta().y()
        step = max(1, (self._max - self._min) // 100)
        if delta > 0:
            self.setValue(self._value + step)
        elif delta < 0:
            self.setValue(self._value - step)


# ═══════════════════════════════════════════════════════════
#  CONTADOR DE TAMBOR MECÁNICO (odómetro analógico)
# ═══════════════════════════════════════════════════════════

class ContadorTambor(QWidget):
    """Un dígito de odómetro mecánico: tambor con números blancos
    visto a través de una ventana biselada empotrada en panel metálico."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._digito = 0
        self._destino = 0
        self._offset = 0.0
        self._animando = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        return QSize(18, 34)

    def minimumSizeHint(self):
        return QSize(12, 22)

    def set_digito(self, valor, animar=True):
        valor = max(0, min(9, int(valor)))
        if valor == self._digito and not self._animando:
            return
        if animar and valor != self._digito:
            self._destino = valor
            self._offset = 0.0
            self._animando = True
            self._timer.start(16)
        else:
            self._digito = valor
            self._animando = False
            self._timer.stop()
            self._offset = 0.0
        self.update()

    def _tick(self):
        self._offset += 0.12
        if self._offset >= 1.0:
            self._offset = 0.0
            self._digito = self._destino
            self._animando = False
            self._timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        if w < 6 or h < 6:
            p.end(); return

        # ── Dimensiones derivadas ──
        marco = max(1.5, w * 0.08)          # grosor del marco metálico
        bisel = max(1.0, marco * 0.55)      # ancho del bisel interior
        radio = max(1.5, w * 0.10)          # radio de esquina

        # Rectángulo exterior del marco
        rx, ry = 0.5, 0.5
        rw, rh = w - 1.0, h - 1.0
        outer = QRectF(rx, ry, rw, rh)

        # ── 1. Fondo del panel (gris metálico cálido) ──
        grad_panel = QLinearGradient(0, 0, 0, h)
        grad_panel.setColorAt(0.0, QColor(145, 142, 135))
        grad_panel.setColorAt(0.5, QColor(155, 152, 145))
        grad_panel.setColorAt(1.0, QColor(138, 135, 128))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_panel))
        p.drawRoundedRect(outer, radio, radio)

        # ── 2. Marco biselado (efecto 3D hundido) ──
        # Borde exterior oscuro
        p.setPen(QPen(QColor(55, 53, 50), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(outer, radio, radio)

        # Bisel interior: 4 líneas (arriba/izq = sombra, abajo/der = luz)
        # Línea superior (sombra — el borde está en penumbra)
        path_sup = QPainterPath()
        path_sup.moveTo(rx + radio, ry + marco)
        path_sup.lineTo(rx + rw - radio, ry + marco)
        p.setPen(QPen(QColor(70, 68, 63), bisel))
        p.drawPath(path_sup)

        # Línea izquierda (sombra)
        path_izq = QPainterPath()
        path_izq.moveTo(rx + marco, ry + radio)
        path_izq.lineTo(rx + marco, ry + rh - radio)
        p.drawPath(path_izq)

        # Línea inferior (luz — refleja la luz)
        p.setPen(QPen(QColor(185, 182, 172), bisel))
        path_inf = QPainterPath()
        path_inf.moveTo(rx + radio, ry + rh - marco)
        path_inf.lineTo(rx + rw - radio, ry + rh - marco)
        p.drawPath(path_inf)

        # Línea derecha (luz)
        path_der = QPainterPath()
        path_der.moveTo(rx + rw - marco, ry + radio)
        path_der.lineTo(rx + rw - marco, ry + rh - radio)
        p.drawPath(path_der)

        # ── 3. Ventana interior (hueco oscuro) ──
        vx = rx + marco
        vy = ry + marco
        vw = rw - marco * 2
        vh = rh - marco * 2
        ventana = QRectF(vx, vy, vw, vh)
        vr = max(1.0, radio - marco)

        # Fondo del hueco: muy oscuro, casi negro
        grad_hueco = QLinearGradient(0, vy, 0, vy + vh)
        grad_hueco.setColorAt(0.0, QColor(12, 11, 10))
        grad_hueco.setColorAt(0.3, QColor(20, 19, 17))
        grad_hueco.setColorAt(0.7, QColor(18, 17, 15))
        grad_hueco.setColorAt(1.0, QColor(10, 9, 8))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_hueco))
        p.drawRoundedRect(ventana, vr, vr)

        # ── 4. Superficie del tambor ──
        # Margen lateral dentro de la ventana
        margen_lat = max(1.0, vw * 0.06)
        drum_l = vx + margen_lat
        drum_r = vx + vw - margen_lat
        drum_w = drum_r - drum_l

        # Cilindro: centro más claro (más cerca), bordes más oscuros
        grad_tambor = QLinearGradient(drum_l, 0, drum_r, 0)
        grad_tambor.setColorAt(0.0, QColor(22, 21, 19))
        grad_tambor.setColorAt(0.25, QColor(40, 38, 35))
        grad_tambor.setColorAt(0.50, QColor(52, 50, 46))
        grad_tambor.setColorAt(0.75, QColor(38, 36, 33))
        grad_tambor.setColorAt(1.0, QColor(20, 19, 17))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_tambor))
        p.drawRect(QRectF(drum_l, vy + 1, drum_w, vh - 2))

        # Líneas de textura del tambor (horizontales)
        paso_linea = max(2.5, h / 14.0)
        p.setPen(QPen(QColor(70, 68, 62, 35), 0.5))
        yl = vy + paso_linea
        while yl < vy + vh - 1:
            p.drawLine(QPointF(drum_l + 1.5, yl), QPointF(drum_r - 1.5, yl))
            yl += paso_linea

        # ── 5. Dígitos (recortados a la ventana) ──
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(ventana.adjusted(0.5, 0.5, -0.5, -0.5), vr, vr)
        p.setClipPath(clip)

        tam_fuente = max(7, min(14, int(h * 0.36)))
        font = get_serigraphy_font(tam_fuente, bold=True)
        p.setFont(font)
        fm = p.fontMetrics()

        actual = self._digito
        anterior = (actual - 1) % 10
        siguiente = (actual + 1) % 10

        # ── Centrado manual preciso de cada dígito ──
        # baseline = centro_vertical + (ascent - descent) / 2
        centro_y  = vy + vh / 2.0
        centro_arriba = vy - vh * 0.25
        centro_abajo  = vy + vh * 0.75
        ajuste = (fm.ascent() - fm.descent()) / 2.0

        def _dibujar_digito(texto, cx, color):
            """Dibuja un dígito centrado horizontal y verticalmente en cx."""
            p.setPen(color)
            tw = fm.horizontalAdvance(texto)
            tx = drum_l + (drum_w - tw) / 2.0
            ty = cx + ajuste
            p.drawText(QPointF(tx, ty), texto)

        if self._animando:
            dy = self._offset * vh
            # Dígito siguiente entrando desde arriba
            alpha_sig = int(160 + 60 * self._offset)
            _dibujar_digito(str(siguiente),
                           vy - vh * 0.55 - dy + vh + vh * 0.35,
                           QColor(200, 198, 188, min(255, alpha_sig)))
            # Dígito actual saliendo hacia abajo
            alpha_act = int(255 * (1.0 - self._offset))
            _dibujar_digito(str(actual),
                           vy + vh * 0.12 - dy + vh * 0.35,
                           QColor(235, 232, 220, max(0, alpha_act)))
        else:
            _dibujar_digito(str(actual),    centro_y,      QColor(238, 235, 222))
            _dibujar_digito(str(anterior),  centro_arriba, QColor(75, 73, 67))
            _dibujar_digito(str(siguiente), centro_abajo,  QColor(70, 68, 62))

        p.restore()

        # ── 6. Sombras de profundidad (curvatura del tambor) ──
        # Sombra superior: el tambor se aleja hacia arriba → oscuridad
        grad_sup = QLinearGradient(0, vy, 0, vy + vh * 0.28)
        grad_sup.setColorAt(0.0, QColor(0, 0, 0, 200))
        grad_sup.setColorAt(0.35, QColor(0, 0, 0, 90))
        grad_sup.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad_sup))
        p.drawRoundedRect(ventana.adjusted(0.5, 0.5, -0.5, -0.5), vr, vr)

        # Sombra inferior
        grad_inf = QLinearGradient(0, vy + vh * 0.72, 0, vy + vh)
        grad_inf.setColorAt(0.0, QColor(0, 0, 0, 0))
        grad_inf.setColorAt(0.55, QColor(0, 0, 0, 75))
        grad_inf.setColorAt(1.0, QColor(0, 0, 0, 185))
        p.setBrush(QBrush(grad_inf))
        p.drawRoundedRect(ventana.adjusted(0.5, 0.5, -0.5, -0.5), vr, vr)

        p.end()


class ContadorDoble(QWidget):
    """Contador mecánico doble: dos odómetros de 5 dígitos
    empotrados en panel metálico, con ruedas de ajuste y tornillería."""

    _textura = None
    _screws = None

    @classmethod
    def _cargar_assets(cls):
        if cls._textura is None:
            from ui.lateral_panel import Spritesheet
            assets = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'assets', 'Modulo_lateral')
            tex_path = os.path.join(assets, 'textura_1.png')
            cls._textura = QPixmap(tex_path) if os.path.exists(tex_path) else None
            screw_path = os.path.join(assets, 'screw.png')
            if os.path.exists(screw_path):
                cls._screws = Spritesheet('screw.png', 10, 'vertical')
            else:
                cls._screws = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cargar_assets()
        self._actual = 0
        self._total = 0
        self._tambores_actual = []
        self._tambores_total = []
        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(14, 16, 14, 14)
        ly.setSpacing(4)

        # ── Fila de tambores ──
        row = QHBoxLayout()
        row.setSpacing(0)

        # Grupo izquierdo: 5 tambores ANALIZADOS
        for i in range(5):
            t = ContadorTambor()
            self._tambores_actual.append(t)
            row.addWidget(t)

        # Espaciador metálico entre grupos
        row.addSpacing(4)

        # Grupo derecho: 5 tambores TOTAL
        for i in range(5):
            t = ContadorTambor()
            self._tambores_total.append(t)
            row.addWidget(t)

        ly.addLayout(row)

        # ── Etiquetas ──
        lbls = QHBoxLayout()
        lbls.setSpacing(0)
        la = QLabel("ANALIZADOS")
        la.setAlignment(Qt.AlignmentFlag.AlignCenter)
        la.setStyleSheet("color:#0F0F0F; background:transparent; font-size:5px; font-weight:bold;")
        lbls.addWidget(la, 5)
        lbls.addSpacing(4)
        lt = QLabel("TOTAL")
        lt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lt.setStyleSheet("color:#0F0F0F; background:transparent; font-size:5px; font-weight:bold;")
        lbls.addWidget(lt, 5)
        ly.addLayout(lbls)

    def set_progreso(self, actual, total):
        if total == self._total and actual == self._actual:
            return
        self._actual = actual
        self._total = total

        def _set(tambores, valor):
            s = str(max(0, min(99999, int(valor)))).zfill(5)
            for i, t in enumerate(tambores):
                t.set_digito(int(s[i]), animar=True)

        _set(self._tambores_actual, actual)
        _set(self._tambores_total, total)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if w < 40 or h < 30:
            p.end(); return

        # ── 1. Textura metálica cepillada (misma que RackGroupBox) ──
        if self._textura and not self._textura.isNull():
            p.drawPixmap(0, 0, w, h, self._textura)

        # ── 2. Borde negro mate con esquinas redondeadas ──
        lw = 8
        cr = 6
        p.setPen(QPen(QColor(10, 10, 10), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(lw, 10, w - 2 * lw, h - 10 - lw, cr, cr)

        # ── 3. Tornillos (mismo spritesheet que RackGroupBox) ──
        if self._screws and self._screws.frame_count() > 0:
            s = 14
            m = 2
            esquinas = [(m, m), (w - s - m, m), (m, h - s - m), (w - s - m, h - s - m)]
            for i, (sx, sy) in enumerate(esquinas):
                tornillo = self._screws.frame(i * 3 % self._screws.frame_count())
                if not tornillo.isNull():
                    p.drawPixmap(sx, sy, s, s, tornillo)

        # ── 4. Divisor metálico: centrado en el hueco entre ambos grupos ──
        if self._tambores_actual and self._tambores_total:
            fin_izq = self._tambores_actual[-1].x() + self._tambores_actual[-1].width()
            ini_der = self._tambores_total[0].x()
            div_x = int((fin_izq + ini_der) / 2.0)
        else:
            div_x = int(w * 0.50)
        p.setPen(QPen(QColor(100, 97, 90), 2))
        p.drawLine(div_x, 16, div_x, h - 18)
        p.setPen(QPen(QColor(80, 78, 72), 1))
        p.drawLine(div_x + 2, 16, div_x + 2, h - 18)

        p.end()