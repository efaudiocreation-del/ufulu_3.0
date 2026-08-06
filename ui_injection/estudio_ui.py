# estudio_ui.py - PESTAÑA ESTUDIO UFULU v33.7
# Montaje, Masterizacion y Distribucion - Audio compartido en memoria
# FLUJO:
#   1. Cargar audio una vez (WAV/FLAC) -> PestEstudio.audio_original, PestEstudio.audio_actual
#   2. Cada pestana (montaje/masterizacion) procesa sobre audio_actual en memoria
#   3. "Fijar cambios" -> guarda punto de control, aplica transformacion a audio_actual
#   4. "Deshacer" -> restaura audio_actual desde el ultimo punto de control
#   5. Solo "EXPORTAR" en Distribucion escribe a disco (WAV/MP3)

import os
import json
import numpy as np
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from scipy import signal
import soundfile as sf
import librosa

# ============================================================
# LIBRERIA DE PROCESAMIENTO (operaciones sobre numpy arrays)
# ============================================================

def procesar_montaje(data, sr, opciones):
    #Aplica operaciones de montaje sobre un array numpy.
    #Retorna (data_procesada, sr).
    # Si es estereo, trabajar en mono para ciertos procesos, luego restaurar
    es_estereo = len(data.shape) > 1
    if es_estereo:
        data_mono = data.mean(axis=1)
    else:
        data_mono = data

    # 1. Eliminar ruido de fondo (noisereduce opcional)
    if opciones.get("eliminar_ruido", False):
        try:
            import noisereduce as nr
            data_mono = nr.reduce_noise(y=data_mono, sr=sr, prop_decrease=0.8,
                                         n_fft=2048, time_mask_smooth_ms=50, use_tqdm=False)
        except ImportError:
            print("[MONTAJE] noisereduce no instalado, saltando eliminacion de ruido")

    # 2. Eliminar silencios inicio/fin
    if opciones.get("eliminar_silencios", False):
        # Detectar umbral RMS
        umbral = 0.02
        frame_len = int(sr * 0.05)  # 50ms
        hop_len = int(sr * 0.01)    # 10ms
        rms = librosa.feature.rms(y=data_mono, frame_length=frame_len, hop_length=hop_len)[0]
        # Encontrar primer y ultimo frame por encima del umbral
        idx_activos = np.where(rms > umbral)[0]
        if len(idx_activos) > 0:
            inicio = max(0, idx_activos[0] * hop_len - frame_len // 2)
            fin = min(len(data_mono), idx_activos[-1] * hop_len + frame_len // 2)
            data_mono = data_mono[inicio:fin]

    # 3. Eliminar silencios internos
    if opciones.get("eliminar_silencios_internos", False):
        frame_len = int(sr * 0.1)  # 100ms
        hop_len = int(sr * 0.05)   # 50ms
        rms = librosa.feature.rms(y=data_mono, frame_length=frame_len, hop_length=hop_len)[0]
        umbral = 0.02
        mascara = rms > umbral
        # Expandir mascara para mantener transiciones
        mascara = np.convolve(mascara.astype(float), np.ones(5), mode='same') > 0
        # Reconstruir audio manteniendo solo frames activos
        indices_activos = np.where(mascara)[0]
        if len(indices_activos) > 0:
            inicio = max(0, indices_activos[0] * hop_len)
            fin = min(len(data_mono), indices_activos[-1] * hop_len + frame_len)
            # Mantener solo segmentos activos con pequenos puentes
            segmentos = []
            ultimo_fin = 0
            for i in range(1, len(mascara)):
                if mascara[i] and not mascara[i-1]:  # inicio de segmento
                    segmentos.append(int(i * hop_len))
                elif not mascara[i] and mascara[i-1]:  # fin de segmento
                    if segmentos:
                        inicio_seg = segmentos.pop()
                        fin_seg = int(i * hop_len + frame_len)
                        segmentos.append((inicio_seg, fin_seg))
            # Unir segmentos
            if segmentos:
                partes = [data_mono[s[0]:s[1]] for s in segmentos]
                if partes:
                    data_mono = np.concatenate(partes)

    # 4. Convertir a mono (si se pide y es estereo)
    if opciones.get("convertir_mono", False) and es_estereo:
        data = np.expand_dims(data_mono, axis=1)
        es_estereo = False  # ahora es mono

    # 5. Fade in (2s)
    if opciones.get("fade_in", False):
        fade_len = min(2 * sr, len(data_mono))
        if fade_len > 0:
            curva = np.linspace(0, 1, fade_len)
            if es_estereo:
                for ch in range(data.shape[1]):
                    data[:fade_len, ch] *= curva
            else:
                data_mono[:fade_len] *= curva

    # 6. Fade out (3s)
    if opciones.get("fade_out", False):
        fade_len = min(3 * sr, len(data_mono))
        if fade_len > 0:
            curva = np.linspace(1, 0, fade_len)
            if es_estereo:
                for ch in range(data.shape[1]):
                    data[-fade_len:, ch] *= curva
            else:
                data_mono[-fade_len:] *= curva

    # 7. Normalizar volumen (-1 dB)
    if opciones.get("normalizar", False):
        if es_estereo:
            pico = np.max(np.abs(data))
        else:
            pico = np.max(np.abs(data_mono))
        if pico > 0:
            target = 10 ** (-1 / 20)  # -1 dB
            ganancia = target / pico
            if es_estereo:
                data *= ganancia
            else:
                data_mono *= ganancia

    # Reconstruir si se trabajo en mono y el original era estereo
    if es_estereo and not opciones.get("convertir_mono", False):
        # data ya se modifico in-place
        pass
    elif es_estereo and opciones.get("convertir_mono", False):
        data = np.expand_dims(data_mono, axis=1)
        es_estereo = False

    resultado = data if es_estereo else data_mono
    return resultado, sr

def procesar_cadena_plugins(data, sr, config_cadena):
    """Aplica una cadena de plugins (pedalboard) sobre un array numpy.
    Si pedalboard no esta instalado, muestra un mensaje.
    """
    try:
        from pedalboard import Pedalboard
        import importlib
        plugins = []
        for cfg in config_cadena:
            nombre = cfg["nombre"]
            params = cfg["params"]
            vst_path = cfg.get("vst_path")

            if vst_path:
                try:
                    from pedalboard import load_plugin
                    plugin = load_plugin(vst_path)
                    for param, valor in params.items():
                        if hasattr(plugin, param):
                            setattr(plugin, param, valor)
                    plugins.append(plugin)
                except Exception as e:
                    print(f"[MASTER] Error VST {vst_path}: {e}")
                    continue
            else:
                plugin = _crear_plugin_nativo(nombre, params)
                if plugin:
                    plugins.append(plugin)

        if not plugins:
            return data, sr  # Sin cambios

        board = Pedalboard(plugins)
        # Procesar en chunks para no saturar memoria
        chunk_duration = 30
        chunk_size = int(chunk_duration * sr)
        resultado_chunks = []
        for inicio in range(0, len(data), chunk_size):
            chunk = data[inicio:inicio + chunk_size]
            procesado = board(chunk, sr, reset=(inicio == 0))
            resultado_chunks.append(procesado)
        return np.concatenate(resultado_chunks), sr

    except ImportError:
        print("[MASTER] pedalboard no instalado. Saltando cadena de efectos.")
        return data, sr

def _crear_plugin_nativo(nombre, params):
    #Crea una instancia de plugin nativo de pedalboard
    try:
        from pedalboard import (NoiseGate, HighpassFilter, LowpassFilter, Compressor,
                                 Limiter, Gain, Expander, Distortion,
                                 Reverb, Delay, PitchShift, Chorus, Phaser, Flanger)
        mapa = {
            "NoiseGate": NoiseGate, "HighpassFilter": HighpassFilter,
            "LowpassFilter": LowpassFilter, "Compressor": Compressor,
            "Limiter": Limiter, "Gain": Gain, "Expander": Expander,
            "Distortion": Distortion, "Reverb": Reverb, "Delay": Delay,
            "PitchShift": PitchShift, "Chorus": Chorus, "Phaser": Phaser,
            "Flanger": Flanger,
        }
        if nombre not in mapa:
            return None
        clase = mapa[nombre]
        kwargs = {}
        for param, valor in params.items():
            # Limpiar nombre de parametro para que coincida con pedalboard
            param_clean = param.replace(" ", "_").lower()
            kwargs[param_clean] = valor
        return clase(**kwargs)
    except Exception as e:
        print(f"[MASTER] Error creando plugin {nombre}: {e}")
        return None


# ============================================================
# RUTA DE PLUGINS VST3 + ESCANEO AUTOMATICO
# ============================================================
CARPETA_VST = os.path.join(os.path.expanduser("~"), "Documents", "UFULU", "vst_plugins")

def escanear_vst3(carpeta=None):
    """Escanea recursivamente la carpeta vst_plugins en busca de archivos .vst3.
    Retorna una lista de (nombre_plugin, ruta_completa).
    """
    if carpeta is None:
        carpeta = CARPETA_VST
    plugins = []
    if not os.path.isdir(carpeta):
        print(f"[VST] Carpeta no encontrada: {carpeta}")
        return plugins
    try:
        for root, dirs, files in os.walk(carpeta):
            for f in files:
                if f.lower().endswith(".vst3"):
                    nombre = os.path.splitext(f)[0]
                    ruta = os.path.join(root, f)
                    plugins.append((nombre, ruta))
    except Exception as e:
        print(f"[VST] Error escaneando {carpeta}: {e}")
    return plugins

# Cache global de VST3 escaneados (se llena en inicializar_cache_vst)
_VST3_CACHE = []

def inicializar_cache_vst():
    #"""Escanea la carpeta vst_plugins y guarda los resultados en _VST3_CACHE.
    #Se llama desde la pantalla de carga (PantallaCarga) para que los VSTs
    #aparezcan automaticamente en el dialogo de anadir plugins sin necesidad
    #de navegacion manual.
    
    global _VST3_CACHE
    _VST3_CACHE = escanear_vst3()
    print(f"[VST] Escaneados {len(_VST3_CACHE)} plugins VST3")
    return _VST3_CACHE

def construir_dict_plugins_con_vst():
    #Construye el diccionario PLUGINS_DISPONIBLES fusionando los plugins
    #nativos de pedalboard con los VST3 descubiertos en la carpeta vst_plugins.
    
    plugins = {}
    # Plugins nativos de pedalboard
    plugins["NoiseGate"] = {"params": {"threshold_db": (-80, 0, -40), "release_ms": (10, 500, 50)}}
    plugins["HighpassFilter"] = {"params": {"cutoff_frequency_hz": (20, 500, 30)}}
    plugins["LowpassFilter"] = {"params": {"cutoff_frequency_hz": (1000, 20000, 18000)}}
    plugins["Compressor"] = {"params": {"threshold_db": (-60, 0, -16), "ratio": (1, 20, 3), "attack_ms": (1, 100, 10), "release_ms": (10, 1000, 100)}}
    plugins["Limiter"] = {"params": {"threshold_db": (-20, 0, -2), "release_ms": (10, 500, 100)}}
    plugins["Gain"] = {"params": {"gain_db": (-30, 30, 0)}}
    plugins["Expander"] = {"params": {"threshold_db": (-80, 0, -40), "ratio": (1, 10, 2)}}
    plugins["Distortion"] = {"params": {"drive_db": (0, 30, 10)}}
    plugins["Reverb"] = {"params": {"room_size": (0.0, 1.0, 0.5), "wet_level_db": (-30, 0, -10)}}
    plugins["Delay"] = {"params": {"delay_seconds": (0.01, 2.0, 0.25), "wet_level_db": (-30, 0, -5)}}
    plugins["PitchShift"] = {"params": {"shift_semitones": (-12, 12, 0)}}
    plugins["Chorus"] = {"params": {"rate_hz": (0.1, 5.0, 1.0), "depth": (0.0, 1.0, 0.5)}}
    plugins["Phaser"] = {"params": {"rate_hz": (0.1, 10.0, 0.5), "depth": (0.0, 1.0, 0.5)}}
    plugins["Flanger"] = {"params": {"rate_hz": (0.1, 10.0, 0.5), "depth": (0.0, 1.0, 0.5)}}
    # VST3 escaneados (se agregan automaticamente si el cache fue inicializado)
    for nombre, ruta in _VST3_CACHE:
        plugins[nombre] = {"vst": True, "_ruta": ruta, "params": {}}
    return plugins

# PLUGINS_DISPONIBLES se construye dinamicamente, incluyendo VSTs cacheados
# NOTA: Se reconstruye cada vez que se necesite, no solo al importar,
#       para que los VSTs escaneados en inicializar_cache_vst() estén disponibles.
_PLUGINS_DISPONIBLES = None

def obtener_plugins_disponibles():
    global _PLUGINS_DISPONIBLES
    _PLUGINS_DISPONIBLES = construir_dict_plugins_con_vst()
    return _PLUGINS_DISPONIBLES

PLUGINS_DISPONIBLES = obtener_plugins_disponibles()

# ============================================================
# PLUGIN WIDGET (una instancia en la cadena)
# ============================================================
class PluginWidget(QFrame):
    #Widget que representa un plugin en la cadena de efectos
    senal_mover_arriba = pyqtSignal(object)
    senal_mover_abajo = pyqtSignal(object)
    senal_eliminar = pyqtSignal(object)
    senal_seleccionado = pyqtSignal(object)
    senal_parametro_cambiado = pyqtSignal()

    def __init__(self, nombre_plugin, params, parent=None):
        super().__init__(parent)
        self.nombre = nombre_plugin
        self.params = params
        self.vst_path = None
        self.setFrameStyle(QFrame.Shape.Box)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setAcceptDrops(True)
        self.setAcceptDrops(True)
        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(8, 4, 8, 4)
        ly.setSpacing(2)
        cab = QHBoxLayout()
        lbl = QLabel(f"\u25a0 {self.nombre}")
        cab.addWidget(lbl)
        cab.addStretch()
        btn_up = QPushButton("\u25b2")
        btn_up.setFixedSize(22, 22)
        btn_up.setToolTip("Mover arriba")
        btn_up.clicked.connect(lambda: self.senal_mover_arriba.emit(self))
        cab.addWidget(btn_up)
        btn_down = QPushButton("\u25bc")
        btn_down.setFixedSize(22, 22)
        btn_down.setToolTip("Mover abajo")
        btn_down.clicked.connect(lambda: self.senal_mover_abajo.emit(self))
        cab.addWidget(btn_down)
        btn_del = QPushButton("\u00d7")
        btn_del.setFixedSize(22, 22)
        btn_del.setToolTip("Eliminar plugin")
        btn_del.clicked.connect(lambda: self.senal_eliminar.emit(self))
        cab.addWidget(btn_del)
        ly.addLayout(cab)
        for param, (vmin, vmax, vdef) in self.params.items():
            fila = QHBoxLayout()
            lbl_p = QLabel(param)
            lbl_p.setFixedWidth(120)
            fila.addWidget(lbl_p)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(int(vmin * 100), int(vmax * 100))
            slider.setValue(int(vdef * 100))
            slider.setFixedWidth(120)
            fila.addWidget(slider)
            lbl_val = QLabel(str(vdef))
            lbl_val.setFixedWidth(50)
            fila.addWidget(lbl_val)
            slider.valueChanged.connect(
                lambda v, l=lbl_val, es_float=isinstance(vdef, float):
                    l.setText(f"{v/100:.2f}" if es_float else f"{v/100:.0f}")
            )
            slider.valueChanged.connect(lambda: self.senal_parametro_cambiado.emit())
            ly.addLayout(fila)
            self.mousePressEvent = lambda e: self.senal_seleccionado.emit(self)

    def obtener_params(self):
        resultado = {}
        for param, (vmin, vmax, vdef) in self.params.items():
            for i in range(self.layout().count()):
                item = self.layout().itemAt(i)
                if isinstance(item, QHBoxLayout):
                    for j in range(item.count()):
                        w = item.itemAt(j).widget()
                        if isinstance(w, QSlider):
                            valor = w.value() / 100.0
                            if isinstance(vdef, int):
                                valor = int(valor)
                            else:
                                valor = round(valor, 2)
                            resultado[param] = valor
                            break
        return resultado

# ============================================================
# CADENA DE EFECTOS
# ============================================================
class CadenaEfectos(QWidget):
    senal_cadena_cambiada = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.plugins = []
        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 0, 0, 0)
        ly.setSpacing(4)
        barra = QHBoxLayout()
        lbl = QLabel("CADENA DE MASTERIZACION")
        barra.addWidget(lbl)
        barra.addStretch()
        btn_add = QPushButton("+ Anadir plugin")
        btn_add.clicked.connect(self._abrir_dialogo_anadir)
        barra.addWidget(btn_add)
        btn_clear = QPushButton("Limpiar")
        btn_clear.clicked.connect(self._limpiar)
        barra.addWidget(btn_clear)
        ly.addLayout(barra)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidgetResizable(True)
        cont = QWidget()
        self.ly_plugins = QVBoxLayout(cont)
        self.ly_plugins.setContentsMargins(4, 4, 4, 4)
        self.ly_plugins.setSpacing(4)
        self.ly_plugins.addStretch()
        self.scroll.setWidget(cont)
        ly.addWidget(self.scroll, 1)

    def _abrir_dialogo_anadir(self):
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Anadir plugin")
        dialogo.setFixedSize(300, 400)
        ly = QVBoxLayout(dialogo)
        lbl = QLabel("Selecciona un plugin:")
        ly.addWidget(lbl)
        lista = QListWidget()
        for nombre in PLUGINS_DISPONIBLES.keys():
            item = QListWidgetItem(nombre)
            if PLUGINS_DISPONIBLES[nombre].get("vst"):
                item.setForeground(QColor("#ffaa00"))
            lista.addItem(item)
        ly.addWidget(lista)
        btn_ly = QHBoxLayout()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(dialogo.reject)
        btn_add = QPushButton("Anadir")
        btn_add.clicked.connect(dialogo.accept)
        btn_ly.addWidget(btn_cancel)
        btn_ly.addWidget(btn_add)
        ly.addLayout(btn_ly)
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            item = lista.currentItem()
            if item:
                nombre = item.text()
                info = PLUGINS_DISPONIBLES[nombre]
                if info.get("vst"):
                    # Buscar ruta del VST (externa o seleccionada)
                    ruta_vst = info.get("_ruta", "")
                    if not ruta_vst:
                        ruta_vst, _ = QFileDialog.getOpenFileName(
                            self, "Seleccionar VST3", CARPETA_VST, "VST3 (*.vst3);;Todos (*)")
                    if ruta_vst and os.path.exists(ruta_vst):
                        plugin = PluginWidget(nombre, {}, self)
                        plugin.vst_path = ruta_vst
                        self._insertar_plugin(plugin)
                else:
                    plugin = PluginWidget(nombre, info["params"], self)
                    self._insertar_plugin(plugin)

    def _insertar_plugin(self, plugin):
        plugin.senal_mover_arriba.connect(self._mover_arriba)
        plugin.senal_mover_abajo.connect(self._mover_abajo)
        plugin.senal_eliminar.connect(self._eliminar_plugin)
        plugin.senal_seleccionado.connect(self._seleccionar_plugin)
        plugin.senal_parametro_cambiado.connect(self.senal_cadena_cambiada.emit)
        self.plugins.append(plugin)
        idx = self.ly_plugins.count() - 1
        self.ly_plugins.insertWidget(idx, plugin)
        self.senal_cadena_cambiada.emit()

    def _eliminar_plugin(self, plugin):
        if plugin in self.plugins:
            self.plugins.remove(plugin)
            self.ly_plugins.removeWidget(plugin)
            plugin.deleteLater()
            self.senal_cadena_cambiada.emit()

    def _mover_arriba(self, plugin):
        idx = self.plugins.index(plugin)
        if idx > 0:
            self.plugins[idx], self.plugins[idx-1] = self.plugins[idx-1], self.plugins[idx]
            self._reconstruir_lista()

    def _mover_abajo(self, plugin):
        idx = self.plugins.index(plugin)
        if idx < len(self.plugins) - 1:
            self.plugins[idx], self.plugins[idx+1] = self.plugins[idx+1], self.plugins[idx]
            self._reconstruir_lista()

    def _reconstruir_lista(self):
        while self.ly_plugins.count() > 1:
            item = self.ly_plugins.takeAt(0)
            if item and item.widget():
                self.ly_plugins.removeWidget(item.widget())
        for p in self.plugins:
            self.ly_plugins.insertWidget(self.ly_plugins.count() - 1, p)

    def _seleccionar_plugin(self, plugin):
        for p in self.plugins:
            p.setStyleSheet("")
        plugin.setStyleSheet("PluginWidget { border: 1px solid #ffaa00; }")

    def _limpiar(self):
        for p in list(self.plugins):
            self._eliminar_plugin(p)

    def obtener_configuracion(self):
        config = []
        for p in self.plugins:
            config.append({"nombre": p.nombre, "vst_path": p.vst_path, "params": p.obtener_params()})
        return config

    def construir_board(self):
        #Construye un objeto Pedalboard con los plugins actuales.
        #Retorna None si no hay plugins o si pedalboard no esta instalado.
        
        try:
            from pedalboard import Pedalboard, load_plugin
            plugins = []
            for p in self.plugins:
                if p.vst_path:
                    try:
                        plugin = load_plugin(p.vst_path)
                        params = p.obtener_params()
                        for param, valor in params.items():
                            if hasattr(plugin, param):
                                setattr(plugin, param, valor)
                        plugins.append(plugin)
                    except Exception as e:
                        print(f"[RACK] Error cargando VST {p.vst_path}: {e}")
                else:
                    plugin = _crear_plugin_nativo(p.nombre, p.obtener_params())
                    if plugin:
                        plugins.append(plugin)
            if not plugins:
                return None
            return Pedalboard(plugins)
        except ImportError:
            return None

# ============================================================
# SECCION MONTAJE
# ============================================================
class SeccionMontaje(QGroupBox):
    def __init__(self, pestudio=None):
        super().__init__("MONTAJE")
        self.setObjectName("grpMontaje")
        self.pestudio = pestudio

        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(10, 20, 10, 10)
        ly.setSpacing(8)

        grid = QGridLayout()
        grid.setVerticalSpacing(6)
        self.chk_eliminar_ruido = QCheckBox("Eliminar ruido de fondo")
        self.chk_eliminar_silencios = QCheckBox("Eliminar silencios (inicio/fin)")
        self.chk_eliminar_silencios_internos = QCheckBox("Eliminar silencios internos")
        self.chk_normalizar = QCheckBox("Normalizar volumen (-1 dB)")
        self.chk_convertir_mono = QCheckBox("Convertir a mono")
        self.chk_fade_in = QCheckBox("Fade in (2s)")
        self.chk_fade_out = QCheckBox("Fade out (3s)")
        grid.addWidget(self.chk_eliminar_ruido, 0, 0)
        grid.addWidget(self.chk_eliminar_silencios, 0, 1)
        grid.addWidget(self.chk_eliminar_silencios_internos, 1, 0)
        grid.addWidget(self.chk_normalizar, 1, 1)
        grid.addWidget(self.chk_convertir_mono, 2, 0)
        grid.addWidget(self.chk_fade_in, 2, 1)
        grid.addWidget(self.chk_fade_out, 3, 0)
        ly.addLayout(grid)

        info_ly = QHBoxLayout()
        self.lbl_info = QLabel("Configura las opciones y pulsa FIJAR CAMBIOS")
        info_ly.addWidget(self.lbl_info, 1)
        ly.addLayout(info_ly)

        btn_ly = QHBoxLayout()
        btn_fijar = QPushButton("FIJAR CAMBIOS EN MEMORIA")

        btn_fijar.clicked.connect(self._fijar_cambios)
        btn_ly.addWidget(btn_fijar)

        btn_deshacer = QPushButton("DESHACER")

        btn_deshacer.clicked.connect(self._deshacer)
        btn_ly.addWidget(btn_deshacer)
        ly.addLayout(btn_ly)

    def _fijar_cambios(self):
        if not self.pestudio or self.pestudio.audio_original is None:
            QMessageBox.warning(self, "MONTAJE", "Carga un archivo de audio primero.")
            return

        main_app = self.pestudio.main_app if self.pestudio else None
        if main_app and hasattr(main_app, '_ejecutar_con_splash'):
            main_app._ejecutar_con_splash(
                total_items=0,
                procesador=lambda actualizar: self._procesar_montaje_en_hilo(actualizar),
                callback_final=lambda r: self._montaje_finalizado(r),
                titulo="MONTAJE"
            )
        else:
            self._procesar_montaje_directo()

    def _procesar_montaje_en_hilo(self, actualizar):
        opciones = {
            "eliminar_ruido": self.chk_eliminar_ruido.isChecked(),
            "eliminar_silencios": self.chk_eliminar_silencios.isChecked(),
            "eliminar_silencios_internos": self.chk_eliminar_silencios_internos.isChecked(),
            "normalizar": self.chk_normalizar.isChecked(),
            "convertir_mono": self.chk_convertir_mono.isChecked(),
            "fade_in": self.chk_fade_in.isChecked(),
            "fade_out": self.chk_fade_out.isChecked(),
        }
        self.pestudio._guardar_punto_control("montaje")
        data, sr = procesar_montaje(self.pestudio.audio_actual, self.pestudio.sr, opciones)
        self._data_cache = data
        self._sr_cache = sr
        actualizar(1, 1)
        return "ok"

    def _montaje_finalizado(self, resultado):
        if resultado == "ok" and hasattr(self, '_data_cache'):
            self.pestudio.audio_actual = self._data_cache
            self.pestudio.sr = self._sr_cache
            self.lbl_info.setText("Montaje aplicado en memoria.")
            self.pestudio._actualizar_visor()

    def _procesar_montaje_directo(self):
        try:
            self.pestudio._guardar_punto_control("montaje")
            opciones = {
                "eliminar_ruido": self.chk_eliminar_ruido.isChecked(),
                "eliminar_silencios": self.chk_eliminar_silencios.isChecked(),
                "eliminar_silencios_internos": self.chk_eliminar_silencios_internos.isChecked(),
                "normalizar": self.chk_normalizar.isChecked(),
                "convertir_mono": self.chk_convertir_mono.isChecked(),
                "fade_in": self.chk_fade_in.isChecked(),
                "fade_out": self.chk_fade_out.isChecked(),
            }
            data_proc, sr = procesar_montaje(self.pestudio.audio_actual, self.pestudio.sr, opciones)
            self.pestudio.audio_actual = data_proc
            self.lbl_info.setText("Montaje aplicado en memoria.")
            self.pestudio._actualizar_visor()
        except Exception as e:
            self.lbl_info.setText(f"Error: {e}")

    def _deshacer(self):
        if self.pestudio:
            self.pestudio._restaurar_punto_control("montaje")
            self.lbl_info.setText("Deshecho. Audio restaurado.")

# ============================================================
# SECCION MASTERIZACION (pedalboard / cadena efectos)
# ============================================================
class SeccionMasterizacion(QGroupBox):
    def __init__(self, pestudio=None):
        super().__init__("MASTERIZACION")
        self.setObjectName("grpMaster")
        self.pestudio = pestudio
        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(10, 20, 10, 10)
        ly.setSpacing(8)

        self.cadena = CadenaEfectos()
        ly.addWidget(self.cadena, 1)

        btn_ly = QHBoxLayout()
        btn_fijar = QPushButton("FIJAR CADENA EN MEMORIA")

        btn_fijar.clicked.connect(self._fijar_cambios)
        btn_ly.addWidget(btn_fijar)

        btn_deshacer = QPushButton("DESHACER")
        btn_deshacer.clicked.connect(self._deshacer)
        btn_ly.addWidget(btn_deshacer)
        ly.addLayout(btn_ly)

        self.lbl_info = QLabel("Configura la cadena de efectos y pulsa FIJAR CAMBIOS")
        ly.addWidget(self.lbl_info)

    def _fijar_cambios(self):
        if not self.pestudio or self.pestudio.audio_original is None:
            QMessageBox.warning(self, "MASTERIZACION", "Carga un archivo de audio primero.")
            return
        config = self.cadena.obtener_configuracion()
        if not config:
            QMessageBox.warning(self, "MASTERIZACION", "La cadena de efectos esta vacia.")
            return

        main_app = self.pestudio.main_app if self.pestudio else None
        if main_app and hasattr(main_app, '_ejecutar_con_splash'):
            self._config_cache = config
            main_app._ejecutar_con_splash(
                total_items=0,
                procesador=lambda actualizar: self._procesar_master_en_hilo(actualizar),
                callback_final=lambda r: self._master_finalizado(r),
                titulo="MASTERIZACION"
            )
        else:
            self._procesar_master_directo(config)

    def _procesar_master_en_hilo(self, actualizar):
        self.pestudio._guardar_punto_control("masterizacion")
        data, sr = procesar_cadena_plugins(self.pestudio.audio_actual, self.pestudio.sr, self._config_cache)
        self._data_cache = data
        self._sr_cache = sr
        actualizar(1, 1)
        return "ok"

    def _master_finalizado(self, resultado):
        if resultado == "ok" and hasattr(self, '_data_cache'):
            self.pestudio.audio_actual = self._data_cache
            self.pestudio.sr = self._sr_cache
            self.lbl_info.setText("Cadena aplicada en memoria.")
            self.pestudio._actualizar_visor()

    def _procesar_master_directo(self, config):
        try:
            self.pestudio._guardar_punto_control("masterizacion")
            data_proc, sr = procesar_cadena_plugins(self.pestudio.audio_actual, self.pestudio.sr, config)
            self.pestudio.audio_actual = data_proc
            self.lbl_info.setText("Cadena aplicada en memoria.")
            self.pestudio._actualizar_visor()
        except Exception as e:
            self.lbl_info.setText(f"Error: {e}")

    def _deshacer(self):
        if self.pestudio:
            self.pestudio._restaurar_punto_control("masterizacion")
            self.lbl_info.setText("Deshecho. Audio restaurado.")
# ============================================================
# SECCION DISTRIBUCION (edicion de tags + exportar)
# ============================================================
class SeccionDistribucion(QGroupBox):
    def __init__(self, pestudio=None):
        super().__init__("DISTRIBUCION — EXPORTAR + TAGS")
        self.setObjectName("grpDistribucion")
        self.pestudio = pestudio

        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(10, 20, 10, 10)
        ly.setSpacing(6)

        grid = QGridLayout()
        grid.setVerticalSpacing(4)
        grid.setHorizontalSpacing(10)
        labels = [
            (0, "Titulo:"), (1, "Artista:"), (2, "Album:"),
            (3, "Genero:"), (4, "Ano:"), (5, "Numero pista:"),
            (6, "BPM:"), (7, "Comentario:")
        ]
        self.entries = {}
        for row, texto in labels:
            lbl = QLabel(texto)
            grid.addWidget(lbl, row, 0)
            entry = QLineEdit()
            grid.addWidget(entry, row, 1)
            self.entries[texto.replace(":", "").lower()] = entry

        lbl_portada = QLabel("Portada:")
        grid.addWidget(lbl_portada, 8, 0)
        portada_ly = QHBoxLayout()
        self.lbl_portada_info = QLabel("Sin imagen")
        portada_ly.addWidget(self.lbl_portada_info)
        btn_portada = QPushButton("Seleccionar imagen...")
        btn_portada.clicked.connect(self._seleccionar_portada)
        portada_ly.addWidget(btn_portada)
        grid.addLayout(portada_ly, 8, 1)
        ly.addLayout(grid)
        self.ruta_portada = ""

        self.lbl_info = QLabel("Sin archivo cargado en Estudio")
        ly.addWidget(self.lbl_info)

        # --- BOTON EXPORTAR (UNICO que escribe a disco) ---
        btn_exportar = QPushButton("EXPORTAR AUDIO A DISCO (WAV/MP3)")
        btn_exportar.clicked.connect(self._exportar_audio)
        ly.addWidget(btn_exportar)

    def _seleccionar_portada(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar imagen de portada", "",
            "Imagenes (*.jpg *.jpeg *.png *.bmp)")
        if ruta:
            self.ruta_portada = ruta
            self.lbl_portada_info.setText(os.path.basename(ruta))


    def _exportar_audio(self):
        if not self.pestudio or self.pestudio.audio_original is None:
            QMessageBox.warning(self, "EXPORTAR", "No hay audio cargado en memoria.")
            return

        fmt, ok = QInputDialog.getItem(
            self, "Formato de exportacion",
            "Selecciona formato:",
            ["WAV (calidad maxima)", "MP3 320kbps", "MP3 256kbps", "MP3 128kbps"],
            0, False)
        if not ok or not fmt:
            return

        nombre_sugerido = self.entries.get("titulo", QLineEdit()).text().strip() or "sesion_exportada"
        if fmt.startswith("WAV"):
            default_name = nombre_sugerido + ".wav"
            filtro = "WAV (*.wav)"
        else:
            default_name = nombre_sugerido + ".mp3"
            filtro = "MP3 (*.mp3)"

        ruta_salida, _ = QFileDialog.getSaveFileName(
            self, "Guardar audio exportado", default_name, filtro)
        if not ruta_salida:
            return

        main_app = self.pestudio.main_app if self.pestudio else None
        if main_app and hasattr(main_app, '_ejecutar_con_splash'):
            self._fmt_cache = fmt
            self._ruta_salida_cache = ruta_salida
            main_app._ejecutar_con_splash(
                total_items=0,
                procesador=lambda actualizar: self._exportar_en_hilo(actualizar),
                callback_final=lambda r: self._exportar_finalizado(r),
                titulo="EXPORTAR"
            )
        else:
            self._exportar_directo(ruta_salida, fmt)

    def _exportar_en_hilo(self, actualizar):
        ruta_salida = self._ruta_salida_cache
        fmt = self._fmt_cache
        data = self.pestudio.audio_actual
        sr = self.pestudio.sr

        sf.write(ruta_salida, data, sr)

        if fmt.startswith("MP3"):
            try:
                from pydub import AudioSegment
                bitrate = fmt.split()[1].replace("kbps", "k")
                audio_pydub = AudioSegment.from_file(ruta_salida, format="wav")
                ruta_mp3 = ruta_salida.replace(".wav", ".mp3") if ruta_salida.endswith(".wav") else ruta_salida
                audio_pydub.export(ruta_mp3, format="mp3", bitrate=bitrate)
                if ruta_mp3 != ruta_salida:
                    os.remove(ruta_salida)
                ruta_salida = ruta_mp3
            except ImportError:
                pass

        self._escribir_tags(ruta_salida)
        actualizar(1, 1)
        return ruta_salida

    def _exportar_finalizado(self, ruta_salida):
        if ruta_salida:
            self.lbl_info.setText(f"Exportado: {os.path.basename(ruta_salida)}")
            QMessageBox.information(self, "EXPORTAR",
                f"Audio exportado:\n{os.path.basename(ruta_salida)}")

    def _escribir_tags(self, ruta_salida):
        try:
            import mutagen
            audio_mut = mutagen.File(ruta_salida)
            if audio_mut:
                for key, entry_name in [("title", "titulo"), ("artist", "artista"),
                                         ("album", "album"), ("genre", "genero"),
                                         ("date", "ano"), ("tracknumber", "numero pista"),
                                         ("comment", "comentario")]:
                    val = self.entries.get(entry_name, QLineEdit()).text().strip()
                    if val:
                        audio_mut[key] = val
                bpm = self.entries.get("bpm", QLineEdit()).text().strip()
                if bpm:
                    try:
                        audio_mut["bpm"] = str(int(float(bpm)))
                    except:
                        pass
                if self.ruta_portada and os.path.exists(self.ruta_portada):
                    with open(self.ruta_portada, "rb") as f:
                        img_data = f.read()
                    from mutagen.id3 import ID3, APIC
                    from mutagen.flac import Picture
                    if ruta_salida.endswith(".mp3"):
                        try:
                            id3 = ID3(ruta_salida)
                        except:
                            id3 = ID3()
                        id3.add(APIC(encoding=3, mime="image/jpeg", type=3,
                                     desc="Cover", data=img_data))
                        id3.save(ruta_salida)
                    else:
                        pic = Picture()
                        pic.data = img_data
                        pic.type = 3
                        pic.desc = "Cover"
                        pic.mime = "image/jpeg"
                        audio_mut["picture"] = pic
                audio_mut.save()
        except Exception as e:
            print(f"[EXPORT] Error tags: {e}")

    def _exportar_directo(self, ruta_salida, fmt):
        """Fallback sin splash."""
        try:
            self.lbl_info.setText("Exportando...")
            QApplication.processEvents()
            data = self.pestudio.audio_actual
            sr = self.pestudio.sr
            sf.write(ruta_salida, data, sr)
            if fmt.startswith("MP3"):
                try:
                    from pydub import AudioSegment
                    bitrate = fmt.split()[1].replace("kbps", "k")
                    audio_pydub = AudioSegment.from_file(ruta_salida, format="wav")
                    ruta_mp3 = ruta_salida.replace(".wav", ".mp3") if ruta_salida.endswith(".wav") else ruta_salida
                    audio_pydub.export(ruta_mp3, format="mp3", bitrate=bitrate)
                    if ruta_mp3 != ruta_salida:
                        os.remove(ruta_salida)
                    ruta_salida = ruta_mp3
                except ImportError:
                    QMessageBox.information(self, "EXPORTAR", "pydub no instalado. Exportado como WAV.")
            self._escribir_tags(ruta_salida)
            self.lbl_info.setText(f"Exportado: {os.path.basename(ruta_salida)}")
            QMessageBox.information(self, "EXPORTAR", f"Audio exportado:\n{os.path.basename(ruta_salida)}")
        except Exception as e:
            self.lbl_info.setText(f"Error: {e}")
            QMessageBox.critical(self, "ERROR", f"Error al exportar:\n{e}")


# ============================================================
# PESTANA PRINCIPAL: ESTUDIO
# ============================================================
class PestEstudio(QWidget):
    #Pestana de Estudio: audio compartido en memoria entre las 3 secciones.

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("pestEstudio")

        # Audio compartido en memoria
        self.audio_original = None  # numpy array, copia intacta
        self.audio_actual = None    # numpy array, se modifica con cada fijar cambios
        self.sr = None              # sample rate
        self._ruta_original = ""    # ruta del archivo cargado

        # Puntos de control (para deshacer)
        self._puntos_control = {
            "montaje": None,
            "masterizacion": None,
        }        
        self.main_app = parent  # Referencia a MainApp para usar splash
        self._build_ui()

    def _build_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(20, 20, 20, 20)
        ly.setSpacing(15)

        # Cabecera con carga de audio
        cab = QHBoxLayout()
        lbl_titulo = QLabel("ESTUDIO UFULU")

        cab.addWidget(lbl_titulo)
        cab.addStretch()

        self.lbl_info = QLabel("Sin archivo cargado")
        cab.addWidget(self.lbl_info)

        btn_cargar = QPushButton("Cargar audio (WAV/FLAC)")

        btn_cargar.clicked.connect(self._cargar_audio)
        cab.addWidget(btn_cargar)

        btn_info = QPushButton("Info audio")

        btn_info.clicked.connect(self._mostrar_info)
        cab.addWidget(btn_info)

        ly.addLayout(cab)

        # Scroll unico con todo el contenido
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        cont = QWidget()
        scroll_ly = QVBoxLayout(cont)
        scroll_ly.setContentsMargins(0, 0, 0, 0)
        scroll_ly.setSpacing(15)

        # ============================================================
        # VISOR DE FORMA DE ONDA
        # ============================================================
        sep_onda = QFrame()
        sep_onda.setFrameShape(QFrame.Shape.HLine)
        sep_onda.setStyleSheet("QFrame { color: #ffaa00; }")
        scroll_ly.addWidget(sep_onda)
        lbl_onda = QLabel("FORMA DE ONDA — AUDIO ACTUAL")
        scroll_ly.addWidget(lbl_onda)
        self._visor_estudio = self.VisorOndaRack()
        self._visor_estudio.setMinimumHeight(100)
        self._visor_estudio.setMaximumHeight(140)
        scroll_ly.addWidget(self._visor_estudio)
        if self.audio_actual is not None:
            self._visor_estudio.set_data(self.audio_actual, self.sr)

        # ============================================================
        # SECCION MONTAJE
        # ============================================================
        sep_montaje = QFrame()
        sep_montaje.setFrameShape(QFrame.Shape.HLine)
        sep_montaje.setStyleSheet("QFrame { color: #ffaa00; }")
        scroll_ly.addWidget(sep_montaje)
        lbl_montaje = QLabel("MONTAJE")
        scroll_ly.addWidget(lbl_montaje)
        self.grp_montaje = SeccionMontaje(pestudio=self)
        scroll_ly.addWidget(self.grp_montaje)

        # ============================================================
        # SECCION MASTERIZACION (4 botones: Rack, Aplicar, Preescucha, Undo)
        # ============================================================
        sep_master = QFrame()
        sep_master.setFrameShape(QFrame.Shape.HLine)
        sep_master.setStyleSheet("QFrame { color: #ffaa00; }")
        scroll_ly.addWidget(sep_master)
        lbl_master = QLabel("MASTERIZACION")
        scroll_ly.addWidget(lbl_master)
        grp_master = QGroupBox("MASTERIZACION")
        grp_master.setObjectName("grpMaster")
        ly_master = QVBoxLayout(grp_master)
        ly_master.setContentsMargins(10, 20, 10, 10)
        ly_master.setSpacing(8)

        self.lbl_master_info = QLabel("Sin configuracion de mastering")
        self.lbl_master_info
        ly_master.addWidget(self.lbl_master_info)

        btn_rack = QPushButton("RACK")
        btn_rack.setToolTip("Abrir ventana del rack de mastering")

        btn_rack.clicked.connect(self._abrir_rack)

        btn_aplicar = QPushButton("APLICAR")
        btn_aplicar.setToolTip("Aplicar la cadena de mastering sobre el audio")
        btn_aplicar.clicked.connect(self._aplicar_master)

        btn_preescucha = QPushButton("PREESCUCHA")
        btn_preescucha.setToolTip("Enviar audio masterizado al reproductor")

        btn_preescucha.clicked.connect(self._preescucha_master)

        btn_undo = QPushButton("UNDO")
        btn_undo.setToolTip("Revertir el audio al estado anterior a aplicar")

        btn_undo.clicked.connect(self._undo_master)

        btn_grid = QHBoxLayout()
        btn_grid.addWidget(btn_rack)
        btn_grid.addWidget(btn_aplicar)
        btn_grid.addWidget(btn_preescucha)
        btn_grid.addWidget(btn_undo)
        ly_master.addLayout(btn_grid)
        scroll_ly.addWidget(grp_master)

        # ============================================================
        # SECCION DISTRIBUCION
        # ============================================================
        self.grp_distribucion = SeccionDistribucion(pestudio=self)
        scroll_ly.addWidget(self.grp_distribucion)

        scroll_ly.addStretch()
        scroll.setWidget(cont)
        ly.addWidget(scroll, 1)

    def _cargar_audio(self):
        """Carga un archivo de audio en memoria (WAV/FLAC recomendado)."""
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar audio para editar",
            "", "Archivos de audio (*.wav *.flac *.aiff);;Todos (*)")
        if not ruta:
            return

        try:
            self.lbl_info.setText(f"Cargando {os.path.basename(ruta)}...")
            QApplication.processEvents()

            data, sr = sf.read(ruta, dtype='float32')
            self.audio_original = data.copy()
            self.audio_actual = data.copy()
            self.sr = sr
            self._ruta_original = ruta

            # Reiniciar puntos de control
            self._puntos_control = {"montaje": None, "masterizacion": None}

            # Actualizar info
            canales = "Esterero" if len(data.shape) > 1 else "Mono"
            duracion = len(data) / sr
            mins = int(duracion // 60)
            segs = int(duracion % 60)
            self.lbl_info.setText(
                f"{canales} | {sr} Hz | {mins}:{segs:02d} | {os.path.basename(ruta)}")

            self._actualizar_visor()

                        # Propagar nombre a la pestana de distribucion
            self.grp_distribucion.entries.get("titulo", QLineEdit()).setText(
                os.path.splitext(os.path.basename(ruta))[0])

            # Intentar leer BPM y genero desde la BD global si existe
            try:
                # Buscar en cache global de main window
                if hasattr(self.parent(), 'cache_metadatos'):
                    meta = self.parent().cache_metadatos.get(ruta, {})
                    bpm = meta.get("bpm", "")
                    estilo = meta.get("estilo", "")
                    if bpm:
                        self.grp_distribucion.entries["bpm"].setText(str(bpm))
                    if estilo and estilo != "REVISAR":
                        self.grp_distribucion.entries["genero"].setText(estilo)
            except:
                pass

        except Exception as e:
            QMessageBox.critical(self, "ERROR", f"No se pudo cargar el audio:\n{e}")
            self.lbl_info.setText("Error al cargar")

    def _actualizar_visor(self):
        #Actualiza el visor de forma de onda de la pestana si existe.
        if hasattr(self, '_visor_estudio') and self.audio_actual is not None:
            self._visor_estudio.set_data(self.audio_actual, self.sr)

    def _mostrar_info(self):
        if self.audio_original is None:
            QMessageBox.information(self, "Info audio", "No hay audio cargado.")
            return
        data = self.audio_actual
        sr = self.sr
        canales = data.shape[1] if len(data.shape) > 1 else 1
        duracion = len(data) / sr
        pico = np.max(np.abs(data))
        rms = np.sqrt(np.mean(data**2))
        info = (
            f"Archivo original: {os.path.basename(self._ruta_original)}\n"
            f"Duracion: {int(duracion//60)}:{int(duracion%60):02d}\n"
            f"Canales: {canales}\n"
            f"Sample rate: {sr} Hz\n"
            f"Muestras: {len(data)}\n"
            f"Pico: {pico:.4f}\n"
            f"RMS: {rms:.4f}\n"
            f"Puntos de control: montaje={'Si' if self._puntos_control['montaje'] is not None else 'No'}, "
            f"masterizacion={'Si' if self._puntos_control['masterizacion'] is not None else 'No'}"
        )
        QMessageBox.information(self, "Informacion del audio", info)

    # ============================================================
    # METODOS DE MASTERIZACION
    # ============================================================
        # ============================================================
    # VISOR DE FORMA DE ONDA (para el rack de mastering)
    # ============================================================
    class VisorOndaRack(QWidget):
        #Widget simple que dibuja la forma de onda del audio actual (audio_actual).
        #Se actualiza llamando a set_data().
        
        def __init__(self, parent=None):
            super().__init__(parent)
            self._data = None
            self._sr = 44100
            self.setMinimumHeight(80)
            self.setMaximumHeight(120)

        def set_data(self, data, sr):
            self._data = data
            self._sr = sr
            self.update()

        def paintEvent(self, event):
            if self._data is None or len(self._data) == 0:
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w = self.width()
            h = self.height()
            # Fondo
            p.fillRect(0, 0, w, h, QColor("#0d0d1a"))
            # Dibujar forma de onda (mono o promedio de canales)
            data = self._data
            if len(data.shape) > 1:
                data = data.mean(axis=1)
            # Reducir puntos para dibujo
            paso = max(1, len(data) // w)
            pts = data[::paso]
            mitad = h / 2
            escala = (h / 2) * 0.9 / max(np.abs(pts).max(), 0.001)
            p.setPen(QPen(QColor("#ffaa00"), 1))
            for x, i in enumerate(range(0, min(len(pts), w))):
                val = pts[i] * escala
                y0 = mitad - abs(val)
                y1 = mitad + abs(val)
                if val >= 0:
                    p.drawLine(x, int(mitad), x, int(y1))
                else:
                    p.drawLine(x, int(y0), x, int(mitad))

    def _abrir_rack(self):
        #Abre una ventana emergente con la cadena de efectos (rack de mastering)
        #y streaming en vivo del audio procesado.
        
        if self.audio_original is None:
            QMessageBox.warning(self, "RACK", "Carga un archivo de audio primero.")
            return

        # Variable de control para el hilo de streaming
        self._streaming_activo = False
        self._streaming_thread = None
        self._stream_pos = 0  # Posicion de lectura en el audio
        self._board_actual = None  # Pedalboard para el streaming en vivo

        dialogo = QDialog(self)
        dialogo.setWindowTitle("RACK DE MASTERIZACION")
        dialogo.setMinimumSize(580, 560)
        ly = QVBoxLayout(dialogo)

        # --- VISOR DE ONDA ---
        self._visor_rack = self.VisorOndaRack()
        self._visor_rack.set_data(self.audio_actual, self.sr)
        ly.addWidget(self._visor_rack)

        # --- SEPARADOR AMBAR ---
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setStyleSheet("QFrame { color: #ffaa00; border: 1px solid #ffaa00; }")
        ly.addWidget(sep1)
        lbl_sec1 = QLabel("CADENA DE EFECTOS")
        ly.addWidget(lbl_sec1)

        self.cadena_master = CadenaEfectos()
        ly.addWidget(self.cadena_master, 1)

        # Cuando la cadena cambie, actualizar board
        self.cadena_master.senal_cadena_cambiada.connect(self._actualizar_board_rack)

        # --- SEPARADOR AMBAR ---
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("QFrame { color: #ffaa00; border: 1px solid #ffaa00; }")
        ly.addWidget(sep2)
        lbl_sec2 = QLabel("MONITOR EN VIVO")
        ly.addWidget(lbl_sec2)

        # --- Barra de control de monitor ---
        monitor_ly = QHBoxLayout()
        self._btn_monitor = QPushButton("\u25b6 MONITOR")
        self._btn_monitor.setCheckable(True)
        self._btn_monitor.clicked.connect(lambda: self._toggle_monitor_rack(dialogo))
        monitor_ly.addWidget(self._btn_monitor)

        self._lbl_monitor = QLabel("DETENIDO")
        monitor_ly.addWidget(self._lbl_monitor)

        monitor_ly.addStretch()

        lbl_vol = QLabel("Vol:")
        monitor_ly.addWidget(lbl_vol)
        self._slider_vol = QSlider(Qt.Orientation.Horizontal)
        self._slider_vol.setRange(0, 100)
        self._slider_vol.setValue(80)
        self._slider_vol.setFixedWidth(100)
        self._slider_vol.setToolTip("Volumen del monitor")
        monitor_ly.addWidget(self._slider_vol)

        ly.addLayout(monitor_ly)

        # --- SEPARADOR AMBAR ---
        sep3 = QFrame()
        sep3.setFrameShape(QFrame.Shape.HLine)
        sep3.setStyleSheet("QFrame { color: #ffaa00; border: 1px solid #ffaa00; }")
        ly.addWidget(sep3)

        btn_cerrar = QPushButton("CERRAR RACK")
        btn_cerrar.clicked.connect(dialogo.accept)
        ly.addWidget(btn_cerrar)

        # Al cerrar el dialogo, asegurar que el streaming se detiene
        dialogo.finished.connect(lambda: self._detener_monitor_rack())
        dialogo.exec()

    def _actualizar_board_rack(self):
        #Reconstruye el Pedalboard con la configuracion actual del rack#
        self._board_actual = self.cadena_master.construir_board()
        # Actualizar visor por si la cadena modifico audio_actual
        if hasattr(self, '_visor_rack') and self.audio_actual is not None:
            self._visor_rack.set_data(self.audio_actual, self.sr)

    def _toggle_monitor_rack(self, dialogo=None):
        #Activa o desactiva el streaming en vivo del rack.
        if self._streaming_activo:
            self._detener_monitor_rack()
        else:
            self._iniciar_monitor_rack()

    def _iniciar_monitor_rack(self):
        #Inicia el hilo de streaming de audio procesado en vivo.
        if self.audio_actual is None:
            QMessageBox.warning(self, "MONITOR", "No hay audio cargado.")
            return

        # Construir el board inicial
        self._board_actual = self.cadena_master.construir_board()
        if self._board_actual is None:
            QMessageBox.warning(self, "MONITOR", "La cadena de efectos esta vacia o pedalboard no disponible.")
            return

        try:
            import sounddevice as sd
        except ImportError:
            QMessageBox.warning(self, "MONITOR",
                "sounddevice no esta instalado.\n"
                "Instalalo con: pip install sounddevice")
            return

        self._streaming_activo = True
        if hasattr(self, '_btn_monitor'):
            self._btn_monitor.setText("\u25a0 DETENER")
            self._btn_monitor.setChecked(True)
        self._lbl_monitor.setText("MONITOREO EN VIVO")
        self._stream_pos = 0
        sr = self.sr
        data = self.audio_actual

        # Obtener dispositivo de salida por defecto
        try:
            device_info = sd.query_devices(kind='output')
            device = device_info['name']
        except:
            device = None

        def callback(outdata, frames, time_info, status):
            if not self._streaming_activo or self._board_actual is None:
                outdata.fill(0)
                return

            inicio = self._stream_pos
            fin = min(inicio + frames, len(data))
            chunk = data[inicio:fin]

            if len(chunk) < frames:
                self._stream_pos = 0
                remanente = frames - len(chunk)
                chunk = np.concatenate([chunk, data[:remanente]])
                self._stream_pos = remanente
            else:
                self._stream_pos = fin

            try:
                procesado = self._board_actual(chunk, sr, reset=False)
                if len(procesado.shape) == 1:
                    procesado = np.expand_dims(procesado, axis=1)
                vol = self._slider_vol.value() / 100.0
                procesado = procesado * vol
                outdata[:len(procesado)] = procesado
                if len(procesado) < frames:
                    outdata[len(procesado):] = 0
            except Exception:
                chunk_out = chunk if len(chunk.shape) > 1 else np.expand_dims(chunk, axis=1)
                outdata[:len(chunk_out)] = chunk_out
                if len(chunk_out) < frames:
                    outdata[len(chunk_out):] = 0

        try:
            n_canales = data.shape[1] if len(data.shape) > 1 else 1
            self._stream = sd.OutputStream(
                samplerate=sr,
                blocksize=int(sr * 0.1),
                channels=n_canales,
                callback=callback,
                device=device
            )
            self._stream.start()
            self._lbl_monitor.setText("MONITOREO EN VIVO")
        except Exception as e:
            self._streaming_activo = False
            if hasattr(self, '_btn_monitor'):
                self._btn_monitor.setText("\u25b6 MONITOR")
                self._btn_monitor.setChecked(False)
            self._lbl_monitor.setText(f"Error: {e}")

    def _detener_monitor_rack(self):
        #Detiene el streaming de audio
        self._streaming_activo = False
        if hasattr(self, '_stream') and self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except:
                pass
            self._stream = None
        self._btn_monitor.setText("\u25b6 MONITOR")
        self._btn_monitor.setChecked(False)
        self._lbl_monitor.setText("DETENIDO")

    def _aplicar_master(self):
        #Aplica la cadena de mastering sobre el audio en memoria.
        if self.audio_original is None:
            QMessageBox.warning(self, "APLICAR", "Carga un archivo de audio primero.")
            return
        if not hasattr(self, 'cadena_master'):
            QMessageBox.warning(self, "APLICAR", "Abre el RACK primero y configura la cadena.")
            return
        config = self.cadena_master.obtener_configuracion()
        if not config:
            QMessageBox.warning(self, "APLICAR", "La cadena de efectos esta vacia. Anade plugins en el RACK.")
            return
        self._guardar_punto_control("masterizacion")
        try:
            data_proc, sr = procesar_cadena_plugins(self.audio_actual, self.sr, config)
            self.audio_actual = data_proc
            self.lbl_master_info.setText("Mastering aplicado en memoria.")
            self.lbl_master_info
            self._actualizar_visor()
        except Exception as e:
            self.lbl_master_info.setText(f"Error: {e}")
            self.lbl_master_info

    def _preescucha_master(self):
        #Envia el audio masterizado (audio_actual) al reproductor.
        if self.audio_actual is None:
            QMessageBox.warning(self, "PREESCUCHA", "No hay audio en memoria.")
            return
        # Escribir a un archivo temporal y reproducirlo
        import tempfile
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_path = tmp.name
        tmp.close()
        try:
            sf.write(tmp_path, self.audio_actual, self.sr)
            # Buscar el reproductor en el arbol de widgets
            main_app = self.main_app
            if main_app and hasattr(main_app, '_cur_player'):
                main_app._cur_player.setSource(QUrl.fromLocalFile(tmp_path))
                main_app._cur_player.play()
                self.lbl_master_info.setText(f"Pre-escucha: {os.path.basename(tmp_path)}")

            elif main_app and hasattr(main_app, 'reproductor'):
                main_app.reproductor.cargar_tema(tmp_path)
                self.lbl_master_info.setText("Pre-escucha enviada al reproductor.")

        except Exception as e:
            self.lbl_master_info.setText(f"Error pre-escucha: {e}")
            self.lbl_master_info

    def _undo_master(self):
        #Restaura el audio al estado anterior a aplicar el mastering.
        if self._puntos_control.get("masterizacion") is not None:
            self.audio_actual = self._puntos_control["masterizacion"].copy()
            self._puntos_control["masterizacion"] = None
            self.lbl_master_info.setText("UNDO: Audio restaurado antes del mastering.")
            self.lbl_master_info
        else:
            QMessageBox.information(self, "UNDO", "No hay punto de control de mastering.")

    def _guardar_punto_control(self, seccion):
        #Guarda el estado actual de audio_actual como punto de control para una seccion.
        if self.audio_actual is not None:
            self._puntos_control[seccion] = self.audio_actual.copy()

    def _restaurar_punto_control(self, seccion):
        #Restaura el audio_actual desde el punto de control de una seccion.
        if self._puntos_control.get(seccion) is not None:
            self.audio_actual = self._puntos_control[seccion].copy()
            self._puntos_control[seccion] = None


# ============================================================
# FUNCION DE INYECCION
# ============================================================
def inject_estudio_ui(cls):
    #Inyecta la pestana Estudio en la MainApp
    original_init_explorador = getattr(cls, 'init_explorador_ui', None)

    def nuevo_init_explorador(self):
        if original_init_explorador:
            original_init_explorador(self)
        self.tab_estudio = PestEstudio(parent=self)
        self.tabs.insertTab(4, self.tab_estudio, "Estudio")

    cls.init_explorador_ui = nuevo_init_explorador
