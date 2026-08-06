# ufulu_style.py
# UFULU SUIT v1.0 - ESTILO UNICO FIJO + ASSETS VISUALES
# =====================================================
# Fondo texturizado fotorealista para toda la app.
# Utiliza todos los assets PNG disponibles en assets/

from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QWidget, QStyle, QStyledItemDelegate
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QSize
from PyQt6.QtGui import (QPainter, QColor, QPen, QBrush, QFont, QPixmap,
                          QRadialGradient, QLinearGradient, QPaintEvent)
from utils.ufulu_fonts import get_console_font, get_serigraphy_font, get_console_css_size

import os


def asset_path(relative_path):
    """
    Resuelve una ruta relativa a 'assets/' a una ruta absoluta
    con barras normales '/' para QSS.
    """
    base = os.path.dirname(os.path.abspath(__file__))  # utils/
    project_root = os.path.dirname(base)                 # raiz del proyecto
    full = os.path.join(project_root, "assets", relative_path)
    return full.replace("\\", "/")


# ============================================================
# CUES: 8 colores + nombres para M1..M8
# ============================================================
CUE_COLORS = [
    "#FF4444",  # M1 - INTRO (rojo)
    "#44FF44",  # M2 - BUILD (verde)
    "#4488FF",  # M3 - DROP (azul)
    "#FFAA44",  # M4 - BREAK (naranja)
    "#FF44FF",  # M5 - OUTRO (magenta)
    "#44FFFF",  # M6 (cian)
    "#FF8844",  # M7 (naranja intenso)
    "#8844FF",  # M8 (violeta)
]

CUE_NAMES = ["INTRO", "BUILD", "DROP", "BREAK", "OUTRO", "M6", "M7", "M8"]


# ============================================================
# STYLESHEET GLOBAL expandido con todos los assets
# ============================================================

# ============================================================
# PANTALLA MONOCROMO VERDE (CRT antiguo)
# ============================================================

class MonochromeScreen(QFrame):
    """Contenedor tipo pantalla CRT monocromo verde.
    
    Envuelve cualquier widget interior dandole aspecto de
    pantalla de tubo antiguo: fondo oscuro verdoso, bordes
    biselados y opcionalmente lineas de barrido (scanlines).
    
    Uso:
        pantalla = MonochromeScreen()
        tree = QTreeWidget()
        pantalla.setWidget(tree)
    """

    def __init__(self, parent=None, scanlines=True, titulo=""):
        super().__init__(parent)
        self._scanlines = scanlines
        self._titulo = titulo
        self._scan_pos = 0
        self._inner_widget = None
        
        # WA_OpaquePaintEvent: Qt salta el pintado del estilo global (textura plateada).
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        
        # Layout interno: margen generoso
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(10, 10, 10, 10)
        self._layout.setSpacing(0)
        
                # OVERLAY transparente para efectos CRT (scanlines, brillo, reflejo)
        # Se pinta SIEMPRE encima del contenido como el vidrio del monitor
        self._overlay = _CrtOverlay(self)
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._overlay.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._overlay.setStyleSheet("background: transparent;")
        self._overlay.lower()
        
        # Timer reposicionar overlay encima
        self._stack_timer = QTimer(self)
        self._stack_timer.timeout.connect(self._reposicionar_overlay)
        self._stack_timer.start(200)


    def setWidget(self, widget):
        """Establece el widget interior (tree, textedit, etc).
        El widget NO pinta su propio fondo - MonochromeScreen pinta debajo.
        Los efectos CRT (scanlines, brillo) van en overlay encima."""
        self._inner_widget = widget
        self._layout.addWidget(widget)
        
        # El widget debe ser TRANSPARENTE - el MonochromeScreen pinta el fondo
        widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        widget.setAutoFillBackground(False)
        widget.setStyleSheet(f"""
            color: #00ff41;
            font-family: "Workbench", monospace;
                font-size: {get_console_css_size()};
                background: transparent;
        """)
        
        # Viewport: transparente
        if hasattr(widget, 'viewport'):
            vp = widget.viewport()
            if vp:
                vp.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
                vp.setStyleSheet("color: #00ff41; background: transparent;")
        
        # Header de items (QTreeWidget, QTableWidget)
        if hasattr(widget, 'header'):
            hdr = widget.header()
            if hdr:
                hdr.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
                hdr.setStyleSheet("color: #00ff41; background: transparent;")
        
        # Reposicionar overlay encima
        self._reposicionar_overlay()
    
    
    def _reposicionar_overlay(self):
        """Mantiene overlay encima de todo y con el mismo tamano."""
        if self._overlay:
            self._overlay.raise_()
            self._overlay.setGeometry(self.rect())

    def setScanlines(self, activo):
        self._scanlines = activo
        if activo:
            self._overlay._scan_timer.start(50)
        else:
            self._overlay._scan_timer.stop()
            self._scan_pos = 0
        self._overlay.update()
    
    def _animar_scan(self):
        self._scan_pos = (self._scan_pos + 1) % 4
        if self._scanlines:
            self._overlay.update()
    
    def paintEvent(self, event):
        """Pinta solo fondo + bisel. Scanlines/brillo van en overlay encima."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # 1. Fondo verde oscuro solido (tapa la textura global)
        p.fillRect(0, 0, w, h, QColor(8, 20, 8))

        # 2. Borde exterior tipo bisel CRT
        p.setPen(QPen(QColor(12, 35, 12), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(1, 1, w - 3, h - 3, 8, 8)

        # 3. Bisel interior (profundidad de tubo)
        gradient = QRadialGradient(w / 2, h / 2, max(w, h) * 0.7)
        gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
        gradient.setColorAt(0.6, QColor(0, 0, 0, 0))
        gradient.setColorAt(0.85, QColor(0, 0, 0, 80))
        gradient.setColorAt(1.0, QColor(0, 0, 0, 180))
        p.fillRect(2, 2, w - 4, h - 4, QBrush(gradient))

        # 4. Titulo tipo serigrafia en el borde inferior derecho
        if self._titulo:
            p.setPen(QColor(0, 180, 50, 90))
            font = get_serigraphy_font(7, bold=False)
            p.setFont(font)
            p.drawText(2, h - 14, w - 6, 12,
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       self._titulo)
        p.end()
        
        # Reposicionar overlay
        self._reposicionar_overlay()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposicionar_overlay()


# ============================================================
# OVERLAY DE EFECTOS CRT (scanlines, brillo, reflejo)
# Se pinta SIEMPRE encima del contenido como vidrio de monitor
# ============================================================

class _CrtOverlay(QFrame):
    """Overlay transparente que pinta efectos CRT sobre el contenido.
    Actua como el 'vidrio' del monitor: barrido tipo CRT, reflejo, resplandor.
    
    El barrido es UNA SOLA LINEA horizontal que baja de arriba a abajo
    con intervalos e intensidad aleatorios (como CRT real)."""
    
    def __init__(self, screen):
        super().__init__(screen)
        self._screen = screen
        
        # Timers
        self._timer_barrido = QTimer(self)
        self._timer_barrido.timeout.connect(self._animar_barrido)
        self._timer_espera = QTimer(self)
        self._timer_espera.timeout.connect(self._iniciar_barrido)
        
        # Estado del barrido
        self._barrido_y = -10
        self._barrido_activo = False
        self._barrido_intensidad = 80
        self._barrido_velocidad = 3
        
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setStyleSheet("background: transparent;")
        
        # Arrancar con un primer barrido tras 1s
        QTimer.singleShot(1000, self._iniciar_barrido)
    
    def _iniciar_barrido(self):
        """Inicia un barrido desde la parte superior con valores aleatorios."""
        self._timer_espera.stop()
        self._timer_barrido.stop()
        self._barrido_y = 0
        self._barrido_activo = True
        import random
        self._barrido_intensidad = random.randint(15, 45)
        self._barrido_velocidad = random.randint(2, 5)
        self._timer_barrido.start(16)  # ~60 fps
    
    def _animar_barrido(self):
        """Avanza la linea de barrido hacia abajo."""
        if not self._barrido_activo:
            self._timer_barrido.stop()
            return
        h = self.height()
        self._barrido_y += self._barrido_velocidad
        if self._barrido_y > h + 8:
            self._barrido_activo = False
            self._timer_barrido.stop()
            import random
            pausa = random.randint(1500, 7000)
            self._timer_espera.start(pausa)
        self.update()
    
    def paintEvent(self, event):
        screen = self._screen
        if not screen:
            return
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
                # 1. LINEA DE BARRIDO UNICA (sutil)
        if self._barrido_activo:
            y0 = self._barrido_y
            alpha = self._barrido_intensidad
            # Glow suave alrededor de la linea
            for dy in range(-2, 3):
                y = y0 + dy
                if 0 <= y < h:
                    dist = abs(dy)
                    factor = max(0, 1.0 - dist / 3.0)
                    a = int(alpha * factor)
                    if a > 3:
                        p.setPen(QPen(QColor(100, 255, 120, a), 1))
                        p.drawLine(0, y, w, y)
        
        # 2. REFLEJO DE VIDRIO
        reflect = QLinearGradient(0, 0, w * 0.4, h * 0.5)
        reflect.setColorAt(0.0, QColor(255, 255, 255, 0))
        reflect.setColorAt(0.4, QColor(255, 255, 255, 8))
        reflect.setColorAt(0.5, QColor(255, 255, 255, 15))
        reflect.setColorAt(0.6, QColor(255, 255, 255, 8))
        reflect.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(0, 0, w, h, QBrush(reflect))
        
        # 3. RESPLANDOR FOSFORO
        glow = QRadialGradient(w / 2, h / 2, min(w, h) * 0.35)
        glow.setColorAt(0.0, QColor(20, 60, 20, 12))
        glow.setColorAt(0.7, QColor(10, 30, 10, 4))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, w, h, QBrush(glow))
        
        p.end()


# ============================================================
# DELEGATE CRT: pinta celdas de tabla en estilo terminal monocromo
# ============================================================

class CrtTableDelegate(QStyledItemDelegate):
    """Delegate que pinta celdas como terminal CRT: texto verde fosforo,
    bordes ascii, fondo transparente (lo pinta MonochromeScreen)."""

    COLOR_TEXT    = QColor(100, 240, 100)  # verde fosforo puro
    COLOR_HEAD_TX = QColor(160, 255, 160)
    COLOR_GRID    = QColor(22, 50, 22)    # bordes ASCII
    COLOR_SEL     = QColor(16, 40, 16)    # sutil contraste seleccion

    def paint(self, painter, option, index):
        painter.save()
        rect = option.rect
        col = index.column()

        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if is_selected:
            painter.fillRect(rect, self.COLOR_SEL)
        # NO pintar fondo cuando NO seleccionado - MonochromeScreen lo hace

        # Separador vertical ASCII (borde de terminal)
        painter.setPen(QPen(self.COLOR_GRID, 1))
        painter.drawLine(rect.right(), rect.top(), rect.right(), rect.bottom())

        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        # Verificar si el item tiene CheckStateRole (es checkable)
        chk_state = index.data(Qt.ItemDataRole.CheckStateRole)
        has_check = chk_state is not None and chk_state != Qt.CheckState.PartiallyChecked
        
        if col == 0 and has_check:
            # Columna check: simbolo ASCII (solo si el item es checkable)
            checked = (chk_state == Qt.CheckState.Checked)
            symbol = "[X]" if checked else "[ ]"
            painter.setPen(self.COLOR_HEAD_TX)
            painter.setFont(get_console_font(10, bold=True))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, symbol)
        else:
            painter.setPen(self.COLOR_TEXT)
            font = get_console_font(10, bold=False)
            painter.setFont(font)
            align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            painter.drawText(rect.adjusted(6, 0, -4, 0), align, text)

        painter.restore()

    def sizeHint(self, option, index):
        return QSize(80, 22)


def green_screen_stylesheet() -> str:
    """Devuelve QSS para widgets que deben verse como pantalla monocromo verde."""
    return """
        background-color: #0a1a0a;
        color: #00ff41;
                font-family: "Workbench", monospace;
                font-size: 12px;
                border: 1px solid #003300;
    """


# ============================================================
# STYLESHEET GLOBAL expandido con todos los assets
# ============================================================

def get_ufulu_stylesheet() -> str:
    """
    Devuelve el QSS global con texturas fotorealistas y assets.
    Usa rutas absolutas resueltas via asset_path().
    Los tamaños de fuente se calculan dinámicamente desde ScaleManager.
    """
    # Fuentes dinámicas desde ScaleManager
    try:
        from utils.scale_manager import scale
        _main_fs = scale.css_font_size(1.0)
        _header_fs = scale.css_font_size(1.4)
        _lcd_fs = scale.css_font_size(1.1)
        _group_fs = scale.css_font_size(0.8)
        _search_fs = scale.css_font_size(1.3)
        _btn_fs = scale.css_font_size(1.0)
        _input_fs = scale.css_font_size(1.1)
    except ImportError:
        _main_fs = "11px"
        _header_fs = "15px"
        _lcd_fs = "12px"
        _group_fs = "9px"
        _search_fs = "14px"
        _btn_fs = "10px"
        _input_fs = "12px"

    # --- Resolver rutas de assets ---
    TEX_FONDO     = asset_path("Modulo_lateral/textura_1.png")
    SCREW         = asset_path("screw.png")
    KNOB          = asset_path("potenciometro2.png")
    LED_VERDE     = asset_path("Modulo_lateral/led_verde.png")
    LED_AZUL      = asset_path("Modulo_lateral/led_azul.png")
    LED_NARANJA   = asset_path("Modulo_lateral/led_naranja.png")
    RED_BUTTON    = asset_path("Modulo_lateral/Red_Button.png")
    SELECTOR      = asset_path("Modulo_lateral/selector.png")

    # --- Plantilla QSS con placeholders ---
    qss = r"""
    /* ==========================================================
       UFULU SUIT v1.0 - ESTILO GLOBAL CON ASSETS FOTOREALISTAS
       ========================================================== */

    /* ---------- FONDO PRINCIPAL (textura_1) ---------- */
    QMainWindow, QWidget {{
        background-image: url({TEX_FONDO});
        background-repeat: repeat;
        background-position: top left;
        color: #E0A83A;
        font-family: "Workbench", monospace;
        font-size: {_main_fs};
    }}

    /* ---------- TOOLTIPS (fondo blanco, texto negro, bordes redondeados) ---------- */
    QToolTip {{
        background: #FFFFFF;
        background-image: none;
        color: #000000;
        border: 1px solid #CCCCCC;
        border-radius: 6px;
        padding: 4px 8px;
        font-family: "Segoe UI", sans-serif;
        font-size: 11px;
    }}

    QLabel {{
        color: #E0A83A;
        font-weight: 500;
        letter-spacing: 0.5px;
    }}

        /* ---------- HEADERS ---------- */
    QLabel#maletaHeader {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        color: #E0A83A;
        font-family: "Gabriela", serif;
        font-size: {_header_fs};
        font-weight: bold;
        padding: 12px;
        border: 1px solid #7A6B3A;
        border-radius: 3px;
        letter-spacing: 4px;
    }}

    /* ---------- DISPLAY LCD (verde monospace) ---------- */
    QLabel#timeLabel, QLabel.lcdSmall {{
        color: #A6FF9E;
        background: #1A2B1F;
        border: 1px solid #7A6B3A;
        border-radius: 2px;
        padding: 3px 8px;
        font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
        font-weight: bold;
        min-width: 60px;
        letter-spacing: 1px;
    }}

    QLabel#conteoMaleta {{
        color: #E0A83A;
        background: #1A2B1F;
        border: 1px solid #7A6B3A;
        padding: 4px 10px;
        font-family: "Workbench", monospace;
        font-weight: bold;
        font-size: {_lcd_fs};
        letter-spacing: 2px;
    }}

    /* ---------- TABS ---------- */
    QTabWidget::pane {
        background: transparent;
        border-top: 2px solid #E0A83A;
    }
    QTabBar::tab {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        color: #8E98A3;
        padding: 11px 28px;
        font-weight: bold;
        letter-spacing: 3px;
        border: 1px solid #7A6B3A;
        border-bottom: none;
    }
    QTabBar::tab:selected {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #263443);
        color: #E0A83A;
        border-top: 2px solid #E0A83A;
    }
    QTabBar::tab:hover { color: #E0A83A; }

        /* ---------- GROUP BOXES (base) ---------- */
    QGroupBox {
        border: 1px solid #E0A83A;
        margin-top: 14px;
        padding-top: 10px;
        background: rgba(26, 36, 48, 180);
        border-radius: 3px;
                font-family: "Gabriela", serif;
        font-weight: bold;
        color: #E0A83A;
        letter-spacing: 2px;
        font-size: {_group_fs};
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 8px;
        background: rgba(38, 52, 67, 200);
    }

    /* --- GROUP BOXES ESPECIFICOS CON TEXTURAS --- */
    QGroupBox#grpTabla,
    QGroupBox#grpContenido {
        border: 1px solid #E0A83A;
    }

    QGroupBox#grpBanco,
    QGroupBox#grp_q,
    QGroupBox#grpMontaje,
    QGroupBox#grpMaster {
        border: 1px solid #E0A83A;
    }

    QGroupBox#grpCtrls,
    QGroupBox#grpHtas {
        border: 1px solid #7A6B3A;
    }

        /* ---------- INPUTS ---------- */
    QLineEdit {
        background: #1A2B1F;
        color: #A6FF9E;
        border: 1px solid #7A6B3A;
        border-radius: 2px;
        padding: 5px 8px;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
        selection-background-color: #E0A83A;
        selection-color: #1A2430;
    }
    QLineEdit#buscadorMaleta {
        background: #1A2B1F;
        color: #A6FF9E;
                font-family: "Workbench", monospace;
        font-size: {_search_fs};
        border: 1px solid #4CFF88;
        padding: 7px;
        letter-spacing: 1px;
    }

    QComboBox {
        background: #1A2B1F;
        color: #A6FF9E;
        border: 1px solid #E0A83A;
        padding: 5px 8px;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
    }
    QComboBox::drop-down { border: none; width: 18px; }
    QComboBox QAbstractItemView {
        background: #1A2B1F;
        color: #A6FF9E;
        selection-background-color: #E0A83A;
        selection-color: #1A2430;
    }

    /* ---------- BOTONES (base) ---------- */
    QPushButton {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        color: #E0A83A;
        border: 1px solid #E0A83A;
        border-radius: 2px;
        padding: 7px 14px;
        font-weight: bold;
        letter-spacing: 1px;
    }
    QPushButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #6a727b,
                                    stop:1 #263443);
        color: #E0A83A;
        border: 1px solid #E0A83A;
    }
    QPushButton:pressed {
        background: #1A2430;
        color: #3CFF7A;
    }
    QPushButton:checked {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #006633, stop:1 #003319);
        color: #3CFF7A;
        border: 1px solid #3CFF7A;
    }

    /* --- BOTONES ESPECIALES CON ASSETS --- */
    QPushButton#btn_aem_carpeta,
    QPushButton#btn_aem_tema {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        border: 1px solid #4488FF;
        font-weight: bold;
        letter-spacing: 2px;
    }

    QPushButton#btn_inyectar,
    QPushButton#injectBtn {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #006633, stop:1 #003319);
        border: 1px solid #3CFF7A;
        color: #3CFF7A;
        font-weight: bold;
    }

    QPushButton#btn_organizar {
        border: 1px solid #FFAA44;
        letter-spacing: 1px;
    }

    QPushButton#btn_marcar_todos {
        border: 1px solid #44FFFF;
        letter-spacing: 1px;
    }

    QPushButton#btn_grabar_tags {
        border: 1px solid #44FF44;
        letter-spacing: 1px;
    }

    QPushButton#btn_bpm_ufulu {
        border: 1px solid #FF44FF;
        letter-spacing: 1px;
    }

    /* ---------- SLIDERS con imagen de fader ---------- */
    QSlider::groove:horizontal {
        background: #1A2B1F;
        border: 1px solid #7A6B3A;
        height: 6px;
        border-radius: 2px;
    }

    QSlider::handle:horizontal {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        border: 1px solid #E0A83A;
        width: 16px;
        height: 20px;
        margin: -8px 0;
        border-radius: 2px;
    }

    QSlider::groove:vertical {
        background: #1A2B1F;
        border: 1px solid #7A6B3A;
        width: 6px;
        border-radius: 2px;
    }

    QSlider::handle:vertical {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        border: 1px solid #E0A83A;
        width: 20px;
        height: 14px;
        margin: 0 -8px;
        border-radius: 2px;
    }

    QSlider::handle:horizontal:hover,
    QSlider::handle:vertical:hover {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #6a727b,
                                    stop:1 #263443);
        border: 1px solid #E0A83A;
    }

        /* ---------- TABLAS ---------- */
    QTableWidget {
        background: #1A2B1F;
        gridline-color: #1a3320;
        color: #A6FF9E;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
        selection-background-color: #E0A83A;
        selection-color: #1A2430;
        alternate-background-color: #0c1a14;
        border: 2px solid #7A6B3A;
        border-radius: 3px;
    }
    QTableWidget::item { padding: 4px; }
    QHeaderView::section {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                    stop:0 #3F566B,
                                    stop:1 #1A2430);
        color: #E0A83A;
        padding: 7px;
        border: 1px solid #7A6B3A;
                font-family: "Gabriela", serif;
        font-weight: bold;
        font-size: {_group_fs};
        letter-spacing: 2px;
    }

        /* ---------- TREE LATERAL (pantalla monocromo) ---------- */
    QTreeView {
        background: transparent;
        background-image: none;
        color: #00ff41;
        border: none;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
        outline: 0;
    }

    /* ---------- QTextEdit (consola monocromo) ---------- */
    QTextEdit {
        background: transparent;
        background-image: none;
        color: #00ff41;
        border: none;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
    }

    /* ---------- SCROLLBARS ---------- */
    QScrollBar:vertical {
        background: rgba(26, 36, 48, 180);
        width: 10px; margin: 0;
    }
    QScrollBar::handle:vertical {
        background: #E0A83A;
        min-height: 25px;
        border-radius: 2px;
    }
    QScrollBar::handle:vertical:hover { background: #E0A83A; }
    QScrollBar:horizontal {
        background: rgba(26, 36, 48, 180);
        height: 10px; margin: 0;
    }
    QScrollBar::handle:horizontal {
        background: #E0A83A;
        min-width: 25px;
        border-radius: 2px;
    }
    QScrollBar::handle:horizontal:hover { background: #E0A83A; }
    QScrollBar::add-line, QScrollBar::sub-line { background: none; border: none; }

    /* ---------- MENUBAR / MENUS ---------- */
    QMenuBar {
        background: rgba(26, 36, 48, 200);
        color: #E0A83A;
        border-bottom: 1px solid #7A6B3A;
        font-weight: bold;
        letter-spacing: 1px;
    }
    QMenuBar::item:selected {
        background: #3F566B;
        color: #E0A83A;
    }
    QMenu {
        background: rgba(26, 36, 48, 230);
        color: #E0A83A;
        border: 1px solid #E0A83A;
    }
    QMenu::item:selected {
        background: #E0A83A;
        color: #1A2430;
    }

    /* ---------- DIALOGOS ---------- */
    QDialog, QMessageBox { background: rgba(38, 52, 67, 220); }

    /* ---------- CHECKBOXES con estilo LED ---------- */
    QCheckBox {
        color: #E0A83A;
        letter-spacing: 1px;
        spacing: 6px;
    }
    QCheckBox::indicator {
        width: 16px;
        height: 16px;
        border: 1px solid #7A6B3A;
        background: #1A2B1F;
        border-radius: 3px;
    }
    QCheckBox::indicator:checked {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                    stop:0 #3CFF7A,
                                    stop:1 #1A5A2A);
        border: 1px solid #3CFF7A;
    }
    QCheckBox::indicator:hover {
        border: 1px solid #E0A83A;
    }

        /* ---------- PROGRESS BAR ---------- */
    QProgressBar {
        background: #1A2B1F;
        color: #E0A83A;
        border: 1px solid #E0A83A;
        text-align: center;
                font-family: "Workbench", monospace;
        font-size: {_lcd_fs};
    }
    QProgressBar::chunk {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                    stop:0 #3CFF7A,
                                    stop:1 #E0A83A);
    }

    /* ---------- FRAME / QFrame decorativos ---------- */
    QFrame#sepAmbar {
        color: #E0A83A;
        border: none;
        border-top: 1px solid #E0A83A;
    }
    """

    # --- Reemplazar placeholders de fuentes dinamicas ---
    qss = qss.replace("{_main_fs}", _main_fs)
    qss = qss.replace("{_header_fs}", _header_fs)
    qss = qss.replace("{_lcd_fs}", _lcd_fs)
    qss = qss.replace("{_group_fs}", _group_fs)
    qss = qss.replace("{_search_fs}", _search_fs)
    qss = qss.replace("{_btn_fs}", _btn_fs)
    qss = qss.replace("{_input_fs}", _input_fs)

    # --- Reemplazar placeholders con rutas absolutas ---
    qss = qss.replace("__TEX_FONDO__", TEX_FONDO)
    qss = qss.replace("__SCREW__", SCREW)
    qss = qss.replace("__KNOB__", KNOB)
    qss = qss.replace("__LED_VERDE__", LED_VERDE)
    qss = qss.replace("__LED_AZUL__", LED_AZUL)
    qss = qss.replace("__LED_NARANJA__", LED_NARANJA)
    qss = qss.replace("__RED_BUTTON__", RED_BUTTON)
    qss = qss.replace("__SELECTOR__", SELECTOR)

    return qss
