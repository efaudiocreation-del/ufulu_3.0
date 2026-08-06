# dsp_output.py
# UFULU SUIT v0.4.1 — Etapa OUTPUT (fusion 5 plugins Console)
# =====================================================================
# Etapa de salida de consola analogica. Tecnicas extraidas de:
#
#  Console8BussIn    → asin() decode (cierra par sin/asin),
#                      slew soften con umbral 0.56852180 (mas apretado)
#  Console8BussOut   → sin() gain staging, ClipOnly2 smart clipping
#                      con buffer de latencia y momentum
#  ZOutputStage      → Opamp DC blocker, dual LPF 15.5kHz Q=0.935,
#                      5th-order polynomial soft clip
#  Console9Channel   → expm1/log1p golden ratio soft clip
#  Desk4             → Slew sin() softening + balance last/raw
#
# Orden: asin() decode → slew soften (bus) → opamp DC blocker
#        → dual LPF → 5th-order poly → sin() encode
#        → golden ratio soft clip → ClipOnly2
# =====================================================================

import math
import numpy as np
from numba import njit

from .dsp_core import SR, PHI, PHI_CONJ


def output_stage(audio, drive=0.0, fs=SR):
    """Etapa de salida de consola — Console8Buss + ZOutputStage + ClipOnly2.

    - asin() decode (Console8BussIn, cierra sin/asin del input)
    - Slew soften bus (umbral 0.56852180, mas apretado que canal)
    - Opamp DC blocker (ZOutputStage: iirAmount=0.00069/scale)
    - Dual LPF 15.5kHz Q=0.935 (ZOutputStage, 2 etapas identicas)
    - 5th-order polynomial soft clip (ZOutputStage: x-x⁵·0.1768)
    - sin() gain encode (Console8BussOut)
    - Golden ratio soft clip (Console9Channel)
    - ClipOnly2 smart clipping con momentum (Console8BussOut)

    drive: 0.0 (limpio) a 1.0 (maximo character analogico).
    """
    if drive < 0.05:
        return audio
    return _output_stage_jit(audio, drive, fs)


@njit(cache=True)
def _output_stage_jit(audio, drive, fs):
    overallscale = fs / 44100.0
    n = len(audio)
    out = np.zeros_like(audio)

    # ── Console8BussIn: slew soften bus (tighter threshold) ──
    slew_threshold_bus = 0.56852180 * (1.0 - drive * 0.3)
    soft_ring = np.zeros(10)

    # ── ZOutputStage: opamp DC blocker ──
    iir_dc = 0.00069 / overallscale * drive
    iir_dc_st = 0.0

    # ── ZOutputStage: dual LPF 15.5kHz Q=0.935 ──
    lpf_freq = 15500.0 / fs
    lpf_q = 0.935
    K_lpf = math.tan(math.pi * lpf_freq)
    norm_lpf = 1.0 / (1.0 + K_lpf / lpf_q + K_lpf * K_lpf)
    lpf_a0 = K_lpf * K_lpf * norm_lpf
    lpf_a1 = 2.0 * lpf_a0
    lpf_a2 = lpf_a0
    lpf_b1 = 2.0 * (K_lpf * K_lpf - 1.0) * norm_lpf
    lpf_b2 = (1.0 - K_lpf / lpf_q + K_lpf * K_lpf) * norm_lpf
    # Estados para las 2 etapas LPF (Direct Form I)
    lpf1_z1 = 0.0; lpf1_z2 = 0.0; lpf1_z3 = 0.0; lpf1_z4 = 0.0
    lpf2_z1 = 0.0; lpf2_z2 = 0.0; lpf2_z3 = 0.0; lpf2_z4 = 0.0

    # ── 5th-order poly (ZOutputStage) ──
    poly_amt = 0.1768 * drive

    # ── Console9Channel: golden ratio soft clip ──
    gc_scale = PHI_CONJ

    # ── ClipOnly2 (Console8BussOut) ──
    was_pos_clip = False; was_neg_clip = False
    last_clip = 0.0
    spacing = int(max(1.0, math.floor(overallscale)))
    if spacing > 16: spacing = 16
    clip_buf = np.zeros(spacing + 1)
    clip_idx = spacing

    # ── Output gain trim (Console8BussOut) ──
    in_trim = 1.0 + drive * 0.3  # 1.0 a 1.3

    for i in range(n):
        x = audio[i]

        # ── 1. Console8BussIn: asin() decode ──
        if x > 1.0: x = 1.0
        if x < -1.0: x = -1.0
        x = math.asin(x)

        # ── 2. Console8BussIn: slew soften bus ──
        for j in range(9, 0, -1):
            soft_ring[j] = soft_ring[j - 1]
        soft_ring[0] = x
        sdiff = (soft_ring[0] - soft_ring[4]) - (soft_ring[4] - soft_ring[8])
        if sdiff > slew_threshold_bus:
            x = soft_ring[4] + abs(soft_ring[4]) * math.sin(sdiff - slew_threshold_bus) * (1.0 - slew_threshold_bus)
        elif -sdiff > slew_threshold_bus:
            x = soft_ring[4] - abs(soft_ring[4]) * math.sin(-sdiff - slew_threshold_bus) * (1.0 - slew_threshold_bus)
        if x > 1.57079633: x = 1.57079633
        if x < -1.57079633: x = -1.57079633

        # ── 3. ZOutputStage: opamp DC blocker ──
        if abs(iir_dc_st) < 1.18e-37: iir_dc_st = 0.0
        iir_dc_st = iir_dc_st * (1.0 - iir_dc) + x * iir_dc
        x -= iir_dc_st * drive

        # ── 4. ZOutputStage: dual LPF 15.5kHz Q=0.935 ──
        # Stage 1
        lpf1_out = lpf_a0 * x + lpf_a1 * lpf1_z1 + lpf_a2 * lpf1_z2 - lpf_b1 * lpf1_z3 - lpf_b2 * lpf1_z4
        lpf1_z2 = lpf1_z1; lpf1_z1 = x
        lpf1_z4 = lpf1_z3; lpf1_z3 = lpf1_out
        x = lpf1_out
        # Stage 2
        lpf2_out = lpf_a0 * x + lpf_a1 * lpf2_z1 + lpf_a2 * lpf2_z2 - lpf_b1 * lpf2_z3 - lpf_b2 * lpf2_z4
        lpf2_z2 = lpf2_z1; lpf2_z1 = x
        lpf2_z4 = lpf2_z3; lpf2_z3 = lpf2_out
        x = lpf2_out

        # ── 5. ZOutputStage: 5th-order polynomial ──
        x_clip = max(-1.0, min(1.0, x))
        x = x_clip - (x_clip ** 5) * poly_amt

        # ── 6. Console8BussOut: sin() gain encode ──
        x *= in_trim
        if x > 1.57079633: x = 1.57079633
        if x < -1.57079633: x = -1.57079633
        x = math.sin(x)

        # ── 7. Console9Channel: golden ratio soft clip ──
        x *= gc_scale
        if x > 1.0:
            x = 1.0
        elif x > 0.0:
            x = -math.expm1(math.log1p(-x) * PHI)
        if x < -1.0:
            x = -1.0
        elif x < 0.0:
            x = math.expm1(math.log1p(x) * PHI)

        # ── 8. Console8BussOut: ClipOnly2 ──
        if x > 4.0: x = 4.0
        if x < -4.0: x = -4.0
        if was_pos_clip:
            if x < last_clip: last_clip = 0.7058208 + x * 0.2609148
            else: last_clip = 0.2491717 + last_clip * 0.7390851
        was_pos_clip = False
        if x > 0.9549925859:
            was_pos_clip = True
            x = 0.7058208 + last_clip * 0.2609148
        if was_neg_clip:
            if x > last_clip: last_clip = -0.7058208 + x * 0.2609148
            else: last_clip = -0.2491717 + last_clip * 0.7390851
        was_neg_clip = False
        if x < -0.9549925859:
            was_neg_clip = True
            x = -0.7058208 + last_clip * 0.2609148
        # Latency buffer
        clip_buf[clip_idx] = x
        x = last_clip
        for j in range(spacing, 0, -1):
            clip_buf[j - 1] = clip_buf[j]
        last_clip = clip_buf[0]

        out[i] = x

    return out
