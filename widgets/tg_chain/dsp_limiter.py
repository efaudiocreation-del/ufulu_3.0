# dsp_limiter.py
# UFULU SUIT v0.4.1 — Etapa LIMITER
# =====================================================================
# Limitador adaptativo fusionando tecnicas de:
#
#  Pressure6    → muComp/muSpd adaptativo, stereo link, sin() wet
#  ButterComp2  → pos/neg split, 4-bank switching, divisor adaptivo
#  VariMu       → squared detection anti-crossover, muAttack sqrt
#  Logical4     → Power sag desk coloration, multi-stage ratio
#  TG1 original → Puente de diodos no lineal, soft clip
#
# Orden de procesamiento:
#   1. Sidechain HPF (opcional)
#   2. VariMu squared detection (anti-crossover)
#   3. Pressure6 muComp adaptativo (stereo-linked)
#   4. ButterComp2 pos/neg split (4-bank)
#   5. Logical4 power sag coloration
#   6. Diode bridge gain
#   7. sin() soft saturation
#   8. Dry/wet mix
# =====================================================================

import math
import numpy as np
from numba import njit

from .dsp_core import SR, TWO_PI, PHI_CONJ
from .dsp_core import diode_bridge_gain


LIMITER_MODES = ["ORIGINAL", "MODERN", "LIMIT"]
RECOVERY_STEPS = [0.1, 0.2, 0.5, 0.8, 1.2, 2.0]


def tg1_limiter(audio, mode_idx, recovery_idx, makeup_db, ratio_pct,
                sc_active, mix_pct, fs=SR):
    """Limitador adaptativo TG1 — fusion Pressure6 + ButterComp2 + VariMu.

    Combina:
    - muComp/muSpd adaptativo con stereo link (Pressure6)
    - Pos/neg split con 4 bancos de smoothing y divisor adaptivo (ButterComp2)
    - Squared detection anti-crossover (VariMu)
    - Power sag desk coloration (Logical4)
    - Puente de diodos TG1 no lineal
    - sin() soft clip

    Retorna (audio_procesado, gr_max_db).
    """
    return _tg1_limiter_jit(audio, mode_idx, recovery_idx, makeup_db,
                            ratio_pct, sc_active, mix_pct, fs)


@njit(cache=True)
def _tg1_limiter_jit(audio, mode_idx, recovery_idx, makeup_db, ratio_pct,
                      sc_active, mix_pct, fs):
    out = np.zeros_like(audio); gr_max = 0.0
    overallscale = fs / 44100.0

    # ── Threshold + muSpd por modo (Pressure6) ──
    if mode_idx == 0:       # ORIGINAL: mas compresion, mas lento
        threshold = 1.0 - (0.7 ** 3)
        adj_spd = 180.0 * overallscale
        compfactor = 0.012 * 0.074
    elif mode_idx == 2:     # LIMIT: apenas comprime, rapido
        threshold = 1.0 - (0.94 ** 3)
        adj_spd = 600.0 * overallscale
        compfactor = 0.012 * 0.0074
    else:                   # MODERN
        threshold = 1.0 - (0.82 ** 3)
        adj_spd = 350.0 * overallscale
        compfactor = 0.012 * 0.037

    rec_s = RECOVERY_STEPS[recovery_idx]
    mu_comp = threshold
    mu_spd = adj_spd * rec_s / 0.5
    makeup_lin = 10.0 ** (makeup_db / 20.0)

    # ── ButterComp2: 4 bancos ──
    cApos = 1.0; cAneg = 1.0; cBpos = 1.0; cBneg = 1.0
    tpos = 1.0; tneg = 1.0
    last_out = 0.0; flip = False

    # ── VariMu squared detection ──
    prev_sample = 0.0

    # ── Logical4 power sag ──
    sag_intensity = 0.015
    sag_offset = int(2.42 * overallscale)
    if sag_offset < 1: sag_offset = 1
    if sag_offset > 200: sag_offset = 200
    sag_buf = np.zeros(500)
    sag_count = 0
    sag_control = 0.0
    power_sag_const = 0.0033

    # ── Sidechain ──
    sc_prev = 0.0
    sc_coeff = math.exp(-TWO_PI * 80.0 / fs) if sc_active else 0.0

    n = len(audio)

    for i in range(n):
        x = audio[i]

        # ── 1. Sidechain HPF ──
        if sc_active:
            sc_hpf = x - sc_prev
            sc_prev += sc_coeff * sc_hpf
            sc_val = abs(sc_hpf)
        else:
            sc_val = abs(x)

        # ── 2. VariMu squared detection (anti-crossover) ──
        if abs(x) > abs(prev_sample):
            squared = prev_sample * prev_sample
        else:
            squared = x * x
        prev_sample = x

        # ── 3. Pressure6 muComp adaptativo ──
        input_abs = sc_val * (mu_comp / threshold)

        if input_abs > threshold:
            mu_comp *= mu_spd
            if threshold / max(input_abs, 1e-12) < threshold:
                mu_comp += threshold * max(input_abs, 1e-12)
            else:
                mu_comp -= threshold / max(input_abs, 1e-12)
            mu_comp /= mu_spd
        else:
            mu_comp *= (mu_spd * mu_spd)
            mu_comp += ((1.1 + threshold) - max(input_abs, 1e-12))
            mu_comp /= (mu_spd * mu_spd)

        mu_comp = max(min(mu_comp, 1.0), threshold)
        mu_spd = max(min(
            ((mu_spd * (mu_spd - 1.0)) + input_abs * adj_spd) / mu_spd,
            adj_spd * 2.0), adj_spd)

        # Apply muComp^2 (double compression for stereo field)
        x_comp = x * (mu_comp * mu_comp)

        # ── 4. ButterComp2 pos/neg split ──
        divisor = compfactor / (1.0 + abs(last_out))
        divisor /= overallscale
        remainder = divisor
        divisor = 1.0 - divisor

        # Positive half (0 to 2, squared)
        input_pos = x_comp + 1.0
        if input_pos < 0.0: input_pos = 0.0
        output_pos = input_pos / 2.0
        if output_pos > 1.0: output_pos = 1.0
        input_pos *= input_pos
        tpos = tpos * divisor + input_pos * remainder
        calc_pos = pow(1.0 / max(tpos, 1e-12), 2)

        # Negative half (0 to 2, squared)
        input_neg = (-x_comp) + 1.0
        if input_neg < 0.0: input_neg = 0.0
        output_neg = input_neg / 2.0
        if output_neg > 1.0: output_neg = 1.0
        input_neg *= input_neg
        tneg = tneg * divisor + input_neg * remainder
        calc_neg = pow(1.0 / max(tneg, 1e-12), 2)

        # 4-bank update
        if x_comp > 0:
            if flip: cApos = cApos * divisor + calc_pos * remainder
            else: cBpos = cBpos * divisor + calc_pos * remainder
        else:
            if flip: cAneg = cAneg * divisor + calc_neg * remainder
            else: cBneg = cBneg * divisor + calc_neg * remainder

        flip = not flip

        # Combine pos/neg
        if flip:
            total_mult = (cApos * output_pos + cAneg * output_neg)
        else:
            total_mult = (cBpos * output_pos + cBneg * output_neg)

        # ── 5. Logical4 power sag ──
        sag_count = (sag_count + 1) % 500
        sag_buf[sag_count] = abs(x_comp) * (
            sag_intensity - (total_mult * power_sag_const))
        sag_control += sag_buf[sag_count] / sag_offset
        sag_control -= sag_buf[(sag_count - sag_offset) % 500] / sag_offset
        sag_control -= 0.000001
        clamp = 1.0
        if sag_control < 0: sag_control = 0.0
        if sag_control > 1:
            clamp -= (sag_control - 1.0)
            sag_control = 1.0
        if clamp < 0.5: clamp = 0.5
        # Apply power sag coloring
        thickness = ((1.0 - sag_control) * 2.0) - 1.0
        sag_out = abs(thickness)
        br = abs(x_comp)
        if br > 1.57079633: br = 1.57079633
        if thickness > 0:
            br = math.sin(br)
        else:
            br = 1.0 - math.cos(br)
        if x_comp > 0:
            x_sag = x_comp * (1.0 - sag_out) + br * sag_out
        else:
            x_sag = x_comp * (1.0 - sag_out) - br * sag_out
        if clamp != 1.0: x_sag *= clamp

        # ── 6. Diode bridge gain ──
        gr_db = 20.0 * math.log10(max(mu_comp, 1e-12))
        g = diode_bridge_gain(x_sag, max(gr_db * 0.04, 1e-9))
        wet_val = x_sag * g * total_mult * makeup_lin

        # ── 7. sin() soft saturation ──
        wet_val = math.sin(max(-math.pi / 2, min(math.pi / 2, wet_val * PHI_CONJ * 2.0))) / PHI_CONJ

        # ── 8. Dry/wet mix ──
        wet_amt = min(mix_pct / 100.0, 0.9)
        out[i] = x * (1.0 - wet_amt * 1.1) + wet_val * wet_amt
        last_out = out[i]
        gr_max = max(gr_max, abs(gr_db))

    return out, gr_max

