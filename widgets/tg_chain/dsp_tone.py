# dsp_tone.py
# UFULU SUIT v0.4.1 — Etapa TONE (EQ + Spreader)
# =====================================================================
# EQ de 4 bandas con topologia Baxandall subtractive + saturacion de
# inductor. Pattern: Airwindows Baxandall3 + BiquadNonLin.
# =====================================================================

import math
import numpy as np
from scipy.signal import lfilter
from numba import njit

from .dsp_core import SR, Q_BESSEL
from .dsp_core import bq_lpf, bq_hpf, bq_peak, bq_lowshelf, bq_highshelf


SHAPE_NAMES = ["LOW", "BL", "MED", "SH", "HIGH"]
TONE_FREQS = {
    0: [4.1, 5.8, 8.1, 11.0, 16.0],       # HI (kHz)
    1: [1.02, 1.45, 2.05, 2.6, 7.25],       # HI-MID (kHz)
    2: [181, 256, 362, 512, 724],            # LO-MID (Hz)
    3: [32, 45, 64, 91, 128],                # LO (Hz)
}


def spreader_process(left, right, spread_idx):
    """Procesador stereo spreader Mid/Side.

    spread_idx: -5 (mono) a +5 (max spread), 0 = sin cambio.
    """
    w = {-5: 0.0, -4: 0.3, -3: 0.5, -2: 0.6, -1: 0.8,
         0: 1.0, 1: 1.2, 2: 1.4, 3: 1.6, 4: 1.8, 5: 2.0}.get(spread_idx, 1.0)
    mid = (left + right) * 0.5
    side = (left - right) * 0.5
    side *= max(0.0, min(2.0, w))
    return mid + side, mid - side


def tone_band(audio, band_idx, freq_step, gain_db, shape_idx, fs=SR):
    """Banda de EQ — Baxandall3 sin→biquad→asin + subtractive topology.

    Topologia real de consola EMI TG12410:
    - sin() pre-encode para limpieza (Baxandall3 Console5)
    - LPF + substraccion para agudos (Baxandall verdadero, no shelf)
    - HPF + substraccion para graves
    - a0 modulado por muestra (BiquadNonLin)
    - asin() post-decode para amplitud
    - sin() THD para saturacion de inductor pasivo

    band_idx: 0=HI, 1=HI-MID, 2=LO-MID, 3=LO
    freq_step: indice dentro de TONE_FREQS[band_idx]
    shape_idx: 0=LOW, 1=BL, 2=MED, 3=SH(shelf), 4=HIGH
    """
    if abs(gain_db) < 0.1:
        return audio

    freq = TONE_FREQS[band_idx][freq_step]
    gain_lin = 10.0 ** (gain_db / 20.0)
    non_lin = abs(gain_db) * 0.015
    n = len(audio)
    y = np.zeros_like(audio)

    # Shape → Q (Bessel-based)
    if shape_idx <= 1:
        q_val = Q_BESSEL * 0.8 - shape_idx * 0.1
    elif shape_idx == 4:
        q_val = Q_BESSEL * 5.0 + abs(gain_db) * 0.5
    elif shape_idx == 3:
        # Shelf directo — lfilter de scipy (ya es rápido, no JIT)
        if band_idx <= 1:
            b, a = bq_highshelf(freq, gain_db, 0.7, fs)
        else:
            b, a = bq_lowshelf(freq, gain_db, 0.7, fs)
        return lfilter(b, a, audio)
    else:
        q_val = Q_BESSEL * 1.5 + abs(gain_db) * 0.08

    # ── Baxandall3 sin/asin encoding (por muestra, JIT) ──
    is_high_band = band_idx <= 1
    is_subtractive = shape_idx <= 2

    if is_subtractive:
        if is_high_band:
            b_filt, a_filt = bq_lpf(freq * 0.85, q_val, fs)
        else:
            b_filt, a_filt = bq_hpf(freq * 1.15, q_val, fs)
    else:
        b_filt, a_filt = bq_peak(freq, gain_db, min(q_val, 6.0), fs)

    b0 = b_filt[0]; b1 = b_filt[1]; b2 = b_filt[2]
    a1 = -a_filt[1]; a2 = -a_filt[2]

    return _tone_band_jit(audio, gain_db, gain_lin, non_lin,
                          is_high_band, is_subtractive,
                          b0, b1, b2, a1, a2)


@njit(cache=True)
def _tone_band_jit(audio, gain_db, gain_lin, non_lin,
                   is_high_band, is_subtractive,
                   b0, b1, b2, a1, a2):
    n = len(audio)
    y = np.zeros_like(audio)
    z1 = 0.0; z2 = 0.0

    for i in range(n):
        x = audio[i]

        # ── Baxandall3 Console5: sin() pre-encode ──
        x_enc = math.sin(max(-math.pi / 2, min(math.pi / 2, x)))

        # ── BiquadNonLin: a0 modulado por muestra ──
        dia0 = abs(b0 * (1.0 + x * non_lin))
        if dia0 > 1.0: dia0 = 1.0
        dia2 = -dia0 if not (is_subtractive and is_high_band) else dia0

        # Direct Form I biquad
        bq_out = x_enc * dia0 + z1
        z1_new = x_enc * b1 - bq_out * a1 + z2
        z2_new = x_enc * dia2 - bq_out * a2
        z1 = z1_new; z2 = z2_new

        if is_subtractive:
            # Baxandall subtractive: input - LPF = shelf
            if is_high_band:
                bq_out = x_enc - bq_out  # treble = signal - LPF
            # Para graves: bq_out ya es HPF
            y[i] = x_enc * (1.0 - dia0 * gain_lin) + bq_out * dia0 * gain_lin
        else:
            y[i] = bq_out

        # ── Inductor saturation ──
        thd = abs(gain_db) * 0.0015
        if thd > 0.0003:
            y[i] += thd * math.sin(max(-math.pi / 2, min(math.pi / 2, y[i] * 2.5)))

        # ── Baxandall3: asin() post-decode ──
        y[i] = math.asin(max(-0.99999, min(0.99999, y[i])))

    return y
