#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
master_pest.py - Mixin de logica para la pestana "Masterizacion"
TG12410 Mastering Console.
"""
import json
import os
import numpy as np
import soundfile as sf
import sounddevice as sd
from threading import Event
from PyQt6.QtWidgets import *
from core.data_paths import get_data_dir



class MasterPestMixin:
    """Mixin para Masterizacion. init_master_ui se inyecta desde ui_injection/master_ui.py"""

    audio_original = None
    audio_actual = None
    sr = None
    _master_profile_selected = 0
    _master_profile_names = [
        "BÁSICO", "CLUB PUNCH", "LOW END WARM", "VOCAL CUT", "USR1", "USR2"
    ]

    # ── Transporte ──
    _playhead = 0
    _playing = False
    _paused = False
    _stream = None
    _running = Event()

    def _cargar_audio_master(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar audio para masterizar",
            "", "Audio (*.wav *.flac *.aiff);;Todos (*)")
        if not ruta:
            return
        try:
            data, sr = sf.read(ruta, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._actualizar_visor_master()
            if hasattr(self, '_actualizar_info_master'):
                self._actualizar_info_master(ruta, data, sr)
        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"No se pudo cargar:\n{e}")

    def _get_master_profile_name(self, idx):
        if 0 <= idx < len(self._master_profile_names):
            return self._master_profile_names[idx]
        return f"Perfil {idx+1}"

    def _actualizar_info_master(self, ruta, data, sr):
        canales = "Stereo" if len(data.shape) > 1 else "Mono"
        dur = len(data) / sr
        txt = f"{canales} | {sr} Hz | {int(dur//60)}:{int(dur%60):02d} | {os.path.basename(ruta)}"
        if hasattr(self, 'lbl_master_status'):
            self.lbl_master_status.setText(txt)

    def _get_master_profile_name(self, idx):
        if 0 <= idx < len(self._master_profile_names):
            return self._master_profile_names[idx]
        return f"Perfil {idx+1}"

    def _update_master_profile_screen(self, idx):
        if hasattr(self, 'lbl_master_profile'):
            self.lbl_master_profile.setText(self._get_master_profile_name(idx))
        if hasattr(self, '_lbl_master_profile_config'):
            self._lbl_master_profile_config.setText(f"Perfil activo: {self._get_master_profile_name(idx)}")
        for i, btn in enumerate(getattr(self, '_master_profile_buttons_master', [])):
            btn.setChecked(i == idx)
        for i, btn in enumerate(getattr(self, '_master_profile_buttons_config', [])):
            btn.setChecked(i == idx)

    def _master_profiles_path(self):
        return os.path.join(get_data_dir(), "master_profiles.json")

    def _load_master_profiles(self):
        try:
            with open(self._master_profiles_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_master_profiles(self, perfiles):
        try:
            with open(self._master_profiles_path(), "w", encoding="utf-8") as f:
                json.dump(perfiles, f, indent=2)
        except Exception as e:
            print(f"[MASTER] Error guardando perfiles: {e}")

    def _ensure_default_master_profiles(self):
        perfiles = self._load_master_profiles()
        if not perfiles:
            perfiles = {
                "1": {
                    "on1": True, "on2": True, "on3": True, "on4": False,
                    "modo1": 0, "input_db": 0.0, "tape_eq": 2, "pole_l": False,
                    "transpose": False, "balance": 0.0, "phase": 1,
                    "modo2": 0, "lpf": 5, "presence_f": 2, "presence_g": 0,
                    "hpf": 0, "modo3": 0, "limiter_mode": 0, "recovery": 2,
                    "makeup_db": 0.0, "ratio_idx": 1, "sc_filters": False,
                    "mix_pct": 100.0, "modo4": 0,
                    "tone_active": [False, False, False, False],
                    "tone_freq": [2, 2, 2, 2], "tone_gain": [0.0, 0.0, 0.0, 0.0],
                    "tone_shape": [2, 2, 2, 2],
                    "spreader": 5, "mon_l": False, "mon_r": False,
                    "mon_m": False, "mon_s": False, "stereo": True,
                    "mono_out": False, "fader_l_db": 0.0, "fader_r_db": 0.0,
                    "link": True
                },
                "2": {
                    "on1": True, "on2": True, "on3": True, "on4": False,
                    "input_db": 1.5, "tape_eq": 1, "balance": 0.5,
                    "presence_f": 3, "presence_g": 2, "hpf": 1,
                    "modo3": 0, "limiter_mode": 1, "recovery": 1,
                    "makeup_db": 2.5, "ratio_idx": 2, "sc_filters": True,
                    "mix_pct": 95.0, "spreader": 7,
                    "fader_l_db": 1.5, "fader_r_db": 1.5
                },
                "3": {
                    "on1": True, "on2": True, "on3": True, "on4": False,
                    "input_db": 0.5, "tape_eq": 4, "balance": -0.5,
                    "presence_f": 1, "presence_g": -2, "hpf": 2,
                    "modo3": 0, "limiter_mode": 0, "recovery": 2,
                    "makeup_db": 0.8, "ratio_idx": 1, "mix_pct": 90.0,
                    "spreader": 6,
                    "fader_l_db": 0.0, "fader_r_db": 0.0
                },
                "4": {
                    "on1": True, "on2": True, "on3": True, "on4": True,
                    "input_db": 0.0, "tape_eq": 2, "balance": 0.0,
                    "presence_f": 4, "presence_g": 2, "hpf": 0,
                    "modo3": 0, "limiter_mode": 0, "recovery": 2,
                    "makeup_db": 1.0, "ratio_idx": 1, "sc_filters": False,
                    "mix_pct": 80.0, "tone_active": [True, True, False, False],
                    "tone_freq": [3, 3, 2, 2], "tone_gain": [2.0, 1.5, 0.0, 0.0],
                    "tone_shape": [2, 2, 2, 2], "spreader": 5,
                    "fader_l_db": 0.5, "fader_r_db": 0.5
                },
                "5": {},
                "6": {}
            }
            self._save_master_profiles(perfiles)
        return perfiles

    def _cargar_perfil_master(self, idx):
        self._master_profile_selected = idx
        perfiles = self._load_master_profiles()
        perfil = perfiles.get(str(idx + 1), {})
        if not hasattr(self, '_cadena_master') or self._cadena_master is None:
            return
        if perfil:
            self._cadena_master.set_params(perfil)
            self._update_master_profile_screen(idx)
        else:
            QMessageBox.information(self, "Perfil maestro", f"El perfil {idx+1} está vacío.")

    def _guardar_perfil_master(self):
        if not hasattr(self, '_cadena_master') or self._cadena_master is None:
            QMessageBox.information(self, "Masterización", "La consola TG12410 no está disponible.")
            return
        perfiles = self._load_master_profiles()
        perfiles[str(self._master_profile_selected + 1)] = self._cadena_master.get_all_params()
        self._save_master_profiles(perfiles)
        if hasattr(self, 'lbl_master_status'):
            self.lbl_master_status.setText(f"Perfil {self._master_profile_selected+1} guardado")

    # ── TRANSPORTE ───────────────────────────────────────────────────────

    def _play_master(self):
        if self.audio_original is None:
            QMessageBox.information(self, "Sin audio", "Carga un archivo de audio primero.")
            return
        if self._playing and not self._paused:
            return

        if self._paused:
            self._paused = False
            return

        self._stop_stream()
        self.audio_actual = self.audio_original.copy()
        self._playhead = 0
        self._paused = False
        self._playing = True
        self._running.set()

        try:
            self._stream = sd.OutputStream(
                samplerate=self.sr or 44100,
                channels=2,
                callback=self._master_callback,
                blocksize=1024,
                latency='low'
            )
            self._stream.start()
        except Exception as e:
            self._playing = False
            self._running.clear()
            return

    def _stop_master(self):
        self._stop_stream()
        self._playhead = 0
        self._playing = False
        self._paused = False
        self._actualizar_visor_master()

    def _pause_master(self):
        if not self._playing:
            return
        self._paused = not self._paused

    def _rewind_master(self):
        self._playhead = 0

    def _stop_stream(self):
        self._running.clear()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _master_callback(self, outdata, frames, time_info, status):
        if status:
            if status.output_underflow:
                print("[MASTER] Underflow")

        if not self._playing or self._paused or self.audio_actual is None:
            outdata.fill(0)
            return

        total = len(self.audio_actual)
        if self._playhead >= total:
            outdata.fill(0)
            self._playing = False
            self._stop_stream()
            return

        end = min(self._playhead + frames, total)
        chunk = self.audio_actual[self._playhead:end].copy()

        if hasattr(self, '_cadena_master') and self._cadena_master is not None:
            try:
                chunk = self._cadena_master.process_block(chunk, self.sr)
            except Exception:
                pass

        if hasattr(self, '_band_analyzer') and self._band_analyzer is not None:
            try:
                self._band_analyzer.queue_data(chunk, self.sr)
            except Exception:
                pass

        if chunk.ndim == 1:
            chunk = np.column_stack([chunk, chunk])
        elif chunk.shape[1] == 1:
            chunk = np.repeat(chunk, 2, axis=1)

        actual = len(chunk)
        outdata[:actual] = chunk
        if actual < frames:
            outdata[actual:] = 0

        self._playhead = end

    # ── EXPORTAR / DISTRIBUIR ────────────────────────────────────────────

    def _exportar_master(self):
        """Procesa audio_original con la cadena TG12410 (offline) y lo guarda como WAV."""
        if self.audio_original is None:
            QMessageBox.information(self, "Sin audio", "Carga un archivo de audio primero.")
            return
        if not hasattr(self, '_cadena_master') or self._cadena_master is None:
            QMessageBox.information(self, "Sin cadena", "La consola TG12410 no está disponible.")
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar audio masterizado", "master_ufulu.wav",
            "WAV (*.wav)")
        if not ruta:
            return
        try:
            resultado = self._cadena_master.process(self.audio_original.copy(), self.sr)
            sf.write(ruta, resultado, self.sr or 44100)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{e}")

    def _mandar_a_distribucion(self):
        """Procesa audio_original con la cadena TG12410 (offline) y lo envía a Distribución."""
        if self.audio_original is None:
            QMessageBox.information(self, "Sin audio", "Carga un archivo de audio primero.")
            return
        if not hasattr(self, '_cadena_master') or self._cadena_master is None:
            QMessageBox.information(self, "Sin cadena", "La consola TG12410 no está disponible.")
            return
        try:
            import tempfile
            resultado = self._cadena_master.process(self.audio_original.copy(), self.sr)
            cache_dir = os.path.join(tempfile.gettempdir(), 'ufulu_cache')
            os.makedirs(cache_dir, exist_ok=True)
            ruta_cache = os.path.join(cache_dir, 'master_a_distribucion.wav')
            sf.write(ruta_cache, resultado, self.sr or 44100)
            if hasattr(self, 'lbl_info_dist'):
                canales = "Stereo" if len(resultado.shape) > 1 else "Mono"
                dur = len(resultado) / (self.sr or 44100)
                self.lbl_info_dist.setText(
                    f"{canales} | {self.sr or 44100} Hz | {int(dur//60)}:{int(dur%60):02d} | "
                    f"{os.path.basename(ruta_cache)}")
            if hasattr(self, 'in_titulo'):
                self.in_titulo.setText("Master UFULU")
            if hasattr(self, '_cargar_audio_distribucion_desde_cache'):
                self._cargar_audio_distribucion_desde_cache(ruta_cache)
        except Exception as e:
            QMessageBox.critical(self, "Error",
                                 f"No se pudo enviar a Distribución:\n{e}")
