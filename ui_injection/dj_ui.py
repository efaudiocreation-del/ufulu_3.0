#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
dj_ui.py — Módulo de inyección de UI para la pestaña "Sala de Ensayo" (DJ)
==========================================================================
Conecta el DJEngine con la interfaz DJDeckWidget.
Estructura:
  - Chasis con textura de rack metálico.
  - ScrollArea para adaptarse a cualquier tamaño de ventana.
  - Widget DJDeckWidget (2 decks + mezclador central).
  - Carga de pistas desde la curaduría (playlist) o desde archivo.
  - Integración con el sistema de metadatos UFULU (cache_metadatos).
"""

import os
import math
import numpy as np
import threading
from scipy.signal import resample_poly
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QScrollArea, QFileDialog, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter

from ui.lateral_panel import RackGroupBox
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_style import MonochromeScreen


# ═════════════════════════════════════════════════════════════════════════════
#  _ChasisDJ — Widget con textura de aluminio cepillado de fondo
# ═════════════════════════════════════════════════════════════════════════════

class _ChasisDJ(QWidget):
    """Pinta la textura metálica del rack como fondo del área DJ."""

    def paintEvent(self, event):
        RackGroupBox._cargar_assets()
        if RackGroupBox._textura and not RackGroupBox._textura.isNull():
            p = QPainter(self)
            p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
            p.end()
        super().paintEvent(event)


# ═════════════════════════════════════════════════════════════════════════════
#  inject_dj_ui — Función de inyección principal
# ═════════════════════════════════════════════════════════════════════════════

def _resample_audio(data, orig_sr, target_sr):
    """Resample audio with scipy for faster deck loading."""
    if data is None or orig_sr == target_sr:
        return data, orig_sr
    try:
        gcd = math.gcd(orig_sr, target_sr)
        up = target_sr // gcd
        down = orig_sr // gcd
        data = resample_poly(data, up, down, axis=0)
        return data.astype(np.float32, copy=False), target_sr
    except Exception:
        try:
            from librosa import resample
            if data.ndim > 1:
                channels = [resample(data[:, ch], orig_sr, target_sr) for ch in range(data.shape[1])]
                data = np.vstack(channels).T
            else:
                data = resample(data, orig_sr, target_sr)
            return data.astype(np.float32, copy=False), target_sr
        except Exception:
            return data, orig_sr


def inject_dj_ui(cls):
    """
    Inyecta init_dj_ui en la clase MainApp.
    Crea la pestaña DJ con:
      - Barra superior de carga (cargar pista desde archivo o desde curaduría).
      - DJDeckWidget: 2 decks + mezclador central.
      - Inicialización del DJEngine.
      - Conexión de señales bidireccionales.
    """

    def init_dj_ui(self):
        """
        Inicializa la interfaz de usuario de la pestaña DJ.
        Se llama desde app.py durante el arranque de MainApp.
        """
        # ── 1. Crear el tab si no existe ──
        if not hasattr(self, 'tab_dj'):
            self.tab_dj = QWidget()
            # La pestaña DJ se inserta en la posición 3 (índice 3)
            self.tabs.insertTab(3, self.tab_dj, "Sala de ensayo")

        # ── 2. ScrollArea con chasis metálico ──
        self._scroll_dj = QScrollArea()
        self._scroll_dj.setWidgetResizable(True)
        self._scroll_dj.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
        )

        chasis = _ChasisDJ()
        self._scroll_dj.setWidget(chasis)
        chasis_ly = QVBoxLayout(chasis)
        chasis_ly.setContentsMargins(12, 12, 12, 12)
        chasis_ly.setSpacing(12)

        # Layout principal del tab
        ly_main = QVBoxLayout(self.tab_dj)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_dj)

        # ── 3. Módulo de carga ──
        mod_carga = RackGroupBox("CARGA DE PISTAS")
        carga_ly = QHBoxLayout(mod_carga)
        carga_ly.setContentsMargins(10, 18, 10, 8)
        carga_ly.setSpacing(10)

        # Estilo serigrafia negra sobre metal
        _css_ser = "color:#000000; background:transparent; font-family:'Gabriela',serif; font-size:7px; font-weight:bold; letter-spacing:1px;"

        # ── CARGAR EN A ──
        col_a = QVBoxLayout()
        col_a.setSpacing(2)
        lbl_a = QLabel("CARGAR\nEN A")
        lbl_a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_a.setStyleSheet(_css_ser)
        col_a.addWidget(lbl_a)
        self.btn_cargar_a = PlasticLedButton("", led_color="#FF6644", size="small")
        self.btn_cargar_a.setToolTip("Cargar archivo de audio en Deck A (WAV, FLAC, MP3, AIFF)")
        self.btn_cargar_a.clicked.connect(lambda: self._cargar_pista_deck(0))
        col_a.addWidget(self.btn_cargar_a)
        carga_ly.addLayout(col_a)

        # ── CARGAR EN B ──
        col_b = QVBoxLayout()
        col_b.setSpacing(2)
        lbl_b = QLabel("CARGAR\nEN B")
        lbl_b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_b.setStyleSheet(_css_ser)
        col_b.addWidget(lbl_b)
        self.btn_cargar_b = PlasticLedButton("", led_color="#44AAFF", size="small")
        self.btn_cargar_b.setToolTip("Cargar archivo de audio en Deck B (WAV, FLAC, MP3, AIFF)")
        self.btn_cargar_b.clicked.connect(lambda: self._cargar_pista_deck(1))
        col_b.addWidget(self.btn_cargar_b)
        carga_ly.addLayout(col_b)

        # ── DESDE CURADURÍA ──
        col_c = QVBoxLayout()
        col_c.setSpacing(2)
        lbl_c = QLabel("DESDE\nCURADURIA")
        lbl_c.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_c.setStyleSheet(_css_ser)
        col_c.addWidget(lbl_c)
        self.btn_cargar_playlist = PlasticLedButton("", led_color="#AA88FF", size="small")
        self.btn_cargar_playlist.setToolTip("Cargar las pistas de la curaduría actual en los decks")
        self.btn_cargar_playlist.clicked.connect(self._cargar_desde_curaduria)
        col_c.addWidget(self.btn_cargar_playlist)
        carga_ly.addLayout(col_c)

        # ── STOP ALL ──
        col_d = QVBoxLayout()
        col_d.setSpacing(2)
        lbl_d = QLabel("STOP\nALL")
        lbl_d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_d.setStyleSheet(_css_ser)
        col_d.addWidget(lbl_d)
        self.btn_stop_all = PlasticLedButton("", led_color="#FF4444", size="small")
        self.btn_stop_all.setToolTip("Detener ambos decks")
        self.btn_stop_all.clicked.connect(self._stop_all_decks)
        col_d.addWidget(self.btn_stop_all)
        carga_ly.addLayout(col_d)

        # ── Visor central (MonochromeScreen, 3 tracks: anterior · seleccionado · siguiente) ──
        carga_ly.addStretch(1)

        visor_w = QWidget()
        visor_w.setStyleSheet("background:transparent;")
        visor_ly = QVBoxLayout(visor_w)
        visor_ly.setContentsMargins(4, 2, 4, 2)
        visor_ly.setSpacing(0)

        self._lbl_prev = QLabel("")
        self._lbl_prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_prev.setStyleSheet(
            "color:#006622; background:transparent; "
            "font-family:'Workbench',monospace; font-size:9px;"
        )
        visor_ly.addWidget(self._lbl_prev)

        self._lbl_sel = QLabel("— SIN PLAYLIST —")
        self._lbl_sel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_sel.setStyleSheet(
            "color:#00ff41; background:transparent; "
            "font-family:'Workbench',monospace; font-size:11px; font-weight:bold;"
        )
        visor_ly.addWidget(self._lbl_sel)

        self._lbl_next = QLabel("")
        self._lbl_next.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_next.setStyleSheet(
            "color:#006622; background:transparent; "
            "font-family:'Workbench',monospace; font-size:9px;"
        )
        visor_ly.addWidget(self._lbl_next)

        self._screen_central = MonochromeScreen(scanlines=True, titulo="PLAYLIST")
        self._screen_central.setWidget(visor_w)
        self._screen_central.setFixedSize(280, 68)
        carga_ly.addWidget(self._screen_central, 3)

        carga_ly.addStretch(1)

        # ── GRABACIÓN ──
        col_rec = QVBoxLayout()
        col_rec.setSpacing(2)
        lbl_rec = QLabel("REC")
        lbl_rec.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_rec.setStyleSheet(_css_ser)
        col_rec.addWidget(lbl_rec)
        self.btn_rec = PlasticLedButton("REC", led_color="#FF2222", size="large",
                                         body_color="#FF4444")
        self.btn_rec.setCheckable(True)
        self.btn_rec.setToolTip("Grabar sesión en caché — pulsa para iniciar/detener grabación")
        self.btn_rec.clicked.connect(self._toggle_recording)
        col_rec.addWidget(self.btn_rec)
        carga_ly.addLayout(col_rec)

        col_wav = QVBoxLayout()
        col_wav.setSpacing(2)
        lbl_wav = QLabel("EXPORTAR\nWAV")
        lbl_wav.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_wav.setStyleSheet(_css_ser)
        col_wav.addWidget(lbl_wav)
        self.btn_export_wav = PlasticLedButton("", led_color="#44AAFF", size="small")
        self.btn_export_wav.setToolTip("Exportar grabación en caché a archivo WAV")
        self.btn_export_wav.clicked.connect(self._export_rec_wav)
        col_wav.addWidget(self.btn_export_wav)
        carga_ly.addLayout(col_wav)

        col_mon = QVBoxLayout()
        col_mon.setSpacing(2)
        lbl_mon = QLabel("MONTaje")
        lbl_mon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_mon.setStyleSheet(_css_ser)
        col_mon.addWidget(lbl_mon)
        self.btn_send_mont = PlasticLedButton("", led_color="#AA88FF", size="small")
        self.btn_send_mont.setToolTip("Enviar grabación en caché a la pestaña Montaje")
        self.btn_send_mont.clicked.connect(self._send_rec_to_montaje)
        col_mon.addWidget(self.btn_send_mont)
        carga_ly.addLayout(col_mon)

        col_undo = QVBoxLayout()
        col_undo.setSpacing(2)
        lbl_undo = QLabel("UNDO")
        lbl_undo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_undo.setStyleSheet(_css_ser)
        col_undo.addWidget(lbl_undo)
        self.btn_undo_rec = PlasticLedButton("", led_color="#FF6644", size="xsmall")
        self.btn_undo_rec.setToolTip("Eliminar sesión de grabación en caché")
        self.btn_undo_rec.clicked.connect(self._undo_recording)
        col_undo.addWidget(self.btn_undo_rec)
        carga_ly.addLayout(col_undo)

        # Etiqueta de estado oculta para fallback interno
        self.lbl_estado_dj = QLabel("")
        self.lbl_estado_dj.setStyleSheet("color:#ffffff; font-family:'Workbench',monospace; font-size:10px;")
        self.lbl_estado_dj.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_estado_dj.hide()

        chasis_ly.addWidget(mod_carga)

        # ── 4. Widget DJ principal ──
        from ui.dj_pest import DJDeckWidget
        self.dj_widget = DJDeckWidget()
        chasis_ly.addWidget(self.dj_widget, 1)

        # ── 5. Inicializar DJEngine ──
        self._init_dj_engine()

        # ── 6. Conectar DJEngine ↔ UI ──
        self.dj_widget.connect_engine(self.dj_engine)

        # ── 7. Playlist + navegación browse ──
        self._playlist_data = []
        self._playlist_index = 0

        self.dj_widget.center.browse_left.connect(self._nav_playlist_left)
        self.dj_widget.center.browse_right.connect(self._nav_playlist_right)
        self.dj_widget.center.load_a_clicked.connect(lambda: self._cargar_sel_deck(0))
        self.dj_widget.center.load_b_clicked.connect(lambda: self._cargar_sel_deck(1))

    # ── Navegación de playlist ───────────────────────────────────────

    def _nav_playlist_left(self):
        if not self._playlist_data:
            return
        if self._playlist_index > 0:
            self._playlist_index -= 1
            self._actualizar_visor_playlist()

    def _nav_playlist_right(self):
        if not self._playlist_data:
            return
        if self._playlist_index < len(self._playlist_data) - 1:
            self._playlist_index += 1
            self._actualizar_visor_playlist()

    def _actualizar_visor_playlist(self, alerta=None):
        """Actualiza el visor central. Si hay alerta, la muestra en la linea central."""
        if alerta:
            self._lbl_prev.setText("")
            self._lbl_sel.setText(alerta[:40])
            self._lbl_next.setText("")
            return

        if not self._playlist_data:
            self._lbl_prev.setText("")
            self._lbl_sel.setText("— SIN PLAYLIST —")
            self._lbl_next.setText("")
            return

        idx = self._playlist_index
        prev = self._playlist_data[idx - 1] if idx > 0 else None
        sel  = self._playlist_data[idx]
        nxt  = self._playlist_data[idx + 1] if idx < len(self._playlist_data) - 1 else None

        self._lbl_prev.setText(self._nombre_track(prev) if prev else "")
        self._lbl_sel.setText(self._nombre_track(sel))
        self._lbl_next.setText(self._nombre_track(nxt) if nxt else "")

    def _mostrar_alerta(self, msg):
        """Muestra un mensaje en el visor central (y en lbl_estado_dj como respaldo)."""
        if hasattr(self, 'lbl_estado_dj'):
            self.lbl_estado_dj.setText(msg)
        self._actualizar_visor_playlist(alerta=msg)

    def _nombre_track(self, item):
        """Extrae el nombre visible de un item de la playlist de curaduria."""
        if item is None:
            return ""
        if isinstance(item, str):
            return item[:30]
        if isinstance(item, dict):
            # Formato curaduria: {'data': [nombre, bpm, ...], 'tiempo': ..., 'acto': ...}
            data = item.get("data", [])
            if isinstance(data, (list, tuple)) and len(data) > 0:
                nombre = os.path.basename(str(data[0]))
                # Quitar extension
                if '.' in nombre:
                    nombre = nombre.rsplit('.', 1)[0]
                return nombre[:30]
            return item.get("nombre", item.get("name", "?"))[:30]
        if isinstance(item, (list, tuple)):
            for val in item:
                s = str(val)
                if s and not s.startswith("UF-") and len(s) > 2:
                    nombre = os.path.basename(s)
                    if '.' in nombre:
                        nombre = nombre.rsplit('.', 1)[0]
                    return nombre[:30]
            return str(item[0])[:30] if len(item) > 0 else "?"
        return str(item)[:30]

    def _resolver_ruta_item(self, item):
        """Resuelve la ruta de archivo de un item de la playlist."""
        # Formato curaduria: {'data': [nombre_archivo, bpm, ...]}
        nombre_archivo = ""
        if isinstance(item, dict):
            data = item.get("data", [])
            if isinstance(data, (list, tuple)) and len(data) > 0:
                nombre_archivo = str(data[0])
            ruta = item.get("ruta", item.get("path", ""))
            if ruta and os.path.exists(ruta):
                return ruta

        if isinstance(item, (list, tuple)):
            nombre_archivo = str(item[0]) if len(item) > 0 else ""

        # Buscar en carpeta raiz
        if nombre_archivo and hasattr(self, 'carpeta_raiz') and self.carpeta_raiz:
            import os
            nombre_archivo = os.path.basename(nombre_archivo)
            for root, dirs, files in os.walk(self.carpeta_raiz):
                for f in files:
                    if f == nombre_archivo:
                        return os.path.join(root, f)
                    if nombre_archivo in f and f.endswith(('.wav', '.flac', '.mp3', '.aiff', '.ogg', '.m4a')):
                        return os.path.join(root, f)

        return None

    def _cargar_sel_deck(self, deck_id):
        """Carga el tema seleccionado en el deck indicado."""
        if not self._playlist_data:
            self._mostrar_alerta("Sin playlist cargada")
            return
        if self._playlist_index >= len(self._playlist_data):
            return

        item = self._playlist_data[self._playlist_index]
        nombre = self._nombre_track(item)
        ruta = self._resolver_ruta_item(item)

        if not ruta or not os.path.exists(ruta):
            self._mostrar_alerta(f"No encontrado: {nombre}")
            return

        self._cargar_pista_archivo(ruta, deck_id, nombre)

    def _cargar_pista_archivo(self, ruta, deck_id, nombre=""):
        """Carga un archivo de audio en el deck de forma asíncrona."""
        if self.dj_engine is None:
            self._init_dj_engine()
            if self.dj_engine is None:
                QMessageBox.warning(self, "Error", "No se pudo iniciar el motor de audio.")
                return

        if not ruta or not os.path.exists(ruta):
            self._mostrar_alerta("Ruta de audio inválida")
            return

        nombre = nombre or os.path.splitext(os.path.basename(ruta))[0]
        self.btn_cargar_a.setEnabled(False)
        self.btn_cargar_b.setEnabled(False)
        self._mostrar_alerta(f"Cargando {nombre}...")

        def _finish(message, error=False):
            def _on_main():
                self.btn_cargar_a.setEnabled(True)
                self.btn_cargar_b.setEnabled(True)
                self._mostrar_alerta(message)
                if error:
                    QMessageBox.critical(self, "Error de carga", message)
            QTimer.singleShot(0, _on_main)

        def _update_bpm(deck_id, bpm):
            deck = self.dj_engine.deck_a if deck_id == 0 else self.dj_engine.deck_b
            deck.bpm_original = bpm
            deck.bpm_current = bpm
            deck._compute_grid()
            self.dj_engine.deck_cargo.emit(deck_id)
            self._mostrar_alerta(f"Deck {'A' if deck_id == 0 else 'B'} BPM actualizado: {bpm:.1f}")

        def _worker():
            import soundfile as sf
            try:
                data, sr = sf.read(ruta, always_2d=False, dtype='float32')
                if sr != 44100:
                    data, sr = _resample_audio(data, sr, 44100)

                if data.ndim > 1 and data.shape[1] > 2:
                    data = data[:, :2]

                tn = nombre
                track_info = {
                    "nombre": tn,
                    "ruta": ruta,
                    "bpm": 130.0,
                    "key_camelot": "-",
                }

                if hasattr(self, 'cache_metadatos'):
                    for codigo_uf, meta in self.cache_metadatos.items():
                        if meta.get("nombre", "") == tn or tn in meta.get("nombre", ""):
                            track_info["bpm"] = float(meta.get("bpm", track_info["bpm"]))
                            track_info["key_camelot"] = meta.get("key_camelot", "-")
                            track_info["nombre"] = meta.get("nombre", tn)
                            break

                self.dj_engine.load_audio_to_deck(deck_id, data, sr, track_info)
                _finish(f"Cargado en Deck {'A' if deck_id == 0 else 'B'}: {track_info['nombre']}")

                if track_info["bpm"] == 130.0:
                    bpm = self.dj_engine.detect_bpm(data, sr)
                    QTimer.singleShot(0, lambda: _update_bpm(deck_id, bpm))
            except Exception as e:
                _finish(f"No se pudo cargar el archivo:\n{e}", error=True)

        threading.Thread(target=_worker, daemon=True).start()

    # ── Método auxiliar: inicializar el motor DJ ─────────────────────────

    def _init_dj_engine(self):
        """
        Inicializa el DJEngine.
        Se asegura de que solo se cree una instancia.
        """
        if hasattr(self, 'dj_engine') and self.dj_engine is not None:
            return

        try:
            from core.dj_engine import DJEngine
            self.dj_engine = DJEngine(sample_rate=getattr(self, '_cfg_samplerate', 44100), channels=2, blocksize=getattr(self, '_cfg_blocksize', 1024), crossfader_curve=getattr(self, '_cfg_crossfader', 1.2))
            # Conectar señal de error
            self.dj_engine.error_audio.connect(self._on_dj_error)
            # Iniciar stream de audio
            self.dj_engine.start()
            self._mostrar_alerta("Motor DJ iniciado. Listo para cargar pistas.")
        except Exception as e:
            self._mostrar_alerta(f"Error al iniciar motor DJ: {e}")
            self.dj_engine = None

    # ── Método para cargar pista desde archivo ───────────────────────────

    def _cargar_pista_deck(self, deck_id):
        """
        Abre un diálogo de archivo y carga la pista seleccionada en el deck.
        deck_id: 0 para Deck A, 1 para Deck B.
        """
        if self.dj_engine is None:
            self._init_dj_engine()
            if self.dj_engine is None:
                QMessageBox.warning(self, "Error", "No se pudo iniciar el motor de audio.")
                return

        ruta, _ = QFileDialog.getOpenFileName(
            self,
            f"Cargar pista en Deck {'A' if deck_id == 0 else 'B'}",
            self.carpeta_raiz if hasattr(self, 'carpeta_raiz') else "",
            "Audio (*.wav *.flac *.mp3 *.aiff *.ogg *.opus *.m4a);;Todos (*)"
        )

        if not ruta:
            return

        nombre_base = os.path.splitext(os.path.basename(ruta))[0]
        self._cargar_pista_archivo(ruta, deck_id, nombre_base)

    # ── Método para cargar desde curaduría ───────────────────────────────

    def _cargar_desde_curaduria(self):
        """Carga la playlist de curaduria en el visor central. No carga audio aun."""
        if self.dj_engine is None:
            self._init_dj_engine()
            if self.dj_engine is None:
                QMessageBox.warning(self, "Error", "No se pudo iniciar el motor de audio.")
                return

        playlist = []
        if hasattr(self, 'current_playlist_data') and self.current_playlist_data:
            playlist = self.current_playlist_data
        elif hasattr(self, '_playlist_cur') and self._playlist_cur:
            playlist = self._playlist_cur

        if not playlist:
            QMessageBox.information(
                self, "Sin playlist",
                "No hay una playlist de curaduria activa.\n"
                "Genera una curaduria primero en la pestana Curaduria."
            )
            return

        self._playlist_data = list(playlist)
        self._playlist_index = 0
        self._actualizar_visor_playlist()
        self._mostrar_alerta(f"Playlist cargada: {len(playlist)} temas. Usa BROWSE para navegar.")

    # ── Detener todos los decks ──────────────────────────────────────────

    def _stop_all_decks(self):
        """Detiene ambos decks y silencia la salida."""
        if self.dj_engine is None:
            return
        self.dj_engine.stop_deck(0)
        self.dj_engine.stop_deck(1)
        self._mostrar_alerta("Todos los decks detenidos.")

    # ── Manejo de errores del engine ─────────────────────────────────────

    def _on_dj_error(self, msg):
        """Callback para errores del DJEngine."""
        self._mostrar_alerta(f"Error DJ: {msg}")
        print(f"[DJ Engine Error] {msg}")

    # ── Limpieza al cerrar ───────────────────────────────────────────────

    def _cleanup_dj(self):
        """Limpia recursos del motor DJ al cerrar la aplicación."""
        if hasattr(self, 'dj_engine') and self.dj_engine is not None:
            try:
                self.dj_engine.stop()
                self.dj_engine.cleanup()
            except Exception:
                pass
            self.dj_engine = None

    # ── Grabación incremental a disco (sin acumular en RAM) ─────────────

    def _toggle_recording(self):
        """Inicia o detiene la grabación directa a WAV temporal de la salida master."""
        print("[DJ] _toggle_recording called")
        self._mostrar_alerta("REC handler called")
        if not hasattr(self, '_is_recording'):
            self._is_recording = False
            self._rec_file = None
            self._rec_path = None

        if self._is_recording:
            # ── Detener grabación ──
            self._is_recording = False
            self.btn_rec.stop_blink()
            self.btn_rec.setChecked(False)
            self._mostrar_alerta("Grabación detenida.")
            if hasattr(self, 'dj_engine') and self.dj_engine:
                self.dj_engine.set_recording_active(False)
                try:
                    self.dj_engine.master_mix.disconnect(self._on_rec_chunk)
                except Exception:
                    pass
            if self._rec_file is not None:
                try:
                    try:
                        self._rec_file.flush()
                    except Exception as e:
                        print(f"[DJ] Flush on close error: {e}")
                    self._rec_file.close()
                except Exception as e:
                    print(f"[DJ] Close record file error: {e}")
                finally:
                    self._rec_file = None
                    if self._rec_path and os.path.exists(self._rec_path):
                        try:
                            size = os.path.getsize(self._rec_path)
                        except Exception:
                            size = 0
                        print(f"[DJ] Recorded WAV saved: {self._rec_path}, size={size}")
                        self._mostrar_alerta(f"Grabación guardada: {size} bytes")
                    else:
                        print(f"[DJ] Recorded WAV missing after close: {self._rec_path}")
                        self._mostrar_alerta("Grabación detenida, pero no se encontró WAV.")
        else:
            # ── Iniciar grabación ──
            try:
                import soundfile as sf
                import tempfile
                cache_dir = os.path.join(tempfile.gettempdir(), 'ufulu_cache')
                os.makedirs(cache_dir, exist_ok=True)
                self._rec_path = os.path.join(cache_dir, 'grabacion_cache.wav')
                if hasattr(self, 'dj_engine') and self.dj_engine is not None:
                    sr = getattr(self.dj_engine, 'fs', 44100)
                else:
                    sr = 44100
                self._rec_file = sf.SoundFile(
                    self._rec_path, mode='w',
                    samplerate=sr, channels=2,
                    subtype='PCM_16')
                print(f"[DJ] Rec file opened: {self._rec_path}, exists={os.path.exists(self._rec_path)}, sr={sr}")
            except Exception as e:
                self._mostrar_alerta(f"Error al crear archivo: {e}")
                print(f"[DJ] Error creating record file: {e}")
                return

            self._is_recording = True
            self.btn_rec.start_blink()
            self.btn_rec.setChecked(True)
            self._mostrar_alerta(f"Grabando... {self._rec_path}")

            if not hasattr(self, 'dj_engine') or self.dj_engine is None or getattr(self.dj_engine, '_stream', None) is None:
                self._init_dj_engine()

            if hasattr(self, 'dj_engine') and self.dj_engine and getattr(self.dj_engine, '_stream', None) is not None:
                self.dj_engine.set_recording_active(True)
                try:
                    self.dj_engine.master_mix.connect(self._on_rec_chunk)
                    print("[DJ] master_mix connected to _on_rec_chunk")
                    self._mostrar_alerta(f"Grabando... {self._rec_path}")
                except Exception as e:
                    print(f"[DJ] master_mix connect failed: {e}")
                    self._mostrar_alerta(f"Error al conectar grabación: {e}")
            else:
                self._mostrar_alerta("Error: no se pudo iniciar el motor DJ.")
                self._is_recording = False
                self.btn_rec.stop_blink()
                self.btn_rec.setChecked(False)
                if self._rec_file is not None:
                    try:
                        self._rec_file.close()
                    except Exception:
                        pass
                    self._rec_file = None
                return

    def _on_rec_chunk(self, chunk):
        """Escribe el chunk master directamente a disco (sin acumular en RAM)."""
        print(f"[DJ] _on_rec_chunk called, chunk shape={getattr(chunk, 'shape', None)}")
        if self._is_recording and self._rec_file is not None:
            try:
                self._rec_file.write(chunk)
                try:
                    self._rec_file.flush()
                except Exception as e:
                    print(f"[DJ] Flush error: {e}")
            except Exception as e:
                print(f"[DJ] Write error: {e}")

    def _export_rec_wav(self):
        """Copia el WAV temporal de grabación a la ruta elegida por el usuario."""
        if self._is_recording:
            QMessageBox.information(self, "Grabación activa",
                                    "Detén la grabación antes de exportar.")
            return
        if self._rec_path is None or not os.path.exists(self._rec_path):
            QMessageBox.information(self, "Sin grabación",
                                    "No hay ninguna grabación en caché.")
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar grabación WAV", "grabacion_ufulu.wav",
            "WAV (*.wav)")
        if not ruta:
            return
        try:
            import shutil
            shutil.copy2(self._rec_path, ruta)
            self._mostrar_alerta(f"Exportado: {os.path.basename(ruta)}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{e}")

    def _send_rec_to_montaje(self):
        """Envía el WAV temporal de grabación directamente a Montaje."""
        if self._is_recording:
            QMessageBox.information(self, "Grabación activa",
                                    "Detén la grabación antes de enviar a Montaje.")
            return
        if self._rec_path is None or not os.path.exists(self._rec_path):
            QMessageBox.information(self, "Sin grabación",
                                    "No hay ninguna grabación en caché.")
            return
        try:
            self._cached_rec_path = self._rec_path
            self._cargar_audio_en_montaje(self._cached_rec_path)
            self._mostrar_alerta("Grabación enviada a Montaje.")
        except Exception as e:
            QMessageBox.critical(self, "Error",
                                 f"No se pudo enviar a Montaje:\n{e}")

    def _cargar_audio_en_montaje(self, ruta):
        """Carga un archivo de audio en la pestaña Montaje."""
        import soundfile as sf
        data, sr = sf.read(ruta, dtype='float32')
        self.audio_original = data.copy()
        self.audio_actual = data.copy()
        self.sr = sr
        self._ruta_original = ruta
        if hasattr(self, '_visor_orig'):
            self._visor_orig.set_data(self.audio_original, self.sr)
        if hasattr(self, '_visor_mod'):
            self._visor_mod.set_data(self.audio_actual, self.sr)
        if hasattr(self, '_actualizar_visor_montaje'):
            self._actualizar_visor_montaje()

    def _undo_recording(self):
        """Elimina el archivo WAV temporal de grabación."""
        if self._is_recording:
            # Forzar parada antes de borrar
            self._is_recording = False
            self.btn_rec.stop_blink()
            self.btn_rec.setChecked(False)
            if hasattr(self, 'dj_engine') and self.dj_engine:
                self.dj_engine.set_recording_active(False)
                try:
                    self.dj_engine.master_mix.disconnect(self._on_rec_chunk)
                except Exception:
                    pass
        if self._rec_file is not None:
            try:
                self._rec_file.close()
            except Exception:
                pass
            self._rec_file = None
        if self._rec_path and os.path.exists(self._rec_path):
            try:
                os.remove(self._rec_path)
            except Exception:
                pass
        self._rec_path = None
        self._mostrar_alerta("Grabación eliminada.")

    # ── Inyectar los métodos en la clase ──

    cls.init_dj_ui = init_dj_ui
    cls._init_dj_engine = _init_dj_engine
    cls._cargar_pista_deck = _cargar_pista_deck
    cls._cargar_desde_curaduria = _cargar_desde_curaduria
    cls._stop_all_decks = _stop_all_decks
    cls._on_dj_error = _on_dj_error
    cls._cleanup_dj = _cleanup_dj
    cls._nav_playlist_left = _nav_playlist_left
    cls._nav_playlist_right = _nav_playlist_right
    cls._actualizar_visor_playlist = _actualizar_visor_playlist
    cls._nombre_track = _nombre_track
    cls._mostrar_alerta = _mostrar_alerta
    cls._resolver_ruta_item = _resolver_ruta_item
    cls._cargar_sel_deck = _cargar_sel_deck
    cls._cargar_pista_archivo = _cargar_pista_archivo
    cls._toggle_recording = _toggle_recording
    cls._on_rec_chunk = _on_rec_chunk
    cls._export_rec_wav = _export_rec_wav
    cls._send_rec_to_montaje = _send_rec_to_montaje
    cls._cargar_audio_en_montaje = _cargar_audio_en_montaje
    cls._undo_recording = _undo_recording
