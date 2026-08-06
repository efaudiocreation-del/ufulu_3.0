# reproductor_retro.py
# UFULU SUIT - REPRODUCTOR ALTAROZ RETRO
# ============================================================
# Widget reutilizable: reproductor de audio con estilo retro
# Se conecta a todas las tablas de la suit mediante señales.
# ============================================================

import os
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from widgets.ufulu_widgets import PlasticLedButton

# =====================================================
# ICONOS SVG INTEGRADOS (estilo Rodec)
# =====================================================
ICON_PLAY = """
<svg viewBox="0 0 24 24" fill="#00ffcc">
  <polygon points="6,4 20,12 6,20"/>
</svg>"""

ICON_PAUSE = """
<svg viewBox="0 0 24 24" fill="#00ffcc">
  <rect x="6" y="4" width="4" height="16"/>
  <rect x="14" y="4" width="4" height="16"/>
</svg>"""

ICON_STOP = """
<svg viewBox="0 0 24 24" fill="#ff4444">
  <rect x="6" y="6" width="12" height="12"/>
</svg>"""

ICON_PREV = """
<svg viewBox="0 0 24 24" fill="#D6D2C4">
  <polygon points="18,4 8,12 18,20"/>
  <rect x="6" y="4" width="2" height="16"/>
</svg>"""

ICON_NEXT = """
<svg viewBox="0 0 24 24" fill="#D6D2C4">
  <polygon points="6,4 16,12 6,20"/>
  <rect x="16" y="4" width="2" height="16"/>
</svg>"""

ICON_VOLUME = """
<svg viewBox="0 0 24 24" fill="#D6D2C4">
  <polygon points="8,9 13,4 13,20 8,15 3,15 3,9"/>
  <path d="M16,8 C18,10 18,14 16,16"/>
  <path d="M19,5 C23,9 23,15 19,19"/>
</svg>"""

ICON_MUTE = """
<svg viewBox="0 0 24 24" fill="#ff4444">
  <polygon points="8,9 13,4 13,20 8,15 3,15 3,9"/>
  <line x1="19" y1="6" x2="15" y2="18" stroke="#ff4444" stroke-width="2"/>
  <line x1="15" y1="6" x2="19" y2="18" stroke="#ff4444" stroke-width="2"/>
</svg>"""


class ReproductorRetro(QWidget):
    """
    Widget reproductor de audio con estilo retro.
    
    Señales:
        tema_cargado(str): se emite cuando se carga un nuevo tema (ruta)
        reproduciendo(bool): True si está sonando, False si parado
    
    Métodos principales:
        cargar_tema(ruta): carga un archivo para reproducir
        cargar_playlist(lista_rutas): carga una lista de reproduccion
        play(), pause(), stop(), toggle_play()
        siguiente(), anterior()
    """

    tema_cargado = pyqtSignal(str)
    reproduciendo = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._player = QMediaPlayer()
        self._audio_out = QAudioOutput()
        self._player.setAudioOutput(self._audio_out)
        
        # Estado interno
        self._playlist = []          # Lista de rutas
        self._indice_actual = -1     # Índice en la playlist
        self._tema_actual = ""       # Ruta del tema actual
        self._duracion = 0
        self._arrastrando = False    # Para el slider
        
        # Conectar señales del player
        self._player.positionChanged.connect(self._on_posicion_cambiada)
        self._player.durationChanged.connect(self._on_duracion_cambiada)
        self._player.mediaStatusChanged.connect(self._on_estado_media)
        self._player.playbackStateChanged.connect(self._on_estado_reproduccion)
        
        self._init_ui()
        self.setStyleSheet("QToolTip { background: #FFFFFF; background-image: none; color: #000000; border: 1px solid #CCC; border-radius: 4px; padding: 3px 6px; font-family: 'Segoe UI', sans-serif; font-size: 11px; }")

        # Conectar resize
        try:
            from utils.scale_manager import scale
            scale.scale_changed.connect(self._aplicar_escala)
        except ImportError:
            pass

    # -------------------------------------------------------
    # CONSTRUCCIÓN DE LA INTERFAZ
    # -------------------------------------------------------
    def _init_ui(self):
        # Layout principal: vertical, compacto para sidebar de 280px
        main_ly = QVBoxLayout(self)
        main_ly.setContentsMargins(4, 4, 4, 4)
        main_ly.setSpacing(3)

                        # --- FILA 1: LCD + tiempos + slider de progreso ---
        fila1 = QHBoxLayout()
        fila1.setSpacing(4)

        # Display LCD: nombre del tema
        self.lcd_tema = QLabel("-- SIN TEMA --")
        self.lcd_tema.setObjectName("timeLabel")
        self.lcd_tema.setToolTip("Nombre del tema en reproducción")
        self.lcd_tema.setStyleSheet("""
            QLabel#timeLabel {
                color: #00ff41;
                background: #001a00;
                font-family: "Consolas", "Courier New", monospace;
                font-size: 9px;
                font-weight: bold;
                padding: 1px 4px;
                border: 1px solid #003300;
            }
        """)
        self.lcd_tema.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.lcd_tema.setFixedHeight(20)
        fila1.addWidget(self.lcd_tema, 1)

        # Tiempo transcurrido
        self.lbl_tiempo = QLabel("00:00")
        self.lbl_tiempo.setToolTip("Tiempo transcurrido")
        self.lbl_tiempo.setStyleSheet("color: #D6D2C4; font-family: Consolas; font-size: 9px;")
        self.lbl_tiempo.setFixedWidth(32)
        fila1.addWidget(self.lbl_tiempo)

        # Slider de progreso
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("slider_progreso")
        self.slider.setToolTip("Progreso de reproducción — arrastra para navegar")
        self.slider.setRange(0, 1000)
        self.slider.setFixedHeight(14)
        self.slider.sliderPressed.connect(self._slider_presionado)
        self.slider.sliderReleased.connect(self._slider_soltado)
        self.slider.setStyleSheet("""
            QSlider::groove:horizontal {
                background: #333;
                height: 3px;
                border-radius: 1px;
            }
            QSlider::handle:horizontal {
                background: #00ffcc;
                width: 8px;
                height: 8px;
                margin: -3px 0;
                border-radius: 4px;
            }
            QSlider::sub-page:horizontal {
                background: #00ffcc;
                border-radius: 1px;
            }
        """)
        fila1.addWidget(self.slider, 1)

        # Duración total
        self.lbl_duracion = QLabel("00:00")
        self.lbl_duracion.setToolTip("Duración total del tema")
        self.lbl_duracion.setStyleSheet("color: #D6D2C4; font-family: Consolas; font-size: 9px;")
        self.lbl_duracion.setFixedWidth(32)
        fila1.addWidget(self.lbl_duracion)

        main_ly.addLayout(fila1)

                        # --- FILA 2: Controles de transporte + volumen ---
        fila2 = QHBoxLayout()
        fila2.setSpacing(3)

        # Anterior
        self.btn_prev = PlasticLedButton("\u25C0\u25C0", led_color="#D6D2C4", size="xsmall")
        self.btn_prev.setToolTip("Anterior / Inicio")
        self.btn_prev.clicked.connect(self.anterior)
        fila2.addWidget(self.btn_prev)

        # Play/Pause
        self.btn_play = PlasticLedButton("▶", led_color="#00FFCC", size="small")
        self.btn_play.setToolTip("Play / Pause")
        self.btn_play.clicked.connect(self.toggle_play)
        fila2.addWidget(self.btn_play)

        # Siguiente
        self.btn_next = PlasticLedButton("\u25B6\u25B6", led_color="#D6D2C4", size="xsmall")
        self.btn_next.setToolTip("Siguiente")
        self.btn_next.clicked.connect(self.siguiente)
        fila2.addWidget(self.btn_next)

        fila2.addStretch()

        # Mute
        self.btn_mute = PlasticLedButton("\u266B", led_color="#D6D2C4", size="xsmall")
        self.btn_mute.setToolTip("Silenciar")
        self.btn_mute.clicked.connect(self._toggle_mute)
        fila2.addWidget(self.btn_mute)

        # Volumen slider
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setObjectName("slider_volumen")
        self.vol_slider.setToolTip("Volumen de preescucha")
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(70)
        self.vol_slider.setFixedWidth(60)
        self.vol_slider.valueChanged.connect(self._cambiar_volumen)
        self.vol_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                background: #333;
                height: 3px;
                border-radius: 1px;
            }
            QSlider::handle:horizontal {
                background: #D6D2C4;
                width: 8px;
                height: 8px;
                margin: -2px 0;
                border-radius: 4px;
            }
            QSlider::sub-page:horizontal {
                background: #D6D2C4;
                border-radius: 1px;
            }
        """)
        fila2.addWidget(self.vol_slider)

        main_ly.addLayout(fila2)

        # --- Fondo del widget ---
        self.setStyleSheet("""
            ReproductorRetro {
                background-color: #0a0a0a;
                border-top: 1px solid #333;
                border-bottom: 1px solid #222;
            }
        """)

        # Inicializar volumen
        self._audio_out.setVolume(0.7)

    def _aplicar_escala(self):
        """Reajusta tamaños fijos al cambiar la escala del viewport."""
        try:
            from utils.scale_manager import scale
            s = scale
        except ImportError:
            return
        h_lcd = s.size_px(1.6, 'h')
        h_slider = s.size_px(1.1, 'h')
        w_time = s.size_px(2.6, 'min')
        w_vol = s.size_px(5.0, 'min')
        self.lcd_tema.setFixedHeight(max(14, h_lcd))
        self.slider.setFixedHeight(max(10, h_slider))
        self.lbl_tiempo.setFixedWidth(max(24, w_time))
        self.lbl_duracion.setFixedWidth(max(24, w_time))
        self.vol_slider.setFixedWidth(max(40, w_vol))

    # -------------------------------------------------------
    # MÉTODOS PÚBLICOS
    # -------------------------------------------------------
    def cargar_tema(self, ruta: str):
        """Carga un tema para reproducir. Si ya está sonando, empieza."""
        if not ruta or not os.path.exists(ruta):
            return
        self._tema_actual = ruta
        self._player.setSource(QUrl.fromLocalFile(ruta))
        self.lcd_tema.setText(os.path.basename(ruta)[:40])
        self.tema_cargado.emit(ruta)
        # Si hay playlist, buscar el índice
        if ruta in self._playlist:
            self._indice_actual = self._playlist.index(ruta)
        self._player.play()

    def cargar_playlist(self, rutas: list):
        """Carga una lista de reproducción y empieza por el primero."""
        if not rutas:
            return
        self._playlist = list(rutas)
        self._indice_actual = 0
        self.cargar_tema(self._playlist[0])

    def play(self):
        """Reproduce el tema actual."""
        self._player.play()

    def pause(self):
        """Pausa el tema actual."""
        self._player.pause()

    def stop(self):
        """Detiene la reproducción."""
        self._player.stop()
        self.lcd_tema.setText("-- DETENIDO --")
        self.slider.setValue(0)
        self.lbl_tiempo.setText("00:00")

    def toggle_play(self):
        """Alterna entre play y pausa."""
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            if self._tema_actual:
                self._player.play()
            elif self._playlist:
                self._indice_actual = 0
                self.cargar_tema(self._playlist[0])

    def siguiente(self):
        """Avanza al siguiente tema en la playlist."""
        if not self._playlist:
            return
        self._indice_actual = (self._indice_actual + 1) % len(self._playlist)
        self.cargar_tema(self._playlist[self._indice_actual])

    def anterior(self):
        """Retrocede al tema anterior en la playlist."""
        if not self._playlist:
            return
        # Si estamos en los primeros segundos, va al anterior; si no, reinicia el actual
        if self._player.position() > 3000:  # más de 3 segundos
            self._player.setPosition(0)
            return
        self._indice_actual = (self._indice_actual - 1) % len(self._playlist)
        self.cargar_tema(self._playlist[self._indice_actual])

    def obtener_tema_actual(self) -> str:
        """Devuelve la ruta del tema actual."""
        return self._tema_actual

    def obtener_playlist(self) -> list:
        """Devuelve la playlist actual."""
        return list(self._playlist)

    # -------------------------------------------------------
    # MÉTODOS INTERNOS
    # -------------------------------------------------------
    def _on_posicion_cambiada(self, pos_ms):
        """Actualiza slider y tiempo cuando cambia la posición."""
        if self._arrastrando:
            return
        duracion = self._player.duration()
        if duracion > 0:
            self.slider.blockSignals(True)
            self.slider.setValue(int(pos_ms / duracion * 1000))
            self.slider.blockSignals(False)
        seg = pos_ms // 1000
        self.lbl_tiempo.setText(f"{seg//60:02d}:{seg%60:02d}")

    def _on_duracion_cambiada(self, dur_ms):
        """Actualiza la duración total."""
        self._duracion = dur_ms
        if dur_ms > 0:
            seg = dur_ms // 1000
            self.lbl_duracion.setText(f"{seg//60:02d}:{seg%60:02d}")

    def _on_estado_media(self, estado):
        """Cuando el media cambia de estado (termina, etc.)."""
        if estado == QMediaPlayer.MediaStatus.EndOfMedia:
            # Pasar al siguiente tema automáticamente
            self.siguiente()

    def _on_estado_reproduccion(self, estado):
        """Actualiza el botón play según el estado."""
        if estado == QMediaPlayer.PlaybackState.PlayingState:
            self.btn_play.setText("⏸")
            self.btn_play.setToolTip("Pausa")
            self.reproduciendo.emit(True)
        else:
            self.btn_play.setText("▶")
            self.btn_play.setToolTip("Play")
            self.reproduciendo.emit(False)

    def _slider_presionado(self):
        self._arrastrando = True

    def _slider_soltado(self):
        """Salta a la posición del slider cuando se suelta."""
        self._arrastrando = False
        duracion = self._player.duration()
        if duracion > 0:
            pos = int(self.slider.value() / 1000 * duracion)
            self._player.setPosition(pos)

    def _toggle_mute(self):
        """Silencia / activa el sonido."""
        if self._audio_out.isMuted():
            self._audio_out.setMuted(False)
            self.btn_mute.setText("\u266B")
            self.btn_mute.set_led_color("#D6D2C4")
        else:
            self._audio_out.setMuted(True)
            self.btn_mute.setText("\u2715")
            self.btn_mute.set_led_color("#FF4444")

    def _cambiar_volumen(self, valor):
        """Cambia el volumen (0-100)."""
        self._audio_out.setVolume(valor / 100.0)

    # -------------------------------------------------------
    # UTILIDADES
    # -------------------------------------------------------
    def _svg_to_bytes(self, svg_str: str) -> bytes:
        """Convierte un string SVG a bytes."""
        return svg_str.encode("utf-8")

    def _btn_style(self, activo=False):
        """Estilo para los botones de control."""
        if activo:
            return """
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #2a4a3a, stop:1 #1a2a1a);
                    border: 1px solid #00ffcc;
                    border-radius: 18px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #3a5a4a, stop:1 #2a3a2a);
                    border: 1px solid #44ffdd;
                }
                QPushButton:pressed {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #1a3a2a, stop:1 #0a1a0a);
                }
            """
        return """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #3a3a3a, stop:1 #1a1a1a);
                border: 1px solid #555;
                border-radius: 14px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #4a4a4a, stop:1 #2a2a2a);
                border: 1px solid #D6D2C4;
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #2a2a2a, stop:1 #0a0a0a);
            }
        """
