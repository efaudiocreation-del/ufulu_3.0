#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
distribucion_pest.py - Mixin de logica para la pestana "Distribucion"
Edicion de metadatos y exportacion de audio.
"""
import os
import soundfile as sf
from PyQt6.QtWidgets import *


class DistribucionPestMixin:
    """Mixin para Distribucion. init_distribucion_ui se inyecta desde ui_injection/distribucion_ui.py"""

    audio_original = None
    audio_actual = None
    sr = None
    _ruta_original = ""

    def _cargar_audio_dist(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar audio", "",
            "Audio (*.wav *.flac *.aiff);;Todos (*)")
        if not ruta:
            return
        try:
            data, sr = sf.read(ruta, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._ruta_original = ruta
            if hasattr(self, 'lbl_info_dist'):
                canales = "Stereo" if len(data.shape) > 1 else "Mono"
                dur = len(data) / sr
                self.lbl_info_dist.setText(f"{canales} | {sr} Hz | {int(dur//60)}:{int(dur%60):02d} | {os.path.basename(ruta)}")
            # Auto-llenar titulo
            if hasattr(self, 'in_titulo'):
                self.in_titulo.setText(os.path.splitext(os.path.basename(ruta))[0])
        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"No se pudo cargar:\n{e}")

    def _cargar_audio_distribucion_desde_cache(self, ruta_cache):
        """Carga un audio desde un WAV temporal (recibido de otra pestaña)."""
        try:
            data, sr = sf.read(ruta_cache, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._ruta_original = ruta_cache
            if hasattr(self, 'lbl_info_dist'):
                canales = "Stereo" if len(data.shape) > 1 else "Mono"
                dur = len(data) / sr
                self.lbl_info_dist.setText(
                    f"{canales} | {sr} Hz | {int(dur//60)}:{int(dur%60):02d} | "
                    f"{os.path.basename(ruta_cache)}")
            if hasattr(self, 'in_titulo'):
                self.in_titulo.setText("Master UFULU")
        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"No se pudo cargar desde caché:\n{e}")

    def _exportar_audio(self, ruta_salida, fmt):
        if self.audio_actual is None:
            return
        try:
            if fmt == "FLAC":
                comp = getattr(self, '_cfg_flac_compression', 5)
                subtype = 'PCM_24' if getattr(self, '_cfg_wav_depth', 16) == 24 else 'PCM_16'
                with sf.SoundFile(ruta_salida, 'w', samplerate=self.sr, channels=2,
                                  format='FLAC', subtype=subtype,
                                  compression_level=int(comp)) as f:
                    f.write(self.audio_actual)
            elif fmt == "WAV":
                depth = getattr(self, '_cfg_wav_depth', 16)
                subtype = {16: 'PCM_16', 24: 'PCM_24', 32: 'PCM_32'}.get(depth, 'PCM_16')
                sf.write(ruta_salida, self.audio_actual, self.sr, subtype=subtype)
            else:
                sf.write(ruta_salida, self.audio_actual, self.sr)
            if fmt.startswith("MP3") or fmt == "MP3":
                try:
                    from pydub import AudioSegment
                    br = str(getattr(self, '_cfg_mp3_bitrate', 320)) + "k"
                    aud = AudioSegment.from_file(ruta_salida, format="wav")
                    mp3 = ruta_salida.replace(".wav", ".mp3") if ruta_salida.endswith(".wav") else ruta_salida
                    aud.export(mp3, format="mp3", bitrate=br)
                    if mp3 != ruta_salida:
                        os.remove(ruta_salida)
                    ruta_salida = mp3
                except ImportError:
                    pass
            self._escribir_tags(ruta_salida)
            if hasattr(self, 'lbl_estado_dist'):
                self.lbl_estado_dist.setText(f"Exportado: {os.path.basename(ruta_salida)}")
            QMessageBox.information(self, "EXPORTAR", f"Audio exportado:\n{os.path.basename(ruta_salida)}")
        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"Error al exportar:\n{e}")

    def _escribir_tags(self, ruta_salida):
        try:
            import mutagen
            aud = mutagen.File(ruta_salida)
            if aud:
                mapa = [("title","in_titulo"),("artist","in_artista"),("album","in_album"),
                        ("genre","in_genero"),("date","in_ano"),("tracknumber","in_pista"),
                        ("comment","in_comentario")]
                for tag, attr in mapa:
                    w = getattr(self, attr, None)
                    if w:
                        val = w.text().strip()
                        if val:
                            aud[tag] = val
                bpm_w = getattr(self, 'in_bpm', None)
                if bpm_w:
                    bpm = bpm_w.text().strip()
                    if bpm:
                        try:
                            aud["bpm"] = str(int(float(bpm)))
                        except: pass
                if hasattr(self, '_ruta_portada') and self._ruta_portada and os.path.exists(self._ruta_portada):
                    with open(self._ruta_portada, "rb") as f:
                        img = f.read()
                    if ruta_salida.endswith(".mp3"):
                        from mutagen.id3 import ID3, APIC
                        try: id3 = ID3(ruta_salida)
                        except: id3 = ID3()
                        id3.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=img))
                        id3.save(ruta_salida)
                    else:
                        from mutagen.flac import Picture
                        pic = Picture(); pic.data = img; pic.type = 3; pic.desc = "Cover"; pic.mime = "image/jpeg"
                        aud["picture"] = pic
                aud.save()
        except Exception as e:
            print(f"[TAGS] Error: {e}")
