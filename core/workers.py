#workers.py


import os, json, random, warnings
from collections import Counter
import numpy as np
import librosa
import soundfile as sf
from PyQt6.QtCore import QThread, pyqtSignal
from .data_paths import get_features_npz_path, get_feature_names_path, get_genre_definitions_path, get_clustering_path, get_data_dir
warnings.filterwarnings("ignore")

FEATURE_NAMES = None

_names_path = get_feature_names_path()
if os.path.exists(_names_path):
    try:
        with open(_names_path, "r", encoding="utf-8") as f:
            FEATURE_NAMES = json.load(f)
    except:
        pass


def calcular_diferencias_features_por_cluster(X, labels, feature_names=None, umbral=1e-12):
    """Devuelve todas las features con diferencia no nula entre cada cluster y la media global.

    El resultado se usa por la UI de clustering para mostrar las señales distintivas
    de cada cluster sin recortar el espacio de features a un subconjunto arbitrario.
    """
    X = np.asarray(X, dtype=np.float32)
    labels = np.asarray(labels)
    if X.ndim != 2 or labels.ndim != 1 or X.shape[0] != labels.shape[0]:
        return []

    media_global = np.mean(X, axis=0)
    std_global = np.std(X, axis=0) + 1e-10
    diferencias = []

    for lab in sorted(set(labels)):
        mask = labels == lab
        if np.sum(mask) < 1:
            continue
        media_cluster = np.mean(X[mask], axis=0)
        delta = np.abs(media_cluster - media_global) / std_global
        indices = np.where(delta > umbral)[0]
        for idx in indices:
            diferencias.append({
                "cluster": int(lab),
                "feature_index": int(idx),
                "feature_name": feature_names[idx] if feature_names and idx < len(feature_names) else f"f{idx}",
                "delta_sigma": float(delta[idx]),
                "cluster_mean": float(media_cluster[idx]),
                "global_mean": float(media_global[idx]),
                "direction": "ALTA" if media_cluster[idx] > media_global[idx] else "BAJA",
            })

    diferencias.sort(key=lambda item: (item["cluster"], -item["delta_sigma"], item["feature_index"]))
    return diferencias


def resumir_diferencias_features_por_cluster(feature_diffs, max_items=6, umbral_sigma=0.5):
    """Reduce el listado completo a una firma compacta por cluster.

    Mantiene solo las diferencias con mayor señal y descarta el ruido de cola.
    """
    if not feature_diffs:
        return {}

    agrupadas = {}
    for item in feature_diffs:
        cluster = int(item.get("cluster", -1))
        if cluster < 0:
            continue
        if float(item.get("delta_sigma", 0.0)) < umbral_sigma:
            continue
        agrupadas.setdefault(cluster, []).append(item)

    resumen = {}
    for cluster, items in agrupadas.items():
        items_ordenados = sorted(
            items,
            key=lambda item: (-float(item.get("delta_sigma", 0.0)), item.get("feature_index", 0))
        )[:max_items]
        resumen[cluster] = items_ordenados

    return resumen


def calcular_firma_campo_cluster(X, labels, feature_names=None, max_items=6):
    """Calcula la firma de campo de cada cluster a partir de su patrón interno.

    En lugar de mirar solo la diferencia frente a la media global, esta función
    detecta qué dimensiones mantienen una tendencia recurrente dentro del cluster,
    es decir, la huella de campo que define su estructura colectiva.
    """
    X = np.asarray(X, dtype=np.float32)
    labels = np.asarray(labels)
    if X.ndim != 2 or labels.ndim != 1 or X.shape[0] != labels.shape[0]:
        return {}

    firma = {}
    for lab in sorted(set(labels)):
        mask = labels == lab
        if np.sum(mask) < 2:
            continue
        cluster_values = X[mask]
        media_cluster = np.mean(cluster_values, axis=0)
        std_cluster = np.std(cluster_values, axis=0) + 1e-10
        media_global = np.mean(X, axis=0)
        std_global = np.std(X, axis=0) + 1e-10
        # Señal de campo: una dimensión entra como firma cuando el cluster la
        # eleva de forma consistente respecto a la media global, y además su
        # variación interna es baja. Así se captura la huella del campo y no el ruido.
        delta = np.maximum((media_cluster - media_global) / (std_global + 1e-10), 0.0)
        estabilidad = 1.0 / (std_cluster + 1e-10)
        score = delta * estabilidad * (1.0 + np.abs(media_cluster))
        top_idx = np.argsort(score)[::-1][:max_items]
        items = []
        for idx in top_idx:
            if score[idx] <= 0.0:
                continue
            items.append({
                "cluster": int(lab),
                "feature_index": int(idx),
                "feature_name": feature_names[idx] if feature_names and idx < len(feature_names) else f"f{idx}",
                "delta_sigma": float(score[idx]),
                "cluster_mean": float(media_cluster[idx]),
                "global_mean": float(media_global[idx]),
            })
        if items:
            firma[int(lab)] = items
    return firma


def construir_matriz_afinidad_distancia(X, pesos=None):
    """Devuelve (affinity, distance) para clustering espectral + silueta.

    affinity: matriz de afinidad normalizada (producto escalar coseno).
    distance: 1 - affinity, con diagonal cero para silhouette_score.
    """
    X = np.asarray(X, dtype=np.float32)
    if X.ndim != 2:
        empty = np.empty((0, 0), dtype=np.float32)
        return empty, empty

    if pesos is None:
        pesos = np.std(X, axis=0)
        pesos = pesos / (np.sum(pesos) + 1e-10)
    else:
        pesos = np.asarray(pesos, dtype=np.float32)

    X_std = (X - np.mean(X, axis=0)) / (np.std(X, axis=0) + 1e-10)
    X_w = X_std * np.sqrt(pesos)
    norms = np.linalg.norm(X_w, axis=1, keepdims=True) + 1e-10
    X_norm = X_w / norms
    affinity = X_norm @ X_norm.T
    affinity = np.clip(affinity, 0.0, 1.0)
    np.fill_diagonal(affinity, 0.0)
    dist = 1.0 - affinity
    np.fill_diagonal(dist, 0.0)
    return affinity, dist


class WorkerExtraer(QThread):
    progreso = pyqtSignal(str)
    avance = pyqtSignal(int)
    activo = pyqtSignal(bool)

    def __init__(self, raiz, max_por):
        super().__init__()
        self.raiz = raiz
        self.max_por = max_por

    def run(self):
        self.activo.emit(True)
        global FEATURE_NAMES


        SR = 22050
        carpetas = [d for d in os.listdir(self.raiz) if os.path.isdir(os.path.join(self.raiz, d))]
        carpetas.sort()
        self.progreso.emit("Escaneando carpetas...\n")
        X = []
        y = []
        paths = []
        total_carpetas = len(carpetas)

        for carp_idx, carp in enumerate(carpetas):
            dir_c = os.path.join(self.raiz, carp)
            archivos = [f for f in os.listdir(dir_c) if f.lower().endswith(('.mp3', '.wav', '.flac'))]
            random.shuffle(archivos)
            seleccion = archivos[:self.max_por]
            for arch_idx, arch in enumerate(seleccion):
                ruta = os.path.join(dir_c, arch)
                try:
                    yy, sr_orig = sf.read(ruta)
                    if len(yy.shape) > 1:
                        yy = yy.mean(axis=1)
                    if len(yy) < SR * 5:
                        continue
                    max_s = SR * 30
                    if len(yy) > max_s:
                        yy = yy[:max_s]
                    if sr_orig != SR:
                        yy = librosa.resample(yy, orig_sr=sr_orig, target_sr=SR)
                    mfcc = librosa.feature.mfcc(y=yy, sr=SR, n_mfcc=40, n_fft=2048, hop_length=512)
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
                    chroma = librosa.feature.chroma_stft(y=yy, sr=SR, n_chroma=12)
                    ch_mn = np.mean(chroma, axis=1)
                    ch_sd = np.std(chroma, axis=1)
                    cont = librosa.feature.spectral_contrast(y=yy, sr=SR, n_bands=6)
                    ct_mn = np.mean(cont, axis=1)
                    ct_sd = np.std(cont, axis=1)
                    ct_mi = np.min(cont, axis=1)
                    ct_mx = np.max(cont, axis=1)
                    ton = librosa.feature.tonnetz(y=yy, sr=SR)
                    tn_mn = np.mean(ton, axis=1)
                    tn_sd = np.std(ton, axis=1)
                    poly = librosa.feature.poly_features(y=yy, sr=SR, order=2)
                    pl_mn = np.mean(poly, axis=1)
                    pl_sd = np.std(poly, axis=1)
                    sc = librosa.feature.spectral_centroid(y=yy, sr=SR)[0]
                    sb = librosa.feature.spectral_bandwidth(y=yy, sr=SR)[0]
                    sr2 = librosa.feature.spectral_rolloff(y=yy, sr=SR)[0]
                    zcr = librosa.feature.zero_crossing_rate(yy)[0]
                    rms = librosa.feature.rms(y=yy)[0]
                    tempo_arr, beats = librosa.beat.beat_track(y=yy, sr=SR)
                    try:
                        if np.isscalar(tempo_arr):
                            tempo = float(np.real(tempo_arr))
                        elif isinstance(tempo_arr, (np.ndarray, list)) and len(tempo_arr) > 0:
                            tempo = float(np.real(tempo_arr[0]))
                        else:
                            tempo = 0.0
                    except (TypeError, IndexError):
                        tempo = 0.0
                    onset_env = librosa.onset.onset_strength(y=yy, sr=SR)
                    pulse = librosa.beat.plp(y=yy, sr=SR)
                    if len(beats) > 1:
                        bi = np.diff(beats)
                        bs = np.std(bi) / (np.mean(bi) + 1e-10)
                        br = 1.0 - min(1.0, bs)
                        nb = len(beats)
                    else:
                        br, nb = 0.0, 0

                    # --- PATRÓN RÍTMICO: histograma de 16 posiciones (semicorcheas en 4/4) ---
                    patron_16 = np.zeros(16, dtype=np.float32)
                    if len(beats) > 4 and tempo > 0:
                        # Duración de un compás en samples (asumiendo 4/4)
                        compas_samples = (240.0 / tempo) * SR  # 4 beats = 4 * (60/tempo) = 240/tempo segundos
                        if compas_samples > 0:
                            for b in beats:
                                fase = (b % compas_samples) / compas_samples  # 0..1 dentro del compás
                                pos = int(fase * 16) % 16
                                patron_16[pos] += 1
                        # Normalizar
                        total = np.sum(patron_16)
                        if total > 0:
                            patron_16 = patron_16 / total

                    # --- DENSIDAD DE TRANSITORIOS ---
                    # onsets fuertes por segundo (onset_env normalizado)
                    onset_env_norm = onset_env / (np.max(onset_env) + 1e-10)
                    transients = np.sum(onset_env_norm > 0.5)  # onsets por encima del 50% del máximo
                    duracion_seg = len(yy) / SR
                    densidad_transitorios = transients / max(duracion_seg, 1.0)

                    feat = np.concatenate([
                        mfcc_mn, mfcc_sd, mfcc_mi, mfcc_mx,
                        d_mn, d_sd, d2_mn, d2_sd,
                        ch_mn, ch_sd, ct_mn, ct_sd, ct_mi, ct_mx,
                        tn_mn, tn_sd, pl_mn, pl_sd,
                        [tempo, np.mean(onset_env), np.std(onset_env), np.max(onset_env),
                         br, nb, np.mean(pulse), np.std(pulse),
                         np.mean(sc), np.std(sc), np.mean(sb), np.std(sb),
                         np.mean(sr2), np.std(sr2), np.mean(zcr), np.std(zcr),
                         np.mean(rms), np.std(rms), np.min(rms), np.max(rms),
                         np.mean(yy), np.std(yy), np.max(np.abs(yy)),
                         densidad_transitorios],
                        patron_16  # 16 features de patrón rítmico
                    ])
                    if len(feat) < 512:
                        feat = np.pad(feat, (0, 512 - len(feat)))
                    else:
                        feat = feat[:512]
                    X.append(feat)
                    y.append(carp)
                    paths.append(ruta)
                except Exception as e:
                    self.progreso.emit(f"  Error {arch}: {str(e)[:60]}\n")

            pct = int((carp_idx + 1) / total_carpetas * 100)
            self.avance.emit(pct)
            self.progreso.emit(f"Carpeta {carp_idx+1}/{total_carpetas}: {carp} ({len(seleccion)} archivos)\n")

        X = np.array(X).astype(np.float32)
        y = np.array(y)
        paths = np.array(paths)
        salida = get_features_npz_path()
        np.savez(salida, X=X, y=y, paths=paths)
        clases = sorted(set(y))
        self.progreso.emit(f"\nTotal: {len(X)} muestras en {len(clases)} clases\n")
        self.progreso.emit(f"Dimension: {X.shape[1]}\n")
        for c in clases:
            self.progreso.emit(f"  {c}: {sum(y == c)}\n")
        self.progreso.emit(f"\nGuardado en: {salida}\n")

        # Guardar nombres de features
        nombres = []
        for i in range(40):
            nombres.append(f"mfcc_mean_{i+1}")
        for i in range(40):
            nombres.append(f"mfcc_std_{i+1}")
        for i in range(40):
            nombres.append(f"mfcc_min_{i+1}")
        for i in range(40):
            nombres.append(f"mfcc_max_{i+1}")
        for i in range(40):
            nombres.append(f"delta_mean_{i+1}")
        for i in range(40):
            nombres.append(f"delta_std_{i+1}")
        for i in range(40):
            nombres.append(f"delta2_mean_{i+1}")
        for i in range(40):
            nombres.append(f"delta2_std_{i+1}")
        for i in range(12):
            nombres.append(f"chroma_mean_{i+1}")
        for i in range(12):
            nombres.append(f"chroma_std_{i+1}")
        for i in range(7):
            nombres.append(f"contrast_mean_{i+1}")
        for i in range(7):
            nombres.append(f"contrast_std_{i+1}")
        for i in range(7):
            nombres.append(f"contrast_min_{i+1}")
        for i in range(7):
            nombres.append(f"contrast_max_{i+1}")
        for i in range(6):
            nombres.append(f"tonnetz_mean_{i+1}")
        for i in range(6):
            nombres.append(f"tonnetz_std_{i+1}")
        for i in range(3):
            nombres.append(f"poly_mean_{i+1}")
        for i in range(3):
            nombres.append(f"poly_std_{i+1}")
        extras = [
            "tempo", "onset_mean", "onset_std", "onset_max",
            "beat_regularity", "n_beats", "pulse_mean", "pulse_std",
            "spec_centroid_mean", "spec_centroid_std",
            "spec_bandwidth_mean", "spec_bandwidth_std",
            "rolloff_mean", "rolloff_std",
            "zcr_mean", "zcr_std",
            "rms_mean", "rms_std", "rms_min", "rms_max",
            "amplitude_mean", "amplitude_std", "amplitude_max",
            "densidad_transitorios"
        ]
        nombres.extend(extras)
        for i in range(16):
            nombres.append(f"patron_16_{i+1}")
        while len(nombres) < 512:
            nombres.append(f"pad_{len(nombres)}")
        names_path = get_feature_names_path()
        with open(names_path, "w", encoding="utf-8") as f:
            json.dump(nombres[:512], f, indent=2)
        FEATURE_NAMES = nombres[:512]
        self.resultado = (X, y, paths, clases, salida)
        self.activo.emit(False)

class WorkerConsenso(QThread):
    progreso = pyqtSignal(str)
    avance = pyqtSignal(int)
    activo = pyqtSignal(bool)

    def __init__(self, X, X_uso, k_forzado=0):
        super().__init__()
        self.X = X
        self.X_uso = X_uso
        self.k_forzado = k_forzado

    def run(self):
        self.activo.emit(True)
        from sklearn.cluster import SpectralClustering
        from sklearn.metrics import silhouette_score
        import umap

        self.progreso.emit("Clustering por excitacion de campos...\n")
        pesos = np.std(self.X_uso, axis=0)
        pesos = pesos / (np.sum(pesos) + 1e-10)
        top_indices = np.argsort(pesos)[-10:][::-1]
        if FEATURE_NAMES and len(FEATURE_NAMES) >= 512:
            top_nombres = [f"{FEATURE_NAMES[i]}[{i}]" for i in top_indices]
        else:
            top_nombres = [str(i) for i in top_indices]
        top10 = ', '.join(top_nombres)
        self.progreso.emit(f"Features con mas peso: {top10}\n")
        n = self.X_uso.shape[0]
        self.progreso.emit(f"Calculando afinidad de campo ({n}x{n})...\n")

        affinity, dist = construir_matriz_afinidad_distancia(self.X_uso, pesos=pesos)
        self.progreso.emit("Matriz de afinidad calculada.\n")
        self.progreso.emit("Buscando K optimo...\n")
        if self.k_forzado > 0:
            mejor_k = self.k_forzado
            mejor_s = 0
            self.progreso.emit(f"K forzado a {self.k_forzado}\n")
        else:
            mejor_k = 10
            mejor_s = -1
            for k in range(8, 16):
                sc = SpectralClustering(
                    n_clusters=k,
                    affinity='precomputed',
                    random_state=42,
                    assign_labels='kmeans',
                    n_init=10,
                )
                labels = sc.fit_predict(affinity)
                s = silhouette_score(dist, labels, metric='precomputed')
                self.progreso.emit(f"  K={k}: silueta={s:.4f}\n")
                if s > mejor_s:
                    mejor_s = s
                    mejor_k = k
                self.avance.emit(50 + int((k - 7) / 8 * 50))

        self.progreso.emit(f"\n>>> Mejor K={mejor_k} (silueta={mejor_s:.4f})\n\n")
        sc_final = SpectralClustering(
            n_clusters=mejor_k,
            affinity='precomputed',
            random_state=42,
            assign_labels='kmeans',
            n_init=10,
        )
        cooc_labels = sc_final.fit_predict(affinity)

        # UMAP para visualización
        umap_model = umap.UMAP(
            n_components=2, random_state=42, n_neighbors=15, min_dist=0.1
        )
        X_umap = umap_model.fit_transform(self.X_uso)

        feature_diffs = calcular_diferencias_features_por_cluster(
            self.X_uso,
            cooc_labels,
            FEATURE_NAMES
        )
        field_firma = calcular_firma_campo_cluster(
            self.X_uso,
            cooc_labels,
            FEATURE_NAMES
        )
        self.progreso.emit(f"Diferencias de features detectadas: {len(feature_diffs)}\n")
        self.progreso.emit(f"Firmas de campo detectadas: {sum(len(v) for v in field_firma.values())}\n")
        self.resultado = (cooc_labels, X_umap, umap_model, mejor_k, mejor_s, feature_diffs, field_firma)
        self.activo.emit(False)
class WorkerUmap(QThread):
    progreso = pyqtSignal(str)
    avance = pyqtSignal(int)
    activo = pyqtSignal(bool)

    def __init__(self, X, X_uso, k_forzado=0):
        super().__init__()
        self.X = X
        self.X_uso = X_uso
        self.k_forzado = k_forzado

    def run(self):
        self.activo.emit(True)
        import umap
        from sklearn.cluster import KMeans
        from sklearn.metrics import silhouette_score

        self.progreso.emit("UMAP reduciendo a 2D...\n")
        umap_model = umap.UMAP(
            n_components=2, random_state=42, n_neighbors=15, min_dist=0.1
        )
        X_umap = umap_model.fit_transform(self.X_uso)

        self.progreso.emit(f"UMAP OK: {X_umap.shape[0]} puntos en 2D\n\nBuscando K optimo...\n")

        if self.k_forzado > 0:
            mejor_k = self.k_forzado
            mejor_s = 0
            self.progreso.emit(f"K forzado a {self.k_forzado}\n")
        else:
            mejor_k = 10
            mejor_s = -1
            for k in range(8, 16):
                km = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = km.fit_predict(X_umap)
                s = silhouette_score(X_umap, labels)
                self.progreso.emit(f"  K={k}: silueta={s:.4f}\n")
                if s > mejor_s:
                    mejor_s = s
                    mejor_k = k
                self.avance.emit(int((k - 7) / 8 * 100))

        self.progreso.emit(f"\n>>> Mejor K={mejor_k} (silueta={mejor_s:.4f})\n\n")

        km = KMeans(n_clusters=mejor_k, random_state=42, n_init=10)
        labels = km.fit_predict(X_umap)

        feature_diffs = calcular_diferencias_features_por_cluster(
            self.X_uso,
            labels,
            FEATURE_NAMES
        )
        self.progreso.emit(f"Diferencias de features detectadas: {len(feature_diffs)}\n")
        self.resultado = (umap_model, X_umap, labels, mejor_k, mejor_s, feature_diffs)
        self.activo.emit(False)


class WorkerJerarquico(QThread):
    progreso = pyqtSignal(str)
    avance = pyqtSignal(int)
    activo = pyqtSignal(bool)

    def __init__(self, X, X_uso, k_forzado=0):
        super().__init__()
        self.X = X
        self.X_uso = X_uso
        self.k_forzado = k_forzado

    def run(self):
        self.activo.emit(True)
        from scipy.cluster.hierarchy import linkage, fcluster
        from sklearn.metrics import silhouette_score
        from sklearn.decomposition import PCA

        self.progreso.emit("Calculando dendrograma...\n")
        Z = linkage(self.X_uso, method='ward', metric='euclidean')
        self.progreso.emit("Dendrograma OK. Buscando K optimo...\n")

        n = self.X.shape[0]
        if self.k_forzado > 0:
            mejor_k = self.k_forzado
            mejor_s = 0
            self.progreso.emit(f"K forzado a {self.k_forzado}\n")
        else:
            mejor_k = 10
            mejor_s = -1
            for k in range(8, min(16, n - 1)):
                labels = fcluster(Z, k, criterion='maxclust')
                s = silhouette_score(self.X_uso, labels)
                self.progreso.emit(f"  K={k}: silueta={s:.4f}\n")
                if s > mejor_s:
                    mejor_s = s
                    mejor_k = k
                self.avance.emit(int((k - 7) / 8 * 100))

        self.progreso.emit(f"\n>>> Mejor K={mejor_k} (silueta={mejor_s:.4f})\n\n")

        labels = fcluster(Z, mejor_k, criterion='maxclust') - 1

        # PCA para visualización
        pca = PCA(n_components=2, random_state=42)
        X_umap = pca.fit_transform(self.X_uso)

        feature_diffs = calcular_diferencias_features_por_cluster(
            self.X_uso,
            labels,
            FEATURE_NAMES
        )
        self.progreso.emit(f"Diferencias de features detectadas: {len(feature_diffs)}\n")
        self.resultado = (Z, labels, X_umap, mejor_k, mejor_s, feature_diffs)
        self.activo.emit(False)


class WorkerFijarGeneros(QThread):
    progreso = pyqtSignal(str)
    activo = pyqtSignal(bool)

    def __init__(self, X, y, paths, labels, generos_asignados, db):
        super().__init__()
        self.X = X
        self.y = y
        self.paths = paths
        self.labels = labels
        self.generos_asignados = generos_asignados
        self.db = db

    def run(self):
        self.activo.emit(True)
        import importlib
        import genre_definitions
        gen_path = get_genre_definitions_path()
        generos_asignados = self.generos_asignados

        generos_anteriores = [g for g in genre_definitions.ESTILOS_UFULU if g not in generos_asignados]
        inactivos_anteriores = list(getattr(genre_definitions, "ESTILOS_INACTIVOS", []))

        # ── 1. Reescribir genre_definitions.py ──
        with open(gen_path, "w", encoding="utf-8") as f:
            f.write('# genre_definitions.py\n')
            f.write('# UFULU SUIT v1.0 – Definiciones centralizadas de géneros y rangos\n')
            f.write('# ------------------------------------------------------------------\n')
            f.write('# Este archivo se reescribe COMPLETAMENTE cada vez que se fijan\n')
            f.write('# géneros desde la pestaña A.E.M. (Clustering).\n')
            f.write('# NO MODIFICAR MANUALMENTE – los cambios se perderán.\n\n')
            f.write('# --- LISTA DE GÉNEROS ACTIVOS (se reescribe desde clustering) ---\n')
            f.write('ESTILOS_UFULU = [\n')
            for g in generos_asignados:
                f.write(f'    "{g}",\n')
            f.write(']\n\n')
            f.write('# --- LISTA DE GÉNEROS INACTIVOS (histórico, no se usan en la app) ---\n')
            f.write('ESTILOS_INACTIVOS = [\n')
            for g in generos_anteriores + inactivos_anteriores:
                if g not in generos_asignados:
                    f.write(f'    "{g}",\n')
            f.write(']\n\n')
            f.write('# --- RANGOS DE BPM POR ESTILO ACTIVO (se reescribe desde clustering) ---\n')
            f.write('RANGOS_BPM = {\n')
            f.write('}\n\n')
            f.write('# --- UMBRALES POR ESTILO PARA LA FUNCIÓN NARRATIVA (se reescribe desde clustering) ---\n')
            f.write('UMBRALES_FUNCION = {\n')
            f.write('}\n\n')
            f.write('def obtener_umbrales_funcion(estilo: str) -> dict:\n')
            f.write('    """Devuelve los umbrales para un estilo. Si no está definido, usa valores por defecto."""\n')
            f.write('    clave = estilo.strip().lower() if estilo else ""\n')
            f.write('    for k, v in UMBRALES_FUNCION.items():\n')
            f.write('        if k.lower() in clave or clave in k.lower():\n')
            f.write('            return v\n')
            f.write('    return {"presion": (0.50, 0.59), "densidad": (0.29, 0.32), "variabilidad": (0.11, 0.19)}\n')

        importlib.reload(genre_definitions)
        self.progreso.emit("genre_definitions.py reescrito completamente.\n")

        # ── 2. ACTUALIZAR BD ──
        self.progreso.emit("\n--- ACTUALIZANDO ESTILOS EN BD ---\n")
        c = self.db._conn.cursor()

        actualizados_bd = 0
        for i, path in enumerate(self.paths):
            if i >= len(self.labels):
                continue
            genero = self.y[i] if self.y is not None else str(self.labels[i])
            if genero not in generos_asignados:
                continue
            try:
                codigo_uf = str(path) if (str(path).startswith("UF-")) else ""
                if not codigo_uf:
                    continue
                c.execute(
                    "UPDATE tracks SET estilo=? WHERE notas=?",
                    (genero, codigo_uf)
                )
                if c.rowcount > 0:
                    actualizados_bd += 1
            except Exception as e:
                self.progreso.emit(f"  Error en path[{i}]: {e}\n")

        self.db._conn.commit()
        self.progreso.emit(f"Estilos actualizados en BD: {actualizados_bd} tracks\n")

        # ── 3. Guardar .npz principal ──
        ruta_principal = get_features_npz_path()
        paths_limpias = np.array([str(p) for p in self.paths])
        np.savez(ruta_principal, X=self.X, y=self.y, paths=paths_limpias)
        self.progreso.emit(f".npz guardado: {ruta_principal}\n")

        # ── 3b. Guardar clustering.npz ──
        ruta_clustering = get_clustering_path()
        pesos = np.std(self.X, axis=0)
        pesos = pesos / (np.sum(pesos) + 1e-10)
        n = self.X.shape[0]
        bins = 10
        X_disc = np.zeros_like(self.X)
        percentiles_por_dim = {}
        for dim in range(self.X.shape[1]):
            percentiles = np.percentile(self.X[:,dim], np.linspace(0, 100, bins+1)[1:-1])
            X_disc[:,dim] = np.digitize(self.X[:,dim], percentiles)
            percentiles_por_dim[dim] = percentiles

        cluster_info = {}
        for lab in sorted(set(self.labels)):
            mask = self.labels == lab
            clases_en_cluster = self.y[mask]
            cnt = Counter(clases_en_cluster)
            genero_mayor = cnt.most_common(1)[0][0]
            cluster_info[int(lab)] = {
                "genero": genero_mayor,
                "n_muestras": int(sum(mask)),
                "composicion": dict(cnt.most_common())
            }

        np.savez(ruta_clustering,
            X=self.X, y=self.y, paths=paths_limpias,
            labels=self.labels, cluster_info=cluster_info,
            pesos=pesos, X_disc=X_disc,
            percentiles_por_dim=percentiles_por_dim,
            bins=bins, n_clusters=len(set(self.labels)))
        self.progreso.emit(f"clustering.npz guardado: {ruta_clustering}\n")

        # ── 4. Recargar clasificador ──
        import core.genre_excitacion as genre_excitacion
        importlib.reload(genre_excitacion)
        genre_excitacion.cargar_datos_cluster(ruta_principal)
        self.progreso.emit("Clasificador recargado.\n")

        # ── 5. Crear carpetas ──
        raiz_maleta = self.db.get_default_path() if self.db else ""
        self.progreso.emit(f"Ruta de colección usada: {raiz_maleta}\n")
        if not raiz_maleta or not os.path.isdir(raiz_maleta):
            raiz_maleta = os.path.join(get_data_dir(), "..", "..", "music")
            self.progreso.emit(f"Ruta alternativa usada: {raiz_maleta}\n")

        carpetas_creadas = 0
        if os.path.isdir(raiz_maleta):
            for genero in generos_asignados:
                carpeta = os.path.join(raiz_maleta, genero)
                try:
                    if not os.path.exists(carpeta):
                        os.makedirs(carpeta, exist_ok=True)
                        carpetas_creadas += 1
                        self.progreso.emit(f"Carpeta creada: {carpeta}\n")
                    else:
                        self.progreso.emit(f"Carpeta ya existe: {carpeta}\n")
                except Exception as e:
                    self.progreso.emit(f"Error creando carpeta {carpeta}: {e}\n")
        else:
            self.progreso.emit(f"Raiz de maleta no encontrada: {raiz_maleta}\n")

        # ── 6. Calcular umbrales ──
        self.progreso.emit("\n--- CALCULANDO UMBRALES ---\n")
        umbrales_por_genero = {}
        for genero in generos_asignados:
            try:
                umbrales_por_genero[genero] = self.db.calcular_umbrales_para_estilo(genero)
                u = umbrales_por_genero[genero]
                self.progreso.emit(
                    f"Umbrales para '{genero}': "
                    f"BPM={u['bpm']}, "
                    f"presion={u['presion']}, "
                    f"densidad={u['densidad']}, "
                    f"variabilidad={u['variabilidad']}\n"
                )
            except Exception as e:
                self.progreso.emit(f"Error calculando umbrales para '{genero}': {e}\n")
                umbrales_por_genero[genero] = None

        # ── 7. Reescribir RANGOS_BPM y UMBRALES_FUNCION ──
        if umbrales_por_genero:
            with open(gen_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            nuevas_lines = []
            saltar_rangos = False
            saltar_umbrales = False

            for line in lines:
                if "RANGOS_BPM = {" in line:
                    nuevas_lines.append("RANGOS_BPM = {\n")
                    for genero in generos_asignados:
                        if umbrales_por_genero.get(genero):
                            bpm_lo, bpm_hi = umbrales_por_genero[genero]["bpm"]
                            nuevas_lines.append(f'    "{genero}": ({bpm_lo}, {bpm_hi}),\n')
                    nuevas_lines.append("}\n")
                    saltar_rangos = True
                    continue
                if saltar_rangos:
                    if "}" in line:
                        saltar_rangos = False
                    continue

                if "UMBRALES_FUNCION = {" in line:
                    nuevas_lines.append("UMBRALES_FUNCION = {\n")
                    for genero in generos_asignados:
                        if umbrales_por_genero.get(genero):
                            u = umbrales_por_genero[genero]
                            p_lo, p_hi = u["presion"]
                            d_lo, d_hi = u["densidad"]
                            v_lo, v_hi = u["variabilidad"]
                            nuevas_lines.append(
                                f'    "{genero}": {{"presion": ({p_lo}, {p_hi}), '
                                f'"densidad": ({d_lo}, {d_hi}), '
                                f'"variabilidad": ({v_lo}, {v_hi})}},\n'
                            )
                    nuevas_lines.append("}\n")
                    saltar_umbrales = True
                    continue
                if saltar_umbrales:
                    if "}" in line:
                        saltar_umbrales = False
                    continue

                nuevas_lines.append(line)

            with open(gen_path, "w", encoding="utf-8") as f:
                f.writelines(nuevas_lines)

            importlib.reload(genre_definitions)
            self.progreso.emit("RANGOS_BPM y UMBRALES_FUNCION actualizados con los nuevos géneros.\n")

        # ── Informe final ──
        self.progreso.emit(f"\n=== GENEROS FIJADOS ===\n")
        self.progreso.emit(f"Activos ({len(generos_asignados)}): {', '.join(generos_asignados)}\n")
        self.progreso.emit(f"Tracks actualizados en BD: {actualizados_bd}\n")
        self.progreso.emit(f"Carpetas creadas: {carpetas_creadas}\n")
        total_inactivos = len(generos_anteriores) + len(inactivos_anteriores)
        if total_inactivos > 0:
            self.progreso.emit(f"Inactivos (conservados): {total_inactivos}\n")

        self.actualizados_bd = actualizados_bd
        self.carpetas_creadas = carpetas_creadas
        self.generos_anteriores = generos_anteriores
        self.inactivos_anteriores = inactivos_anteriores
        self.generos_asignados = generos_asignados
        self.activo.emit(False)