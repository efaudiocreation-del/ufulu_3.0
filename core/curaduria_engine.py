
import random
from datetime import timedelta
from utils.utils import normalizar
# --- [MÓDULO 1: ALGORITMO ARMÓNICO CAMELOT PRO] ---
def calcular_compatibilidad_armonica(key1, key2, nivel_tolerancia=0):
    """
    Rueda Camelot Inteligente.
    Nivel 0: Match Perfecto (11A -> 11A) o Relativa de Modo (11A -> 11B).
    Nivel 1: Salto de Energía Lateral (11A -> 12A / 10A) o Cambio de Modo con Energía (11A -> 10B / 12B).
    Nivel 2: Salto de +2 (Boost de mezcla dinámica).
    """
    if key1 == "-" or key2 == "-":
        return True
    if key1 == key2:
        return True

    try:
        n1, escala1 = int(key1[:-1]), key1[-1].upper()
        n2, escala2 = int(key2[:-1]), key2[-1].upper()

        # 1. Cambio de Modo (misma energía): 11A -> 11B
        if n1 == n2 and escala1 != escala2:
            return True

        # 2. Saltos Laterales (mismo modo): +/- 1
        if escala1 == escala2:
            if abs(n1 - n2) == 1:
                return True
            if (n1 == 12 and n2 == 1) or (n1 == 1 and n2 == 12):
                return True

        # 3. Saltos de Modo Cruzado (cambio de modo + energía): 11A -> 10B / 12B
        if escala1 != escala2:
            if abs(n1 - n2) == 1:
                return True
            if (n1 == 12 and n2 == 1) or (n1 == 1 and n2 == 12):
                return True

        # 4. Tolerancia Dinámica (+2 mismo modo)
        if nivel_tolerancia >= 1:
            if escala1 == escala2 and abs(n1 - n2) == 2:
                return True

    except Exception:
        pass

    return False


# --- [MÓDULO 2: ARCO NARRATIVO DE 10 PASOS (6 FUNCIONES)] ---
def obtener_estructura_literaria(momento, perfil=None):
    """
    Devuelve un arco literario de 10 pasos (6 funciones) según el momento y el perfil de luz.
    perfil: 'DIA' o 'NOCHE' (opcional). Si no se da, elige aleatorio entre los dos arcos del momento.
    """
    # ------------------------------------------------------------
    # 1. VIAJE DEL HÉROE (Monomito clásico)
    # ------------------------------------------------------------
    ARCO_VIAJE_HEROE = [
        "1. OPEN", "2. HOLD", "3. GROW", "5. PEAK", "4. DOWN",
        "2. HOLD", "3. GROW", "5. PEAK", "4. DOWN", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # 2. TRAGEDIA GRIEGA (Caída por hybris)
    # ------------------------------------------------------------
    ARCO_TRAGEDIA = [
        "1. OPEN", "2. HOLD", "3. GROW", "5. PEAK", "4. DOWN",
        "4. DOWN", "2. HOLD", "4. DOWN", "5. PEAK", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # 3. THRILLER PSICOLÓGICO (Suspenso y revelación)
    # ------------------------------------------------------------
    ARCO_THRILLER = [
        "1. OPEN", "2. HOLD", "3. GROW", "4. DOWN", "2. HOLD",
        "3. GROW", "5. PEAK", "4. DOWN", "2. HOLD", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # 4. COMEDIA ROMÁNTICA (Encuentros y malentendidos)
    # ------------------------------------------------------------
    ARCO_COMEDIA = [
        "1. OPEN", "2. HOLD", "3. GROW", "5. PEAK", "4. DOWN",
        "2. HOLD", "3. GROW", "5. PEAK", "2. HOLD", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # 5. REDENCIÓN DEL ANTIHÉROE (Desde la ruina al sacrificio)
    # ------------------------------------------------------------
    ARCO_REDENCION = [
        "1. OPEN", "4. DOWN", "2. HOLD", "3. GROW", "5. PEAK",
        "4. DOWN", "2. HOLD", "3. GROW", "5. PEAK", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # 6. DESCENSO A LOS INFIERNOS (Viaje iniciático)
    # ------------------------------------------------------------
    ARCO_INFIERNOS = [
        "1. OPEN", "2. HOLD", "3. GROW", "5. PEAK", "4. DOWN",
        "2. HOLD", "4. DOWN", "2. HOLD", "4. DOWN", "6. CLOSE"
    ]

    # ------------------------------------------------------------
    # MAPEO: momento -> (arco_dia, arco_noche)
    # ------------------------------------------------------------
    MODO_ARCOS = {
        "WARM-UP": (ARCO_VIAJE_HEROE, ARCO_COMEDIA),
        "PEAK":    (ARCO_TRAGEDIA, ARCO_THRILLER),
        "CLOSING": (ARCO_REDENCION, ARCO_INFIERNOS),
    }

    # Normalizar momento
    if "WARM-UP" in momento.upper():
        clave_momento = "WARM-UP"
    elif "PEAK" in momento.upper() or "CENIT" in momento.upper():
        clave_momento = "PEAK"
    elif "CLOSING" in momento.upper() or "CIERRE" in momento.upper():
        clave_momento = "CLOSING"
    else:
        return ARCO_THRILLER  # Fallback

    arco_dia, arco_noche = MODO_ARCOS[clave_momento]

    # Seleccionar según perfil
    if perfil:
        if perfil.upper() == "DIA" or perfil.upper() == "DÍA":
            return arco_dia
        elif perfil.upper() == "NOCHE":
            return arco_noche

    # Sin perfil o perfil no reconocido -> aleatorio entre los dos
    return random.choice([arco_dia, arco_noche])


# --- [MÓDULO 3: MOTOR DE SELECCIÓN EN CASCADA] ---
def generar_sesion_ufulu(pool_total, config):
    """
    Construye la playlist definitiva cruzando metadatos físicos y forenses.
    pool_total: [(filename, bpm, func, luz, estilo, energia, key, conf, codigo_uf), ...]
    """
    if not pool_total:
        return []

        # Diagnóstico armónico (opcional, puedes eliminarlo si no quieres verlo)
    claves_validas = sum(1 for t in pool_total if len(t) > 6 and t[6] and t[6] != "-")
    print(f"[CURADURÍA] Stock total: {len(pool_total)} pistas, "
          f"con clave armónica: {claves_validas} "
          f"({100 * claves_validas // max(1, len(pool_total))}%)")

    # 1. PARAMETRIZACIÓN DEL TIEMPO
    densidad = config.get('densidad', 'NORMAL')
    t_rapida = int(config.get('tiempo_rapida', 4))
    t_normal = int(config.get('tiempo_normal', 6))
    t_per_track = t_rapida if "RÁPIDA" in densidad else (10 if "LARGA" in densidad else t_normal)
    duracion_min = int(config.get('duracion', 60))
    n_objetivo = duracion_min // t_per_track

    # 2. FILTRADO INICIAL POR ESTILO (SIN LUZ, ya que no es relevante)
    estilo_req = config.get('estilo', 'TODOS').upper()
    estilos_permitidos = config.get('estilos_lista', [estilo_req])
    pool_estilo = [t for t in pool_total
               if "TODOS" in estilos_permitidos or any(normalizar(e) == normalizar(str(t[4])) for e in estilos_permitidos)]

        # 3. PREPARACIÓN DEL ARCO (con perfil día/noche)
    perfil = config.get('perfil', None)
    arco = obtener_estructura_literaria(config.get('momento', 'WARM-UP'), perfil)
    playlist_final = []
    tiempo_acumulado = 0

    def _key_de(track):
        try:
            return track[6] if len(track) > 6 and track[6] else "-"
        except Exception:
            return "-"

    # 4. BUCLE DE NARRATIVA MUSICAL (OPTIMIZADO)
    # Pre-indexar tracks por fase para evitar filtrados O(n) por iteracion
    tracks_por_fase = {}
    for t in pool_estilo:
        fase_key = str(t[2]).upper()
        for palabra in fase_key.replace('.', ' ').split():
            if palabra not in ('1', '2', '3', '4', '5', '6'):
                tracks_por_fase.setdefault(palabra, []).append(t)
    usados = set()

    for i in range(n_objetivo):
        fase_actual = arco[int((i / n_objetivo) * len(arco))]
        keyword = fase_actual.split('.')[-1].strip().upper()

        key_anterior = '-'
        if playlist_final:
            key_anterior = _key_de(playlist_final[-1]['data'])

        candidato_elegido = None
        motivo_eleccion = ''

        # Candidatos base: fase flexible, no repetidos
        cands_base = [t for t in tracks_por_fase.get(keyword, []) if id(t) not in usados]

        # NIVEL 1: Match Armonico Perfecto
        match_1 = [c for c in cands_base
                   if calcular_compatibilidad_armonica(key_anterior, _key_de(c), 0)]
        if match_1:
            candidato_elegido = random.choice(match_1)
            motivo_eleccion = f'Match Armonico Perfecto ({fase_actual})'
        else:
            # NIVEL 2: Transicion de Energia
            match_2 = [c for c in cands_base
                       if calcular_compatibilidad_armonica(key_anterior, _key_de(c), 1)]
            if match_2:
                candidato_elegido = random.choice(match_2)
                motivo_eleccion = f'Transicion de Energia ({fase_actual})'
            else:
                # NIVEL 3: Ajuste de Fase
                if cands_base:
                    candidato_elegido = random.choice(cands_base)
                    motivo_eleccion = f'Ajuste de Fase ({fase_actual})'
                else:
                    # NIVEL 4: Emergencia
                    match_4 = [t for t in pool_estilo if id(t) not in usados]
                    if not match_4:
                        break
                    candidato_elegido = random.choice(match_4)
                    motivo_eleccion = 'Seleccion de Emergencia (Sin stock en fase)'

        # Inyeccion de Semilla (primer track)
        if i == 0 and config.get('usar_semilla') and config.get('semilla'):
            sem_codigo = config.get('semilla')
            for t in pool_total:
                codigo_uf_t = ''
                if len(t) > 8 and isinstance(t[8], str) and t[8].startswith('UF-'):
                    codigo_uf_t = t[8]
                elif len(t) > 5 and isinstance(t[5], str) and t[5].startswith('UF-'):
                    codigo_uf_t = t[5]
                if codigo_uf_t == sem_codigo or codigo_uf_t == f'UF-{sem_codigo}':
                    candidato_elegido = t
                    motivo_eleccion = 'Semilla Literaria (Origen)'
                    break

        if candidato_elegido:
            usados.add(id(candidato_elegido))
            playlist_final.append({
                'tiempo': str(timedelta(minutes=tiempo_acumulado))[:-3],
                'acto': fase_actual,
                'data': candidato_elegido,
                'motivo': motivo_eleccion
            })
            tiempo_acumulado += t_per_track

    return playlist_final