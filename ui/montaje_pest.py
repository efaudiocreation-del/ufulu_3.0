#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
montaje_pest.py - Mixin de logica para la pestana "Montaje"
Procesamiento de audio: normalizar, fade in/out, eliminar silencios, ruido.
"""
import os
import numpy as np
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
import soundfile as sf
import librosa


def procesar_montaje(data, sr, opciones):
    """Aplica operaciones de montaje sobre un array numpy.
    Soporta mono (1D) y estéreo (2D)."""
    es_estereo = len(data.shape) > 1
    # Referencia mono para detección (RMS, umbrales)
    ref_mono = data.mean(axis=1) if es_estereo else data

    # 1. Eliminar ruido de fondo
    if opciones.get("eliminar_ruido", False):
        try:
            import noisereduce as nr
            if es_estereo:
                canales = []
                for ch in range(data.shape[1]):
                    limpio = nr.reduce_noise(y=data[:, ch], sr=sr, prop_decrease=opciones.get("noise_amount", 0.8),
                                              n_fft=2048, time_mask_smooth_ms=50, use_tqdm=False)
                    canales.append(limpio)
                data = np.column_stack(canales)
            else:
                data = nr.reduce_noise(y=data, sr=sr, prop_decrease=opciones.get("noise_amount", 0.8),
                                        n_fft=2048, time_mask_smooth_ms=50, use_tqdm=False)
        except ImportError:
            print("[MONTAJE] noisereduce no instalado")

    # 2. Eliminar silencios inicio/fin (detección en mono, recorte en todos los canales)
    if opciones.get("eliminar_silencios", False):
        umbral = opciones.get("silence_threshold", 0.02)
        frame_len = int(sr * 0.05)
        hop_len = int(sr * 0.01)
        rms = librosa.feature.rms(y=ref_mono, frame_length=frame_len, hop_length=hop_len)[0]
        idx_activos = np.where(rms > umbral)[0]
        if len(idx_activos) > 0:
            inicio = max(0, idx_activos[0] * hop_len - frame_len // 2)
            fin = min(len(ref_mono), idx_activos[-1] * hop_len + frame_len // 2)
            if es_estereo:
                data = data[inicio:fin, :]
            else:
                data = data[inicio:fin]
            ref_mono = data.mean(axis=1) if es_estereo else data

    # 3. Eliminar silencios internos
    if opciones.get("eliminar_silencios_internos", False):
        frame_len = int(sr * 0.1)
        hop_len = int(sr * 0.05)
        rms = librosa.feature.rms(y=ref_mono, frame_length=frame_len, hop_length=hop_len)[0]
        umbral = opciones.get("silence_threshold", 0.02)
        mascara = rms > umbral
        mascara = np.convolve(mascara.astype(float), np.ones(5), mode='same') > 0
        # Extraer segmentos activos
        segmentos = []
        en_segmento = False
        inicio_seg = 0
        for i in range(len(mascara)):
            if mascara[i] and not en_segmento:
                inicio_seg = int(i * hop_len)
                en_segmento = True
            elif not mascara[i] and en_segmento:
                fin_seg = int(i * hop_len + frame_len)
                segmentos.append((inicio_seg, fin_seg))
                en_segmento = False
        if en_segmento:
            segmentos.append((inicio_seg, len(ref_mono)))
        if segmentos:
            if es_estereo:
                partes = [data[s[0]:s[1], :] for s in segmentos]
            else:
                partes = [data[s[0]:s[1]] for s in segmentos]
            if partes:
                data = np.concatenate(partes, axis=0)
            ref_mono = data.mean(axis=1) if es_estereo else data

    # 4. Convertir a mono
    if opciones.get("convertir_mono", False) and es_estereo:
        data = ref_mono if ref_mono is not None else data.mean(axis=1)
        es_estereo = False

    # 5. Fade in
    if opciones.get("fade_in", False):
        fade_len = min(int(opciones.get("fade_in_secs", 2) * sr), len(data))
        if fade_len > 0:
            curva = np.linspace(0, 1, fade_len)
            if es_estereo:
                data[:fade_len, :] = data[:fade_len, :] * curva[:, np.newaxis]
            else:
                data[:fade_len] *= curva

    # 6. Fade out
    if opciones.get("fade_out", False):
        fade_len = min(int(opciones.get("fade_out_secs", 3) * sr), len(data))
        if fade_len > 0:
            curva = np.linspace(1, 0, fade_len)
            if es_estereo:
                data[-fade_len:, :] = data[-fade_len:, :] * curva[:, np.newaxis]
            else:
                data[-fade_len:] *= curva

    # 7. Normalizar
    if opciones.get("normalizar", False):
        pico = np.max(np.abs(data))
        if pico > 0:
            target_db = opciones.get("normalize_target_db", -1)
            target = 10 ** (target_db / 20)
            data *= (target / pico)

    # 8. Invertir fase
    if opciones.get("invertir_fase", False) and es_estereo:
        data[:, 0] *= -1

    # 9. Reverse
    if opciones.get("reverse", False):
        data = data[::-1] if es_estereo else data[::-1].copy()

    # 10. Balance estéreo
    balance = opciones.get("balance", 0)
    if balance != 0 and es_estereo:
        factor = balance / 100.0
        if factor < 0:
            data[:, 0] *= (1.0 + factor)
        else:
            data[:, 1] *= (1.0 - factor)

    # 11. De-esser
    deesser = opciones.get("deesser", 0)
    if deesser > 0:
        try:
            from scipy.signal import butter, lfilter
            nyq = sr * 0.5
            b, a = butter(2, [5000 / nyq, 8000 / nyq], btype='band')
            ref = ref_mono if ref_mono is not None else data
            sib = lfilter(b, a, ref)
            reduc = deesser / 100.0
            if es_estereo:
                data = data - sib[:, np.newaxis] * reduc * 0.3
            else:
                data = data - sib * reduc * 0.3
        except Exception as e:
            print(f"[DE-ESSER] Error: {e}")

    # 12. Pitch shift
    pitch = opciones.get("pitch", 0)
    if pitch != 0:
        try:
            if es_estereo:
                new_chs = []
                for ch in range(data.shape[1]):
                    shifted = librosa.effects.pitch_shift(y=data[:, ch].astype(np.float32), sr=sr, n_steps=pitch)
                    new_chs.append(shifted)
                data = np.column_stack(new_chs)
            else:
                data = librosa.effects.pitch_shift(y=data.astype(np.float32), sr=sr, n_steps=pitch)
        except Exception as e:
            print(f"[PITCH] Error: {e}")

    # 13. Time stretch
    stretch = opciones.get("stretch", 100)
    if stretch != 100:
        try:
            rate = 100.0 / stretch
            if es_estereo:
                new_chs = []
                for ch in range(data.shape[1]):
                    stretched = librosa.effects.time_stretch(y=data[:, ch].astype(np.float32), sr=sr, rate=rate)
                    new_chs.append(stretched)
                data = np.column_stack(new_chs)
            else:
                data = librosa.effects.time_stretch(y=data.astype(np.float32), rate=rate)
        except Exception as e:
            print(f"[STRETCH] Error: {e}")

    return data, sr


class MontajePestMixin:
    """Mixin para la pestana Montaje.
    init_montaje_ui se inyecta desde ui_injection/montaje_ui.py"""

    # Audio compartido
    audio_original = None
    audio_actual = None
    sr = None
    _ruta_original = ""

    def _cargar_audio_montaje(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar audio para editar",
            "", "Audio (*.wav *.flac *.aiff);;Todos (*)")
        if not ruta:
            return
        try:
            data, sr = sf.read(ruta, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._ruta_original = ruta
            self._actualizar_info_montaje(ruta, data, sr)
            self._actualizar_visor_montaje()
        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"No se pudo cargar:\n{e}")

    def _actualizar_info_montaje(self, ruta, data, sr):
        canales = "Stereo" if len(data.shape) > 1 else "Mono"
        dur = len(data) / sr
        txt = f"{canales} | {sr} Hz | {int(dur//60)}:{int(dur%60):02d} | {os.path.basename(ruta)}"
        if hasattr(self, 'lbl_info_montaje'):
            self.lbl_info_montaje.setText(txt)

    def _actualizar_visor_montaje(self):
        """Actualiza ambos visores de montaje."""
        if hasattr(self, '_visor_orig') and self.audio_original is not None:
            self._visor_orig.set_data(self.audio_original, self.sr)
        if hasattr(self, '_visor_mod') and self.audio_actual is not None:
            self._visor_mod.set_data(self.audio_actual)

    def _recargar_audio_montaje(self):
        """Recarga el audio: desde caché si viene de grabación, desde archivo si no."""
        import tempfile
        cache_dir = os.path.join(tempfile.gettempdir(), 'ufulu_cache')
        if hasattr(self, '_ruta_original') and self._ruta_original.startswith(cache_dir):
            # Viene de caché: recargar desde caché
            if os.path.exists(self._ruta_original):
                data, sr = sf.read(self._ruta_original, dtype='float32')
                self.audio_original = data.copy()
                self.audio_actual = data.copy()
                self.sr = sr
                self._actualizar_info_montaje(self._ruta_original, data, sr)
        elif hasattr(self, '_ruta_original') and os.path.exists(self._ruta_original):
            # Viene de archivo: recargar desde archivo
            data, sr = sf.read(self._ruta_original, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._actualizar_info_montaje(self._ruta_original, data, sr)
        else:
            # Sin ruta: recargar desde audio_original si existe
            if self.audio_original is not None:
                self.audio_actual = self.audio_original.copy()
        self._actualizar_visor_montaje()

    def _exportar_audio_montaje(self):
        """Exporta el audio modificado a un archivo WAV."""
        if self.audio_actual is None:
            QMessageBox.information(self, "Sin audio", "No hay audio para exportar.")
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Exportar audio montaje", "montaje_ufulu.wav",
            "WAV (*.wav)")
        if not ruta:
            return
        try:
            import soundfile as sf
            sf.write(ruta, self.audio_actual, self.sr or 44100)
            if hasattr(self, 'lbl_estado_montaje'):
                self.lbl_estado_montaje.setText(f"Exportado: {os.path.basename(ruta)}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{e}")

    def _preview_montaje(self):
        """Guarda audio_actual a WAV temporal y lo reproduce con el ReproductorRetro."""
        if self.audio_actual is None:
            QMessageBox.information(self, "Sin audio", "No hay audio para previsualizar.")
            return
        try:
            import soundfile as sf
            import tempfile
            cache_dir = os.path.join(tempfile.gettempdir(), 'ufulu_cache')
            os.makedirs(cache_dir, exist_ok=True)
            ruta_preview = os.path.join(cache_dir, 'montaje_preview.wav')
            sf.write(ruta_preview, self.audio_actual, self.sr or 44100)
            if hasattr(self, 'reproductor'):
                self.reproductor.cargar_tema(ruta_preview)
                self.reproductor.play()
            if hasattr(self, 'lbl_estado_montaje'):
                self.lbl_estado_montaje.setText("Reproduciendo preview...")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo previsualizar:\n{e}")

    def _mandar_a_masterizacion(self):
        """Guarda el audio en caché y lo carga en la pestaña Masterización."""
        if self.audio_actual is None:
            QMessageBox.information(self, "Sin audio", "No hay audio para masterizar.")
            return
        try:
            import soundfile as sf
            import tempfile
            cache_dir = os.path.join(tempfile.gettempdir(), 'ufulu_cache')
            os.makedirs(cache_dir, exist_ok=True)
            ruta_cache = os.path.join(cache_dir, 'montaje_a_master.wav')
            sf.write(ruta_cache, self.audio_actual, self.sr or 44100)
            # Cargar en Masterización si existe el método
            if hasattr(self, '_cargar_audio_master'):
                # Simular carga desde archivo en Master
                data, sr = sf.read(ruta_cache, dtype='float32')
                self.audio_original = data.copy()
                self.audio_actual = data.copy()
                self.sr = sr
                self._ruta_original = ruta_cache
                if hasattr(self, '_actualizar_info_master'):
                    self._actualizar_info_master(ruta_cache, data, sr)
                if hasattr(self, '_actualizar_visor_master'):
                    self._actualizar_visor_master()
                if hasattr(self, 'tabs') and hasattr(self, 'tab_master'):
                    self.tabs.setCurrentWidget(self.tab_master)
            if hasattr(self, 'lbl_estado_montaje'):
                self.lbl_estado_montaje.setText("Audio enviado a Masterización.")
        except Exception as e:
            QMessageBox.critical(self, "Error",
                                 f"No se pudo enviar a Masterización:\n{e}")
