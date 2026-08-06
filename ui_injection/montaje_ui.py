# montaje_ui.py - Modulo de inyeccion de UI de Montaje
import os, numpy as np
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from widgets.ufulu_widgets import PlasticLedButton
from widgets.rodec import RodecKnob
from utils.ufulu_fonts import get_console_css, get_serigraphy_css
from utils.ufulu_style import MonochromeScreen
from ui.lateral_panel import RackGroupBox
from utils.scale_manager import scale


class _ChasisMontaje(QWidget):
    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


class _WaveView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = None
    def set_data(self, data, sr=None):
        self._data = data; self.update()
    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            if w < 4 or h < 4 or self._data is None:
                p.fillRect(0, 0, w, h, QColor(8, 20, 8))
                return
            p.fillRect(0, 0, w, h, QColor(8, 20, 8))
            data = self._data
            if len(data.shape) > 1:
                data = data.mean(axis=1)
            paso = max(1, len(data) // w)
            pts = data[::paso]
            pts = np.nan_to_num(pts, nan=0.0, posinf=0.0, neginf=0.0)
            mitad = h / 2
            max_val = np.abs(pts).max()
            esc = (h / 2) * 0.85 / max(max_val, 0.001)
            p.setPen(QPen(QColor("#00ff41"), 1))
            for x, i in enumerate(range(0, min(len(pts), w))):
                val = float(pts[i]) * esc
                if not np.isfinite(val):
                    val = 0.0
                p.drawLine(x, int(mitad), x, int(mitad + abs(val)))
        finally:
            p.end()


class _TogglePerilla(QWidget):
    valueChanged = pyqtSignal(int)
    _PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "perilla.png")
    def __init__(self, parent=None):
        super().__init__(parent)
        self._valor = 0; self._frames = []
        pix = QPixmap(self._PATH)
        if not pix.isNull():
            fh = pix.height() // 2; fw = pix.width()
            self._frames = [pix.copy(0, 0, fw, fh), pix.copy(0, fh, fw, fh)]
        self._apply_scale()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        scale.scale_changed.connect(self._apply_scale)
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
    def _apply_scale(self):
        s = max(40, scale.size_px(7.0, 'min'))
        self.setFixedSize(s, s)
    def esta_activo(self): return self._valor == 1
    def set_activo(self, act):
        v = 1 if act else 0
        if v != self._valor: self._valor = v; self.valueChanged.emit(v); self.update()
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.set_activo(self._valor != 1)
    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        if self._frames:
            f = self._frames[self._valor]
            s = f.scaled(w-4, h-4, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((w-s.width())//2, (h-s.height())//2, s)
        p.end()


def inject_montaje_ui(cls):

    def _reprocesar(self):
        if self.audio_original is None: return
        from ui.montaje_pest import procesar_montaje
        op = {"eliminar_ruido":self._per_ruido.esta_activo() if hasattr(self,"_per_ruido") else False,
              "eliminar_silencios":self._per_silencios.esta_activo() if hasattr(self,"_per_silencios") else False,
              "eliminar_silencios_internos":self._per_silencios_internos.esta_activo() if hasattr(self,"_per_silencios_internos") else False,
              "normalizar":self._per_normalizar.esta_activo() if hasattr(self,"_per_normalizar") else False,
              "convertir_mono":self._per_mono.esta_activo() if hasattr(self,"_per_mono") else False,
              "fade_in":self._per_fade_in.esta_activo() if hasattr(self,"_per_fade_in") else False,
              "fade_out":self._per_fade_out.esta_activo() if hasattr(self,"_per_fade_out") else False,
              "invertir_fase":self._per_fase.esta_activo() if hasattr(self,"_per_fase") else False,
              "reverse":self._per_reverse.esta_activo() if hasattr(self,"_per_reverse") else False,
              "balance":self._knob_balance.value() if hasattr(self,"_knob_balance") else 0,
              "deesser":self._knob_deesser.value() if hasattr(self,"_knob_deesser") else 0,
              "pitch":self._knob_pitch.value() if hasattr(self,"_knob_pitch") else 0,
              "stretch":self._knob_stretch.value() if hasattr(self,"_knob_stretch") else 100,
              "noise_amount": getattr(self, '_cfg_noise_reduction', 80) / 100.0,
              "silence_threshold": getattr(self, '_cfg_silence_threshold', 2) / 100.0,
              "fade_in_secs": getattr(self, '_cfg_fade_in', 2),
              "fade_out_secs": getattr(self, '_cfg_fade_out', 3),
              "normalize_target_db": getattr(self, '_cfg_normalize_target', -1),
        }
        data_proc, sr = procesar_montaje(self.audio_original.copy(), self.sr, op)
        self.audio_actual = data_proc
        if hasattr(self, "_visor_mod"): self._visor_mod.set_data(self.audio_actual)
        if hasattr(self, "lbl_estado_montaje"): self.lbl_estado_montaje.setText("Aplicado.")

    def init_montaje_ui(self):
        if not hasattr(self, "tab_montaje"):
            self.tab_montaje = QWidget()
            self.tabs.insertTab(4, self.tab_montaje, "Montaje")
        self._scroll_montaje = QScrollArea()
        self._scroll_montaje.setWidgetResizable(True)
        self._scroll_montaje.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        chasis = _ChasisMontaje()
        self._scroll_montaje.setWidget(chasis)
        ly = QVBoxLayout(chasis)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)
        ly_main = QVBoxLayout(self.tab_montaje)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_montaje)

        # MOD1: CARGA (izquierda) + VISOR ORIGINAL (derecha)
        mod1 = RackGroupBox("CARGA Y ORIGINAL")
        m1 = QHBoxLayout(mod1); m1.setContentsMargins(10,8,10,8); m1.setSpacing(10)
        col_btn = QVBoxLayout(); col_btn.setSpacing(8)
        btn_c = PlasticLedButton("CARGAR", led_color="#4488FF", size="large")
        btn_c.setToolTip("Cargar archivo de audio para montaje")
        btn_c.setStyleSheet(btn_c.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        btn_c.clicked.connect(self._cargar_audio_montaje); col_btn.addWidget(btn_c)
        btn_r = PlasticLedButton("RECARGAR", led_color="#FFAA44", size="large")
        btn_r.setToolTip("Recargar audio: desde archivo si se cargó de archivo, desde caché si viene de grabación")
        btn_r.setStyleSheet(btn_r.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        btn_r.clicked.connect(self._recargar_audio_montaje); col_btn.addWidget(btn_r)
        self.lbl_info_montaje = QLabel("Sin archivo")
        self.lbl_info_montaje.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css(chr(57)+chr(112)+chr(120))}")
        col_btn.addWidget(self.lbl_info_montaje)
        m1.addLayout(col_btn)
        self._visor_orig = _WaveView()
        so = MonochromeScreen(scanlines=True, titulo="ORG")
        so.setWidget(self._visor_orig)
        so.setToolTip("Forma de onda original del archivo cargado")
        so.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        m1.addWidget(so, 1)
        ly.addWidget(mod1, 1)

        # MOD2: TRES RACKGROUPBOX INDEPENDIENTES (FISICO / ACUSTICO / FX)
        mod2_wrap = QWidget()
        mod2_wrap.setStyleSheet("background:transparent;")
        m2_row = QHBoxLayout(mod2_wrap)
        m2_row.setContentsMargins(0,0,0,0)
        m2_row.setSpacing(10)

        def _perilla_control(txt, attr, tip=""):
            vb = QVBoxLayout(); vb.setSpacing(0)
            lb = QLabel(txt); lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lb.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css(chr(49)+chr(49)+chr(112)+chr(120))}")
            vb.addWidget(lb)
            per = _TogglePerilla()
            if tip:
                per.setToolTip(tip)
            per.valueChanged.connect(lambda v, s=self: _reprocesar(s))
            vb.addWidget(per, alignment=Qt.AlignmentFlag.AlignCenter)
            setattr(self, attr, per)
            return vb

        def _knob_control(txt, attr, vmin, vmax, vdef, tip=""):
            vb = QVBoxLayout(); vb.setSpacing(0)
            lb = QLabel(txt); lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lb.setStyleSheet(f"color:#0F0F0F; background:transparent; {get_serigraphy_css(chr(49)+chr(49)+chr(112)+chr(120))}")
            vb.addWidget(lb)
            kn = RodecKnob()
            if tip:
                kn.setToolTip(tip)
            def _sz_kn():
                s = max(30, scale.size_px(4.0, 'min'))
                kn.setFixedSize(s, s)
            _sz_kn()
            scale.scale_changed.connect(_sz_kn)
            kn.setMinimum(vmin); kn.setMaximum(vmax); kn.setValue(vdef)
            kn.valueChanged.connect(lambda v, s=self: _reprocesar(s))
            setattr(self, attr, kn)
            vb.addWidget(kn, alignment=Qt.AlignmentFlag.AlignCenter)
            return vb

                # --- RACK FÍSICO (3+2) ---
        rack_fis = RackGroupBox("FÍSICO")
        rf_ly = QVBoxLayout(rack_fis); rf_ly.setContentsMargins(8,2,8,2); rf_ly.setSpacing(1)
        rf_f1 = QHBoxLayout(); rf_f1.setSpacing(4)  # centrado
        rf_f2 = QHBoxLayout(); rf_f2.setSpacing(4)  # [Sil.int] [stretch] [Reverse]
        rf_f1.addStretch()
        for i, (txt, attr, tip) in enumerate([("Fade in","_per_fade_in","Añadir fundido de entrada"),
                                          ("Fade out","_per_fade_out","Añadir fundido de salida"),
                                          ("Silencios","_per_silencios","Insertar silencios entre secciones"),
                                          ("Sil.int","_per_silencios_internos","Silencios internos dentro de secciones"),
                                          ("Reverse","_per_reverse","Invertir el audio")]):
            if i < 3:
                rf_f1.addLayout(_perilla_control(txt, attr, tip))
            elif i == 3:
                rf_f2.addLayout(_perilla_control(txt, attr, tip))
                rf_f2.addStretch()
            else:
                rf_f2.addLayout(_perilla_control(txt, attr, tip))
        rf_f1.addStretch()
        rf_ly.addLayout(rf_f1)
        rf_ly.addLayout(rf_f2)
        m2_row.addWidget(rack_fis, 1)

                # --- RACK ACÚSTICO (2+2) ---
        rack_acu = RackGroupBox("ACÚSTICO")
        ra_ly = QVBoxLayout(rack_acu); ra_ly.setContentsMargins(8,2,8,2); ra_ly.setSpacing(1)
        ra_f1 = QHBoxLayout(); ra_f1.setSpacing(4)  # abierto: [Mono] [stretch] [Fase]
        ra_f2 = QHBoxLayout(); ra_f2.setSpacing(4)  # centrado: [stretch] [Normalizar] [Balance] [stretch]
        perillas_acu = [("Mono","_per_mono","Convertir audio a mono"),
                         ("Fase","_per_fase","Invertir fase de la señal"),
                         ("Normalizar","_per_normalizar","Normalizar volumen al máximo sin clipping")]
        for i, (txt, attr, tip) in enumerate(perillas_acu):
            if i == 0:
                ra_f1.addLayout(_perilla_control(txt, attr, tip))
                ra_f1.addStretch()
            elif i == 1:
                ra_f1.addLayout(_perilla_control(txt, attr, tip))
            else:
                pass  # Normalizar se añade después con los stretches
        ra_f2.addStretch()
        ra_f2.addLayout(_perilla_control("Normalizar", "_per_normalizar", "Normalizar volumen al máximo sin clipping"))
        ra_f2.addLayout(_knob_control("Balance", "_knob_balance", -50, 50, 0, "Balance estéreo: -50 izquierda, +50 derecha"))
        ra_f2.addStretch()
        ra_ly.addLayout(ra_f1)
        ra_ly.addLayout(ra_f2)
        m2_row.addWidget(rack_acu, 1)

        # --- RACK FX (2+2) ---
        rack_fx = RackGroupBox("FX")
        rfx_ly = QVBoxLayout(rack_fx); rfx_ly.setContentsMargins(8,2,8,2); rfx_ly.setSpacing(1)
        rfx_f1 = QHBoxLayout(); rfx_f1.setSpacing(4)  # centrado: [stretch] [Ruido] [De-esser] [stretch]
        rfx_f2 = QHBoxLayout(); rfx_f2.setSpacing(4)  # abierto: [Pitch] [stretch] [Stretch%]
        rfx_f1.addStretch()
        rfx_f1.addLayout(_perilla_control("Ruido", "_per_ruido", "Eliminar ruido de fondo (spectral gating)"))
        rfx_f1.addLayout(_knob_control("De-esser", "_knob_deesser", 0, 100, 50, "Reducir sibilancia (sonidos 's' y 't')"))
        rfx_f1.addStretch()
        rfx_f2.addLayout(_knob_control("Pitch", "_knob_pitch", -12, 12, 0, "Cambiar altura tonal (-12 a +12 semitonos)"))
        rfx_f2.addStretch()
        rfx_f2.addLayout(_knob_control("Stretch%", "_knob_stretch", 50, 150, 100, "Estirar/encoger tiempo sin cambiar pitch"))
        rfx_ly.addLayout(rfx_f1)
        rfx_ly.addLayout(rfx_f2)
        m2_row.addWidget(rack_fx, 1)

        ly.addWidget(mod2_wrap, 1)

        # MOD3: RESULTADO + ACCIONES
        mod3 = RackGroupBox("RESULTADO")
        m3 = QHBoxLayout(mod3); m3.setContentsMargins(4,4,4,4); m3.setSpacing(10)
        self._visor_mod = _WaveView()
        sm = MonochromeScreen(scanlines=True, titulo="MOD")
        sm.setWidget(self._visor_mod)
        sm.setToolTip("Forma de onda modificada tras aplicar efectos")
        sm.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        m3.addWidget(sm, 1)
        ac = QVBoxLayout(); ac.addStretch()
        bf = PlasticLedButton("EXPORTAR", led_color="#44FF44", size="small")
        bf.setToolTip("Exportar audio modificado a archivo WAV")
        bf.setStyleSheet(bf.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        bf.clicked.connect(self._exportar_audio_montaje); ac.addWidget(bf)
        bp = PlasticLedButton("PREVIEW", led_color="#FFCC00", size="small")
        bp.setToolTip("Escuchar audio modificado con el reproductor retro")
        bp.setStyleSheet(bp.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        bp.clicked.connect(self._preview_montaje); ac.addWidget(bp)
        bu = PlasticLedButton("MASTERIZAR", led_color="#FF4444", size="small")
        bu.setToolTip("Enviar audio a la pestaña de Masterización")
        bu.setStyleSheet(bu.styleSheet() + "\nQToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")
        bu.clicked.connect(self._mandar_a_masterizacion); ac.addWidget(bu)
        self.lbl_estado_montaje = QLabel("Ajusta opciones")
        self.lbl_estado_montaje.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css(chr(57)+chr(112)+chr(120))}")
        ac.addWidget(self.lbl_estado_montaje); ac.addStretch()
        m3.addLayout(ac); ly.addWidget(mod3, 1)

    cls.init_montaje_ui = init_montaje_ui