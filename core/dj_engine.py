#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
dj_engine.py - Motor de reproduccion DJ para UFULU
===================================================
2 decks independientes con mezcla en tiempo real.
Basado en la arquitectura de DetectiveKiwi/DJ-Project,
adaptado al ecosistema UFULU (PyQt6, sounddevice, widgets propios).

Dependencias:
  - sounddevice (ya en UFULU para Rack de Estudio)
  - numpy, scipy (ya en UFULU)
  - pyrubberband (NUEVA: pip install pyrubberband)
  - librosa (ya en UFULU)
  - soundfile (ya en UFULU)
"""
import math
import numpy as np
from threading import Thread, Event
import sounddevice as sd
import time as time_module
from scipy.signal import butter, lfilter, resample_poly
from PyQt6.QtCore import QObject, pyqtSignal


# ─────────────────────────────────────────────────────────────────────────────
#  FILTROS DE ECOALIZACION (EQ)
#  Basados en audio_dspy, implementados directamente con scipy
# ─────────────────────────────────────────────────────────────────────────────

def design_highshelf(cutoff, Q, gain_db, fs):
    """High-shelf filter coefficients (gain_db en escala lineal, no dB)"""
    w0 = 2 * np.pi * cutoff / fs
    alpha = np.sin(w0) / (2 * Q)
    A = np.sqrt(gain_db) if gain_db > 0 else 1.0

    b = np.array([
        A * ((A + 1) + (A - 1) * np.cos(w0) + 2 * np.sqrt(A) * alpha),
        -2 * A * ((A - 1) + (A + 1) * np.cos(w0)),
        A * ((A + 1) + (A - 1) * np.cos(w0) - 2 * np.sqrt(A) * alpha)
    ])
    a = np.array([
        (A + 1) - (A - 1) * np.cos(w0) + 2 * np.sqrt(A) * alpha,
        2 * ((A - 1) - (A + 1) * np.cos(w0)),
        (A + 1) - (A - 1) * np.cos(w0) - 2 * np.sqrt(A) * alpha
    ])
    return b, a


def design_lowshelf(cutoff, Q, gain_db, fs):
    """Low-shelf filter coefficients"""
    w0 = 2 * np.pi * cutoff / fs
    alpha = np.sin(w0) / (2 * Q)
    A = np.sqrt(gain_db) if gain_db > 0 else 1.0

    b = np.array([
        A * ((A + 1) - (A - 1) * np.cos(w0) + 2 * np.sqrt(A) * alpha),
        2 * A * ((A - 1) - (A + 1) * np.cos(w0)),
        A * ((A + 1) - (A - 1) * np.cos(w0) - 2 * np.sqrt(A) * alpha)
    ])
    a = np.array([
        (A + 1) + (A - 1) * np.cos(w0) + 2 * np.sqrt(A) * alpha,
        -2 * ((A - 1) + (A + 1) * np.cos(w0)),
        (A + 1) + (A - 1) * np.cos(w0) - 2 * np.sqrt(A) * alpha
    ])
    return b, a


def design_bell(cutoff, Q, gain_db, fs):
    """Bell/peak filter coefficients"""
    w0 = 2 * np.pi * cutoff / fs
    alpha = np.sin(w0) / (2 * Q)
    A = np.sqrt(gain_db) if gain_db > 0 else 1.0

    b = np.array([
        1 + alpha * A,
        -2 * np.cos(w0),
        1 - alpha * A
    ])
    a = np.array([
        1 + alpha / A,
        -2 * np.cos(w0),
        1 - alpha / A
    ])
    return b, a


# ─────────────────────────────────────────────────────────────────────────────
#  DECK: representa un reproductor individual
# ─────────────────────────────────────────────────────────────────────────────

class DeckDJ:
    """Un deck de reproduccion con buffer de audio independiente.
    Inspirado en Mixxx: key lock, quantize, hot cues, beat loops."""

    def __init__(self, deck_id=0, sample_rate=44100):
        self.id = deck_id
        self.fs = sample_rate

        # Estado de reproduccion
        self.playing = False
        self.loaded = False
        self.paused = False

        # Buffers de audio
        self.audio_data = None       # numpy array completo
        self.total_frames = 0
        self.current_frame = 0       # frame actual de reproduccion

        # Metadatos del track cargado
        self.track_name = ""
        self.track_path = ""
        self.bpm_original = 130.0
        self.bpm_current = 130.0
        self.key = "-"
        self.duracion = 0.0

        # Parametros de mezcla
        self.volume = 0.8            # 0.0 - 1.0
        self.eq_low = 1.0            # 0.5 - 2.0
        self.eq_mid = 1.0
        self.eq_high = 1.0
        self.hpf = 35                # High Pass Filter (Hz)
        self.lpf = 20000             # Low Pass Filter (Hz)

        # Sincronizacion
        self.pitch = 1.0             # 0.80 - 1.20 (-20% a +20%)
        self.key_lock = False        # Mixxx: master tempo (rubberband)
        self.sync_enabled = False
        self.master = False

        # ── Mixxx-style: Hot Cues (8 bancos: A-H) ──
        self.hot_cues = {}           # {"A": frame, "B": frame, ...}

        # ── Mixxx-style: Beat Loops ──
        self.loop_active = False
        self.loop_start = 0
        self.loop_end = 0
        self.loop_beats = 4          # default 4-beat loop

        # ── Mixxx-style: Quantize ──
        self.quantize = True         # snap a beat grid

        # Beat grid
        self.grid = None             # numpy array de posiciones de beat
        self.time_signature = 4

        # ── Keylock pre‑stretch (rubberband fuera del callback) ──
        self._stretched_audio = None   # track entero time‑stretched
        self._stretched_pitch = 1.0    # pitch con el que se estiró
        self._stretch_ready = Event()
        self._stretch_thread = None
        self._stretch_cancel = Event()

    def load_audio(self, audio_array, sample_rate, track_info=None):
        """Carga un audio numpy array en el deck"""
        audio_array = np.asarray(audio_array, dtype=np.float32)
        if not audio_array.flags['C_CONTIGUOUS']:
            audio_array = np.ascontiguousarray(audio_array)

        self.audio_data = audio_array
        self.fs = sample_rate
        self.total_frames = len(audio_array)
        self.current_frame = 0
        self.loaded = True
        self.playing = False

        # Invalidar stretch anterior al cargar pista nueva
        self._invalidate_stretch()

        if track_info:
            self.track_name = track_info.get("nombre", "")
            self.track_path = track_info.get("ruta", "")
            self.bpm_original = float(track_info.get("bpm", 130))
            self.bpm_current = self.bpm_original
            self.key = track_info.get("key_camelot", "-")
            self.duracion = self.total_frames / self.fs

        # Calcular beat grid basico
        self._compute_grid()

    # ── Keylock pre‑stretch ───────────────────────────────────────────

    def _invalidate_stretch(self):
        """Cancela el stretch en curso y libera el buffer estirado."""
        self._stretch_cancel.set()
        if self._stretch_thread is not None and self._stretch_thread.is_alive():
            self._stretch_thread.join(timeout=0.5)
        self._stretch_thread = None
        self._stretch_cancel.clear()
        self._stretched_audio = None
        self._stretched_pitch = 1.0
        self._stretch_ready.clear()

    def _prepare_stretched(self, pitch):
        """Lanza un hilo que estira el audio completo con pyrubberband.
        El resultado queda en self._stretched_audio."""
        if self.audio_data is None or abs(pitch - 1.0) < 0.005:
            self._stretched_audio = self.audio_data  # sin cambio → usar original
            self._stretched_pitch = pitch
            self._stretch_ready.set()
            return

        self._stretch_ready.clear()
        src = self.audio_data.astype(np.float32, copy=False)
        fs = self.fs
        cancel = self._stretch_cancel
        ready = self._stretch_ready

        def _run():
            try:
                import pyrubberband as pyrb
                stretched = pyrb.time_stretch(src, fs, pitch)
                if not cancel.is_set():
                    self._stretched_audio = stretched.astype(np.float32)
                    self._stretched_pitch = pitch
                    ready.set()
            except Exception:
                if not cancel.is_set():
                    # fallback: usar audio original (sin stretch)
                    self._stretched_audio = src
                    self._stretched_pitch = pitch
                    ready.set()

        self._stretch_thread = Thread(target=_run, daemon=True)
        self._stretch_thread.start()

    def stretch_is_ready(self):
        """True si el buffer estirado está listo para usarse en el callback."""
        return self._stretch_ready.is_set() and self._stretched_audio is not None

    def _compute_grid(self):
        """Calcula la rejilla de beats basada en BPM actual"""
        if self.bpm_current <= 0:
            return
        beats_per_second = self.bpm_current / 60.0
        beat_frames = int(self.fs / beats_per_second)
        # Grid desde frame 0 hasta total_frames
        n_beats = int(self.total_frames / beat_frames) + 1
        self.grid = np.arange(0, n_beats * beat_frames, beat_frames)
        # Filtrar grids fuera del rango
        self.grid = self.grid[self.grid < self.total_frames]

    def get_position_seconds(self):
        """Devuelve la posicion actual en segundos"""
        return self.current_frame / self.fs if self.fs > 0 else 0

    def get_progress(self):
        """Devuelve progreso 0.0 - 1.0"""
        if self.total_frames <= 0:
            return 0.0
        return min(1.0, self.current_frame / self.total_frames)

    def seek_to(self, frame):
        """Salta a una posicion en frames"""
        self.current_frame = max(0, min(frame, self.total_frames - 1))

    def seek_seconds(self, seconds):
        """Salta a una posicion en segundos"""
        self.seek_to(int(seconds * self.fs))

    def set_pitch(self, pitch_ratio):
        """Establece el pitch (0.92 a 1.08 = -8% a +8%)"""
        new_pitch = max(0.80, min(1.20, pitch_ratio))
        if abs(new_pitch - self.pitch) > 0.001:
            self.pitch = new_pitch
            self.bpm_current = self.bpm_original * self.pitch
            # Si keylock activo y el pitch cambió, re‑estirar
            if self.key_lock:
                self._prepare_stretched(self.pitch)

    def get_next_beat_frame(self):
        """Devuelve el frame del siguiente beat en el grid"""
        if self.grid is None or len(self.grid) == 0:
            return self.current_frame + int(self.fs * 60 / self.bpm_current)
        future = self.grid[self.grid > self.current_frame]
        return future[0] if len(future) > 0 else self.current_frame


# ─────────────────────────────────────────────────────────────────────────────
#  DJ ENGINE: motor principal de mezcla con 2 decks
# ─────────────────────────────────────────────────────────────────────────────

class DJEngine(QObject):
    """Motor de reproduccion DJ con 2 decks y mezcla en tiempo real

    Senales:
        frame_actualizado(deck_id, frame) - se emite en cada callback
        deck_cargo(deck_id) - cuando un deck carga audio
        deck_stop(deck_id) - cuando un deck se detiene
        error_audio(msg) - cuando ocurre un error
        vu_actualizado(vu_l, vu_r, peak_l, peak_r) - VU meter 0-1
        beat_actualizado(deck_id, beat_distance) - 0.0-1.0 dentro del beat
    """
    frame_actualizado = pyqtSignal(int, int)
    deck_cargo = pyqtSignal(int)
    deck_stop = pyqtSignal(int)
    error_audio = pyqtSignal(str)
    vu_actualizado = pyqtSignal(float, float, float, float)
    beat_actualizado = pyqtSignal(int, float)
    audio_chunk = pyqtSignal(int, object)
    master_mix = pyqtSignal(object)          # mezcla master estéreo
    master_bpm_changed = pyqtSignal(float)  # (deck_id, numpy_array)

    def __init__(self, sample_rate=44100, channels=2, blocksize=1024, crossfader_curve=1.2):
        super().__init__()
        self.fs = sample_rate
        self.channels = channels
        self.blocksize = blocksize
        self.crossfader_curve = crossfader_curve

        # 2 decks
        self.deck_a = DeckDJ(deck_id=0, sample_rate=sample_rate)
        self.deck_b = DeckDJ(deck_id=1, sample_rate=sample_rate)

        # Mezcla global
        self.crossfader = 0.0          # -1.0 (todo A) a 1.0 (todo B)
        self.master_volume = 0.8

        # ── Mixxx-style: Internal Master Clock ──
        self._master_bpm = 130.0
        self._master_beat_length = sample_rate * 60.0 / self._master_bpm
        self._master_beat_distance = 0.0  # 0.0-1.0 dentro del beat actual

        # ── Pitch bend (nudge temporal para sincronizar fase) ──
        self._pitch_bend = {0: 0.0, 1: 0.0}      # -10% a +10% temporal
        self._pitch_bend_decay = 0.92               # velocidad de retorno

        # VU Meter RMS (Mixxx-style: asymmetric attack/decay)
        self._vu_l = 0.0
        self._vu_r = 0.0
        self._vu_peak_l = 0.0
        self._vu_peak_r = 0.0
        self._vu_peak_hold_l = 0
        self._vu_peak_hold_r = 0
        self._vu_update_counter = 0
        self._vu_update_rate = 30       # Hz, sincronizado con display

        # Estados de filtros EQ por deck (real-time IIR, no filtfilt)
        self._eq_state = {
            0: {"low_z": None, "mid_z": None, "high_z": None, "hpf_z": None, "lpf_z": None},
            1: {"low_z": None, "mid_z": None, "high_z": None, "hpf_z": None, "lpf_z": None},
        }
        # Cache de coeficientes EQ (solo se recalculan si el valor cambia)
        self._eq_coeffs = {
            0: {"low": (1.0, None, None), "mid": (1.0, None, None), "high": (1.0, None, None),
                "hpf": (35, None, None), "lpf": (20000, None, None)},
            1: {"low": (1.0, None, None), "mid": (1.0, None, None), "high": (1.0, None, None),
                "hpf": (35, None, None), "lpf": (20000, None, None)},
        }

        # Stream de audio
        self._stream = None
        self._running = Event()
        self._thread = None
        self._playing_buffer = None

        # Buffer de mezcla reutilizable (evita alloc en cada callback)
        self._mix_buffer = np.zeros((blocksize, channels), dtype=np.float32)

        # Flag de grabación activa (solo emitir master_mix cuando sea necesario)
        self._recording_active = False

        # Cache de metadatos UFULU (se conecta externamente)
        self.cache_ref = None

    # ── GESTION DE STREAM ─────────────────────────────────────────────────

    def start(self):
        """Inicia el stream de audio"""
        if self._stream is not None:
            return

        try:
            self._running.set()
            self._stream = sd.OutputStream(
                samplerate=self.fs,
                channels=self.channels,
                callback=self._audio_callback,
                blocksize=self.blocksize,
                latency='low'
            )
            self._stream.start()
        except Exception as e:
            self.error_audio.emit(f"Error al iniciar stream: {e}")
            self._running.clear()

    def stop(self):
        """Detiene el stream de audio"""
        self._running.clear()
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except:
                pass
            self._stream = None

    # ── CALLBACK DE AUDIO (tiempo real) ───────────────────────────────────

    def _audio_callback(self, outdata, frames, time_info, status):
        """Callback de sounddevice. Mezcla los 2 decks en tiempo real"""
        if status:
            if status.input_overflow:
                self.error_audio.emit("Overflow en entrada de audio")
            if status.output_underflow:
                # Solo reportar underflow si hay decks reproduciendo
                if (self.deck_a.playing and not self.deck_a.paused) or \
                   (self.deck_b.playing and not self.deck_b.paused):
                    self.error_audio.emit("Underflow en salida de audio")

        outdata.fill(0)
        self._mix_buffer.fill(0)
        mezcla = self._mix_buffer[:frames]  # slice reutilizable, sin alloc

        # Mezclar deck A
        if self.deck_a.playing and not self.deck_a.paused and self.deck_a.loaded:
            vol_a = self._crossfader_gain(0) * self.deck_a.volume * self.master_volume
            chunk_a = self._get_deck_chunk(self.deck_a, frames)
            if chunk_a is not None:
                self.audio_chunk.emit(0, chunk_a.copy())
                chunk_a = self._apply_eq_realtime(chunk_a, self.deck_a, 0)
                mezcla += chunk_a * vol_a

        # Mezclar deck B
        if self.deck_b.playing and not self.deck_b.paused and self.deck_b.loaded:
            vol_b = self._crossfader_gain(1) * self.deck_b.volume * self.master_volume
            chunk_b = self._get_deck_chunk(self.deck_b, frames)
            if chunk_b is not None:
                self.audio_chunk.emit(1, chunk_b.copy())
                chunk_b = self._apply_eq_realtime(chunk_b, self.deck_b, 1)
                mezcla += chunk_b * vol_b

        # Limitar a rango [-1, 1] (solo si es necesario)
        mx = mezcla.max()
        mn = mezcla.min()
        if mx > 1.0 or mn < -1.0:
            np.clip(mezcla, -1.0, 1.0, out=mezcla)

        # Emitir mezcla master solo si hay grabación activa
        if self._recording_active:
            print(f"[DJEngine] master_mix emit, recording_active={self._recording_active}, mezcla shape={mezcla.shape}")
            self.master_mix.emit(mezcla.copy())

        outdata[:] = mezcla

        # Pitch bend decay
        self._apply_pitch_bend(self.deck_a, 0)
        self._apply_pitch_bend(self.deck_b, 1)

        # Emitir beat distance para displays
        if self.deck_a.playing:
            self.beat_actualizado.emit(0, self._calc_beat_distance(self.deck_a))
        if self.deck_b.playing:
            self.beat_actualizado.emit(1, self._calc_beat_distance(self.deck_b))

        # VU Meter RMS (Mixxx-style)
        self._update_vu_meter(mezcla, frames)

        # Emitir VU levels
        vu = self.get_vu_levels()
        self.vu_actualizado.emit(vu[0], vu[1], vu[2], vu[3])

    # ── OBTENCION DE CHUNKS (con key lock, loop, quantize) ────────────────

    def _get_deck_chunk(self, deck, frames):
        """Obtiene exactamente `frames` samples del deck.

        Pitch sin key lock: nearest-neighbor resampling.
        Pitch con key lock: rubberband time-stretch (preserva tono).
        Loop: rebobina al loop_start al llegar a loop_end.

        El playhead avanza frames * pitch samples en la fuente por cada bloque.
        """
        if deck.audio_data is None or deck.total_frames < 2:
            return None

        # ── Beat loop: rebobinar al llegar al final ──
        if deck.loop_active and deck.loop_end > deck.loop_start:
            if deck.current_frame >= deck.loop_end - int(frames * deck.pitch):
                deck.current_frame = deck.loop_start

        # Cuantos samples fuente necesitamos para producir `frames` de salida
        needed = max(1, int(frames * deck.pitch))
        start = int(deck.current_frame)
        end = min(start + needed, deck.total_frames)

        # Fin del track
        if start >= deck.total_frames - 2:
            deck.playing = False
            deck.current_frame = 0
            self.deck_stop.emit(deck.id)
            return None

        # Leer chunk fuente
        src = deck.audio_data[start:end]
        actual_read = len(src)

        # ── Key lock: leer del buffer pre‑estirado (rubberband fuera del callback) ──
        if deck.key_lock and deck.stretch_is_ready() and abs(deck.pitch - 1.0) > 0.005:
            stretched = deck._stretched_audio
            # Posición en el buffer estirado: current_frame / pitch
            stretched_pos = int(deck.current_frame / deck.pitch)
            stretched_end = min(stretched_pos + frames, len(stretched))
            src = stretched[stretched_pos:stretched_end]
            if len(src) < frames:
                pad = np.zeros((frames - len(src), src.shape[1] if src.ndim > 1 else 1), dtype=np.float32)
                src = np.vstack([src, pad]) if src.ndim > 1 else np.concatenate([src, pad])
            elif len(src) > frames:
                src = src[:frames]

        # ── Sin key lock (o stretch aún no listo): linear interpolation resampling ──
        elif not deck.key_lock and actual_read > 0:
            if actual_read >= frames:
                idx_f = np.linspace(0, actual_read - 1, frames)
                idx_lo = np.floor(idx_f).astype(int)
                idx_hi = np.minimum(idx_lo + 1, actual_read - 1)
                frac = idx_f - idx_lo
                if src.ndim > 1:
                    src = (src[idx_lo] * (1.0 - frac[:, np.newaxis]) +
                           src[idx_hi] * frac[:, np.newaxis])
                else:
                    src = src[idx_lo] * (1.0 - frac) + src[idx_hi] * frac
            else:
                pad = np.zeros((frames - actual_read, src.shape[1] if src.ndim > 1 else 1))
                pad[:] = src[-1] if src.ndim > 1 else src[-1]
                src = np.vstack([src, pad]) if src.ndim > 1 else np.concatenate([src, pad])

        # ── Asegurar exactamente `frames` samples ──
        if len(src) < frames:
            actual = len(src)
            padded = np.zeros((frames, self.channels))
            padded[:actual] = src
            fade_len = min(128, actual)
            padded[actual - fade_len:actual] *= np.linspace(1, 0, fade_len)[:, np.newaxis]
            src = padded
            deck.playing = False
            self.deck_stop.emit(deck.id)
        elif len(src) > frames:
            src = src[:frames]

        # Avanzar playhead: frames * pitch en la fuente
        deck.current_frame = min(start + needed, deck.total_frames)
        self.frame_actualizado.emit(deck.id, int(deck.current_frame))

        # ── Mono → Stereo ──
        if src.ndim == 1:
            src = np.column_stack([src, src])
        elif src.shape[1] == 1:
            src = np.repeat(src, 2, axis=1)

        return src

    # ── BEAT LOOP + HOT CUES + QUANTIZE ──────────────────────────────────

    def set_loop(self, deck_id, beats=4):
        """Activa un beat loop de N beats desde la posicion actual.
        Si ya hay loop activo, lo duplica/divide."""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        if deck.bpm_current <= 0:
            return
        beat_len = int(self.fs * 60.0 / deck.bpm_current)
        if deck.loop_active:
            deck.loop_beats = max(1, min(32, beats))
            deck.loop_end = deck.loop_start + deck.loop_beats * beat_len
        else:
            # Quantize loop start al beat mas cercano
            deck.loop_start = self._quantize_frame(deck, deck.current_frame)
            deck.loop_beats = beats
            deck.loop_end = deck.loop_start + beats * beat_len
            deck.loop_active = True

    def clear_loop(self, deck_id):
        """Desactiva el beat loop."""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        deck.loop_active = False

    def set_hot_cue(self, deck_id, slot):
        """Guarda un hot cue (A-H) en la posicion actual (quantizada)."""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        frame = self._quantize_frame(deck, deck.current_frame)
        deck.hot_cues[slot] = frame

    def jump_hot_cue(self, deck_id, slot):
        """Salta a un hot cue. Si el deck esta parado, inicia playback."""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        if slot in deck.hot_cues:
            deck.current_frame = deck.hot_cues[slot]
            if not deck.playing:
                self.play_deck(deck_id)

    def _quantize_frame(self, deck, frame):
        """Snap a la posicion de beat mas cercana (quantize)."""
        if not deck.quantize or deck.grid is None or len(deck.grid) == 0:
            return frame
        # Encontrar el beat mas cercano
        idx = np.argmin(np.abs(deck.grid - frame))
        return int(deck.grid[idx])

    def toggle_key_lock(self, deck_id):
        """Activa/desactiva key lock (master tempo)."""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        deck.key_lock = not deck.key_lock
        if deck.key_lock:
            deck._prepare_stretched(deck.pitch)
        else:
            deck._invalidate_stretch()
        return deck.key_lock

    # ── FILTROS EQ EN TIEMPO REAL (lfilter + estado, NO filtfilt) ────────

    def _apply_eq_realtime(self, data, deck, deck_idx):
        """EQ de 3 bandas + HPF/LPF con estado preservado entre chunks.
        Coeficientes cacheados: solo se recalculan si el valor del control cambió."""
        if data is None or len(data) == 0:
            return data

        state = self._eq_state[deck_idx]
        cache = self._eq_coeffs[deck_idx]
        fs = self.fs

        # ── Low shelf (bajos) ──
        if abs(deck.eq_low - 1.0) > 0.05:
            cached_val, b, a = cache["low"]
            if abs(deck.eq_low - cached_val) > 0.001:
                b, a = design_lowshelf(200, 1, deck.eq_low, fs)
                cache["low"] = (deck.eq_low, b, a)
            if b is not None:
                if state["low_z"] is None:
                    state["low_z"] = np.zeros((max(len(a), len(b)) - 1, data.shape[1]))
                data, state["low_z"] = lfilter(b, a, data, axis=0, zi=state["low_z"])

        # ── Bell (medios) ──
        if abs(deck.eq_mid - 1.0) > 0.05:
            cached_val, b, a = cache["mid"]
            if abs(deck.eq_mid - cached_val) > 0.001:
                b, a = design_bell(2000, 1, deck.eq_mid, fs)
                cache["mid"] = (deck.eq_mid, b, a)
            if b is not None:
                if state["mid_z"] is None:
                    state["mid_z"] = np.zeros((max(len(a), len(b)) - 1, data.shape[1]))
                data, state["mid_z"] = lfilter(b, a, data, axis=0, zi=state["mid_z"])

        # ── High shelf (agudos) ──
        if abs(deck.eq_high - 1.0) > 0.05:
            cached_val, b, a = cache["high"]
            if abs(deck.eq_high - cached_val) > 0.001:
                b, a = design_highshelf(8000, 1, deck.eq_high, fs)
                cache["high"] = (deck.eq_high, b, a)
            if b is not None:
                if state["high_z"] is None:
                    state["high_z"] = np.zeros((max(len(a), len(b)) - 1, data.shape[1]))
                data, state["high_z"] = lfilter(b, a, data, axis=0, zi=state["high_z"])

        # ── HPF (Linkwitz-Riley 4th: cascada de 2x Butterworth 2nd) ──
        if deck.hpf >= 40:
            cached_val, b, a = cache["hpf"]
            if abs(deck.hpf - cached_val) > 1:
                b, a = butter(2, deck.hpf / (fs * 0.5), btype='high')
                cache["hpf"] = (deck.hpf, b, a)
            if b is not None:
                if state["hpf_z"] is None:
                    state["hpf_z"] = [np.zeros((max(len(a), len(b)) - 1, data.shape[1])) for _ in range(2)]
                data, state["hpf_z"][0] = lfilter(b, a, data, axis=0, zi=state["hpf_z"][0])
                data, state["hpf_z"][1] = lfilter(b, a, data, axis=0, zi=state["hpf_z"][1])

        # ── LPF (Linkwitz-Riley 4th) ──
        if deck.lpf < 17000:
            cached_val, b, a = cache["lpf"]
            if abs(deck.lpf - cached_val) > 1:
                b, a = butter(2, deck.lpf / (fs * 0.5), btype='low')
                cache["lpf"] = (deck.lpf, b, a)
            if b is not None:
                if state["lpf_z"] is None:
                    state["lpf_z"] = [np.zeros((max(len(a), len(b)) - 1, data.shape[1])) for _ in range(2)]
                data, state["lpf_z"][0] = lfilter(b, a, data, axis=0, zi=state["lpf_z"][0])
                data, state["lpf_z"][1] = lfilter(b, a, data, axis=0, zi=state["lpf_z"][1])

        return data

    # ── VU METER RMS (Mixxx-style: asymmetric attack/decay + peak hold) ───

    def _update_vu_meter(self, mezcla, frames):
        """VU Meter RMS con ataque instantaneo, decay suave y peak hold de 500ms."""
        self._vu_update_counter += frames
        fs = self.fs

        if self._vu_update_counter >= fs / self._vu_update_rate:
            # RMS acumulado
            sum_l = np.sum(np.abs(mezcla[:, 0]))
            sum_r = np.sum(np.abs(mezcla[:, 1])) if mezcla.shape[1] > 1 else sum_l

            # Normalizar a dB-ish (escala log)
            rms_l = np.log10(32767 * sum_l / self._vu_update_counter / 1000 + 1)
            rms_r = np.log10(32767 * sum_r / self._vu_update_counter / 1000 + 1)

            # Asymmetric smoothing: attack instantaneo, decay lento
            attack = 1.0
            decay = 0.15
            if rms_l > self._vu_l:
                self._vu_l = attack * rms_l + (1 - attack) * self._vu_l
            else:
                self._vu_l = decay * rms_l + (1 - decay) * self._vu_l

            if rms_r > self._vu_r:
                self._vu_r = attack * rms_r + (1 - attack) * self._vu_r
            else:
                self._vu_r = decay * rms_r + (1 - decay) * self._vu_r

            # Peak hold (500ms a 30Hz = 15 frames)
            if rms_l > self._vu_peak_l:
                self._vu_peak_l = rms_l
                self._vu_peak_hold_l = 15
            elif self._vu_peak_hold_l > 0:
                self._vu_peak_hold_l -= 1
            else:
                self._vu_peak_l *= 0.95

            if rms_r > self._vu_peak_r:
                self._vu_peak_r = rms_r
                self._vu_peak_hold_r = 15
            elif self._vu_peak_hold_r > 0:
                self._vu_peak_hold_r -= 1
            else:
                self._vu_peak_r *= 0.95

            self._vu_update_counter = 0

    def get_vu_levels(self):
        """Devuelve (vu_l, vu_r, peak_l, peak_r) normalizados 0-1."""
        return (
            max(0.0, min(1.0, self._vu_l)),
            max(0.0, min(1.0, self._vu_r)),
            max(0.0, min(1.0, self._vu_peak_l)),
            max(0.0, min(1.0, self._vu_peak_r)),
        )

    # ── CROSSFADER (Mixxx constant-power curve) ──────────────────────────

    def _crossfader_gain(self, deck_id):
        """Crossfader estilo Mixxx: curva de potencia constante con calibración.

        - Transform: controla la forma de la curva (0.6 suave, 1.0 linear, 1000 corte brusco).
        - Constant-power: gain1² + gain2² ≈ 1, sin bajada de volumen en el centro.
        - Power calibration: ajusta el punto de cruce a -3dB real.
        """
        transform = self.crossfader_curve
        power_cal = 0.5 ** (1.0 / transform)  # punto de -3dB calibrado

        xfade = self.crossfader  # -1.0 (A) a +1.0 (B)

        # Constant-power: escalar posiciones al punto calibrado
        xf_left = xfade - power_cal
        xf_right = xfade + power_cal

        if xf_left < 0:
            gain_b = 1.0 - (abs(xf_left) ** transform)
        else:
            gain_b = 1.0

        if xf_right > 0:
            gain_a = 1.0 - (xf_right ** transform)
        else:
            gain_a = 1.0

        # Anti phase-reversal
        gain_a = max(0.0, gain_a)
        gain_b = max(0.0, gain_b)

        # Constant-power normalization: gain_a² + gain_b² = 1
        norm = np.sqrt(gain_a * gain_a + gain_b * gain_b)
        if norm > 0.001:
            gain_a /= norm
            gain_b /= norm

        return gain_a if deck_id == 0 else gain_b

    # ── CONTROL DE DECKS ──────────────────────────────────────────────────

    def play_deck(self, deck_id):
        """Inicia/reanuda la reproduccion de un deck"""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        if not deck.loaded:
            return
        if not self._running.is_set():
            self.start()
        deck.playing = True
        deck.paused = False

    def pause_deck(self, deck_id):
        """Pausa un deck"""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        deck.paused = True

    def stop_deck(self, deck_id):
        """Detiene un deck y rebobina"""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        deck.playing = False
        deck.paused = False
        deck.current_frame = 0
        self.deck_stop.emit(deck_id)

    def cue_deck(self, deck_id):
        """Vuelve al hot cue A (principal) o al inicio"""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        if "A" in deck.hot_cues:
            deck.current_frame = deck.hot_cues["A"]
        else:
            deck.current_frame = 0

    def set_cue(self, deck_id, slot="A"):
        """Marca un hot cue en la posicion actual (quantizada)"""
        self.set_hot_cue(deck_id, slot)

    # ── SINCRONIZACION (Mixxx-style: beat distance + pitch bend) ─────────

    def set_master_bpm(self, bpm):
        """Establece el BPM del reloj maestro interno."""
        self._master_bpm = max(60, min(200, bpm))
        self._master_beat_length = self.fs * 60.0 / self._master_bpm
        self.master_bpm_changed.emit(self._master_bpm)

    def tap_bpm(self):
        """Tap tempo: actualiza el BPM maestro con filtro de media movil."""
        now = time_module.time()
        if not hasattr(self, '_tap_last'):
            self._tap_last = now
            self._tap_times = []
            return
        elapsed = now - self._tap_last
        self._tap_last = now
        if elapsed > 2.0:  # max 2s entre taps
            self._tap_times = []
            return
        self._tap_times.append(60.0 / elapsed)
        if len(self._tap_times) > 8:
            self._tap_times.pop(0)
        if len(self._tap_times) >= 3:
            # Interquartile mean (robusto contra outliers, como Mixxx TapFilter)
            sorted_taps = sorted(self._tap_times)
            q1 = sorted_taps[len(sorted_taps) // 4]
            q3 = sorted_taps[3 * len(sorted_taps) // 4]
            filtered = [t for t in self._tap_times if q1 <= t <= q3]
            if filtered:
                self.set_master_bpm(sum(filtered) / len(filtered))

    def sync_deck_to_master(self, deck_id):
        """Sincroniza BPM y fase con el reloj maestro (Mixxx-style beat distance)."""
        master = self.deck_b if self.deck_a.master else self.deck_a
        slave = self.deck_a if deck_id == 0 else self.deck_b

        if not master.playing or not master.loaded:
            return

        # ── 1. Sync BPM ──
        slave.set_pitch(master.bpm_current / slave.bpm_original)

        # ── 2. Sync fase via beat distance ──
        master_beat_dist = self._calc_beat_distance(master)
        slave_beat_dist = self._calc_beat_distance(slave)
        beat_diff = master_beat_dist - slave_beat_dist

        # Solo ajustar si la diferencia es significativa (>5% de un beat)
        if abs(beat_diff) > 0.05:
            slave_beats_per_frame = slave.bpm_current / 60.0 / self.fs
            correction_frames = int(beat_diff / slave_beats_per_frame)
            if abs(correction_frames) < self.fs * 2:  # max 2 segundos
                slave.current_frame = max(0, slave.current_frame + correction_frames)

        slave.sync_enabled = True

    def _calc_beat_distance(self, deck):
        """Calcula la posicion dentro del beat actual (0.0-1.0), estilo Mixxx."""
        if deck.bpm_current <= 0:
            return 0.0
        beats_per_second = deck.bpm_current / 60.0
        total_beats = deck.current_frame / self.fs * beats_per_second
        return total_beats - int(total_beats)  # parte fraccional

    def pitch_bend(self, deck_id, direction, amount=0.02):
        """Pitch bend temporal (nudge): acelera/frena momentaneamente.
        direction: +1 acelera, -1 frena. amount: 2-4% tipico."""
        self._pitch_bend[deck_id] = direction * amount

    def _apply_pitch_bend(self, deck, deck_id):
        """Aplica y decae el pitch bend en cada callback."""
        bend = self._pitch_bend[deck_id]
        if abs(bend) > 0.0001:
            deck.current_frame += int(bend * self.blocksize)
            self._pitch_bend[deck_id] *= self._pitch_bend_decay

    # ── BPM DETECTION (simple onset-based) ────────────────────────────────

    def detect_bpm(self, audio_data, fs=None):
        """Deteccion simple de BPM por onset de energia (ventana 4s)."""
        if fs is None:
            fs = self.fs
        if len(audio_data) < fs * 2:
            return 130.0
        # Tomar segmento central de 4 segundos
        start = len(audio_data) // 2 - fs * 2
        segment = audio_data[start:start + fs * 4]
        if segment.ndim > 1:
            segment = segment.mean(axis=1)
        # Onset detection: diferencia de energia
        frame_size = 1024
        energy = np.array([np.sum(np.abs(segment[i:i+frame_size]))
                          for i in range(0, len(segment) - frame_size, frame_size)])
        energy_diff = np.diff(energy)
        onsets = energy_diff > np.mean(energy_diff) * 1.5
        if onsets.sum() < 4:
            return 130.0
        # Distancia media entre onsets
        onset_frames = np.where(onsets)[0]
        intervals = np.diff(onset_frames) * frame_size
        mean_interval = np.median(intervals)
        if mean_interval <= 0:
            return 130.0
        bpm = 60.0 * fs / mean_interval
        # Redondear a BPM musical (entero o .5)
        bpm = round(bpm * 2) / 2
        return max(60, min(200, bpm))

    # ── CARGA DE AUDIO ────────────────────────────────────────────────────

    def load_audio_to_deck(self, deck_id, audio_array, sample_rate, track_info=None):
        """Carga un audio numpy array en un deck"""
        deck = self.deck_a if deck_id == 0 else self.deck_b
        deck.load_audio(audio_array, sample_rate, track_info)
        self.deck_cargo.emit(deck_id)

    def load_from_path(self, deck_id, filepath, track_info=None):
        """Carga un archivo de audio directamente desde disco"""
        import soundfile as sf
        try:
            data, sr = sf.read(filepath, always_2d=False, dtype='float32')
            if sr != self.fs:
                gcd = math.gcd(sr, self.fs)
                up = self.fs // gcd
                down = sr // gcd
                data = resample_poly(data, up, down, axis=0)
                sr = self.fs
            self.load_audio_to_deck(deck_id, data, sr, track_info)
            return True
        except Exception as e:
            self.error_audio.emit(f"Error cargando {filepath}: {e}")
            return False

    # ── GRABACIÓN ────────────────────────────────────────────────────────

    def set_recording_active(self, active):
        """Activa/desactiva la emisión de master_mix para grabación.
        Llamar desde la UI al iniciar/detener grabación."""
        self._recording_active = active

    # ── LIMPIEZA ──────────────────────────────────────────────────────────

    def cleanup(self):
        """Limpia todos los recursos"""
        self.stop()
        self.deck_a.audio_data = None
        self.deck_b.audio_data = None
        self.deck_a.loaded = False
        self.deck_b.loaded = False
