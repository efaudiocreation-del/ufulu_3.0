# genre_excitacion.py
# Clasificador por excitacion de campos (512 features -> clusters)
# Sustituye al CLAP+SVM. Mucho mas rapido, sin modelos pesados.
# ============================================================

import os, sys, json, numpy as np, librosa, soundfile as sf, warnings
from collections import Counter
warnings.filterwarnings("ignore")
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from .data_paths import get_features_npz_path, get_feature_names_path, get_data_dir, get_clustering_path

SR = 22050

FEATURE_NAMES = None
RUTA_NAMES = get_feature_names_path()
if os.path.exists(RUTA_NAMES):
    with open(RUTA_NAMES, "r", encoding="utf-8") as f:
        FEATURE_NAMES = json.load(f)

DATOS_CLUSTER = None
_lock_cluster = threading.Lock()

GRUPOS = [
    ("MFCC Media", 0, 40), ("MFCC Desv", 40, 80), ("MFCC Min", 80, 120), ("MFCC Max", 120, 160),
    ("Delta Media", 160, 200), ("Delta Desv", 200, 240), ("Delta2 Media", 240, 280), ("Delta2 Desv", 280, 320),
    ("Chroma", 320, 344), ("Contraste", 344, 372), ("Tonnetz", 372, 384), ("Poly", 384, 390),
    ("Ritmo/Espectral", 390, 413), ("Relleno", 413, 512)
]


def _cargar_audio(ruta):
    try:
        y, sr_orig = sf.read(ruta)
        if len(y.shape) > 1: y = y.mean(axis=1)
        if len(y) < SR * 5: return None
        max_s = SR * 30
        if len(y) > max_s: y = y[:max_s]
        if sr_orig != SR: y = librosa.resample(y, orig_sr=sr_orig, target_sr=SR)
        return y
    except:
        return None


def _extraer_features(y, calcular_tempo=True):
    try:
        mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=40, n_fft=2048, hop_length=512)
        mfcc_mn = np.mean(mfcc, axis=1); mfcc_sd = np.std(mfcc, axis=1)
        mfcc_mi = np.min(mfcc, axis=1); mfcc_mx = np.max(mfcc, axis=1)
        mfcc_d = librosa.feature.delta(mfcc); mfcc_d2 = librosa.feature.delta(mfcc, order=2)
        d_mn = np.mean(mfcc_d, axis=1); d_sd = np.std(mfcc_d, axis=1)
        d2_mn = np.mean(mfcc_d2, axis=1); d2_sd = np.std(mfcc_d2, axis=1)
        chroma = librosa.feature.chroma_stft(y=y, sr=SR, n_chroma=12)
        ch_mn = np.mean(chroma, axis=1); ch_sd = np.std(chroma, axis=1)
        cont = librosa.feature.spectral_contrast(y=y, sr=SR, n_bands=6)
        ct_mn = np.mean(cont, axis=1); ct_sd = np.std(cont, axis=1)
        ct_mi = np.min(cont, axis=1); ct_mx = np.max(cont, axis=1)
        ton = librosa.feature.tonnetz(y=y, sr=SR)
        tn_mn = np.mean(ton, axis=1); tn_sd = np.std(ton, axis=1)
        poly = librosa.feature.poly_features(y=y, sr=SR, order=2)
        pl_mn = np.mean(poly, axis=1); pl_sd = np.std(poly, axis=1)
        sc = librosa.feature.spectral_centroid(y=y, sr=SR)[0]
        sb = librosa.feature.spectral_bandwidth(y=y, sr=SR)[0]
        sr2 = librosa.feature.spectral_rolloff(y=y, sr=SR)[0]
        zcr = librosa.feature.zero_crossing_rate(y)[0]
        rms = librosa.feature.rms(y=y)[0]
        if calcular_tempo:
            tempo_arr, beats = librosa.beat.beat_track(y=y, sr=SR)
            tempo = float(tempo_arr[0]) if hasattr(tempo_arr,"__iter__") else float(tempo_arr)
            onset_env = librosa.onset.onset_strength(y=y, sr=SR)
        else:
            tempo = 120.0
            beats = np.array([], dtype=int)
            onset_env = np.array([])
        if len(beats) > 1:
            bi = np.diff(beats); bs = np.std(bi)/(np.mean(bi)+1e-10)
            br = 1.0 - min(1.0, bs); nb = len(beats)
        else: br, nb = 0.0, 0
        pulse = np.array([])
        feat = np.concatenate([
            mfcc_mn, mfcc_sd, mfcc_mi, mfcc_mx,
            d_mn, d_sd, d2_mn, d2_sd,
            ch_mn, ch_sd,
            ct_mn, ct_sd, ct_mi, ct_mx,
            tn_mn, tn_sd,
            pl_mn, pl_sd,
            [tempo, np.mean(onset_env), np.std(onset_env), np.max(onset_env),
             br, nb, 0.0, 0.0,
             np.mean(sc), np.std(sc), np.mean(sb), np.std(sb),
             np.mean(sr2), np.std(sr2), np.mean(zcr), np.std(zcr),
             np.mean(rms), np.std(rms), np.min(rms), np.max(rms),
             np.mean(y), np.std(y), np.max(np.abs(y))]
        ])
        if len(feat) < 512: feat = np.pad(feat, (0, 512-len(feat)))
        else: feat = feat[:512]
        return feat.astype(np.float32)
    except:
        return None


def cargar_datos_cluster(ruta_npz=None, allow_recompute=False):
    global DATOS_CLUSTER
    
    # Evitar carga concurrente desde múltiples hilos
    with _lock_cluster:
        if DATOS_CLUSTER is not None:
            return True  # Ya cargado por otro hilo
        
        if ruta_npz is None:
            # Primero intentar cargar clustering.npz (datos ya resueltos)
            ruta_clustering = get_clustering_path()
            if os.path.exists(ruta_clustering):
                try:
                    d = np.load(ruta_clustering, allow_pickle=True)
                    DATOS_CLUSTER = {
                        "X": d["X"], "y": d["y"], "paths": d["paths"],
                        "labels": d["labels"], "cluster_info": d["cluster_info"].item(),
                        "pesos": d["pesos"], "X_disc": d["X_disc"],
                        "percentiles_por_dim": d["percentiles_por_dim"].item(),
                        "bins": int(d["bins"]), "n_clusters": int(d["n_clusters"])
                    }
                    print(f"[EXCITACION] clustering.npz cargado ({len(DATOS_CLUSTER['X'])} muestras, {DATOS_CLUSTER['n_clusters']} clusters)")
                    return True
                except Exception as e:
                    print(f"[EXCITACION] Error cargando clustering.npz: {e}")
                    DATOS_CLUSTER = None

            if not allow_recompute:
                print("[EXCITACION] clustering.npz no encontrado o corrupto. AEM requiere clustering previo.")
                return False

            # Fallback: cargar features_africa.npz y recalcular clustering
            ruta_npz = get_features_npz_path()
        
        try:
            d = np.load(ruta_npz, allow_pickle=True)
            X = d["X"]; y = d["y"]; paths = d["paths"]
            
            pesos = np.std(X, axis=0)
            pesos = pesos / (np.sum(pesos) + 1e-10)
            
            n = X.shape[0]
            n_dims = X.shape[1]
            bins = 10
            
            # Discretizar
            X_disc = np.zeros_like(X)
            percentiles_por_dim = {}
            for dim in range(n_dims):
                percentiles = np.percentile(X[:,dim], np.linspace(0, 100, bins+1)[1:-1])
                X_disc[:,dim] = np.digitize(X[:,dim], percentiles)
                percentiles_por_dim[dim] = percentiles
            
            # Matriz de co-ocurrencia
            cooc = np.zeros((n, n), dtype=np.float32)
            chunk = 100
            for dim in range(n_dims):
                col = X_disc[:, dim]
                w = pesos[dim]
                for i in range(0, n, chunk):
                    end = min(i+chunk, n)
                    cooc[i:end, :] += w * (col[i:end, np.newaxis] == col[np.newaxis, :]).astype(np.float32)
                    np.fill_diagonal(cooc, 0)
            # Spectral Clustering sobre la matriz de similaridad (cooc, no distancia)
            from sklearn.cluster import SpectralClustering
            from sklearn.metrics import silhouette_score
            
            mejor_k = 10
            mejor_s = -1
            for k in range(8, min(16, n - 1)):
                sc = SpectralClustering(
                    n_clusters=k, affinity='precomputed',
                    random_state=42, assign_labels='kmeans',
                    n_init=10
                )
                labels = sc.fit_predict(cooc)
                if len(set(labels)) >= 2:
                    s = silhouette_score(cooc, labels, metric='precomputed')
                else:
                    s = -1
                if s > mejor_s:
                    mejor_s = s
                    mejor_k = k
            
            sc_final = SpectralClustering(
                n_clusters=mejor_k, affinity='precomputed',
                random_state=42, assign_labels='kmeans',
                n_init=10
            )
            labels = sc_final.fit_predict(cooc)
            
            # Información de cada cluster (sin centroides)
            cluster_info = {}
            for lab in sorted(set(labels)):
                mask = labels == lab
                clases_en_cluster = y[mask]
                cnt = Counter(clases_en_cluster)
                genero_mayor = cnt.most_common(1)[0][0]
                cluster_info[int(lab)] = {
                    "genero": genero_mayor,
                    "n_muestras": int(sum(mask)),
                    "composicion": dict(cnt.most_common())
                }
            
            DATOS_CLUSTER = {
                "X": X, "y": y, "paths": paths, "labels": labels,
                "cluster_info": cluster_info, "pesos": pesos,
                "X_disc": X_disc, "cooc": cooc,
                "percentiles_por_dim": percentiles_por_dim,
                "bins": bins, "n_clusters": len(set(labels))
            }
            print(f"[EXCITACION] features_africa.npz cargado y clustering recalculado ({n} muestras, {len(set(labels))} clusters)")
            return True
        except Exception as e:
            print(f"[EXCITACION] Error cargando datos: {e}")
            return False


def _coocurrencia_con_referencia(feat, X_disc, pesos, percentiles_por_dim, bins=10):
    """Calcula co-ocurrencia de feat contra toda la base de referencia.
    Retorna vector (n,) con similitud (0..1) con cada track de referencia.
    """
    n_ref = X_disc.shape[0]
    # Discretizar feat contra los mismos percentiles
    feat_disc = np.zeros(X_disc.shape[1], dtype=int)
    for dim in range(X_disc.shape[1]):
        p = percentiles_por_dim.get(dim)
        if p is not None:
            feat_disc[dim] = np.digitize(feat[dim], p)
    
    # Co-ocurrencia vectorizada: broadcasting (1, n_dims) == (n_ref, n_dims)
    cooc_vec = np.sum(pesos * (feat_disc[None, :] == X_disc).astype(np.float32), axis=1)
    return cooc_vec  # similitud 0..1 (pesos suman 1)


def clasificar(ruta_audio):
    global DATOS_CLUSTER
    if DATOS_CLUSTER is None:
        if not cargar_datos_cluster():
            return ("REVISAR", -1, 0.0, {})
    
    audio = _cargar_audio(ruta_audio)
    if audio is None:
        return ("REVISAR", -1, 0.0, {})
    
    feat = _extraer_features(audio)
    if feat is None:
        return ("REVISAR", -1, 0.0, {})
    
    return _clasificar_por_centroide(feat)


def _clasificar_por_centroide(feat):
    """
    Clasifica feat (512,) contra los centroides de los clusters definidos.
    Retorna (genero, cluster_id, confianza, top_features)
    """
    global DATOS_CLUSTER
    dc = DATOS_CLUSTER
    labels = dc["labels"]
    X = dc["X"]
    cluster_info = dc["cluster_info"]

    # Calcular centroides una sola vez (cache)
    if "_centroides" not in dc:
        centroides = {}
        for lab in sorted(set(labels)):
            mask = labels == lab
            centroides[lab] = np.mean(X[mask], axis=0)
        dc["_centroides"] = centroides

    centroides = dc["_centroides"]

    # Distancia euclidiana a cada centroide (512 features completas)
    distancias = {}
    for lab, centroide in centroides.items():
        distancias[lab] = np.linalg.norm(feat - centroide)

    # Cluster más cercano
    mejor_lab = min(distancias, key=distancias.get)
    genero = cluster_info.get(int(mejor_lab), {}).get("genero", "REVISAR")

    # Confianza: 1 - (dist_ganador / dist_segundo), clamp [0,1]
    dists_ordenados = sorted(distancias.items(), key=lambda x: x[1])
    if len(dists_ordenados) >= 2:
        confianza = max(0.0, min(1.0,
            1.0 - (dists_ordenados[0][1] / (dists_ordenados[1][1] + 1e-10))
        ))
    else:
        confianza = 0.5

    # Features diferenciales (excitación vs media global)
    media_global = np.mean(X, axis=0)
    std_global = np.std(X, axis=0) + 1e-10
    excitacion = np.abs(feat - media_global) / std_global
    top_features = {}
    for idx in np.argsort(excitacion)[-10:][::-1]:
        nombre = FEATURE_NAMES[idx] if FEATURE_NAMES and idx < len(FEATURE_NAMES) else f"f{idx}"
        top_features[nombre] = float(feat[idx])

    return (genero, int(mejor_lab), float(confianza), top_features)


def clasificar_desde_features(feat):
    """
    Clasifica usando un vector de features ya extraido (512 floats).
    No necesita cargar el archivo de audio.
    Retorna (genero, cluster_id, confianza, features_clave)
    """
    global DATOS_CLUSTER
    if DATOS_CLUSTER is None:
        if not cargar_datos_cluster():
            return ("REVISAR", -1, 0.0, {})
    
    if feat is None or len(feat) != 512:
        return ("REVISAR", -1, 0.0, {})
    
    feat = np.array(feat, dtype=np.float32)
    return _clasificar_por_centroide(feat)



def clasificar_multiple(rutas, progress_callback=None):
    resultados = {}
    total = len(rutas)
    for i, ruta in enumerate(rutas):
        resultados[ruta] = clasificar(ruta)
        if progress_callback:
            progress_callback(i + 1, total)
    return resultados


def analizar_archivos_excitacion(rutas=None, progress_callback=None, num_workers=4, codigos_uf=None, cache_metadatos=None, db=None):
    """
    Analiza archivos de audio usando excitacion de campos (MULTIHILO).
    
    Dos modos de uso:
    1) Por rutas: recibe lista de rutas de archivos (usa tags + BD para feat, fallback a lectura física)
    2) Por códigos UF: recibe lista de códigos UF y un cache_metadatos (dict {uf: datos})
       En este modo NO se leen archivos de audio, solo se usan features de la BD.
    
    Retorna dict {ruta_o_uf: "genero"} (compatible con main.py)
    """
    global DATOS_CLUSTER
    # ═══════════════════════════════════════════════════════
    # Forzar carga ANTES de lanzar workers (evita carrera)
    # ═══════════════════════════════════════════════════════
    if DATOS_CLUSTER is None:
        print("[EXCITACION] Cargando modelo de referencia...")
        if not cargar_datos_cluster(allow_recompute=False):
            raise RuntimeError("No se encontró clustering.npz válido. Ejecuta el clustering antes de usar AEM.")
        print(f"[EXCITACION] Modelo cargado OK ({DATOS_CLUSTER['n_clusters']} clusters, {len(DATOS_CLUSTER['X'])} muestras)")

    # Modo códigos UF: usar features desde BD/caché, sin leer archivos
    if codigos_uf is not None and cache_metadatos is not None:
        total = len(codigos_uf)
        if total == 0:
            return {}
        lock = threading.Lock()
        resultados = {}
        print(f"[EXCITACION] Analizando {total} temas por UF (workers={num_workers})...")

        def procesar_por_uf(codigo_uf):
            genero = "REVISAR"
            try:
                meta = cache_metadatos.get(codigo_uf)
                if meta:
                    adn_json = db.get_adn(codigo_uf) if db else None
                    if adn_json and isinstance(adn_json, dict) and "feat_excitacion" in adn_json:
                        feat = adn_json["feat_excitacion"]
                        if feat and len(feat) == 512:
                            gen, cluster_id, confianza, _ = clasificar_desde_features(feat)
                            genero = gen
                        else:
                            print(f"[EXCITACION] UF {codigo_uf} tiene feat_excitacion inválido (len={len(feat) if feat is not None else 'None'})")
                    else:
                        print(f"[EXCITACION] UF {codigo_uf} no tiene feat_excitacion en la BD")
                else:
                    print(f"[EXCITACION] UF {codigo_uf} no está en cache_metadatos")
            except Exception as e:
                print(f"[EXCITACION] Error clasificando UF {codigo_uf}: {e}")
            with lock:
                resultados[codigo_uf] = genero

        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [executor.submit(procesar_por_uf, uf) for uf in codigos_uf]
            for i, _ in enumerate(as_completed(futures)):
                if progress_callback:
                    progress_callback(i + 1, total)
        return resultados

    # Modo rutas (original, con fallback a lectura física)
    if rutas is None:
        rutas = []
    total = len(rutas)
    if total == 0:
        return {}
    lock = threading.Lock()
    resultados = {}

    def procesar(ruta):
        genero = "REVISAR"
        try:
            import core.collection_manager as collection_manager
            db_local = db or collection_manager.CollectionManager()
            import core.tag_manager as tag_manager
            tags_tmp = tag_manager.leer_tags_completos(ruta)
            codigo_uf = tags_tmp[5] if len(tags_tmp) > 5 and tags_tmp[5] and tags_tmp[5].startswith("UF-") else ""
            adn_json = db_local.get_adn(codigo_uf) if codigo_uf else None
            if adn_json and "feat_excitacion" in adn_json:
                feat = adn_json["feat_excitacion"]
                if feat and len(feat) == 512:
                    gen, cluster_id, confianza, _ = clasificar_desde_features(feat)
                    genero = gen
        except:
            pass
        if genero == "REVISAR":
            genero, cluster_id, confianza, features = clasificar(ruta)
        with lock:
            resultados[ruta] = genero

    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = [executor.submit(procesar, ruta) for ruta in rutas]
        for i, _ in enumerate(as_completed(futures)):
            if progress_callback:
                progress_callback(i + 1, total)
    return resultados
