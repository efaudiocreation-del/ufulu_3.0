#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
curaduria_pest.py - Mixin de logica para la pestana "Curaduria".
La UI se inyecta desde ui_injection/curaduria_ui.py
"""
import os, json
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from datetime import datetime
from core.data_paths import get_data_dir


def _perfiles_path():
    return os.path.join(get_data_dir(), "curaduria_profiles.json")


class CuraduriaPestMixin:
    """Mixin que implementa la logica de Curaduria.
    init_curaduria_ui se inyecta desde ui_injection/curaduria_ui.py"""

    # ===================================================================
    # EXPORTACION
    # ===================================================================
    def _exportar_plan_txt(self):
        from utils.playlist_exporters import exportar_txt
        ruta = QFileDialog.getSaveFileName(
            self, "GUARDAR PLAN DE VUELO",
            os.path.join(os.path.expanduser("~"), "Desktop",
                         f"plan_de_vuelo_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"),
            "Archivo de texto (*.txt)"
        )
        if not ruta or not ruta[0]:
            return
        ruta_salida = ruta[0]
        exportar_txt(self.current_playlist_data, ruta_salida, params={
            "luz": self.cb_luz.currentText(),
            "momento": self.cb_mom.currentText(),
            "estilo": self.cb_estilo_cur.currentText(),
            "densidad": self.cb_den.currentText(),
            "duracion": self.in_dur.text()
        })

    # ===================================================================
    # MENU CONTEXTUAL
    # ===================================================================
    def _cur_menu_contextual(self, pos):
        menu = QMenu()
        a = menu.addAction("Cargar lista en reproductor")
        a.triggered.connect(self._cur_cargar_playlist_reproductor)
        menu.exec(self.tabla_cur.viewport().mapToGlobal(pos))

    # ===================================================================
    # BUSQUEDA DE ARCHIVO POR UF
    # ===================================================================
    def _buscar_archivo_por_uf(self, codigo_uf):
        if not codigo_uf or not str(codigo_uf).startswith("UF-"):
            return None
        if not hasattr(self, 'carpeta_raiz') or not self.carpeta_raiz:
            return None
        import core.tag_manager as tm
        for raiz, _, archs in os.walk(self.carpeta_raiz):
            for a in archs:
                if a.lower().endswith(('.mp3', '.flac', '.wav')):
                    path_candidato = os.path.join(raiz, a)
                    try:
                        tags = tm.leer_tags_completos(path_candidato)
                        if len(tags) > 5 and str(tags[5]) == str(codigo_uf):
                            return path_candidato
                    except:
                        pass
        return None

    # ===================================================================
    # CARGAR PLAYLIST COMPLETA EN REPRODUCTOR
    # ===================================================================
    def _cur_cargar_playlist_reproductor(self):
        rutas = []
        for item in self.current_playlist_data:
            d = item.get("data", [])
            if d:
                codigo_uf = d[5] if len(d) > 5 else d[0]
                ruta = self._buscar_archivo_por_uf(codigo_uf)
                if ruta:
                    rutas.append(ruta)
        if rutas:
            self.reproductor.cargar_playlist(rutas)

    # ===================================================================
    # DOBLE CLICK EN TABLA -> CARGAR TEMA EN REPRODUCTOR
    # ===================================================================
    def _cur_doble_click_tema(self, index):
        try:
            row = index.row()
            if row < len(self.current_playlist_data):
                item_data = self.current_playlist_data[row].get("data", [])
                if item_data:
                    codigo_uf = item_data[5] if len(item_data) > 5 else item_data[0]
                    ruta = self._buscar_archivo_por_uf(codigo_uf)
                    if ruta:
                        self.reproductor.cargar_tema(str(ruta))
        except Exception as e:
            print(f"[CURADURIA] Error: {e}")

    # ===================================================================
    # FEEDBACK DE GENERACION
    # ===================================================================
    def run_curaduria_feedback(self):
        self.btn_gen.setText("PROCESANDO NARRATIVA...")
        self.btn_gen.setEnabled(False)
        QTimer.singleShot(100, self.run_curaduria)

    def run_curaduria(self):
        QTimer.singleShot(10, self._run_curaduria_impl)

    # ===================================================================
    # GENERACION DEL PLAN DE VUELO
    # ===================================================================
    def _run_curaduria_impl(self):
        import core.curaduria_engine as curaduria_engine
        try:
            if self._cache_cargado and self.cache_metadatos:
                pool = []
                for key, p in self.cache_metadatos.items():
                    pool.append((
                        p.get("nombre", ""), p.get("bpm", "0"),
                        p.get("funcion", "-"), p.get("iluminacion", "NOCHE"),
                        p.get("estilo", "*"), p.get("codigo_uf", ""),
                        int(p.get("energia", 5)), p.get("key_camelot", "-"),
                        int(p.get("confidence", 0)),
                    ))
            else:
                pool = self.db.get_inventory_existentes()

            if not pool or len(pool) < 5:
                QMessageBox.warning(self, "CURADURIA", "STOCK INSUFICIENTE.")
                self.btn_gen.setText("GENERAR PLAN DE VUELO")
                self.btn_gen.setEnabled(True)
                return

            cfg = self._config_activa
            duracion_widget = self.in_dur.text().strip()
            if not duracion_widget or not duracion_widget.isdigit():
                duracion_widget = cfg.get('duracion', '90')
            densidad_widget = self.cb_den.currentText() if hasattr(self, 'cb_den') else cfg.get('densidad', 'NORMAL')
            config = {
                'luz': cfg.get('luz', 'DIA'),
                'duracion': duracion_widget,
                'densidad': densidad_widget,
                'momento': cfg.get('momento', 'WARM-UP (APERTURA)'),
                'estilo': cfg.get('estilo', 'TODOS'),
                'estilos_lista': cfg.get('estilos_lista', ['TODOS']),
                'usar_semilla': self.chk_semilla.isChecked(),
                'semilla': self.current_codigo_uf if hasattr(self, 'current_codigo_uf') else '',
                'perfil': cfg.get('luz', 'DIA'),
                'tiempo_rapida': getattr(self, '_cfg_tiempo_rapida', 4),
                'tiempo_normal': getattr(self, '_cfg_tiempo_normal', 6),
            }

            self.current_playlist_data = curaduria_engine.generar_sesion_ufulu(pool, config)

            self.tabla_cur.setRowCount(0)
            self.tabla_cur.setSortingEnabled(False)
            self.tabla_cur.blockSignals(True)

            from utils.ufulu_fonts import get_console_font
            _font = get_console_font(9, bold=False)
            for item in self.current_playlist_data:
                r = self.tabla_cur.rowCount()
                self.tabla_cur.insertRow(r)
                d_track = item['data']
                valores = [
                    item['tiempo'], item['acto'],
                    os.path.basename(str(d_track[0])),
                    f"{d_track[1]} BPM", item['motivo']
                ]
                for col, val in enumerate(valores):
                    it = QTableWidgetItem(str(val))
                    it.setFont(_font)
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.tabla_cur.setItem(r, col, it)

            self.tabla_cur.blockSignals(False)
            self.tabla_cur.sortItems(0, Qt.SortOrder.AscendingOrder)
            self.tabla_cur.setSortingEnabled(True)
            self.tabla_cur.viewport().update()

        except Exception as e:
            print(f"Fallo en motor narrativo: {e}")
        finally:
            self.btn_gen.setText("GENERAR PLAN DE VUELO")
            self.btn_gen.setEnabled(True)

    # ===================================================================
    # PERFILES
    # ===================================================================
    def _cargar_perfil(self, numero):
        perfil_path = _perfiles_path()
        if not os.path.exists(perfil_path):
            default = {
                "1": {"luz": "DIA", "momento": "WARM-UP (APERTURA)", "densidad": "NORMAL", "estilo": "Kwaito Amapiano", "duracion": "90"},
                "2": {"luz": "NOCHE", "momento": "PEAK (CENIT)", "densidad": "RAPIDA", "estilo": "Sgubhu", "duracion": "60"},
                "3": {"luz": "DIA", "momento": "CLOSING (CIERRE)", "densidad": "LARGA", "estilo": "Bacardi", "duracion": "120"},
                "4": {"luz": "AMBOS", "momento": "WARM-UP (APERTURA)", "densidad": "NORMAL", "estilo": "TODOS", "duracion": "90"}
            }
            with open(perfil_path, "w", encoding="utf-8") as f:
                json.dump(default, f, indent=2)
        with open(perfil_path, "r", encoding="utf-8") as f:
            perfiles = json.load(f)
        self._config_activa = perfiles.get(str(numero), perfiles.get('1', {}))
        for i, btn in enumerate(self.botones_perfil):
            if i == numero - 1:
                btn.setChecked(True)
            else:
                btn.setChecked(False)

    # ===================================================================
    # PERFILES DE EDICION
    # ===================================================================
    def _cargar_perfil_edicion(self, idx):
        numero = str(idx + 1)
        perfil_path = _perfiles_path()
        if os.path.exists(perfil_path):
            with open(perfil_path, "r", encoding="utf-8") as f:
                perfiles = json.load(f)
        perfil = perfiles.get(numero, {})
        for i, btn in enumerate(self._botones_perfil_editar):
            btn.setChecked(i == idx)
        for btn in self.bg_luz_conf.buttons():
            btn.setChecked(btn.text() == perfil.get("luz", "DIA"))
        for btn in self.bg_mom_conf.buttons():
            btn.setChecked(btn.text() == perfil.get("momento", "WARM-UP (APERTURA)"))
        for btn in self.bg_den_conf.buttons():
            btn.setChecked(btn.text() == perfil.get("densidad", "NORMAL"))
        for btn in self.bg_estilo_conf.buttons():
            btn.setChecked(btn.text() == perfil.get("estilo", "TODOS"))
        self.in_dur_conf.setText(perfil.get("duracion", "90"))

    def _guardar_perfil_actual(self):
        idx = self.grupo_perfil_editar.checkedId()
        if idx < 0:
            idx = 0
        numero = str(idx + 1)
        perfil_path = _perfiles_path()
        try:
            with open(perfil_path, "r", encoding="utf-8") as f:
                perfiles = json.load(f)
        except:
            perfiles = {}
        luz_btn = self.bg_luz_conf.checkedButton()
        mom_btn = self.bg_mom_conf.checkedButton()
        den_btn = self.bg_den_conf.checkedButton()
        est_btn = self.bg_estilo_conf.checkedButton()
        perfiles[numero] = {
            "luz": luz_btn.text() if luz_btn else "DIA",
            "momento": mom_btn.text() if mom_btn else "WARM-UP (APERTURA)",
            "densidad": den_btn.text() if den_btn else "NORMAL",
            "estilo": est_btn.text() if est_btn else "TODOS",
            "duracion": self.in_dur_conf.text()
        }
        with open(perfil_path, "w", encoding="utf-8") as f:
            json.dump(perfiles, f, indent=2)
        self._config_activa = perfiles[numero]