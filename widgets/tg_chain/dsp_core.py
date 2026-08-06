# dsp_core.py
# UFULU SUIT v0.4.1 — Infraestructura DSP compartida
# =====================================================================
# Constantes, biquads, fisica del puente de diodos TG1.
# Usado por todos los modulos de la cadena de mastering.
# =====================================================================

import math
import numpy as np
from numba import njit


# ═══════════════════════════════════════════════════════════════
#  CONSTANTES
# ═══════════════════════════════════════════════════════════════
SR = 44100
TWO_PI = 2.0 * np.pi
ETA = 1.0; VT = 25.85e-3; IS_SAT = 1.0e-12
MU_CORE = 4000.0; LAMINACION = 0.5e-3

# ═══════════════════════════════════════════════════════════════
#  CONSTANTES DE FILTRO (Airwindows Baxandall3)
# ═══════════════════════════════════════════════════════════════
Q_BESSEL = 0.57735026919   # Bessel — maximally flat group delay
Q_BUTTER = 0.70710678118   # Butterworth — maximally flat magnitude
PHI = 1.618033988749894848204586          # golden ratio
PHI_CONJ = 0.618033988749894848204586     # golden ratio conjugate


# ═══════════════════════════════════════════════════════════════
#  FISICA DEL PUENTE DE DIODOS TG1
# ═══════════════════════════════════════════════════════════════

@njit(cache=True)
def diode_current(v):
    """Corriente a traves de un diodo de Shockley con leak resistivo."""
    vc = max(-2.0, min(2.0, v))
    fwd = IS_SAT * (math.exp(vc / (ETA * VT)) - 1.0)
    return fwd + vc / 3.5


@njit(cache=True)
def diode_bridge_gain(v_in, v_bias, rs=600.0, rl=10000.0):
    """Ganancia del puente de diodos TG1 dado bias y señal.
    Modela la impedancia no lineal de los 4 diodos en puente.
    """
    vba = abs(v_bias) + 1e-12
    ib = diode_current(vba)
    iss = diode_current(abs(v_in) + 1e-12)
    rb = vba / max(ib, 1e-12)
    rsig = (abs(v_in) + 1e-12) / max(iss, 1e-12)
    rp = 1.0 / (1.0 / max(rb, 1e-6) + 1.0 / max(rsig, 1e-6))
    return max(0.001, min(1.0, rl / (rs + rl + rp * 2.0)))


# ═══════════════════════════════════════════════════════════════
#  FILTROS BIQUAD (RBJ cookbook)
# ═══════════════════════════════════════════════════════════════

def bq_lpf(fc, q_val, fs=SR):
    """Low-pass biquad (RBJ)."""
    w0 = TWO_PI * fc / fs; alpha = np.sin(w0) / (2.0 * q_val); cw = np.cos(w0)
    b0 = (1.0 - cw) * 0.5; b1 = 1.0 - cw; b2 = b0
    a0 = 1.0 + alpha; a1 = -2.0 * cw; a2 = 1.0 - alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


def bq_hpf(fc, q_val, fs=SR):
    """High-pass biquad (RBJ)."""
    w0 = TWO_PI * fc / fs; alpha = np.sin(w0) / (2.0 * q_val); cw = np.cos(w0)
    b0 = (1.0 + cw) * 0.5; b1 = -(1.0 + cw); b2 = b0
    a0 = 1.0 + alpha; a1 = -2.0 * cw; a2 = 1.0 - alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


def bq_peak(fc, gain_db, q_val, fs=SR):
    """Peak/notch biquad (RBJ)."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = TWO_PI * fc / fs; alpha = np.sin(w0) / (2.0 * q_val); cw = np.cos(w0)
    b0 = 1.0 + alpha * a_lin; b1 = -2.0 * cw; b2 = 1.0 - alpha * a_lin
    a0 = 1.0 + alpha / a_lin; a1 = -2.0 * cw; a2 = 1.0 - alpha / a_lin
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


def bq_lowshelf(fc, gain_db, s, fs=SR):
    """Low-shelf biquad (RBJ)."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = TWO_PI * fc / fs
    alpha = np.sin(w0) * 0.5 * np.sqrt((a_lin + 1.0 / a_lin) * (1.0 / s - 1.0) + 2.0)
    cw = np.cos(w0); sq_a = np.sqrt(a_lin)
    b0 = a_lin * ((a_lin + 1.0) - (a_lin - 1.0) * cw + 2.0 * sq_a * alpha)
    b1 = 2.0 * a_lin * ((a_lin - 1.0) - (a_lin + 1.0) * cw)
    b2 = a_lin * ((a_lin + 1.0) - (a_lin - 1.0) * cw - 2.0 * sq_a * alpha)
    a0 = (a_lin + 1.0) + (a_lin - 1.0) * cw + 2.0 * sq_a * alpha
    a1 = -2.0 * ((a_lin - 1.0) + (a_lin + 1.0) * cw)
    a2 = (a_lin + 1.0) + (a_lin - 1.0) * cw - 2.0 * sq_a * alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


def bq_highshelf(fc, gain_db, s, fs=SR):
    """High-shelf biquad (RBJ)."""
    a_lin = 10.0 ** (gain_db / 40.0)
    w0 = TWO_PI * fc / fs
    alpha = np.sin(w0) * 0.5 * np.sqrt((a_lin + 1.0 / a_lin) * (1.0 / s - 1.0) + 2.0)
    cw = np.cos(w0); sq_a = np.sqrt(a_lin)
    b0 = a_lin * ((a_lin + 1.0) + (a_lin - 1.0) * cw + 2.0 * sq_a * alpha)
    b1 = -2.0 * a_lin * ((a_lin - 1.0) + (a_lin + 1.0) * cw)
    b2 = a_lin * ((a_lin + 1.0) + (a_lin - 1.0) * cw - 2.0 * sq_a * alpha)
    a0 = (a_lin + 1.0) - (a_lin - 1.0) * cw + 2.0 * sq_a * alpha
    a1 = 2.0 * ((a_lin - 1.0) - (a_lin + 1.0) * cw)
    a2 = (a_lin + 1.0) - (a_lin - 1.0) * cw - 2.0 * sq_a * alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))
