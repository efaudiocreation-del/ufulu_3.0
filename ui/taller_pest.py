#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
taller_pest.py - Mixin para la pestana "Taller"
Contiene los metodos que necesita inject_taller_ui para funcionar.
"""
import os, json
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from core.genre_definitions import ESTILOS_UFULU


class TallerPestMixin:
    """Mixin con metodos base que necesita el Taller."""

    def _recargar_tabla_taller(self):
        try:
            folder = self.current_folder_path
            if not folder or not os.path.isdir(folder):
                return
            archivos = [f for f in os.listdir(folder) if f.lower().endswith(('.wav', '.mp3', '.flac', '.aiff'))]
            datos = []
            import core.tag_manager as tm
            for archivo in archivos:
                ruta_completa = os.path.join(folder, archivo)
                codigo_uf = ""
                try:
                    tags = tm.leer_tags_completos(ruta_completa)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo tags de {ruta_completa}: {e}")
                if codigo_uf and codigo_uf in self.cache_metadatos:
                    datos.append(self.cache_metadatos[codigo_uf])
                else:
                    datos.append({
                        "nombre": os.path.splitext(archivo)[0],
                        "bpm": "", "funcion": "", "iluminacion": "",
                        "estilo": "", "energia": "5", "codigo_uf": codigo_uf,
                    })
            if hasattr(self, 'tabla') and self.tabla:
                self.tabla.setSortingEnabled(False)
                self.tabla.setRowCount(0)
                self.tabla.clearContents()
                self.tabla.setRowCount(len(datos))
                for fila, d in enumerate(datos):
                    items = [
                        QTableWidgetItem(""),
                        QTableWidgetItem(d.get("nombre", "")),
                        QTableWidgetItem(d.get("bpm", "")),
                        QTableWidgetItem(""),
                        QTableWidgetItem(d.get("funcion", "")),
                        QTableWidgetItem(d.get("energia", "5")),
                        QTableWidgetItem(d.get("estilo", "")),
                        QTableWidgetItem(""),
                    ]
                    for col, item in enumerate(items):
                        self.tabla.setItem(fila, col, item)
                    self.tabla.item(fila, 0).setData(Qt.ItemDataRole.UserRole, d.get("codigo_uf", ""))
                self.tabla.setSortingEnabled(True)
                self.tabla.viewport().update()
        except Exception as e:
            print(f"[TALLER] Error recargando tabla: {e}")

    def _preparar_analisis_ui(self):
        for attr, texto in [("btn_analizar_tema", "ANALIZANDO..."),
                            ("btn_analizar_carpeta", "ANALIZANDO..."),
                            ("btn_analizar_toda_maleta", "ANALIZANDO..."),
                            ("btn_afc", "A.F.C..."),
                            ("btn_aem", "A.E.M..."),
                            ("btn_afl", "A.F.L...")]:
            w = getattr(self, attr, None)
            if w and hasattr(w, "setEnabled"):
                w.setEnabled(False)
                if "setText" in dir(w):
                    w.setText(texto)
        # El progreso se muestra en el VU meter del panel lateral, no en barra de progreso

    def _restaurar_botones_ia(self):
        pares = [
            ("btn_analizar_tema", "A.E.M."), ("btn_analizar_carpeta", "A.E.M."),
            ("btn_analizar_toda_maleta", "ANALIZAR TODA LA MALETA (AI)"),
            ("btn_afc", "A.F.C."), ("btn_aem", "A.E.M."), ("btn_afl", "A.F.L."),
            ("btn_ia_tema", "A.E.M."), ("btn_ia_carpeta", "A.E.M."),
        ]
        for attr, texto in pares:
            w = getattr(self, attr, None)
            if w and hasattr(w, "setEnabled"):
                w.setEnabled(True)
                if "setText" in dir(w):
                    w.setText(texto)

    def _actualizar_estilos(self, generos):
        import core.tag_manager as tm
        # generos es dict {codigo_uf: "genero"} o {ruta: "genero"} según cómo se haya llamado
        # Detectar si las claves son UF o rutas
        usar_uf = any(k.startswith("UF-") for k in generos.keys() if k)
        for clave, genero in generos.items():
            codigo_uf = clave if usar_uf else ""
            if not usar_uf:
                try:
                    tags = tm.leer_tags_completos(clave)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo tags de {clave}: {e}")
            if "Error" not in str(genero):
                self._guardar_estilo_en_bd_y_tags(clave, genero, es_uf=usar_uf)
            if codigo_uf:
                for r in range(self.tabla.rowCount()):
                    item_uf = self.tabla.item(r, 0)
                    if item_uf and item_uf.data(Qt.ItemDataRole.UserRole) == codigo_uf:
                        self.tabla.setItem(r, 6, QTableWidgetItem(genero))
                        break
        self.refrescar_maleta_tabla()
        if hasattr(self, '_recargar_tabla_taller'):
            self._recargar_tabla_taller()
        self.tree.led_aem.set_state("on")
        QTimer.singleShot(5000, lambda: (
            self.tree.led_aem.set_state("off"),
        ) if hasattr(self.tree, 'led_aem') else None)
        self._restaurar_botones_ia()
        errores = sum(1 for g in generos.values() if "Error" in str(g))
        revisados = sum(1 for g in generos.values() if str(g).upper().startswith("REVISAR"))
        if len(generos) > 0 and revisados == len(generos):
            QMessageBox.warning(self, "AEM incompleto",
                "AEM concluyó, pero no se asignó ningún estilo válido.\n"
                "Verifica que la base de datos contenga feat_excitacion para estos UF.")
        elif len(generos) == 1:
            for ruta, genero in generos.items():
                if "Error" not in str(genero):
                    QMessageBox.information(self, "Analisis completado",
                        f"Tema: {os.path.basename(ruta)}\nEstilo: {genero}")
                else:
                    QMessageBox.warning(self, "Error",
                        f"No se pudo analizar: {os.path.basename(ruta)}\n{genero}")
        else:
            msg = f"Se analizaron {len(generos)} pistas."
            if errores: msg += f"\nNo se pudieron procesar {errores} archivos."
            QMessageBox.information(self, "Analisis completado", msg)

    def _actualizar_progreso(self, actual, total):
        texto = f"({actual}/{total})"
        pares = [
            ("btn_analizar_toda_maleta", f"{texto}"),
            ("btn_analizar_carpeta", f"{texto}"),
            ("btn_analizar_tema", f"{texto}"),
            ("btn_afc", f"A.F.C. {texto}"),
            ("btn_aem", f"A.E.M. {texto}"),
            ("btn_afl", f"A.F.L. {texto}"),
            ("btn_ia_carpeta", f"{texto}"),
            ("btn_ia_tema", f"{texto}"),
        ]
        for attr, t in pares:
            w = getattr(self, attr, None)
            if w and not w.isEnabled() and hasattr(w, "setText"):
                w.setText(t)

    def _guardar_estilo_en_bd_y_tags(self, clave, genero, es_uf=False):
        import core.tag_manager as tm
        try:
            genero_limpio = genero.strip() if genero else "REVISAR"
            if genero_limpio not in ESTILOS_UFULU:
                genero_limpio = "REVISAR"
            
            # Si es UF, usarlo directamente. Si no, leer UF desde tags del archivo
            codigo_uf = clave if es_uf else ""
            if not codigo_uf:
                try:
                    tags = tm.leer_tags_completos(clave)
                    codigo_uf = tags[5] if len(tags) > 5 and tags[5] and tags[5].startswith("UF-") else ""
                except Exception as e:
                    print(f"[TALLER] Error leyendo tags de {clave}: {e}")
            if not codigo_uf:
                return
            c = self.db._conn.cursor()
            row = c.execute(
                "SELECT filename, bpm, funcion, color, wave_data, energia, key_camelot, bpm_confidence, genero_tag FROM tracks WHERE notas=?",
                (codigo_uf,)
            ).fetchone()
            if row:
                # meta sin path: [filename, bpm, funcion, color, estilo, codigo_uf, energia, key, conf]
                meta = [
                    row[0], row[1], row[2], row[3], genero_limpio,
                    codigo_uf,
                    row[5], row[6], row[7]
                ]
                # Al hacer AEM, actualizamos estilo (UFULU) y preservamos genero_tag
                self.db.save_full_track(meta, json.loads(row[4]), genero_tag=row[8] if len(row) > 8 else "")
                ruta_fisica = clave if not es_uf else self._resolver_ruta_por_uf(codigo_uf)
                if ruta_fisica:
                    cues = tm.leer_tags_completos(ruta_fisica)[3]
                    tm.escribir_tags_ufulu(ruta_fisica, row[1], row[2], luz=row[3], estilo=genero_limpio, cues=cues, codigo_uf=codigo_uf)
                if genero_limpio not in ["REVISAR", "*", "GENERO DESCONOCIDO"]:
                    try:
                        self.db.registrar_estilo_en_genre_definitions(genero_limpio)
                    except Exception as e:
                        print(f"[TALLER] Error registrando estilo {genero_limpio}: {e}")
        except Exception as e:
            print(f"[DBG] Error al guardar estilo en {clave}: {e}")

    def _resolver_ruta_por_uf(self, codigo_uf):
        """Busca un archivo físico por su código UF usando el MAPA UFULU.
        Retorna la ruta completa o None si no se encuentra."""
        if not codigo_uf or not codigo_uf.startswith("UF-"):
            return None
        if hasattr(self, '_mapa_ufulu') and self._mapa_ufulu:
            entry = self._mapa_ufulu.get(codigo_uf)
            if entry:
                path = entry.get("path", "")
                if path and os.path.exists(path):
                    return path
        # Fallback: si no hay mapa, usar búsqueda en disco (legacy)
        if not hasattr(self, 'carpeta_raiz') or not self.carpeta_raiz:
            return None
        import core.tag_manager as tm
        for raiz, _, archs in os.walk(self.carpeta_raiz):
            for a in archs:
                if a.lower().endswith(('.mp3', '.flac', '.wav')):
                    path_candidato = os.path.join(raiz, a)
                    try:
                        tags = tm.leer_tags_completos(path_candidato)
                        if len(tags) > 5 and str(tags[5]) == codigo_uf:
                            return path_candidato
                    except Exception as e:
                        print(f"[TALLER] Error leyendo tags de {path_candidato}: {e}")
        return None

    def on_folder_open(self, index_or_path):
        """Abrir carpeta en el arbol de suministro."""
        pass  # Implementado en inject_taller_ui

    def auto_segmentar_handler(self):
        pass  # Implementado en inject_taller_ui

    def log_console(self, msg):
        print(f"[LOG] {msg}")
