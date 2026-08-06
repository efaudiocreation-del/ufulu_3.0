# audio_engine.py
# MOTOR DE INTELIGENCIA FORENSE UFULU: v33.7 - REJILLA FIEL AL KICK + CONFIDENCE + SEGMENTACIÓN
# PROTOCOLO DE RIGOR: PROHIBIDO RESUMIR - FILTROS ANALÓGICOS PROPIOS

import os
import numpy as np
import librosa
import json
from scipy.signal import butter, lfilter, find_peaks
from PyQt6.QtCore import QThread, pyqtSignal
import core.tag_manager as tag_manager
from scipy import signal as scipy_signal
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from core.genre_definitions import obtener_umbrales_funcion

# === ENERGÍA 1-10 (DÍA 1-5 / NOCHE 6-10) v33.5 ===
def calcular_energia_1_10(rms_v, bpm, densidad_pct, centroide_hz):
    """Score 1-10: combinación ponderada de RMS, BPM, densidad y brillo."""
    try:
        rms_score = min(1.0, float(np.mean(rms_v)) / 0.5) if rms_v else 0
        bpm_score = max(0, min(1.0, (float(bpm) - 100) / 50))
        dens_score = float(densidad_pct)
        cent_score = max(0, min(1.0, (float(centroide_hz) - 1500) / 4000))
        weighted = (0.30 * rms_score + 0.25 * bpm_score
                    + 0.25 * dens_score + 0.20 * cent_score)
        return max(1, min(10, int(round(weighted * 10))))
    except Exception:
        return 5


def calcular_estabilidad_ritmica(beat_v, ventana_picos=8):
    """Coeficiente de variación entre intervalos de pico (1.0=estable, 0=caótico)."""
    if not beat_v or len(beat_v) < 4:
        return 0.5
    try:
        idx_picos = [i for i, b in enumerate(beat_v) if b]
        if len(idx_picos) < 4:
            return 0.5
        intervalos = np.diff(idx_picos[:ventana_picos * 2])
        if len(intervalos) == 0:
            return 0.5
        media = np.mean(intervalos)
        std = np.std(intervalos)
        if media <= 0:
            return 0.5
        cv = std / media
        return max(0.0, min(1.0, 1.0 - cv))
    except Exception:
        return 0.5


class EngineUfulu(QThread):
    """Hilo de procesado forense v33.7 - MULTIHILO (4 workers por defecto)."""
    progreso = pyqtSignal(int)
    finished = pyqtSignal()
    error_archivo = pyqtSignal(str, str)  # (ruta, nombre)
    # list: [Título, BPM_Tag, Función, Luz, Estilo, Ruta, Energía, Key, Confidence]
    # dict: {"onda":[], "rms":[], "beat":[], "feat_excitacion":[]}
    # str:  "BPM_UFULU"
    resultado = pyqtSignal(list, dict, str)

    def __init__(self, archivos, pt_a=None, pt_b=None, pt_c=None, num_workers=4, ventana_sondeo=20, resolucion_adn=3000):
        super().__init__()
        self.archivos = archivos
        self.sondas_manuales = [pt_a, pt_b, pt_c]
        self._detener = False
        self.num_workers = num_workers
        self.ventana_sondeo = ventana_sondeo
        self.resolucion_adn = resolucion_adn

    def aplicar_filtro_ufulu(self, data, tipo, freq, sr):
        nyq = 0.5 * sr
        if freq >= nyq:
            freq = nyq - 100
        normal_cutoff = freq / nyq
        b, a = butter(2, normal_cutoff, btype=tipo, analog=False)  # type: ignore
        return lfilter(b, a, data)

    def analizar_sondeo(self, y, sr):
        """
        v33.7 - REJILLA FIEL AL KICK + CONFIDENCE
        Devuelve (bpm, confidence_pct).
          - El kick manda. Los hats SOLO rellenan huecos.
          - confidence: 0-100 (kicks_reales / slots_totales).
        """
        print(f"[ENGINE]       sondeo: filtrando...", flush=True)
        banda_baja = self.aplicar_filtro_ufulu(y, 'low', 150, sr)
        banda_alta = self.aplicar_filtro_ufulu(y, 'high', 5000, sr)
        env_baja = np.abs(banda_baja)
        env_alta = np.abs(banda_alta)
        distancia_minima = int(sr * 0.3)
        print(f"[ENGINE]       sondeo: find_peaks baja (len={len(env_baja)})...", flush=True)

        umbral_baja = np.max(env_baja) * 0.20 if np.max(env_baja) > 0 else 0.1
        picos_bombo, _ = find_peaks(env_baja, distance=distancia_minima, prominence=umbral_baja)
        print(f"[ENGINE]       sondeo: picos_bombo={len(picos_bombo)}", flush=True)
        if len(picos_bombo) < 3:
            return 0.0, 0

        intervalos_kick = np.diff(picos_bombo)
        intervalo_grid = float(np.median(intervalos_kick))
        if intervalo_grid <= 0:
            return 0.0, 0

        umbral_alta = np.max(env_alta) * 0.25 if np.max(env_alta) > 0 else 0.1
        print(f"[ENGINE]       sondeo: find_peaks alta...", flush=True)
        picos_brillo, _ = find_peaks(env_alta, distance=distancia_minima, prominence=umbral_alta)
        print(f"[ENGINE]       sondeo: picos_brillo={len(picos_brillo)}", flush=True)

        margen_grid = intervalo_grid * 0.20
        puntos_validados = list(picos_bombo)
        slots_esperados_total = 0
        slots_rellenos_hat = 0

        print(f"[ENGINE]       sondeo: rellenando huecos ({len(picos_bombo)-1} gaps)...", flush=True)
        for i in range(len(picos_bombo) - 1):
            gap = picos_bombo[i + 1] - picos_bombo[i]
            n_slots = int(round(gap / intervalo_grid))
            if n_slots >= 2:
                slots_esperados_total += (n_slots - 1)
                for k in range(1, n_slots):
                    pos_esperada = picos_bombo[i] + k * intervalo_grid
                    candidatos = [h for h in picos_brillo if abs(h - pos_esperada) < margen_grid]
                    if candidatos:
                        mejor = min(candidatos, key=lambda h: abs(h - pos_esperada))
                        puntos_validados.append(int(mejor))
                        slots_rellenos_hat += 1

        puntos_validados = sorted(set(puntos_validados))
        print(f"[ENGINE]       sondeo: total_validados={len(puntos_validados)}", flush=True)
        if len(puntos_validados) < 2:
            return 0.0, 0

        intervalos_segundos = np.diff(puntos_validados) / sr
        bpm_ventana = 60.0 / np.median(intervalos_segundos)
        if bpm_ventana < 40 or bpm_ventana > 220:
            return 0.0, 0

        kicks_reales = len(picos_bombo)
        slots_total = kicks_reales + slots_esperados_total
        confidence = int(round(100 * kicks_reales / slots_total)) if slots_total > 0 else 100
        confidence = max(0, min(100, confidence))
        print(f"[ENGINE]       sondeo: bpm={bpm_ventana:.1f} conf={confidence}%", flush=True)
        return bpm_ventana, confidence
    
    def determinar_funcion_densidad(self, rms_v, beat_v):
        promedio_presion = np.mean(rms_v) if len(rms_v) > 0 else 0.0
        promedio_densidad = np.mean(beat_v) if len(beat_v) > 0 else 0.0
        umbral_presion = 0.12
        umbral_densidad = 0.15
        if promedio_presion < umbral_presion:
            return "1. OPEN" if promedio_densidad < umbral_densidad else "2. HOLD"
        else:
            return "3. SHIFT" if promedio_densidad < umbral_densidad else "4. PEAK"

    def determinar_luz_espectral(self, y_ventanas, sr_sondeo):
        """
        Calcula luz espectral a partir de las 3 ventanas de 20s ya cargadas.
        y_ventanas: lista de segmentos [y_v1, y_v2, y_v3]
        Devuelve (luz, centroide_hz).
        """
        try:
            if not y_ventanas:
                return ("NOCHE", 0.0)
            # Usar la ventana central (índice 1) o la primera disponible
            idx = 1 if len(y_ventanas) > 1 else 0
            y_muestra = y_ventanas[idx]
            if len(y_muestra) == 0:
                return ("NOCHE", 0.0)
            centroide = np.mean(librosa.feature.spectral_centroid(y=y_muestra, sr=sr_sondeo))
            return ("DÍA" if centroide > 2200 else "NOCHE", float(centroide))
        except Exception:
            return ("NOCHE", 0.0)

    def calcular_key_camelot(self, y_ventanas, sr_sondeo):
        """
        Calcula Camelot Key a partir de las 3 ventanas de 20s ya cargadas.
        y_ventanas: lista de segmentos [y_v1, y_v2, y_v3]
        Devuelve string '5A'/'8B' o '-'.
        """
        try:
            if not y_ventanas:
                return "-"
            idx = 1 if len(y_ventanas) > 1 else 0
            y_k = y_ventanas[idx]
            if len(y_k) == 0:
                return "-"
            chroma = librosa.feature.chroma_stft(y=y_k, sr=sr_sondeo)
            chroma_mean = np.mean(chroma, axis=1)
            mayor = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
            menor = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
            mejor_score, mejor_idx, mejor_modo = -1, 0, 'M'
            for i in range(12):
                rolled_M = np.roll(mayor, i)
                rolled_m = np.roll(menor, i)
                sM = np.corrcoef(chroma_mean, rolled_M)[0, 1]
                sm = np.corrcoef(chroma_mean, rolled_m)[0, 1]
                if sM > mejor_score:
                    mejor_score, mejor_idx, mejor_modo = sM, i, 'M'
                if sm > mejor_score:
                    mejor_score, mejor_idx, mejor_modo = sm, i, 'm'
            mapa_camelot_M = {0:'8B', 1:'3B', 2:'10B', 3:'5B', 4:'12B', 5:'7B',
                              6:'2B', 7:'9B', 8:'4B', 9:'11B', 10:'6B', 11:'1B'}
            mapa_camelot_m = {0:'5A', 1:'12A', 2:'7A', 3:'2A', 4:'9A', 5:'4A',
                              6:'11A', 7:'6A', 8:'1A', 9:'8A', 10:'3A', 11:'10A'}
            return mapa_camelot_M[mejor_idx] if mejor_modo == 'M' else mapa_camelot_m[mejor_idx]
        except Exception:
            return "-"

    def run(self):
        try:
            print(f"[ENGINE] HILO MULTIHILO INICIADO con {len(self.archivos)} archivos ({self.num_workers} workers)", flush=True)
            total = len(self.archivos)
            if total == 0:
                return

            lock = threading.Lock()
            count = [0]
            self._detener = False

            def procesar_archivo(ruta, indice):
                try:
                    if self._detener:
                        print(f"[ENGINE]    DETENIDO POR USUARIO", flush=True)
                        return
                    print(f"[ENGINE] -> ({indice+1}/{total}) {os.path.basename(ruta)}", flush=True)
                    if not os.path.exists(ruta):
                        print(f"[ENGINE]    NO EXISTE, salto", flush=True)
                        return

                    print(f"[ENGINE]    1/5 leyendo duración…", flush=True)
                    dur_total = librosa.get_duration(path=ruta)
                    print(f"[ENGINE]    duración={dur_total:.1f}s", flush=True)

                    print(f"[ENGINE]    2/5 leyendo tags...", flush=True)
                    resultado_tags = tag_manager.leer_tags_completos(ruta)
                    if not resultado_tags or not isinstance(resultado_tags, (list, tuple)):
                        resultado_tags = []
                    if len(resultado_tags) >= 6:
                        t_bpm, t_titulo, t_artista, t_cues, t_genero, t_codigo_uf = resultado_tags
                    elif len(resultado_tags) >= 5:
                        t_bpm, t_titulo, t_artista, t_cues, t_genero = resultado_tags
                        t_codigo_uf = ""
                    else:
                        t_bpm = t_titulo = t_artista = t_cues = t_genero = ""
                        t_codigo_uf = ""
                    print(f"[ENGINE]    tags OK: bpm={t_bpm}, titulo={t_titulo}", flush=True)
                    bpm_referencia = float(t_bpm) if (t_bpm and t_bpm != "0") else 120.0
                    nombre_mostrable = t_titulo if (t_titulo and t_titulo.strip()) else os.path.basename(ruta)
                    genero_mostrable = t_genero if (t_genero and t_genero.strip()) else "GENERO DESCONOCIDO"

                    # Puntos de anclaje
                    p_manuales = [p for p in self.sondas_manuales if p is not None]
                    segundos_ventana = self.ventana_sondeo
                    if p_manuales:
                        puntos_anclaje = p_manuales
                    else:
                        puntos_anclaje = [60.0, dur_total / 2.0, max(0.0, dur_total - 60.0)]

                    # Cargar audio completo (con soundfile o librosa)
                    print(f"[ENGINE]    3/5 cargando audio…", flush=True)
                    try:
                        import soundfile as sf
                        y_all, sr_sondeo = sf.read(ruta, dtype='float32')
                        if len(y_all.shape) > 1:
                            y_all = y_all.mean(axis=1)
                        print(f"[ENGINE]    soundfile OK  sr={sr_sondeo}  muestras={len(y_all)}", flush=True)
                    except Exception as e:
                        print(f"[ENGINE]    soundfile FAIL: {e} -> librosa", flush=True)
                        try:
                            y_all, sr_sondeo = librosa.load(ruta, sr=None, mono=True)
                            y_all = np.asarray(y_all, dtype=np.float32)
                            print(f"[ENGINE]    librosa OK  sr={sr_sondeo}  muestras={len(y_all)}", flush=True)
                        except Exception as e2:
                            print(f"[ENGINE]    librosa FAIL: {e2} -> salto", flush=True)
                            self.resultado.emit(
                                [os.path.basename(ruta), "0", "ERROR", "NOCHE", "UNK", ruta, 5, "-", 0],
                                {"onda":[], "rms":[], "beat":[], "feat_excitacion":[]}, "0")
                            with lock:
                                count[0] += 1
                                self.progreso.emit(count[0])
                            return

                    # SONDEO TRIPLE
                    print(f"[ENGINE]    4/5 sondeo triple…", flush=True)
                    resultados_sondas = []
                    resultados_confidence = []
                    ventanas_20s = []
                    for pt in puntos_anclaje:
                        if pt < dur_total:
                            n_s = int(segundos_ventana * sr_sondeo)
                            offset_s = max(0, int(min(pt, dur_total - segundos_ventana) * sr_sondeo))
                            offset_s = min(offset_s, len(y_all) - n_s - 1)
                            if offset_s < 0 or offset_s + n_s > len(y_all):
                                continue
                            y_v = y_all[offset_s:offset_s + n_s]
                            if len(y_v) == 0:
                                continue
                            ventanas_20s.append(y_v)
                            b, cnf = self.analizar_sondeo(y_v, sr_sondeo)
                            if b > 0:
                                resultados_sondas.append(b)
                                resultados_confidence.append(cnf)

                    # Resolucion por votos
                    if len(resultados_sondas) == 3:
                        r1, r2, r3 = resultados_sondas
                        if abs(r1 - r2) < 0.5 and abs(r2 - r3) < 0.5:
                            bpm_final = (r1 + r2 + r3) / 3
                        elif abs(r1 - r2) < 0.5:
                            bpm_final = (r1 + r2) / 2
                        elif abs(r1 - r3) < 0.5:
                            bpm_final = (r1 + r3) / 2
                        elif abs(r2 - r3) < 0.5:
                            bpm_final = (r2 + r3) / 2
                        else:
                            bpm_final = min(resultados_sondas, key=lambda x: abs(x - bpm_referencia))
                    elif len(resultados_sondas) == 2:
                        r1, r2 = resultados_sondas
                        if abs(r1 - r2) < 0.5:
                            bpm_final = (r1 + r2) / 2
                        else:
                            bpm_final = min(resultados_sondas, key=lambda x: abs(x - bpm_referencia))
                    elif len(resultados_sondas) == 1:
                        bpm_final = resultados_sondas[0]
                    else:
                        bpm_final = bpm_referencia

                    bpm_ufulu_str = str(int(round(bpm_final)))
                    confidence_final = int(np.median(resultados_confidence)) if resultados_confidence else 0

                                        # ADN VISUAL
                    print(f"[ENGINE]    5/5 ADN visual + 512 features…", flush=True)
                    # Submuestreo directo: evitar FFT costosa de scipy.signal.resample
                    ratio_sub = max(1, int(sr_sondeo / 4000))
                    y_draw = np.asarray(y_all[::ratio_sub], dtype=np.float32)

                    pts_objetivo = self.resolucion_adn
                    chunks_raw = np.array_split(y_draw, pts_objetivo)
                    onda_v = [float(np.max(np.abs(c))) for c in chunks_raw]
                    rms_raw = [float(np.sqrt(np.mean(c**2))) for c in chunks_raw]
                    ventana_suave = np.ones(7) / 7
                    rms_suave = np.convolve(rms_raw, ventana_suave, mode='same')
                    max_ener = np.max(rms_suave) if np.max(rms_suave) > 0 else 1.0
                    rms_v = [min(1.0, float(v / max_ener) * 1.2) for v in rms_suave]
                    umbral_ritmo = np.mean(onda_v) * 1.3
                    beat_v = [1 if v > umbral_ritmo else 0 for v in onda_v]
                    onda_v = [v if np.isfinite(v) else 0.0 for v in onda_v]
                    rms_v = [v if np.isfinite(v) else 0.0 for v in rms_v]

                    funcion_final = "-"
                    luz_final, centroide_hz = self.determinar_luz_espectral(ventanas_20s, sr_sondeo)
                    key_camelot = self.calcular_key_camelot(ventanas_20s, sr_sondeo)

                    densidad_pct = sum(beat_v) / len(beat_v) if beat_v else 0
                    energia_final = calcular_energia_1_10(rms_v, bpm_final, densidad_pct, centroide_hz)
                    if energia_final <= 5:
                        luz_final = "DÍA"
                    else:
                        luz_final = "NOCHE"

                    # EXTRAER FEATURES 512
                    print(f"[ENGINE]    5/5 ADN visual + 512 features… (extrayendo features)", flush=True)
                    try:
                        yy = y_all
                        max_s = sr_sondeo * 30
                        if len(yy) > max_s:
                            yy = yy[:max_s]

                        mfcc = librosa.feature.mfcc(y=yy, sr=sr_sondeo, n_mfcc=40, n_fft=2048, hop_length=512)
                        mfcc_mn = np.mean(mfcc, axis=1)
                        mfcc_sd = np.std(mfcc, axis=1)
                        mfcc_mi = np.min(mfcc, axis=1)
                        mfcc_mx = np.max(mfcc, axis=1)
                        mfcc_d = librosa.feature.delta(mfcc)
                        mfcc_d2 = librosa.feature.delta(mfcc, order=2)
                        d_mn = np.mean(mfcc_d, axis=1)
                        d_sd = np.std(mfcc_d, axis=1)
                        d2_mn = np.mean(mfcc_d2, axis=1)
                        d2_sd = np.std(mfcc_d2, axis=1)
                        chroma = librosa.feature.chroma_stft(y=yy, sr=sr_sondeo, n_chroma=12)
                        ch_mn = np.mean(chroma, axis=1)
                        ch_sd = np.std(chroma, axis=1)
                        cont = librosa.feature.spectral_contrast(y=yy, sr=sr_sondeo, n_bands=6)
                        ct_mn = np.mean(cont, axis=1)
                        ct_sd = np.std(cont, axis=1)
                        ct_mi = np.min(cont, axis=1)
                        ct_mx = np.max(cont, axis=1)
                        ton = librosa.feature.tonnetz(y=yy, sr=sr_sondeo)
                        tn_mn = np.mean(ton, axis=1)
                        tn_sd = np.std(ton, axis=1)
                        poly = librosa.feature.poly_features(y=yy, sr=sr_sondeo, order=2)
                        pl_mn = np.mean(poly, axis=1)
                        pl_sd = np.std(poly, axis=1)
                        sc = librosa.feature.spectral_centroid(y=yy, sr=sr_sondeo)[0]
                        sb = librosa.feature.spectral_bandwidth(y=yy, sr=sr_sondeo)[0]
                        sr2 = librosa.feature.spectral_rolloff(y=yy, sr=sr_sondeo)[0]
                        zcr = librosa.feature.zero_crossing_rate(yy)[0]
                        rms_lib = librosa.feature.rms(y=yy)[0]
                        # Usar bpm_final del sondeo triple; evitar beat_track (muy pesado)
                        tempo = float(bpm_final)
                        onset_env = librosa.onset.onset_strength(y=yy, sr=sr_sondeo)
                        pulse = librosa.beat.plp(y=yy, sr=sr_sondeo)
                        # Beat regularity aproximada desde los picos del sondeo
                        if resultados_sondas:
                            br = min(1.0, (1.0 - np.std(resultados_sondas) / (np.mean(resultados_sondas) + 0.001)) * (confidence_final / 100.0))
                            nb = int(len(resultados_sondas) * 3)
                        else:
                            br, nb = 0.0, 0
                        feat = np.concatenate([
                            mfcc_mn, mfcc_sd, mfcc_mi, mfcc_mx,
                            d_mn, d_sd, d2_mn, d2_sd,
                            ch_mn, ch_sd, ct_mn, ct_sd, ct_mi, ct_mx,
                            tn_mn, tn_sd, pl_mn, pl_sd,
                            [tempo, np.mean(onset_env), np.std(onset_env), np.max(onset_env),
                            br, nb, np.mean(pulse), np.std(pulse),
                            np.mean(sc), np.std(sc), np.mean(sb), np.std(sb),
                            np.mean(sr2), np.std(sr2), np.mean(zcr), np.std(zcr),
                            np.mean(rms_lib), np.std(rms_lib), np.min(rms_lib), np.max(rms_lib),
                            np.mean(yy), np.std(yy), np.max(np.abs(yy))]
                        ])
                        if len(feat) < 512:
                            feat = np.pad(feat, (0, 512 - len(feat)))
                        else:
                            feat = feat[:512]
                        feat_excitacion = feat.tolist()
                    except Exception as e:
                        print(f"[ENGINE]    Error extrayendo 512 features: {e}", flush=True)
                        feat_excitacion = []

                    adn_dict = {
                        "onda": onda_v,
                        "rms": rms_v,
                        "beat": beat_v,
                        "feat_excitacion": feat_excitacion,
                        "duracion_seg": dur_total
                    }

                    codigo_uf_desde_tags = t_codigo_uf if (t_codigo_uf and str(t_codigo_uf).startswith("UF-")) else ""
                    meta_final = [
                        nombre_mostrable,
                        t_bpm if (t_bpm and t_bpm != "0") else bpm_ufulu_str,
                        funcion_final,
                        luz_final,
                        genero_mostrable,
                        codigo_uf_desde_tags,
                        energia_final,
                        key_camelot,
                        confidence_final,
                        ruta  # índice 9: ruta física del archivo
                    ]

                    self.resultado.emit(meta_final, adn_dict, bpm_ufulu_str)
                    print(f"[ENGINE]    EMITIDO {os.path.basename(ruta)}", flush=True)

                except Exception as e:
                    print(f"FALLO CANAL {indice}: {os.path.basename(ruta)} -> {e}", flush=True)
                    import traceback
                    traceback.print_exc()
                    self.resultado.emit(
                        [os.path.basename(ruta), "0", "ERROR", "NOCHE", "UNK", ruta, 5, "-", 0],
                        {"onda":[], "rms":[], "beat":[], "feat_excitacion":[]}, "0")

                with lock:
                    count[0] += 1
                    self.progreso.emit(count[0])



            with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
                futures = {executor.submit(procesar_archivo, ruta, i): i for i, ruta in enumerate(self.archivos)}
                for _ in as_completed(futures):
                    pass

            print(f"[ENGINE] HILO TERMINADO. {len(self.archivos)} archivos procesados", flush=True)
            self.finished.emit()
        except Exception as e:
            print(f"[ENGINE] FALLO GRAVE: {e}")
            self.finished.emit()

# ======================================================================
# DETECTOR DE SEGMENTOS ESTRUCTURALES UFULU v33.7
# ======================================================================
def detectar_segmentos_estructurales(rms_v, beat_v, duracion_seg):
    """
    Detecta INTRO / BUILD / DROP / BREAK / OUTRO desde el RMS persistido.
    Devuelve dict {nombre: tiempo_seg}.
    """
    if not rms_v or len(rms_v) < 50 or duracion_seg <= 0:
        return {}
    arr = np.array(rms_v, dtype=float)
    n = len(arr)
    ventana = max(7, n // 60)
    kernel = np.ones(ventana) / ventana
    s = np.convolve(arr, kernel, mode="same")
    media = float(np.mean(s)) if np.mean(s) > 0 else 0.001
    maxv = float(np.max(s)) if np.max(s) > 0 else 0.001

    def _idx_a_seg(idx):
        return float(idx / n * duracion_seg)

    seg = {}
    umbral_intro = media * 0.6
    for i in range(n):
        if s[i] > umbral_intro:
            seg["INTRO"] = _idx_a_seg(i)
            break

    umbral_drop = maxv * 0.85
    sostenido = max(3, n // 30)
    for i in range(n - sostenido):
        if np.min(s[i:i + sostenido]) > umbral_drop:
            seg["DROP"] = _idx_a_seg(i)
            break

    if "INTRO" in seg and "DROP" in seg:
        idx_intro = int(seg["INTRO"] / duracion_seg * n)
        idx_drop = int(seg["DROP"] / duracion_seg * n)
        if idx_drop > idx_intro + 5:
            tramo = s[idx_intro:idx_drop]
            if len(tramo) >= 5:
                deltas = np.diff(tramo)
                inicio_busq = max(0, int(len(deltas) * 0.4))
                if inicio_busq < len(deltas):
                    idx_max_pend = inicio_busq + int(np.argmax(deltas[inicio_busq:]))
                    seg["BUILD"] = _idx_a_seg(idx_intro + idx_max_pend)

    if "DROP" in seg:
        idx_drop = int(seg["DROP"] / duracion_seg * n)
        umbral_break = maxv * 0.45
        sostenido_break = max(5, n // 10)
        inicio = idx_drop + max(2, n // 20)
        for i in range(inicio, n - sostenido_break):
            if np.max(s[i:i + sostenido_break]) < umbral_break:
                seg["BREAK"] = _idx_a_seg(i)
                break

    inicio_outro = int(n * 0.7)
    umbral_outro = media * 0.7
    for i in range(n - 1, inicio_outro, -1):
        if s[i] > umbral_outro:
            outro_idx = min(n - 1, i + max(2, n // 40))
            seg["OUTRO"] = _idx_a_seg(outro_idx)
            break
    if "OUTRO" not in seg:
        seg["OUTRO"] = _idx_a_seg(int(n * 0.85))

    return seg


# =====================================================
# HILO DE REFINAMIENTO AUTOMATICO DE FUNCIONES
# =====================================================
class HiloRefinarFunciones(QThread):
    progreso = pyqtSignal(int, int)
    finalizado = pyqtSignal()

    def __init__(self, db, codigos_uf=None):
        super().__init__()
        self.db = db
        self.codigos_uf = codigos_uf

    def run(self):
        import os as _os
        import numpy as np
        import json

        try:
            print("[REFINAR] Hilo iniciado.")
            cursor = self.db._conn.cursor()
            if self.codigos_uf:
                placeholders = ','.join('?' for _ in self.codigos_uf)
                rows = cursor.execute(
                    f"SELECT notas, filename, estilo, wave_data, color FROM tracks WHERE analyzed=1 AND notas IN ({placeholders})",
                    self.codigos_uf
                ).fetchall()
            else:
                rows = cursor.execute(
                    "SELECT notas, filename, estilo, wave_data, color FROM tracks WHERE analyzed=1"
                ).fetchall()
            total = len(rows)
            print(f"[REFINAR] Se van a procesar {total} pistas.")
            if total == 0:
                self.finalizado.emit()
                return

            # --- PASO 1: Calcular medias POR GÉNERO para presión, densidad y variabilidad ---
            generos = {}
            for row in rows:
                codigo_uf, filename, estilo, wave_json, color = row
                try:
                    adn = json.loads(wave_json)
                    rms_v = np.array(adn.get("rms", []))
                    beat_v = np.array(adn.get("beat", []))
                    if len(rms_v) == 0 or len(beat_v) == 0:
                        continue

                    promedio_presion = float(np.mean(rms_v))
                    promedio_densidad = float(np.mean(beat_v))
                    std_presion = float(np.std(rms_v)) if len(rms_v) > 1 else 0.0
                    variabilidad = std_presion / max(promedio_presion, 0.001)

                    if len(rms_v) > 2:
                        x = np.arange(len(rms_v))
                        pendiente = np.polyfit(x, rms_v, 1)[0]
                        cambio_relativo = (rms_v[-1] - rms_v[0]) / (np.mean(rms_v) + 0.001)
                    else:
                        pendiente = 0.0
                        cambio_relativo = 0.0

                    if len(rms_v) > 10:
                        cuarto = len(rms_v) // 4
                        rms_inicio = np.mean(rms_v[:cuarto])
                        rms_final = np.mean(rms_v[-cuarto:])
                        ratio_cierre = rms_final / (rms_inicio + 0.001)
                    else:
                        ratio_cierre = 1.0

                    estilo_clean = (estilo or "").strip()
                    if estilo_clean not in generos:
                        generos[estilo_clean] = []
                    generos[estilo_clean].append({
                        "presion": promedio_presion,
                        "densidad": promedio_densidad,
                        "variabilidad": variabilidad,
                        "pendiente": pendiente,
                        "cambio_relativo": cambio_relativo,
                        "ratio_cierre": ratio_cierre,
                    })
                except Exception:
                    continue

            # Calcular medias por género
            medias_por_genero = {}
            for estilo, lista in generos.items():
                if len(lista) < 2:
                    medias_por_genero[estilo] = {
                        "presion": np.mean([d["presion"] for d in lista]),
                        "densidad": np.mean([d["densidad"] for d in lista]),
                        "variabilidad": np.mean([d["variabilidad"] for d in lista]),
                    }
                else:
                    medias_por_genero[estilo] = {
                        "presion": float(np.mean([d["presion"] for d in lista])),
                        "densidad": float(np.mean([d["densidad"] for d in lista])),
                        "variabilidad": float(np.mean([d["variabilidad"] for d in lista])),
                    }

            print(f"[REFINAR] Medias calculadas para {len(medias_por_genero)} generos.")

            # --- PASO 2: Clasificar cada tema y actualizar BD por código UF ---
            conteo = {
                "1. OPEN": 0,
                "2. HOLD": 0,
                "3. GROW": 0,
                "4. DOWN": 0,
                "5. PEAK": 0,
                "6. CLOSE": 0
            }

            for idx, row in enumerate(rows):
                codigo_uf, filename, estilo, wave_json, color = row
                try:
                    adn = json.loads(wave_json)
                    rms_v = np.array(adn.get("rms", []))
                    beat_v = np.array(adn.get("beat", []))
                    if len(rms_v) == 0:
                        continue

                    promedio_presion = float(np.mean(rms_v)) if len(rms_v) > 0 else 0.0
                    promedio_densidad = float(np.mean(beat_v)) if len(beat_v) > 0 else 0.0
                    std_presion = float(np.std(rms_v)) if len(rms_v) > 1 else 0.0
                    variabilidad = std_presion / max(promedio_presion, 0.001)

                    if len(rms_v) > 2:
                        x = np.arange(len(rms_v))
                        pendiente = np.polyfit(x, rms_v, 1)[0]
                        cambio_relativo = (rms_v[-1] - rms_v[0]) / (np.mean(rms_v) + 0.001)
                    else:
                        pendiente = 0.0
                        cambio_relativo = 0.0

                    if len(rms_v) > 10:
                        cuarto = len(rms_v) // 4
                        rms_inicio = np.mean(rms_v[:cuarto])
                        rms_final = np.mean(rms_v[-cuarto:])
                        ratio_cierre = rms_final / (rms_inicio + 0.001)
                    else:
                        ratio_cierre = 1.0

                    estilo_clean = (estilo or "").strip()
                    medias = medias_por_genero.get(estilo_clean, {
                        "presion": 0.5,
                        "densidad": 0.3,
                        "variabilidad": 1.0,
                    })

                    ratio_presion = promedio_presion / max(medias["presion"], 0.001)
                    ratio_densidad = promedio_densidad / max(medias["densidad"], 0.001)
                    movilidad = variabilidad / max(medias["variabilidad"], 0.001)

                    UMBRAL_CAMBIO = 0.15
                    UMBRAL_MOVILIDAD_ALTA = 1.3
                    UMBRAL_MOVILIDAD_BAJA = 0.8

                    if ratio_cierre < 0.7 and promedio_presion > medias["presion"] * 0.85:
                        nueva_funcion = "6. CLOSE"
                    elif cambio_relativo > UMBRAL_CAMBIO and pendiente > 0:
                        nueva_funcion = "3. GROW"
                    elif cambio_relativo < -UMBRAL_CAMBIO and pendiente < 0:
                        nueva_funcion = "4. DOWN"
                    elif (ratio_presion > 1.1 and ratio_densidad > 0.9
                          and movilidad < UMBRAL_MOVILIDAD_BAJA):
                        nueva_funcion = "5. PEAK"
                    elif (ratio_presion < 0.85 and ratio_densidad < 0.9
                          and movilidad > UMBRAL_MOVILIDAD_ALTA):
                        nueva_funcion = "1. OPEN"
                    elif (ratio_presion < 1.0 and ratio_densidad < 1.0
                          and movilidad < UMBRAL_MOVILIDAD_BAJA):
                        nueva_funcion = "2. HOLD"
                    elif pendiente > 0 and movilidad > UMBRAL_MOVILIDAD_ALTA:
                        nueva_funcion = "3. GROW"
                    elif pendiente < 0 and movilidad > UMBRAL_MOVILIDAD_ALTA:
                        nueva_funcion = "4. DOWN"
                    else:
                        if ratio_presion > 1.05:
                            nueva_funcion = "5. PEAK"
                        elif ratio_presion < 0.85:
                            nueva_funcion = "1. OPEN"
                        else:
                            nueva_funcion = "2. HOLD"

                    # Actualizar BD por código UF (columna notas), no por path ni filename
                    if codigo_uf and str(codigo_uf).startswith("UF-"):
                        cursor.execute(
                            "UPDATE tracks SET funcion=? WHERE notas=?",
                            (nueva_funcion, codigo_uf)
                        )
                    elif filename:
                        cursor.execute(
                            "UPDATE tracks SET funcion=? WHERE filename=?",
                            (nueva_funcion, filename)
                        )

                    if nueva_funcion in conteo:
                        conteo[nueva_funcion] += 1

                    if idx < 5:
                        nom_mostrar = filename or codigo_uf or f"track_{idx}"
                        print(f"[DIAG] {nom_mostrar}: {nueva_funcion} "
                              f"(pres={promedio_presion:.4f}, dens={promedio_densidad:.4f}, "
                              f"mov={movilidad:.2f}, pend={pendiente:.5f}, cierre={ratio_cierre:.2f})")

                except Exception as e:
                    nom_mostrar = filename or codigo_uf or f"track_{idx}"
                    print(f"[REFINAR] Error en {nom_mostrar}: {e}")

                self.progreso.emit(idx + 1, total)

            self.db._conn.commit()
            print("[REFINAR] RESUMEN:", conteo)
            self.finalizado.emit()

        except Exception as e:
            print(f"[REFINAR] Error grave: {e}")
            self.finalizado.emit()