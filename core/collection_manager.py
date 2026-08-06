# collection_manager.py
# UFULU RODEC EDITION - ALMACÉN MAESTRO SQLITE v33.7
# =====================================================
# Persistencia local,
# tablas: tracks, config, templates, history.
# =====================================================

import os
import json
import sqlite3
from datetime import datetime
import sys
from typing import Optional
from core.genre_definitions import RANGOS_BPM

DB_FILENAME = "ufulu_almacen.db"


def _db_path() -> str:
    """Ruta de la BD en Documents/UFULU/data/"""
    base = os.path.join(os.path.expanduser("~"), "Documents", "UFULU", "data")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, DB_FILENAME)




class CollectionManager:
    """Almacén centralizado del DJ. Wrapper SQLite v33.7."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or _db_path()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=15)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    # =====================================================
    # SCHEMA + MIGRACIONES NO DESTRUCTIVAS
    # =====================================================
    def _init_schema(self):
        c = self._conn.cursor()
        c.executescript("""
            CREATE TABLE IF NOT EXISTS tracks (
                notas TEXT PRIMARY KEY,
                filename TEXT,
                bpm TEXT,
                funcion TEXT,
                color TEXT,
                estilo TEXT,
                wave_data TEXT,
                analyzed INTEGER DEFAULT 1,
                energia INTEGER DEFAULT 5,
                key_camelot TEXT DEFAULT '-',
                bpm_confidence INTEGER DEFAULT 0,
                fecha_analisis TEXT
            );
            CREATE TABLE IF NOT EXISTS config (
                clave TEXT PRIMARY KEY,
                valor TEXT
            );
            CREATE TABLE IF NOT EXISTS templates (
                name TEXT PRIMARY KEY,
                luz TEXT,
                momento TEXT,
                estilo TEXT,
                densidad TEXT,
                duracion TEXT
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                params TEXT,
                rating INTEGER DEFAULT 0,
                notas_sesion TEXT DEFAULT '',
                playlist_json TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_tracks_estilo ON tracks(estilo);
            CREATE INDEX IF NOT EXISTS idx_tracks_color  ON tracks(color);
        """)
        # Migraciones suaves (en bibliotecas antiguas)
        for col, ddl in [
            ("energia",        "ALTER TABLE tracks ADD COLUMN energia INTEGER DEFAULT 5"),
            ("key_camelot",    "ALTER TABLE tracks ADD COLUMN key_camelot TEXT DEFAULT '-'"),
            ("bpm_confidence", "ALTER TABLE tracks ADD COLUMN bpm_confidence INTEGER DEFAULT 0"),
            ("fecha_analisis", "ALTER TABLE tracks ADD COLUMN fecha_analisis TEXT"),
            ("genero_tag",     "ALTER TABLE tracks ADD COLUMN genero_tag TEXT DEFAULT ''"),
            ("duracion",       "ALTER TABLE tracks ADD COLUMN duracion INTEGER DEFAULT 0"),
        ]:
            try:
                c.execute(ddl)
            except sqlite3.OperationalError:
                pass
        self._conn.commit()

    # =====================================================
    # CONFIG
    # =====================================================
    def get_default_path(self) -> str:
        c = self._conn.cursor()
        row = c.execute("SELECT valor FROM config WHERE clave='default_path'").fetchone()
        return row["valor"] if row else ""

    def set_default_path(self, ruta: str):
        c = self._conn.cursor()
        c.execute(
            "INSERT INTO config(clave,valor) VALUES('default_path',?) "
            "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor",
            (ruta or "",)
        )
        self._conn.commit()

    # =====================================================
    # TRACKS
    # =====================================================
    def track_exists(self, codigo_uf: str) -> bool:
        """True si existe un track con ese código UF."""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return False
        c = self._conn.cursor()
        return c.execute("SELECT 1 FROM tracks WHERE notas=?", (codigo_uf,)).fetchone() is not None
    def is_folder_complete(self, path_carpeta: str) -> bool:
        """True si todos los .mp3/.flac de la carpeta tienen código UF en sus tags y están en BD."""
        try:
            if not os.path.isdir(path_carpeta):
                return False
            archivos = [
                os.path.join(path_carpeta, f)
                for f in os.listdir(path_carpeta)
                if f.lower().endswith(('.mp3', '.flac', '.wav', '.webm', '.opus'))
            ]
            if not archivos:
                return False
            import tag_manager as tm
            c = self._conn.cursor()
            for a in archivos:
                codigo_uf = ""
                try:
                    tags = tm.leer_tags_completos(a)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and str(tags[5]).startswith("UF-") else ""
                except:
                    pass
                if not codigo_uf:
                    return False
                row = c.execute("SELECT 1 FROM tracks WHERE notas=?", (codigo_uf,)).fetchone()
                if not row:
                    return False
            return True
        except Exception:
            return False

    def is_folder_complete_with_errors(self, path_carpeta: str) -> int:
        """Retorna 1 si completa sin errores, 2 si completa con errores, 0 si incompleta."""
        try:
            if not os.path.isdir(path_carpeta):
                return 0
            archivos = [
                os.path.join(path_carpeta, f)
                for f in os.listdir(path_carpeta)
                if f.lower().endswith(('.mp3', '.flac', '.wav', '.webm', '.opus'))
            ]
            if not archivos:
                return 0
            import tag_manager as tm
            c = self._conn.cursor()
            total = 0
            errores = 0
            for a in archivos:
                codigo_uf = ""
                try:
                    tags = tm.leer_tags_completos(a)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and str(tags[5]).startswith("UF-") else ""
                except:
                    pass
                if not codigo_uf:
                    return 0
                row = c.execute("SELECT bpm_confidence FROM tracks WHERE notas=?", (codigo_uf,)).fetchone()
                if not row:
                    return 0
                total += 1
                if row["bpm_confidence"] is None or row["bpm_confidence"] < 50:
                    errores += 1
            if errores == 0:
                return 1
            if errores < total:
                return 2
            return 0
        except:
            return 0

    def _proximo_uf(self) -> str:
        """Genera el próximo código UF-XXXXXXXXX secuencial sin límite de 1.000.000."""
        c = self._conn.cursor()
        rows = c.execute("SELECT notas FROM tracks WHERE notas LIKE 'UF-%'").fetchall()
        max_num = 0
        for row in rows:
            try:
                num = int(row["notas"].split("-")[1])
                if num > max_num:
                    max_num = num
            except:
                continue
        return f"UF-{max_num + 1:06d}"

    def save_full_track(self, meta, adn, genero_tag=""):
        """
        Guarda/actualiza un track completo usando EXCLUSIVAMENTE el código UF.
                meta: [filename, bpm, funcion, color, estilo,
               codigo_uf?, energia?, key_camelot?, bpm_confidence?]
        adn:  {"onda":[], "rms":[], "beat":[]}
        genero_tag: género original del tag (se guarda aparte, no interfiere con estilo UFULU)

        Retorna el código UF asignado al track.
        Siempre busca por notas (código UF), nunca por path.
        NO recibe ni guarda path del archivo físico.
        """
        try:
            filename = str(meta[0]) if len(meta) > 0 else ""
            bpm      = str(meta[1]) if len(meta) > 1 else "0"
            funcion  = str(meta[2]) if len(meta) > 2 else "-"
            color    = str(meta[3]) if len(meta) > 3 else "NOCHE"
            estilo   = str(meta[4]) if len(meta) > 4 else "*"
            codigo_uf = str(meta[5]) if len(meta) > 5 and str(meta[5]).startswith("UF-") else ""
            energia  = int(meta[6]) if len(meta) > 6 and str(meta[6]).isdigit() else 5
            key      = str(meta[7]) if len(meta) > 7 else "-"
            conf     = int(meta[8]) if len(meta) > 8 and str(meta[8]).isdigit() else 0

            wave_json = json.dumps(adn or {"onda": [], "rms": [], "beat": []})
            # Extraer duración del ADN si está disponible
            duracion = 0
            if adn and isinstance(adn, dict):
                dur = adn.get("duracion_seg")
                if dur:
                    try:
                        duracion = int(float(dur))
                    except (ValueError, TypeError):
                        pass
            ahora = datetime.now().isoformat(timespec="seconds")

            c = self._conn.cursor()

            if codigo_uf and self.track_exists(codigo_uf):
                # Actualizar por código UF
                c.execute("""
                    UPDATE tracks SET
                        filename=?, bpm=?, funcion=?, color=?, estilo=?,
                        wave_data=?, energia=?, key_camelot=?, bpm_confidence=?,
                        genero_tag=?, fecha_analisis=?, duracion=?
                    WHERE notas=?
                """, (filename, bpm, funcion, color, estilo, wave_json,
                      energia, key, conf, genero_tag, ahora, duracion, codigo_uf))
                codigo_asignado = codigo_uf
            else:
                # Verificar si YA existe otro UF con el mismo filename+bpm (anti-duplicados)
                if not codigo_uf and filename and bpm and bpm != "0":
                    existente = c.execute(
                        "SELECT notas FROM tracks WHERE filename=? AND bpm=? AND notas LIKE 'UF-%' LIMIT 1",
                        (filename, bpm)
                    ).fetchone()
                    if existente:
                        codigo_uf = existente["notas"]
                        print(f"[DB] save_full_track: reusando UF existente {codigo_uf} para {filename}")
                
                # Generar UF si sigue sin tener
                if not codigo_uf:
                    codigo_uf = self._proximo_uf()
                
                # Insertar con UF como PK (INSERT OR REPLACE = actualiza si ya existe)
                c.execute("""
                    INSERT OR REPLACE INTO tracks
                        (notas, filename, bpm, funcion, color, estilo, wave_data,
                         analyzed, energia, key_camelot, bpm_confidence, genero_tag, fecha_analisis, duracion)
                    VALUES
                        (?,?,?,?,?,?,?,1,?,?,?,?,?,?)
                """, (codigo_uf, filename, bpm, funcion, color, estilo, wave_json,
                      energia, key, conf, genero_tag, ahora, duracion))
                codigo_asignado = codigo_uf

            self._conn.commit()
            return codigo_asignado
        except Exception as e:
            print(f"[DB] save_full_track fallo: {e}")
            return ""

    def get_track_by_uf(self, codigo_uf: str):
        """Devuelve la fila completa si existe por código UF, o None.
        NO devuelve path del archivo físico. Las posiciones son:
        (filename, bpm, funcion, color, estilo, energia, key_camelot, bpm_confidence, genero_tag, notas)"""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return None
        c = self._conn.cursor()
        row = c.execute(
            "SELECT filename, bpm, funcion, color, estilo, "
            "energia, key_camelot, bpm_confidence, genero_tag, notas FROM tracks "
            "WHERE notas=? and notas!=''",
            (codigo_uf,)
        ).fetchone()
        if row:
            return tuple(row)
        return None


    def get_tracks_in_folder(self, carpeta: str):
        """
        Devuelve filas tipo (filename, bpm, funcion, color, estilo, energia, key, conf, genero_tag).
        Busca por código UF desde los tags del archivo.
        """
        return self.get_tracks_in_folder_by_name(carpeta)

    def get_tracks_in_folder_by_name(self, carpeta: str):
        """
        Devuelve filas tipo (filename, bpm, funcion, color, estilo, energia, key, conf, genero_tag)
        buscando exclusivamente por código UF desde los tags del archivo.
        NO devuelve path del archivo físico.
        """
        if not os.path.isdir(carpeta):
            return []
        archivos = [
            f for f in os.listdir(carpeta)
            if f.lower().endswith(('.mp3', '.flac', '.wav'))
        ]
        if not archivos:
            return []
        c = self._conn.cursor()
        resultado = []
        for f in archivos:
            ruta_completa = os.path.join(carpeta, f)
            codigo_uf = ""
            try:
                import tag_manager
                tags = tag_manager.leer_tags_completos(ruta_completa)
                t_hash = tags[5] if len(tags) > 5 else ""
                if t_hash and t_hash.startswith("UF-"):
                    codigo_uf = t_hash
            except:
                pass
            
            if not codigo_uf:
                continue
            
            row = c.execute(
                "SELECT filename, bpm, funcion, color, estilo, "
                "energia, key_camelot, bpm_confidence, genero_tag, notas FROM tracks "
                "WHERE notas=?",
                (codigo_uf,)
            ).fetchone()
            if row:
                resultado.append(tuple(row))
        return resultado


    def get_inventory_full(self):
        """Inventario global (todos los tracks).
        Tupla: (filename, bpm, funcion, color, estilo, energia, key_camelot, bpm_confidence, notas).
        NO devuelve path del archivo físico."""
        c = self._conn.cursor()
        rows = c.execute("""
            SELECT filename, bpm, funcion, color, estilo,
                   energia, key_camelot, bpm_confidence, notas
            FROM tracks
            ORDER BY filename ASC
        """).fetchall()
        return [tuple(r) for r in rows]

    def get_inventory_existentes(self):
        """Inventario de todos los tracks que tienen código UF.
        Tupla: (filename, bpm, funcion, color, estilo, energia, key_camelot, bpm_confidence, notas).
        NO devuelve path del archivo físico.
        Antes filtraba por path + os.path.exists, ahora solo devuelve todos los tracks con UF válido."""
        c = self._conn.cursor()
        rows = c.execute("""
            SELECT filename, bpm, funcion, color, estilo,
                   energia, key_camelot, bpm_confidence, notas
            FROM tracks
            WHERE notas LIKE 'UF-%'
            ORDER BY filename ASC
        """).fetchall()
        return [tuple(r) for r in rows]

    def get_adn(self, codigo_uf: str = ""):
        """Busca el ADN (wave_data) exclusivamente por código UF.
        Si no se proporciona UF, devuelve ADN vacío."""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return {"onda": [], "rms": [], "beat": []}
        c = self._conn.cursor()
        row = c.execute("SELECT wave_data FROM tracks WHERE notas=?", (codigo_uf,)).fetchone()
        if not row or not row["wave_data"]:
            return {"onda": [], "rms": [], "beat": []}
        try:
            return json.loads(row["wave_data"])
        except Exception:
            return {"onda": [], "rms": [], "beat": []}      
    # =====================================================
    # NOTAS POR TEMA
    # =====================================================
    def get_notas(self, codigo_uf: str = "") -> str:
        """Busca notas exclusivamente por código UF."""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return ""
        c = self._conn.cursor()
        row = c.execute("SELECT notas FROM tracks WHERE notas=?", (codigo_uf,)).fetchone()
        return (row["notas"] or "") if row else ""

    def set_notas(self, codigo_uf: str, notas: str):
        """Actualiza notas buscando exclusivamente por código UF."""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return
        c = self._conn.cursor()
        c.execute("UPDATE tracks SET notas=? WHERE notas=?", (notas or "", codigo_uf))
        self._conn.commit()

    # =====================================================
    # COHERENCIA BPM ↔ ESTILO
    # =====================================================
    def juzgar_coherencia_bpm(self, estilo: str, bpm) -> bool:
        try:
            b = float(bpm)
        except Exception:
            return True
        if not estilo:
            return True
        clave = str(estilo).upper()
        for k, (lo, hi) in RANGOS_BPM.items():
            if k in clave:
                return lo <= b <= hi
        return True  # estilos desconocidos: no marcamos rojo
    # =====================================================
    # CALCULO AUTOMATICO DE UMBRALES PARA NUEVOS ESTILOS
    # =====================================================
    def calcular_umbrales_para_estilo(self, estilo: str) -> dict:
        import numpy as np
        import json
        c = self._conn.cursor()
        rows = c.execute(
            "SELECT bpm, wave_data FROM tracks WHERE estilo=? AND wave_data IS NOT NULL",
            (estilo,)
        ).fetchall()
        if not rows or len(rows) < 3:
            return {"bpm": (100, 130), "presion": (0.50, 0.59), "densidad": (0.29, 0.32), "variabilidad": (0.11, 0.19)}
        bpms, presiones, densidades, variabilidades = [], [], [], []
        for row in rows:
            try:
                bpm_val = float(row["bpm"]) if row["bpm"] else None
                if bpm_val and bpm_val > 0: bpms.append(bpm_val)
            except: pass
            try:
                adn = json.loads(row["wave_data"])
                rms = adn.get("rms", [])
                beat = adn.get("beat", [])
                if rms: presiones.append(float(np.mean(rms)))
                if beat:
                    densidades.append(float(np.mean(beat)))
                    if len(beat) > 1:
                        variabilidades.append(float(np.std(beat)) / max(float(np.mean(beat)), 0.001))
            except: pass
        if not bpms: bpm_rango = (100, 130)
        else:
            bpm_arr = np.array(bpms)
            bpm_rango = (int(np.percentile(bpm_arr, 10)), int(np.percentile(bpm_arr, 90)))
            bpm_rango = (max(bpm_rango[0], 80), min(bpm_rango[1], 160))
        if len(presiones) < 3: presion_umbral = (0.50, 0.59)
        else:
            p_arr = np.array(presiones)
            presion_umbral = (round(float(np.percentile(p_arr, 25)), 2), round(float(np.percentile(p_arr, 75)), 2))
        if len(densidades) < 3: densidad_umbral = (0.29, 0.32)
        else:
            d_arr = np.array(densidades)
            densidad_umbral = (round(float(np.percentile(d_arr, 25)), 2), round(float(np.percentile(d_arr, 75)), 2))
        if len(variabilidades) < 3: variabilidad_umbral = (0.11, 0.19)
        else:
            v_arr = np.array(variabilidades)
            variabilidad_umbral = (round(float(np.percentile(v_arr, 25)), 2), round(float(np.percentile(v_arr, 75)), 2))
        return {"bpm": bpm_rango, "presion": presion_umbral, "densidad": densidad_umbral, "variabilidad": variabilidad_umbral}

    def registrar_estilo_en_genre_definitions(self, estilo: str):
        import genre_definitions
        import importlib
        importlib.reload(genre_definitions)
        if estilo in genre_definitions.ESTILOS_UFULU: return False
        umbrales = self.calcular_umbrales_para_estilo(estilo)
        gen_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "genre_definitions.py")
        with open(gen_path, "r", encoding="utf-8") as f:
            text = f.read()
        text = text.replace("ESTILOS_UFULU = [", "ESTILOS_UFULU = [\n    \"" + estilo + "\",", 1)
        bpm_lo, bpm_hi = umbrales["bpm"]
        text = text.replace("RANGOS_BPM = {", "RANGOS_BPM = {\n    \"" + estilo + "\": (" + str(bpm_lo) + ", " + str(bpm_hi) + "),", 1)
        p_lo, p_hi = umbrales["presion"]
        d_lo, d_hi = umbrales["densidad"]
        v_lo, v_hi = umbrales["variabilidad"]
        entry = "UMBRALES_FUNCION = {\n    \"" + estilo + "\": {\"presion\": (" + str(p_lo) + ", " + str(p_hi) + "), \"densidad\": (" + str(d_lo) + ", " + str(d_hi) + "), \"variabilidad\": (" + str(v_lo) + ", " + str(v_hi) + ")},"
        text = text.replace("UMBRALES_FUNCION = {", entry, 1)
        with open(gen_path, "w", encoding="utf-8") as f:
            f.write(text)
        importlib.reload(genre_definitions)
        print(f"[DB] Estilo \"{estilo}\" registrado en genre_definitions.py")
        return True
    # =====================================================
    # SALUD DE LA MALETA
    # =====================================================
    def diagnosticar_salud_maleta(self):
        """Detecta problemas: BPM=0, FUNCIÓN=ERROR,
        BPM incoherente con estilo, ausencia de KEY."""
        problemas = []
        for r in self.get_inventory_full():
            fn, bpm, func, color, estilo, energia, key, conf, notas = r
            probs = []
            try:
                if int(float(bpm)) <= 0:
                    probs.append("BPM=0")
            except Exception:
                probs.append("BPM INVÁLIDO")
            if str(func).upper() == "ERROR":
                probs.append("FUNC=ERROR")
            if not self.juzgar_coherencia_bpm(estilo, bpm):
                probs.append("BPM↔ESTILO")
            if not key or key == "-":
                probs.append("SIN KEY")
            try:
                if int(conf) < 30:
                    probs.append(f"CONFIANZA BAJA ({conf}%)")
            except Exception:
                pass
            if probs:
                problemas.append((notas, fn, probs))
        return problemas

    # =====================================================
    # ESTADÍSTICAS DASHBOARD
    # =====================================================
    def get_stats(self) -> dict:
        rows = self.get_inventory_full()
        out = {
            "total": len(rows),
            "luz_dist": {"DÍA": 0, "NOCHE": 0},
            "estilo_dist": [],
            "bpm_hist": {},
            "energia_avg": 0.0,
        }
        if not rows:
            return out
        estilos = {}
        energias = []
        for fn, bpm, func, color, estilo, ener, key, conf, notas in rows:
            # luz
            c = (color or "").upper()
            if "DÍA" in c or "DIA" in c: out["luz_dist"]["DÍA"] += 1
            else: out["luz_dist"]["NOCHE"] += 1
            # estilo
            estilos[estilo or "?"] = estilos.get(estilo or "?", 0) + 1
            # bpm bucket de 5
            try:
                b = int(float(bpm))
                bucket = (b // 5) * 5
                out["bpm_hist"][bucket] = out["bpm_hist"].get(bucket, 0) + 1
            except Exception:
                pass
            # energia
            try: energias.append(int(ener))
            except Exception: pass
        out["estilo_dist"] = sorted(estilos.items(), key=lambda x: -x[1])
        if energias:
            out["energia_avg"] = round(sum(energias) / len(energias), 2)
        return out

    # =====================================================
    # TEMPLATES (PLANTILLAS DE SESIÓN)
    # =====================================================
    def listar_templates(self):
        c = self._conn.cursor()
        rows = c.execute(
            "SELECT name, luz, momento, estilo, densidad, duracion "
            "FROM templates ORDER BY name ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def guardar_template(self, name: str, luz: str, momento: str,
                         estilo: str, densidad: str, duracion: str):
        c = self._conn.cursor()
        c.execute("""
            INSERT INTO templates(name,luz,momento,estilo,densidad,duracion)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(name) DO UPDATE SET
                luz=excluded.luz, momento=excluded.momento,
                estilo=excluded.estilo, densidad=excluded.densidad,
                duracion=excluded.duracion
        """, (name, luz, momento, estilo, densidad, duracion))
        self._conn.commit()

    def borrar_template(self, name: str):
        c = self._conn.cursor()
        c.execute("DELETE FROM templates WHERE name=?", (name,))
        self._conn.commit()

    # =====================================================
    # HISTORY
    # =====================================================
    def registrar_sesion(self, params: dict, playlist: list,
                         rating: int = 0, notas: str = "") -> int:
        c = self._conn.cursor()
        c.execute("""
            INSERT INTO history(timestamp, params, rating, notas_sesion, playlist_json)
            VALUES(?,?,?,?,?)
        """, (
            datetime.now().isoformat(timespec="seconds"),
            json.dumps(params or {}, ensure_ascii=False),
            int(rating or 0),
            notas or "",
            json.dumps(playlist or [], default=str, ensure_ascii=False),
        ))
        self._conn.commit()
        lastrowid = c.lastrowid
        assert lastrowid is not None
        return lastrowid
    def listar_historial(self, limit: int = 50):
        c = self._conn.cursor()
        rows = c.execute("""
            SELECT id, timestamp, params, rating, notas_sesion
            FROM history
            ORDER BY id DESC
            LIMIT ?
        """, (int(limit),)).fetchall()
        return [dict(r) for r in rows]

    def actualizar_rating_sesion(self, sesion_id: int, rating: int, notas: str = ""):
        c = self._conn.cursor()
        c.execute(
            "UPDATE history SET rating=?, notas_sesion=? WHERE id=?",
            (int(rating or 0), notas or "", int(sesion_id))
        )
        self._conn.commit()

    # =====================================================
    # CIERRE
    # =====================================================
    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass
