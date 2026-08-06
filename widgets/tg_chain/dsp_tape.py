# dsp_tape.py
# UFULU SUIT v0.4.1 — Etapa TAPE (fusion 9 plugins Airwindows)
# =====================================================================
# Procesador de cinta unificado. Tecnicas extraidas de:
#
#  ToTape6  → sin→biquad→asin sandwich, mid/side split,
#             highs thinning via 1-cos(), flutter rate sweep
#  ToTape7  → Dubly encode/decode logaritmico, bias gslew ladder,
#             head bump v2 (cubic drive + dual biquad cascade)
#  ToTape8  → Dubly mejorado con averaging, sub filter
#  Tape     → Head bump original (biquad 0.0072/0.0009)
#  TapeFat  → Multi-tap FIR fall-through con primos
#  TapeBias → Golden ratio slew: underBias/overBias asimetricos
#  IronOxideClassic → IPS-dependent time constants,
#             bridge rectifier sin(), multi-tap FIR 32 taps
#  ChromeOxide → Noise interpolation 5-sample, bias constant
#             1.31578947368421, density sin() saturation
#  FromTape → Replay EQ curve + bridge rectifier highs
#
# Etapas en orden de señal:
#   1. Flutter/wow mecanico
#   2. Dubly encode (compresion HF logaritmica)
#   3. Bias gslew ladder (golden ratio)
#   4. Mid/side split + highs thinning + lows sin() sat
#   5. Head bump v2 (cubic drive + dual biquad + sin/asin)
#   6. IronOxide multi-tap FIR (32 taps, weighted cascade)
#   7. ChromeOxide density sin() saturation
#   8. Dubly decode (expansion HF)
#   9. Magnetic soften via sin/asin
# =====================================================================

import math
import numpy as np
from scipy.signal import lfilter
from numba import njit

from .dsp_core import SR, TWO_PI, Q_BESSEL, MU_CORE, LAMINACION
from .dsp_core import bq_hpf, bq_lpf

# ═══════════════════════════════════════════════════════════════
#  CONSTANTES DE CINTA
# ═══════════════════════════════════════════════════════════════
PHI = 1.618033988749894848204586          # golden ratio
PHI_CONJ = 0.618033988749894848204586     # golden ratio conjugate
DUBLY_LOG_DIV = 2.4082399653118496        # log(1+255) = log(256)
CHROME_BIAS_CONST = 1.31578947368421      # Chrome tape formula


def _make_tape_eq(audio, mode_idx, fs=SR):
    """NAB/IEC playback EQ — scipy lfilter (no JIT)."""
    if mode_idx == 0:
        tau_play, tau_gap = 50e-6, 70e-6
    elif mode_idx == 4:
        tau_play, tau_gap = 70e-6, 70e-6
    else:
        tau_play, tau_gap = 35e-6, 35e-6
    tau_core = LAMINACION * LAMINACION * MU_CORE / 1e-6
    fc_play = 1.0 / (TWO_PI * tau_play)
    fc_gap = 1.0 / (TWO_PI * tau_gap)
    fc_core = 1.0 / (TWO_PI * tau_core)
    b1, a1 = bq_hpf(min(fc_play, fs * 0.45), Q_BESSEL * 0.7, fs)
    b2, a2 = bq_hpf(min(fc_gap, fs * 0.45), Q_BESSEL * 0.7, fs)
    b3, a3 = bq_lpf(min(fc_core, fs * 0.45), Q_BESSEL * 0.7, fs)
    y = lfilter(b1, a1, audio)
    y = lfilter(b2, a2, y)
    y = lfilter(b3, a3, y)
    return y


def tape_process(audio, mode_idx, fs=SR):
    """Procesador de cinta unificado — fusion real de 9 plugins Airwindows.

    mode_idx: 0=7.5 NAB, 1=15 IPS, 2=FLAT, 3=15 IPS, 4=7.5 IEC
    """
    if mode_idx == 2:
        return _flat_saturation(audio, fs)

    # NAB/IEC EQ via scipy (fuera de JIT)
    y_eq = _make_tape_eq(audio, mode_idx, fs)

    return _tape_process_jit(y_eq, mode_idx, fs)


@njit(cache=True)
def _tape_process_jit(audio, mode_idx, fs):
    overallscale = fs / 44100.0
    ips = 7.5 if (mode_idx in (0, 4)) else 15.0
    sqrt_scale = math.sqrt(overallscale)

    # ══════════════════════════════════════════════════════════
    #  CONSTANTES POR VELOCIDAD (IronOxideClassic IPS model)
    # ══════════════════════════════════════════════════════════
    fast_taper = 1.0 + (ips / 15.0) / overallscale
    slow_taper = 1.0 + (2.0 / (ips * ips)) / overallscale

    # ══════════════════════════════════════════════════════════
    #  FLUTTER/WOW (ToTape7/8 — L/R independent sweeps)
    # ══════════════════════════════════════════════════════════
    flut_depth = 0.08 * overallscale * 50.0
    flut_freq = (0.02 * 0.125) / overallscale
    buf = np.zeros(1000)
    gcount = 999
    # L y R tienen sweeps independientes (ToTape7/8)
    sweep_l = math.pi; sweep_r = math.pi * 0.618
    nextmax_l = 0.5; nextmax_r = 0.5

    # ══════════════════════════════════════════════════════════
    #  DUBLY ENCODE/DECODE (ToTape8 — averaging + log comp)
    # ══════════════════════════════════════════════════════════
    dubly_amt_enc = 0.052734
    dubly_amt_dec = 0.052734
    iir_enc_freq = 0.5 / overallscale
    iir_dec_freq = 0.5 / overallscale
    iir_enc_st = 0.0
    iir_dec_st = 0.0
    comp_enc_st = 0.0; avg_enc_st = 0.0
    comp_dec_st = 0.0; avg_dec_st = 0.0

    # ══════════════════════════════════════════════════════════
    #  BIAS GSLEW LADDER (ToTape7 — golden ratio, 10 umbrales)
    # ══════════════════════════════════════════════════════════
    bias = -0.15  # ligero under-bias (mas calido)
    under_bias = max(0.0, (bias ** 4) * 0.25) / overallscale
    over_bias_val = (1.0 - bias) ** 3 / overallscale
    if bias > 0.0: under_bias = 0.0
    if bias < 0.0: over_bias_val = 1.0 / overallscale
    gslew = np.zeros(30)  # 10 grupos de 3 (signal, signal, threshold)
    base = over_bias_val
    for j in range(0, 30, 3):
        gslew[j + 2] = base
        base *= PHI

    # ══════════════════════════════════════════════════════════
    #  MID/SIDE SPLIT + HEAD BUMP V2 (ToTape7/8)
    # ══════════════════════════════════════════════════════════
    iir_mid_freq = ((0.5 * PHI_CONJ) + 0.382) / overallscale
    iir_mid_st = 0.0
    # Sub filter (ToTape7)
    sub_curve = math.sin(0.25 * math.pi)  # G=0.25
    iir_sub_freq = max(0.0, sub_curve * 0.008) / overallscale
    iir_sub_st = 0.0
    # Head bump v2: cubic drive + dual biquad cascade
    hb_drive = 0.025 / overallscale
    hb_mix = 0.125
    hb_state = 0.0
    # Biquad A: freq = (H²*175+25)/fs, Q = 0.618
    hb_freq_a = (0.25 * 175.0 + 25.0) / fs  # H=0.5 → 68.75/fs
    hb_reso = PHI_CONJ
    K_a = math.tan(math.pi * hb_freq_a)
    norm_a = 1.0 / (1.0 + K_a / hb_reso + K_a * K_a)
    hb_a0 = K_a / hb_reso * norm_a
    hb_a1 = 0.0
    hb_a2 = -hb_a0
    hb_b1_a = 2.0 * (K_a * K_a - 1.0) * norm_a
    hb_b2_a = (1.0 - K_a / hb_reso + K_a * K_a) * norm_a
    # Biquad B: freq * 0.9375
    hb_freq_b = hb_freq_a * 0.9375
    K_b = math.tan(math.pi * hb_freq_b)
    norm_b = 1.0 / (1.0 + K_b / hb_reso + K_b * K_b)
    hb_b0 = K_b / hb_reso * norm_b
    hb_b1 = 0.0
    hb_b2 = -hb_b0
    hb_b1_b = 2.0 * (K_b * K_b - 1.0) * norm_b
    hb_b2_b = (1.0 - K_b / hb_reso + K_b * K_b) * norm_b
    # Estados head bump
    hb_z1a = 0.0; hb_z2a = 0.0
    hb_z1b = 0.0; hb_z2b = 0.0

    # ══════════════════════════════════════════════════════════
    #  IRONOXIDE MULTI-TAP FIR (IronOxideClassic — 32 taps)
    # ══════════════════════════════════════════════════════════
    fir_buf = np.zeros(262)  # 131*2
    fir_count = 131
    fast_iir = 0.0; slow_iir = 0.0

    # ══════════════════════════════════════════════════════════
    #  CHROMEOXIDE NOISE INTERPOLATION
    # ══════════════════════════════════════════════════════════
    chrome_intensity = 0.65
    chrome_bias = 0.3 / CHROME_BIAS_CONST
    chrome_noise = chrome_intensity / (1.0 + chrome_bias) * overallscale
    chrome_density = chrome_intensity * 80.0 + 1.0
    s2 = 0.0; s3 = 0.0; s4 = 0.0; s5 = 0.0  # 5-sample buffer

    n = len(audio)
    out = np.zeros_like(audio)

    for i in range(n):
        x = audio[i]

        # ══════════════════════════════════════════════════════
        #  1. FLUTTER/WOW (ToTape7/8 — L independent sweep)
        # ══════════════════════════════════════════════════════
        if flut_depth > 0.0:
            buf[gcount] = x
            offset = flut_depth + flut_depth * math.sin(sweep_l)
            sweep_l += nextmax_l * flut_freq
            if sweep_l > 2.0 * math.pi:
                sweep_l -= 2.0 * math.pi
                r1 = 0.24 + np.random.random() * 0.74
                r2 = 0.24 + np.random.random() * 0.74
                if abs(r1 - math.sin(sweep_r + nextmax_r)) < abs(r2 - math.sin(sweep_r + nextmax_r)):
                    nextmax_l = r1
                else:
                    nextmax_l = r2
            ri = int(gcount + math.floor(offset))
            frac = offset - math.floor(offset)
            r0 = ri % 1000; r1 = (ri + 1) % 1000
            x = buf[r0] * (1.0 - frac) + buf[r1] * frac
            gcount = (gcount - 1) % 1000

        # ══════════════════════════════════════════════════════
        #  2. DUBLY ENCODE (ToTape8 — log compression + averaging)
        # ══════════════════════════════════════════════════════
        if dubly_amt_enc > 0.0:
            iir_enc_st = iir_enc_st * (1.0 - iir_enc_freq) + x * iir_enc_freq
            high_part = (x - iir_enc_st) * 2.848
            high_part += avg_enc_st
            avg_enc_st = (x - iir_enc_st) * 1.152
            if high_part > 1.0: high_part = 1.0
            if high_part < -1.0: high_part = -1.0
            dubly = abs(high_part)
            if dubly > 0.0:
                adjust = math.log(1.0 + 255.0 * dubly) / DUBLY_LOG_DIV
                if adjust > 0.0:
                    dubly /= adjust
                comp_enc_st = comp_enc_st * (1.0 - iir_enc_freq) + dubly * iir_enc_freq
                x += high_part * comp_enc_st * dubly_amt_enc

        # ══════════════════════════════════════════════════════
        #  3. BIAS GSLEW LADDER (ToTape7)
        # ══════════════════════════════════════════════════════
        if abs(bias) > 0.001:
            for j in range(0, 30, 3):
                if under_bias > 0.0:
                    stuck = abs(x - gslew[j] / 0.975) / under_bias
                    if stuck < 1.0:
                        x = x * stuck + (gslew[j] / 0.975) * (1.0 - stuck)
                if (x - gslew[j]) > gslew[j + 2]:
                    x = gslew[j] + gslew[j + 2]
                if -(x - gslew[j]) > gslew[j + 2]:
                    x = gslew[j] - gslew[j + 2]
                gslew[j] = x * 0.975

        # ══════════════════════════════════════════════════════
        #  4. MID/SIDE SPLIT + HIGHS/LOWS (ToTape7/8 core)
        # ══════════════════════════════════════════════════════
        iir_mid_st = iir_mid_st * (1.0 - iir_mid_freq) + x * iir_mid_freq
        highs = x - iir_mid_st
        lows = iir_mid_st
        # Sub filter cleanup
        if iir_sub_freq > 0.0:
            iir_sub_st = iir_sub_st * (1.0 - iir_sub_freq) + lows * iir_sub_freq
            lows -= iir_sub_st
        # Lows: sin() saturation (ToTape7)
        if lows > 1.57079633: lows = 1.57079633
        if lows < -1.57079633: lows = -1.57079633
        lows = math.sin(lows)
        # Highs: 1-cos() thinning (ToTape7)
        thinned = abs(highs) * 1.57079633
        if thinned > 1.57079633: thinned = 1.57079633
        thinned = 1.0 - math.cos(thinned)
        if highs < 0: thinned = -thinned
        highs -= thinned

        # ══════════════════════════════════════════════════════
        #  5. HEAD BUMP V2 (ToTape7/8 — cubic drive + dual biquad)
        # ══════════════════════════════════════════════════════
        hb_sample = 0.0
        if hb_mix > 0.0:
            hb_state += lows * hb_drive
            hb_state -= hb_state * hb_state * hb_state * (0.0618 / sqrt_scale)
            # Biquad A
            biq_a = hb_state * hb_a0 + hb_z1a
            hb_z1a = hb_state * hb_a1 - biq_a * hb_b1_a + hb_z2a
            hb_z2a = hb_state * hb_a2 - biq_a * hb_b2_a
            # Biquad B
            hb_sample = biq_a * hb_b0 + hb_z1b
            hb_z1b = biq_a * hb_b1 - hb_sample * hb_b1_b + hb_z2b
            hb_z2b = biq_a * hb_b2 - hb_sample * hb_b2_b

        x = lows + highs + hb_sample * hb_mix

        # ══════════════════════════════════════════════════════
        #  6. IRONOXIDE MULTI-TAP FIR (IronOxideClassic)
        # ══════════════════════════════════════════════════════
        fir_buf[fir_count + 131] = fir_buf[fir_count] = x
        fast_iir = fast_iir / fast_taper + x
        # 32-tap weighted cascade with prime-number spacing
        cnt = fir_count + 3
        acc = fir_buf[cnt + 127] + fir_buf[cnt + 113] + fir_buf[cnt + 109]
        acc += fir_buf[cnt + 107] + fir_buf[cnt + 103] + fir_buf[cnt + 101]
        acc += fir_buf[cnt + 97] + fir_buf[cnt + 89] + fir_buf[cnt + 83]
        acc *= 0.5
        acc += fir_buf[cnt + 79] + fir_buf[cnt + 73] + fir_buf[cnt + 71]
        acc += fir_buf[cnt + 67] + fir_buf[cnt + 61] + fir_buf[cnt + 59]
        acc += fir_buf[cnt + 53] + fir_buf[cnt + 47] + fir_buf[cnt + 43]
        acc += fir_buf[cnt + 41] + fir_buf[cnt + 37] + fir_buf[cnt + 31]
        acc += fir_buf[cnt + 29]
        acc *= 0.5
        acc += fir_buf[cnt + 23] + fir_buf[cnt + 19] + fir_buf[cnt + 17]
        acc += fir_buf[cnt + 13] + fir_buf[cnt + 11]
        acc *= 0.5
        acc += fir_buf[cnt + 7] + fir_buf[cnt + 5] + fir_buf[cnt + 3]
        acc *= 0.5
        acc += fir_buf[cnt + 2] + fir_buf[cnt + 1]
        slow_iir = slow_iir / slow_taper + acc / 128.0
        fir_count = (fir_count - 1) % 131
        x = fast_iir - slow_iir / slow_taper

        # ══════════════════════════════════════════════════════
        #  7. CHROMEOXIDE NOISE + DENSITY SATURATION
        # ══════════════════════════════════════════════════════
        randy = chrome_bias + np.random.random() * chrome_noise
        if 0.0 <= randy < 1.0: x = x * randy + s2 * (1.0 - randy)
        elif 1.0 <= randy < 2.0: x = s2 * (randy - 1.0) + s3 * (2.0 - randy)
        elif 2.0 <= randy < 3.0: x = s3 * (randy - 2.0) + s4 * (3.0 - randy)
        elif 3.0 <= randy < 4.0: x = s4 * (randy - 3.0) + s5 * (4.0 - randy)
        s5 = s4; s4 = s3; s3 = s2; s2 = x
        # Density sin() saturation
        br = abs(x) * chrome_density
        if br > 1.57079633: br = 1.57079633
        br = math.sin(br)
        if x > 0: x = br / chrome_density
        else: x = -br / chrome_density

        # ══════════════════════════════════════════════════════
        #  8. DUBLY DECODE (ToTape8 — log expansion)
        # ══════════════════════════════════════════════════════
        if dubly_amt_dec > 0.0:
            iir_dec_st = iir_dec_st * (1.0 - iir_dec_freq) + x * iir_dec_freq
            high_part = (x - iir_dec_st) * 2.628
            high_part += avg_dec_st
            avg_dec_st = (x - iir_dec_st) * 1.372
            if high_part > 1.0: high_part = 1.0
            if high_part < -1.0: high_part = -1.0
            dubly = abs(high_part)
            if dubly > 0.0:
                adjust = math.log(1.0 + 255.0 * dubly) / DUBLY_LOG_DIV
                if adjust > 0.0:
                    dubly /= adjust
                comp_dec_st = comp_dec_st * (1.0 - iir_dec_freq) + dubly * iir_dec_freq
                x += high_part * comp_dec_st * dubly_amt_dec

        # ══════════════════════════════════════════════════════
        #  9. MAGNETIC SOFTEN (ToTape6 sin/asin sandwich)
        # ══════════════════════════════════════════════════════
        x = math.sin(max(-1.0, min(1.0, x)))
        if x > 1.0: x = 1.0
        if x < -1.0: x = -1.0
        x = math.asin(max(-0.999, min(0.999, x)))

        out[i] = x

    return out


def _flat_saturation(audio, fs=SR):
    """Modo FLAT: saturacion suave de cinta sin EQ de reproduccion."""
    overallscale = fs / 44100.0
    out = np.zeros_like(audio)
    iir_amount = 0.004 / overallscale
    iir_state = 0.0
    for i in range(len(audio)):
        x = audio[i]
        iir_state = iir_state * (1.0 - iir_amount) + x * iir_amount
        x = x + (x - iir_state) * 0.1
        br = abs(x) * 40.0
        if br > 1.57079633: br = 1.57079633
        br = math.sin(br)
        if x > 0: x = x * 0.7 + (br / 40.0) * 0.3
        else: x = x * 0.7 - (br / 40.0) * 0.3
        out[i] = x
    return out
