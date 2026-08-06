# dsp_input.py
# UFULU SUIT v0.4.1 — Etapa INPUT (fusion 6 plugins Console)
# =====================================================================
# Etapa de entrada de consola analogica. Tecnicas extraidas de:
#
#  Console8ChannelIn   → DC blocker distribuido (2 etapas IIR acopladas),
#                        slew soften via segunda derivada + sin()
#  Console8ChannelOut  → sin() gain staging (doble etapa)
#  Console9Channel     → sin() pan law, expm1/log1p golden ratio soft clip,
#                        gain curve asimetrica (sqrt boost, ² cut)
#  Desk4               → Power sag desk coloration, slew sin() softening,
#                        balance last/raw
#  Channel9            → Dielectric absorption HPF (señal-dependiente)
#  PurestConsoleChannel → sin() puro para limpieza
#
# Orden: DC blocker → slew soften → sin() encode → dielectric HPF
#        → golden ratio soft clip → power sag color
# =====================================================================

import math
import numpy as np
from numba import njit

from .dsp_core import SR, PHI, PHI_CONJ


def console_input_stage(audio, drive=0.0, fs=SR):
    """Etapa de entrada de consola — Console8 In/Out + Console9 + Desk4.

    - DC blocker distribuido de 2 etapas (Console8ChannelIn)
    - Slew soften via segunda derivada + sin() (Console8ChannelIn)
    - sin() encode + golden ratio soft clip (Console9Channel)
    - Dielectric absorption opcional (Channel9)
    - Power sag desk coloration (Desk4)

    drive: 0.0 (limpio) a 1.0 (maxima saturacion analogica).
    """
    if drive < 0.01:
        return audio
    return _input_stage_jit(audio, drive, fs)


@njit(cache=True)
def _input_stage_jit(audio, drive, fs):
    overallscale = fs / 44100.0
    n = len(audio)
    out = np.zeros_like(audio)

    # ── Console8ChannelIn: DC blocker distribuido ──
    iir_amount_a = 12.66 / fs * drive
    iir_a = 0.0; iir_b = 0.0

    # ── Console8ChannelIn: slew soften ring buffer ──
    slew_threshold = 0.91416342 * (1.0 - drive * 0.4)
    soft_ring = np.zeros(10)  # soft[0..9]

    # ── Console9Channel: golden ratio soft clip ──
    gc_scale = PHI_CONJ  # 0.618...

    # ── Channel9: dielectric absorption ──
    non_lin = 5.0 - drive * 1.5  # 3.5 a 5.0
    local_iir_amount = (0.004 / overallscale) * drive
    dielectric_state = 0.0

    # ── Desk4: power sag ──
    sag_intensity = 0.06 * drive
    sag_offset = int(pow(drive, 4) * 940.0 + 1.0)
    if sag_offset < 1: sag_offset = 1
    if sag_offset > 200: sag_offset = 200
    sag_buf = np.zeros(500)
    sag_count = 0
    sag_control = 0.0

    # ── Desk4: slew softening ──
    slew_gain = pow(drive, 3) * 40.0 * overallscale
    last_sample = 0.0; last_out_sample = 0.0
    balance_b = 0.15 * drive
    balance_a = 1.0 - balance_b

    for i in range(n):
        x = audio[i]

        # ── 1. Console8ChannelIn: DC blocker distribuido ──
        iir_a = iir_a * (1.0 - iir_amount_a) + x * iir_amount_a
        iir_b_amt = abs(iir_a) + 0.00001
        iir_b = iir_b * (1.0 - iir_b_amt) + iir_a * iir_b_amt
        x -= iir_b * drive

        # ── 2. Console8ChannelIn: slew soften ──
        for j in range(9, 0, -1):
            soft_ring[j] = soft_ring[j - 1]
        soft_ring[0] = x
        sdiff = (soft_ring[0] - soft_ring[4]) - (soft_ring[4] - soft_ring[8])
        if sdiff > slew_threshold:
            x = soft_ring[4] + abs(soft_ring[4]) * math.sin(sdiff - slew_threshold) * (1.0 - slew_threshold)
        elif -sdiff > slew_threshold:
            x = soft_ring[4] - abs(soft_ring[4]) * math.sin(-sdiff - slew_threshold) * (1.0 - slew_threshold)
        if x > 1.57079633: x = 1.57079633
        if x < -1.57079633: x = -1.57079633

        # ── 3. Console8ChannelOut: sin() gain encode ──
        gain_trim = 1.0 + drive * 0.5  # inTrim: 1.0 a 1.5
        x *= gain_trim
        if x > 1.57079633: x = 1.57079633
        if x < -1.57079633: x = -1.57079633
        x = math.sin(x)
        # Second stage (Console8ChannelOut double sin)
        x *= gain_trim
        if x > 1.57079633: x = 1.57079633
        if x < -1.57079633: x = -1.57079633
        x = math.sin(x)

        # ── 4. Channel9: dielectric absorption HPF ──
        if drive > 0.1:
            dielectric_scale = abs(2.0 - ((x + non_lin) / non_lin))
            dielectric_state = (dielectric_state * (1.0 - local_iir_amount * dielectric_scale)
                                + x * local_iir_amount * dielectric_scale)
            x -= dielectric_state * drive * 0.5

        # ── 5. Console9Channel: golden ratio soft clip ──
        x *= gc_scale
        if x > 1.0:
            x = 1.0
        elif x > 0.0:
            x = -math.expm1(math.log1p(-x) * PHI)
        if x < -1.0:
            x = -1.0
        elif x < 0.0:
            x = math.expm1(math.log1p(x) * PHI)

        # ── 6. Desk4: power sag desk coloration ──
        if drive > 0.15:
            sag_count = (sag_count + 1) % 500
            sag_buf[sag_count] = abs(x) * sag_intensity
            sag_control += sag_buf[sag_count] / sag_offset
            sag_control -= sag_buf[(sag_count - sag_offset) % 500] / sag_offset
            sag_control -= 0.000001
            clamp = 1.0
            if sag_control < 0: sag_control = 0.0
            if sag_control > 1:
                clamp -= (sag_control - 1.0)
                sag_control = 1.0
            if clamp < 0.5: clamp = 0.5
            # Thickness-based sin/1-cos
            thickness = ((1.0 - sag_control) * 2.0) - 1.0
            sag_out = abs(thickness)
            br = abs(x)
            if br > 1.57079633: br = 1.57079633
            if thickness > 0:
                br = math.sin(br)
            else:
                br = 1.0 - math.cos(br)
            if x > 0:
                x = x * (1.0 - sag_out) + br * sag_out
            else:
                x = x * (1.0 - sag_out) - br * sag_out
            x *= clamp

            # Desk4: slew sin() softening
            slew = x - last_sample
            last_sample = x
            br_slew = abs(slew * slew_gain)
            if br_slew > 1.57079633: br_slew = 1.0
            else: br_slew = math.sin(br_slew)
            if slew > 0: slew = br_slew / max(slew_gain, 0.0001)
            else: slew = -(br_slew / max(slew_gain, 0.0001))
            x = last_out_sample * balance_a + last_sample * balance_b + slew
            last_out_sample = x

        out[i] = x

    return out
