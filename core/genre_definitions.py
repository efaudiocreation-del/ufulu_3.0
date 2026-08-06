# genre_definitions.py
# UFULU SUIT v1.0 – Definiciones centralizadas de géneros y rangos
# ------------------------------------------------------------------
# Este archivo se reescribe COMPLETAMENTE cada vez que se fijan
# géneros desde la pestaña A.E.M. (Clustering).
# NO MODIFICAR MANUALMENTE – los cambios se perderán.

# --- LISTA DE GÉNEROS ACTIVOS (se reescribe desde clustering) ---
ESTILOS_UFULU = [
    "Af1",
    "Af2",
    "Af3",
    "Af4",
    "Af5",
    "Af6",
    "Af7",
    "Af8",
    "Af9",
]

# --- LISTA DE GÉNEROS INACTIVOS (histórico, no se usan en la app) ---
ESTILOS_INACTIVOS = [
    "1",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
]

# --- RANGOS DE BPM POR ESTILO ACTIVO (se reescribe desde clustering) ---
RANGOS_BPM = {
    "Af1": (126, 154),
    "Af2": (121, 121),
    "Af3": (113, 115),
    "Af4": (120, 120),
    "Af5": (122, 122),
    "Af6": (124, 125),
    "Af7": (95, 112),
    "Af8": (123, 123),
    "Af9": (117, 119),
}

# --- UMBRALES POR ESTILO PARA LA FUNCIÓN NARRATIVA (se reescribe desde clustering) ---
UMBRALES_FUNCION = {
    "Af1": {"presion": (0.55, 0.76), "densidad": (0.25, 0.34), "variabilidad": (1.4, 1.74)},
    "Af2": {"presion": (0.64, 0.79), "densidad": (0.23, 0.34), "variabilidad": (1.38, 1.84)},
    "Af3": {"presion": (0.52, 0.67), "densidad": (0.29, 0.36), "variabilidad": (1.34, 1.57)},
    "Af4": {"presion": (0.68, 0.8), "densidad": (0.22, 0.34), "variabilidad": (1.39, 1.83)},
    "Af5": {"presion": (0.69, 0.79), "densidad": (0.2, 0.34), "variabilidad": (1.4, 1.96)},
    "Af6": {"presion": (0.69, 0.81), "densidad": (0.18, 0.33), "variabilidad": (1.42, 2.04)},
    "Af7": {"presion": (0.51, 0.66), "densidad": (0.29, 0.36), "variabilidad": (1.34, 1.57)},
    "Af8": {"presion": (0.69, 0.8), "densidad": (0.19, 0.33), "variabilidad": (1.43, 2.07)},
    "Af9": {"presion": (0.54, 0.75), "densidad": (0.27, 0.34), "variabilidad": (1.4, 1.65)},
}

def obtener_umbrales_funcion(estilo: str) -> dict:
    """Devuelve los umbrales para un estilo. Si no está definido, usa valores por defecto."""
    clave = estilo.strip().lower() if estilo else ""
    for k, v in UMBRALES_FUNCION.items():
        if k.lower() in clave or clave in k.lower():
            return v
    return {"presion": (0.50, 0.59), "densidad": (0.29, 0.32), "variabilidad": (0.11, 0.19)}
