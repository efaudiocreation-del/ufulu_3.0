# data_paths.py
# UFULU SUITE - Rutas de datos editables (Documentos)
# ====================================================
# Todos los archivos que la app necesita leer/escribir dinámicamente
# (genre_definitions.py, features_africa.npz, feature_names.json, etc.)
# se almacenan exclusivamente en %USERPROFILE%/Documents/UFULU/data/
# para evitar problemas de permisos en carpetas de programa.
#
# NORMA: NUNCA se crean ni se buscan estos archivos dentro de
# Program Files, carpetas del proyecto ni ninguna otra ubicación
# del sistema. SOLO en Documents/UFULU/data/.
# ====================================================

import os
import sys
import shutil


def get_data_dir() -> str:
    """Devuelve la ruta a la carpeta de datos editables.
    SIEMPRE apunta a Documentos/UFULU/data/, tanto en desarrollo
    como en producción. Nunca a carpetas del proyecto o programa.
    Si no existe, la crea automáticamente.
    """
    base = os.path.join(os.path.expanduser("~/Documents"), "UFULU", "data")
    os.makedirs(base, exist_ok=True)
    return base


def get_src_dir() -> str:
    """Devuelve la ruta donde están los archivos fuente ORIGINALES
    (genre_definitions.py, features_africa.npz, feature_names.json, etc.)
    que deben copiarse a Documents/UFULU/data/ la primera vez.

    En desarrollo: la carpeta core/ del proyecto (solo lectura).
    En producción (PyInstaller): la carpeta _internal/ o la raíz del .exe.
    """
    if getattr(sys, 'frozen', False):
        base = os.path.join(sys._MEIPASS, "core")
        if not os.path.exists(base):
            base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return base


def get_src_ui_dir() -> str:
    """Ruta donde están los archivos fuente de UI
    (curaduria_profiles.json, etc.)"""
    if getattr(sys, 'frozen', False):
        base = os.path.join(sys._MEIPASS, "ui")
        if not os.path.exists(base):
            base = sys._MEIPASS
    else:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ui")
    return os.path.normpath(base)


def get_genre_definitions_path() -> str:
    """Ruta completa a genre_definitions.py en Documents/UFULU/data/"""
    return os.path.join(get_data_dir(), "genre_definitions.py")


def get_features_npz_path() -> str:
    """Ruta completa a features_africa.npz en Documents/UFULU/data/"""
    return os.path.join(get_data_dir(), "features_africa.npz")


def get_feature_names_path() -> str:
    """Ruta completa a feature_names.json en Documents/UFULU/data/"""
    return os.path.join(get_data_dir(), "feature_names.json")


def get_features_consenso_path() -> str:
    """Ruta completa a features_africa_consenso.npz en Documents/UFULU/data/"""
    return os.path.join(get_data_dir(), "features_africa_consenso.npz")


def get_clustering_path() -> str:
    """Ruta completa a clustering.npz en Documents/UFULU/data/
    Contiene los clusters ya definidos (labels, cluster_info, pesos, X_disc, percentiles, etc.)
    para que el AEM cargue directamente sin recalcular."""
    return os.path.join(get_data_dir(), "clustering.npz")


def asegurar_archivos_data():
    """Copia los archivos por defecto desde la instalación (src_dir)
    a Documents/UFULU/data/ si no existen ya.
    Se llama al iniciar la app. Los originales nunca se modifican."""
    src_dir = get_src_dir()
    src_ui_dir = get_src_ui_dir()
    dst_dir = get_data_dir()

    # Hacer que genre_definitions.py sea importable
    if dst_dir not in sys.path:
        sys.path.insert(0, dst_dir)
    
    archivos = [
        ("genre_definitions.py", src_dir),
        ("features_africa.npz", src_dir),
        ("feature_names.json", src_dir),
        ("curaduria_profiles.json", src_ui_dir),
        ("master_profiles.json", src_ui_dir),
    ]
    
    for nombre, origen in archivos:
        src = os.path.join(origen, nombre)
        dst = os.path.join(dst_dir, nombre)
        if os.path.exists(src) and not os.path.exists(dst):
            try:
                shutil.copy2(src, dst)
                print(f"[DATA] Copiado {nombre} -> {dst}")
            except Exception as e:
                print(f"[DATA] Error copiando {nombre}: {e}")
