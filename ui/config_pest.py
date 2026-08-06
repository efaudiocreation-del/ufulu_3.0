#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
config_pest.py - Mixin para la pestana "Configuracion"
"""
import os, json
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from utils.ufulu_style import get_ufulu_stylesheet, MonochromeScreen
from widgets.ufulu_widgets import PlasticLedButton
from ui.lateral_panel import RackGroupBox
from utils.ufulu_fonts import get_console_font, get_console_css, get_serigraphy_css
from utils.scale_manager import scale
from core.genre_definitions import ESTILOS_UFULU
from core.data_paths import get_data_dir


def _engine_config_path():
    return os.path.join(get_data_dir(), "engine_config.json")


class ConfigPestMixin:
    """Mixin que implementa init_config_ui y gestion de perfiles."""

    def init_config_ui(self):
        self._scroll_config = QScrollArea()
        self._scroll_config.setWidgetResizable(True)
        self._scroll_config.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self._scroll_config.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        class _ChasisConfig(QWidget):
            def paintEvent(self, ev):
                RackGroupBox._cargar_assets()
                if RackGroupBox._textura and not RackGroupBox._textura.isNull():
                    p = QPainter(self)
                    p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
                    p.end()
                super().paintEvent(ev)

        scroll_content = _ChasisConfig()
        self._scroll_config.setWidget(scroll_content)
        ly = QVBoxLayout(scroll_content)
        ly.setContentsMargins(15, 15, 15, 15)
        ly.setSpacing(15)

        ly_main = QVBoxLayout(self.tab_config)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(self._scroll_config)

        # GRUPO 2: PERFILES DE CURADURIA
        grp_perfiles = RackGroupBox("PERFILES DE CURADURIA")
        ly_perfiles_v = QVBoxLayout(grp_perfiles)
        ly_perfiles_v.setContentsMargins(10, 20, 10, 10)
        ly_perfiles_v.setSpacing(15)

        # ── Fila 1: Botones de perfil (size="small", ancho completo) ──
        perf_sel_ly = QHBoxLayout()
        perf_sel_ly.setSpacing(0)
        self.grupo_perfil_editar = QButtonGroup(self)
        self.grupo_perfil_editar.setExclusive(True)
        self._botones_perfil_editar = []
        for i in range(4):
            perf_sel_ly.addStretch()
            btn = PlasticLedButton(f"{i+1}", led_color="#4488FF", size="small")
            btn.setCheckable(True)
            btn.setToolTip(f"Seleccionar perfil {i+1} para editar su configuración")
            self.grupo_perfil_editar.addButton(btn, i)
            perf_sel_ly.addWidget(btn)
            self._botones_perfil_editar.append(btn)
        perf_sel_ly.addStretch()
        self._botones_perfil_editar[0].setChecked(True)
        self.grupo_perfil_editar.idClicked.connect(lambda idx: self._cargar_perfil_edicion(idx))
        ly_perfiles_v.addLayout(perf_sel_ly)

        # ── Fila 2: LUZ | MOMENTO | ESTILO (horizontal, botones centrados) ──
        grupos_ly = QHBoxLayout()
        grupos_ly.setSpacing(10)

        def _crear_grupo_botones(titulo, items, conn, tip=""):
            grupo = RackGroupBox(titulo)
            if tip:
                grupo.setToolTip(tip)
            ly2 = QHBoxLayout()
            ly2.setContentsMargins(5, 15, 5, 5)
            ly2.setSpacing(4)
            bg = QButtonGroup(self)
            bg.setExclusive(True)
            ly2.addStretch()
            for i, item in enumerate(items):
                btn = PlasticLedButton(item, led_color="#4488FF", size="xsmall")
                btn.setCheckable(True)
                if i == 0:
                    btn.setChecked(True)
                bg.addButton(btn, i)
                ly2.addWidget(btn)
            ly2.addStretch()
            bg.idClicked.connect(conn)
            grupo.setLayout(ly2)
            return grupo, bg

        grp_luz, self.bg_luz_conf = _crear_grupo_botones("LUZ", ["AMBOS", "DIA", "NOCHE"], lambda _: self._guardar_perfil_actual(), "Iluminación: AMBOS (día+noche), DIA o NOCHE")
        grupos_ly.addWidget(grp_luz, 1)
        grp_mom, self.bg_mom_conf = _crear_grupo_botones("MOMENTO", ["WARM-UP (APERTURA)", "PEAK (CENIT)", "CLOSING (CIERRE)"], lambda _: self._guardar_perfil_actual(), "Momento de la sesión: apertura, cenit o cierre")
        grupos_ly.addWidget(grp_mom, 1)
        grp_estilo, self.bg_estilo_conf = _crear_grupo_botones("ESTILO", ["TODOS"] + ESTILOS_UFULU, lambda _: self._guardar_perfil_actual(), "Estilo musical predominante del perfil")
        grupos_ly.addWidget(grp_estilo, 1)

        ly_perfiles_v.addLayout(grupos_ly)

        # ── Ocultos: DENSIDAD + DURACION (Curaduría los controla) ──
        ocultos_ly = QHBoxLayout()
        grp_den, self.bg_den_conf = _crear_grupo_botones("DENSIDAD", ["NORMAL", "RAPIDA", "LARGA"], lambda _: self._guardar_perfil_actual())
        grp_den.setVisible(False)
        ocultos_ly.addWidget(grp_den)
        self.in_dur_conf = QLineEdit("90")
        self.in_dur_conf.setFixedWidth(60); self.in_dur_conf.setObjectName("lcdSmall")
        self.in_dur_conf.setVisible(False)
        ocultos_ly.addWidget(self.in_dur_conf)
        ocultos_ly.addStretch()
        ly_perfiles_v.addLayout(ocultos_ly)

        ly.addWidget(grp_perfiles)

        # GRUPO 2b: PERFILES MASTERIZACION
        grp_master_perfiles = RackGroupBox("PERFILES MASTERIZACION")
        ly_master_perfiles = QVBoxLayout(grp_master_perfiles)
        ly_master_perfiles.setContentsMargins(10, 20, 10, 10)
        ly_master_perfiles.setSpacing(10)

        self._master_profile_group_config = QButtonGroup(self)
        self._master_profile_group_config.setExclusive(True)
        self._master_profile_buttons_config = []
        row_master = QHBoxLayout()
        row_master.setSpacing(8)
        row_master.addStretch()
        for i in range(6):
            btn = PlasticLedButton(f"P{i+1}", led_color="#4488FF", size="small")
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, n=i: self._cargar_perfil_master(n))
            self._master_profile_group_config.addButton(btn, i)
            row_master.addWidget(btn)
            self._master_profile_buttons_config.append(btn)
        row_master.addStretch()
        ly_master_perfiles.addLayout(row_master)

        self._lbl_master_profile_config = QLabel("Perfil activo: BÁSICO")
        self._lbl_master_profile_config.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css('9px')}")
        self._lbl_master_profile_config.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scr_master_cfg = MonochromeScreen(scanlines=True, titulo="MASTER")
        scr_master_cfg.setWidget(self._lbl_master_profile_config)
        ly_master_perfiles.addWidget(scr_master_cfg)

        ly.addWidget(grp_master_perfiles)

        # GRUPO 3: MOTOR FORENSE
        grp_forense = RackGroupBox("MOTOR FORENSE")
        ly_forense = QHBoxLayout(grp_forense)
        ly_forense.setContentsMargins(10, 20, 10, 10)
        ly_forense.setSpacing(10)

        self._cfg_workers = 4
        self._cfg_cluster_workers = 4
        def set_workers(v): self._cfg_workers = v; self._guardar_config_engine()

        def _crear_modulo(titulo, opciones, default_idx, callback, tip=""):
            """Crea un RackGroupBox con botones centrados, cada uno con callback(valor)."""
            grupo = RackGroupBox(titulo)
            if tip:
                grupo.setToolTip(tip)
            ly2 = QHBoxLayout()
            ly2.setContentsMargins(5, 15, 5, 5)
            ly2.setSpacing(4)
            bg = QButtonGroup(self)
            bg.setExclusive(True)
            ly2.addStretch()
            for i, (texto, valor) in enumerate(opciones):
                btn = PlasticLedButton(texto, led_color="#4488FF", size="xsmall")
                btn.setCheckable(True)
                if i == default_idx:
                    btn.setChecked(True)
                btn.clicked.connect(lambda chk, v=valor, cb=callback: cb(v))
                bg.addButton(btn, i)
                ly2.addWidget(btn)
            ly2.addStretch()
            grupo.setLayout(ly2)
            return grupo

        g_hilos = _crear_modulo("Hilos paralelos", [("1",1),("2",2),("4",4),("8",8)], 2, set_workers, "Número de hilos de CPU para extracción paralela")
        ly_forense.addWidget(g_hilos, 1)
        ly.addWidget(grp_forense)

        # GRUPO 4: NARRATIVA
        grp_narrativa = RackGroupBox("NARRATIVA")
        ly_narrativa = QHBoxLayout(grp_narrativa)
        ly_narrativa.setContentsMargins(10, 20, 10, 10)
        ly_narrativa.setSpacing(10)
        self._cfg_tiempo_rapida = 4; self._cfg_tiempo_normal = 6

        def st_r(v): self._cfg_tiempo_rapida = v; self._guardar_config_engine()
        def st_n(v): self._cfg_tiempo_normal = v; self._guardar_config_engine()

        ly_narrativa.addWidget(_crear_modulo("Tiempo (alta)", [("2 min",2),("4 min",4),("6 min",6)], 1, st_r, "Duración estimada por track en sesiones de alta densidad"), 1)
        ly_narrativa.addWidget(_crear_modulo("Tiempo (normal)", [("4 min",4),("6 min",6),("8 min",8)], 1, st_n, "Duración estimada por track en sesiones de densidad normal"), 1)
        ly.addWidget(grp_narrativa)

        # GRUPO 4b: MONTAJE
        grp_montaje = RackGroupBox("MONTAJE")
        ly_montaje = QHBoxLayout(grp_montaje)
        ly_montaje.setContentsMargins(10, 20, 10, 10)
        ly_montaje.setSpacing(10)

        self._cfg_noise_reduction = 80
        self._cfg_silence_threshold = 2
        self._cfg_fade_in = 2
        self._cfg_fade_out = 3
        self._cfg_normalize_target = -1
        def set_noise(v): self._cfg_noise_reduction = v; self._guardar_config_engine()
        def set_silence(v): self._cfg_silence_threshold = v; self._guardar_config_engine()
        def set_fadein(v): self._cfg_fade_in = v; self._guardar_config_engine()
        def set_fadeout(v): self._cfg_fade_out = v; self._guardar_config_engine()
        def set_normtarget(v): self._cfg_normalize_target = v; self._guardar_config_engine()

        ly_montaje.addWidget(_crear_modulo("Reduccion ruido", [("50%",50),("65%",65),("80%",80),("95%",95)], 2, set_noise, "Intensidad de la reducción de ruido de fondo"), 1)
        ly_montaje.addWidget(_crear_modulo("Umbral silencio", [("Bajo",1),("Medio",2),("Alto",3)], 1, set_silence, "Sensibilidad del detector de silencio"), 1)
        ly_montaje.addWidget(_crear_modulo("Fade in", [("1s",1),("2s",2),("4s",4)], 1, set_fadein, "Duración del fundido de entrada"), 1)
        ly_montaje.addWidget(_crear_modulo("Fade out", [("2s",2),("3s",3),("6s",6)], 1, set_fadeout, "Duración del fundido de salida"), 1)
        ly_montaje.addWidget(_crear_modulo("Normalizar a", [("-0.5 dB",-0.5),("-1 dB",-1),("-3 dB",-3)], 1, set_normtarget, "Nivel máximo de normalización"), 1)
        ly.addWidget(grp_montaje)

        # GRUPO 5: DISTRIBUCION
        grp_dist = RackGroupBox("DISTRIBUCION")
        ly_dist = QHBoxLayout(grp_dist)
        ly_dist.setContentsMargins(10, 20, 10, 10)
        ly_dist.setSpacing(10)

        self._cfg_mp3_bitrate = 320
        self._cfg_wav_depth = 16
        self._cfg_flac_compression = 5
        self._cfg_output_folder = ""
        def set_mp3_br(v): self._cfg_mp3_bitrate = v; self._guardar_config_engine()
        def set_wav_depth(v): self._cfg_wav_depth = v; self._guardar_config_engine()
        def set_flac_comp(v): self._cfg_flac_compression = v; self._guardar_config_engine()

        ly_dist.addWidget(_crear_modulo("Bitrate MP3", [("128",128),("256",256),("320",320)], 2, set_mp3_br, "Calidad de compresión MP3"), 1)
        ly_dist.addWidget(_crear_modulo("Bits WAV", [("16",16),("24",24),("32",32)], 0, set_wav_depth, "Profundidad de bits para WAV"), 1)
        ly_dist.addWidget(_crear_modulo("FLAC compr.", [("0",0),("3",3),("5",5),("8",8)], 2, set_flac_comp, "Nivel de compresión FLAC"), 1)
        # Carpeta de salida
        ruta_mod = RackGroupBox("Carpeta salida")
        ruta_mod.setToolTip("Carpeta donde se guardarán los archivos exportados por defecto")
        ruta_ly = QVBoxLayout(ruta_mod)
        ruta_ly.setContentsMargins(5, 15, 5, 5)
        self._cfg_output_label = QLabel("(usar diálogo)")
        self._cfg_output_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._cfg_output_label.setStyleSheet(f"color:#00ff41; background:transparent; {get_console_css('8px')}")
        ruta_ly.addWidget(self._cfg_output_label)
        btn_ruta = PlasticLedButton("...", led_color="#FFAA44", size="xsmall")
        btn_ruta.setToolTip("Seleccionar carpeta de salida por defecto")
        btn_ruta.clicked.connect(self._sel_output_folder)
        ruta_ly.addWidget(btn_ruta, alignment=Qt.AlignmentFlag.AlignCenter)
        ly_dist.addWidget(ruta_mod)
        ly.addWidget(grp_dist)

        # GRUPO 6: BASE DE DATOS
        grp_db = RackGroupBox("BASE DE DATOS")
        ly_db = QHBoxLayout(grp_db)
        ly_db.setContentsMargins(10, 20, 10, 10)
        ly_db.setSpacing(10)

        self._cfg_historial = 50

        def set_historial(v): self._cfg_historial = v; self._guardar_config_engine()
        ly_db.addWidget(_crear_modulo("Limite historial", [("20",20),("50",50),("100",100),("200",200)], 1, set_historial, "Número máximo de sesiones guardadas"), 1)
        ly.addWidget(grp_db)

        scale.scale_changed.connect(self._resize_config)
        self._cargar_config_engine()

        ly.addStretch()

    def _guardar_config_engine(self):
        datos = {
            "ventana": self._cfg_ventana,
            "resolucion": self._cfg_resolucion,
            "workers": self._cfg_workers,
            "blocksize": self._cfg_blocksize,
            "crossfader": self._cfg_crossfader,
            "samplerate": self._cfg_samplerate,
            "cluster_workers": self._cfg_cluster_workers,
            "tiempo_rapida": self._cfg_tiempo_rapida,
            "tiempo_normal": self._cfg_tiempo_normal,
            "noise_reduction": self._cfg_noise_reduction,
            "silence_threshold": self._cfg_silence_threshold,
            "fade_in": self._cfg_fade_in,
            "fade_out": self._cfg_fade_out,
            "normalize_target": self._cfg_normalize_target,
            "mp3_bitrate": self._cfg_mp3_bitrate,
            "wav_depth": self._cfg_wav_depth,
            "flac_compression": self._cfg_flac_compression,
            "output_folder": self._cfg_output_folder,
            "historial": self._cfg_historial,
        }
        try:
            with open(_engine_config_path(), "w", encoding="utf-8") as f:
                json.dump(datos, f, indent=2)
        except Exception:
            pass

    def _cargar_config_engine(self):
        try:
            with open(_engine_config_path(), "r", encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            datos = {}
        self._cfg_ventana = datos.get("ventana", 20)
        self._cfg_resolucion = datos.get("resolucion", 3000)
        self._cfg_workers = datos.get("workers", 4)
        self._cfg_blocksize = datos.get("blocksize", 1024)
        self._cfg_crossfader = datos.get("crossfader", 1.2)
        self._cfg_samplerate = datos.get("samplerate", 44100)
        self._cfg_cluster_workers = datos.get("cluster_workers", 4)
        self._cfg_tiempo_rapida = datos.get("tiempo_rapida", 4)
        self._cfg_tiempo_normal = datos.get("tiempo_normal", 6)
        self._cfg_noise_reduction = datos.get("noise_reduction", 80)
        self._cfg_silence_threshold = datos.get("silence_threshold", 2)
        self._cfg_fade_in = datos.get("fade_in", 2)
        self._cfg_fade_out = datos.get("fade_out", 3)
        self._cfg_normalize_target = datos.get("normalize_target", -1)
        self._cfg_mp3_bitrate = datos.get("mp3_bitrate", 320)
        self._cfg_wav_depth = datos.get("wav_depth", 16)
        self._cfg_flac_compression = datos.get("flac_compression", 5)
        self._cfg_output_folder = datos.get("output_folder", "")
        self._cfg_historial = datos.get("historial", 50)
        if self._cfg_output_folder and hasattr(self, '_cfg_output_label'):
            self._cfg_output_label.setText(self._cfg_output_folder)

    def _resize_config(self):
        pass

    def _sel_output_folder(self):
        ruta = QFileDialog.getExistingDirectory(self._cfg_output_label, "Carpeta de salida")
        if ruta:
            self._cfg_output_folder = ruta
            self._cfg_output_label.setText(ruta)
            self._guardar_config_engine()

