# playlist_exporters.py
# UFULU SUIT v1.0 - EXPORTADORES DE PLAN DE VUELO
# =================================================
# Solo se mantienen:
# - TXT Tracklist (texto plano legible)
# - Traktor NML + HotCues (CUE_V2 inyectados)
# =========================================================

import os
import urllib.parse
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime


# =========================================================
# Helpers
# =========================================================
def _row(item):
    """Devuelve la tupla de datos del track desde el item de playlist."""
    return item.get("data") or []


def _safe(val, default=""):
    return str(val) if val is not None else default


def _xml_pretty(root) -> bytes:
    raw = ET.tostring(root, encoding="utf-8")
    return minidom.parseString(raw).toprettyxml(indent="  ", encoding="utf-8")


def _resolver_ruta_por_uf(codigo_uf):
    """
    Busca un archivo fisico que contenga el codigo UF dado en sus tags.
    Retorna la ruta completa o string vacio.
    """
    if not codigo_uf or not str(codigo_uf).startswith("UF-"):
        return ""
    import core.tag_manager as tm
    bases = [
        os.path.join(os.path.expanduser("~"), "Documents", "UFULU"),
        os.path.expanduser("~"),
    ]
    for base in bases:
        if not os.path.isdir(base):
            continue
        for r, _, archs in os.walk(base):
            for a in archs:
                if a.lower().endswith(('.mp3', '.flac', '.wav', '.aiff', '.m4a')):
                    path_c = os.path.join(r, a)
                    try:
                        tags = tm.leer_tags_completos(path_c)
                        if len(tags) > 5 and str(tags[5]) == str(codigo_uf):
                            return path_c
                    except:
                        pass
    return ""


# =========================================================
# 1) Traktor NML (con CUE_V2 inyectados)
# =========================================================
def exportar_nml_traktor(playlist, ruta_salida: str, cues_por_codigo: dict = None):
    if not playlist:
        raise ValueError("Plan de vuelo vacio.")
    if not ruta_salida.lower().endswith(".nml"):
        ruta_salida += ".nml"
    cues_por_codigo = cues_por_codigo or {}

    nml = ET.Element("NML", attrib={"VERSION": "19"})
    ET.SubElement(nml, "HEAD", attrib={
        "COMPANY": "Native Instruments",
        "PROGRAM": "Traktor"
    })
    collection = ET.SubElement(nml, "COLLECTION", attrib={
        "ENTRIES": str(len(playlist))
    })

    for item in playlist:
        d = _row(item)
        if len(d) < 9:
            continue
        codigo_uf = str(d[8]).strip()
        if not codigo_uf.startswith("UF-"):
            continue
        path_abs = _resolver_ruta_por_uf(codigo_uf)
        if not path_abs:
            continue
        bpm = _safe(d[1], "0")
        key = _safe(d[6], "") if len(d) > 6 else ""
        titulo = _safe(d[0]) or os.path.basename(path_abs)

        drive, rest = os.path.splitdrive(path_abs)
        carpeta_padre = os.path.dirname(rest).replace("\\", "/").lstrip("/")
        if carpeta_padre and not carpeta_padre.endswith("/"):
            carpeta_padre += "/"
        volumen = drive.replace(":", "") if drive else ""

        entry = ET.SubElement(collection, "ENTRY", attrib={
            "MODIFIED_DATE": datetime.now().strftime("%Y/%m/%d"),
            "MODIFIED_TIME": datetime.now().strftime("%H:%M:%S"),
            "TITLE": titulo,
            "ARTIST": "",
        })
        ET.SubElement(entry, "LOCATION", attrib={
            "DIR": "/:" + carpeta_padre.replace("/", "/:"),
            "FILE": os.path.basename(path_abs),
            "VOLUME": volumen,
            "VOLUMEID": volumen,
        })
        ET.SubElement(entry, "ALBUM", attrib={"TITLE": ""})
        try:
            tempo_val = float(bpm) if bpm else 0.0
        except Exception:
            tempo_val = 0.0
        ET.SubElement(entry, "TEMPO", attrib={
            "BPM": f"{tempo_val:.6f}",
            "BPM_QUALITY": "100.000000",
        })
        if key:
            ET.SubElement(entry, "MUSICAL_KEY", attrib={"VALUE": "0"})
            ET.SubElement(entry, "INFO", attrib={"KEY": key})

        # === HOTCUES (UFULU) ===
        cues = cues_por_codigo.get(codigo_uf) or {}
        for n_cue, t_seg in sorted(cues.items()):
            try:
                start_ms = float(t_seg) * 1000.0
            except Exception:
                continue
            ET.SubElement(entry, "CUE_V2", attrib={
                "NAME":     f"UFULU M{n_cue}",
                "DISPL_ORDER": "0",
                "TYPE":     "0",
                "START":    f"{start_ms:.6f}",
                "LEN":      "0.000000",
                "REPEATS":  "-1",
                "HOTCUE":   str(int(n_cue) - 1),
            })

    # PLAYLIST nodo
    playlists = ET.SubElement(nml, "PLAYLISTS")
    node = ET.SubElement(playlists, "NODE", attrib={
        "TYPE": "FOLDER", "NAME": "$ROOT"
    })
    subnodes = ET.SubElement(node, "SUBNODES", attrib={"COUNT": "1"})
    pnode = ET.SubElement(subnodes, "NODE", attrib={
        "TYPE": "PLAYLIST", "NAME": "UFULU SESSION"
    })
    pl = ET.SubElement(pnode, "PLAYLIST", attrib={
        "ENTRIES": str(len(playlist)),
        "TYPE": "LIST",
        "UUID": "ufulu-" + datetime.now().strftime("%Y%m%d%H%M%S"),
    })
    for item in playlist:
        d = _row(item)
        if len(d) < 9:
            continue
        codigo_uf = str(d[8]).strip()
        if not codigo_uf.startswith("UF-"):
            continue
        path_abs = _resolver_ruta_por_uf(codigo_uf)
        if not path_abs:
            continue
        drive, rest = os.path.splitdrive(path_abs)
        rest_n = rest.replace("\\", "/")
        if not rest_n.startswith("/"):
            rest_n = "/" + rest_n
        primary = ET.SubElement(pl, "ENTRY")
        primary_key = (drive.replace(":", "") if drive else "") + "/:" + rest_n.replace("/", "/:")
        ET.SubElement(primary, "PRIMARYKEY", attrib={
            "TYPE": "TRACK",
            "KEY":  primary_key,
        })

    pretty = _xml_pretty(nml)
    with open(ruta_salida, "wb") as f:
        f.write(pretty)
    return ruta_salida


# =========================================================
# 2) TXT (tracklist en texto plano)
# =========================================================
def exportar_txt(playlist, ruta_salida: str, params: dict = None):
    """Genera una tracklist en texto plano legible."""
    if not playlist:
        raise ValueError("Plan de vuelo vacio.")
    if not ruta_salida.lower().endswith(".txt"):
        ruta_salida += ".txt"

    params = params or {}
    lines = []
    lines.append("=" * 60)
    lines.append("  UFULU SUIT  ·  PLAN DE VUELO")
    lines.append("=" * 60)
    lines.append(f"  Fecha:     {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"  Luz:       {params.get('luz', '-')}")
    lines.append(f"  Momento:   {params.get('momento', '-')}")
    lines.append(f"  Estilo:    {params.get('estilo', '-')}")
    lines.append(f"  Densidad:  {params.get('densidad', '-')}")
    lines.append(f"  Duracion:  {params.get('duracion', '-')} min")
    lines.append("-" * 60)
    lines.append("")

    for i, item in enumerate(playlist, 1):
        d = item.get("data") or []
        nombre = str(d[0]) if len(d) > 0 else "?"
        bpm = str(d[1]) if len(d) > 1 else "-"
        key = str(d[6]) if len(d) > 6 else "-"
        codigo_uf = str(d[8]) if len(d) > 8 else ""
        tiempo = item.get("tiempo", "")
        acto = item.get("acto", "")
        motivo = item.get("motivo", "")

        line = f"  {i:2d}. "
        if tiempo:
            line += f"[{tiempo}] "
        line += f"{nombre}"
        if bpm and bpm != "0":
            line += f"  ({bpm} BPM"
            if key and key != "-":
                line += f" | {key}"
            line += ")"
        if codigo_uf:
            line += f"  [{codigo_uf}]"
        lines.append(line)
        if acto:
            lines.append(f"       -> {acto}")
        if motivo:
            lines.append(f"       | {motivo}")
        lines.append("")

    lines.append("-" * 60)
    lines.append(f"  Total: {len(playlist)} temas")
    lines.append("=" * 60)

    with open(ruta_salida, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return ruta_salida
