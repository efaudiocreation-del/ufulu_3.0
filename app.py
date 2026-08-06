"""
app.py - Clase MainApp (esqueleto principal)
==============================================
Orquesta las pestanas, el sidebar y los eventos globales.
Cada pestana se inicializa desde su propio modulo en ui/
"""
import os
from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from core import tag_manager as _tag_manager_unused
from ui_injection.dj_ui import inject_dj_ui
from utils.i18n import _
from utils.ufulu_style import get_ufulu_stylesheet
from ui.lateral_panel import LateralPanel
from widgets.ufulu_widgets import PantallaCarga
from ui.maleta_pest import MaletaPestMixin
from ui.curaduria_pest import CuraduriaPestMixin
from ui.config_pest import ConfigPestMixin
from ui.menu_bar import MenuBarMixin
from ui.taller_pest import TallerPestMixin
from ui.montaje_pest import MontajePestMixin
from ui.master_pest import MasterPestMixin
from ui.distribucion_pest import DistribucionPestMixin
from ui_injection.taller_ui import inject_taller_ui
from ui_injection.curaduria_ui import inject_curaduria_ui
from ui_injection.montaje_ui import inject_montaje_ui
from ui_injection.master_ui import inject_master_ui
from ui_injection.distribucion_ui import inject_distribucion_ui
from ui_injection.manual_ui import inject_manual_ui


class MainApp(QMainWindow,
              MaletaPestMixin,
              CuraduriaPestMixin,
              ConfigPestMixin,
              MenuBarMixin,
              TallerPestMixin,
              MontajePestMixin,
              MasterPestMixin,
              DistribucionPestMixin):
    analisis_completado = pyqtSignal(dict)
    analisis_progreso = pyqtSignal(int, int)

    def __init__(self, root_path, db):
        super().__init__()
        # --- VENTANA FRAMELESS ---
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self._drag_pos = None
        self._resize_margin = 6
        # --- ESTADO INTERNO ---
        self.db = db
        self.carpeta_raiz = root_path
        self.todos_los_temas = []
        self.current_codigo_uf = ""
        self.current_folder_path = ""
        self.track_duration = 1.0
        self.current_zoom = 1
        self.cue_times = {i: None for i in range(1, 9)}
        self.armed_cue = None
        self.adn_actual = None
        self.current_playlist_data = []
        self.botones_perfil = []
        self._config_activa = {}
        self._cargar_perfil(1)

        # Configuracion por defecto
        self._confianza = 0.25
        self._duracion_muestreo = 60
        self._ventana_sondeo = 20
        self._umbral_open = 0.22
        self._umbral_hold = 0.28
        self._umbral_peak = 0.36
        self._tolerancia_armonica = 1
        self._densidad_default = "NORMAL"
        self.cache_metadatos = {}
        self._cache_cargado = False

        # --- PIEL RODEC ---
        self.setStyleSheet(get_ufulu_stylesheet())

        # Tooltips: QToolTip.setPalette() estático — ignora herencia de stylesheets
        tip_pal = QPalette()
        tip_pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 255))
        tip_pal.setColor(QPalette.ColorRole.ToolTipText, QColor(0, 0, 0))
        QToolTip.setPalette(tip_pal)
        self.setWindowTitle(f"UFULU SUIT - {os.path.basename(root_path).upper()}")

        # --- LAYOUT PRINCIPAL ---
        cw = QWidget()
        cw.setObjectName("centralWidget")
        self.setCentralWidget(cw)
        main_ly = QHBoxLayout(cw)
        main_ly.setContentsMargins(0, 0, 0, 0)
        main_ly.setSpacing(0)

                # Inyectar modulos
        inject_taller_ui(MainApp)
        inject_curaduria_ui(MainApp)
        inject_montaje_ui(MainApp)
        inject_master_ui(MainApp)
        inject_distribucion_ui(MainApp)
        inject_manual_ui(MainApp)
        inject_dj_ui(MainApp)

        # Panel lateral (reemplaza al antiguo ArbolSuministro)
        self.tree = LateralPanel(root_path, self.db)
        self.tree.doble_click_carpeta.connect(self.on_folder_open)
        self.tree.salir_clicked.connect(self.close)
        self.tree.tab_selected.connect(self._on_lateral_tab_selected)
        self.reproductor = self.tree.reproductor
        main_ly.addWidget(self.tree)
        self._sidebar_ref = self.tree

        # Tabs centrales
        self.tabs = QTabWidget()
        main_ly.addWidget(self.tabs)

        self.tab_col = QWidget()
        self.tab_maleta = QWidget()
        self.tab_cur = QWidget()
        self.tab_dj = QWidget()
        self.tab_explorar = QWidget()
        self.tab_config = QWidget()

        self.tabs.addTab(self.tab_col, _("tab_taller"))
        self.tabs.addTab(self.tab_maleta, _("tab_maleta"))
        self.tabs.addTab(self.tab_cur, _("tab_curaduria"))
        self.tabs.addTab(self.tab_dj, "Sala de ensayo")
        self.tabs.addTab(self.tab_explorar, _("tab_explorar"))
        self.tabs.addTab(self.tab_config, _("tab_config"))
        self.tabs.tabBar().hide()

        # Conectar boton detener (despues de inyeccion para que exista el metodo)
        self.tree.btn_detener.clicked.connect(self._detener_analisis)

        # Inicializar pestanas (definidos en los Mixins)
        self.init_coleccion_ui()
        self.init_maleta_ui()
        self.init_curaduria_ui()
        self.init_montaje_ui()
        self.init_master_ui()
        self.init_distribucion_ui()
        self.init_manual_ui()
        self.init_config_ui()
        self.init_explorador_ui()
        self.init_dj_ui()

        self.tabs.currentChanged.connect(self._on_tab_changed)

        # Reproductor auxiliar v33.7
        self._cur_player = QMediaPlayer()
        self._cur_audio_out = QAudioOutput()
        self._cur_player.setAudioOutput(self._cur_audio_out)

        # Senales de analisis
        self.analisis_completado.connect(self._actualizar_estilos)
        self.analisis_progreso.connect(self._actualizar_progreso)
        # Ocultar barra de menu (todo se controla desde el selector lateral)
        self.menuBar().hide()

        self._instalar_extensiones_v337()

    def _actualizar_progreso(self, actual, total):
        """Callback de progreso del AEM — actualiza el contador de tambor."""
        if hasattr(self, 'tree') and hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(actual, total)

    def _actualizar_estilos(self, generos):
        """Callback de finalización del AEM."""
        total = len(generos)
        if hasattr(self, 'tree') and hasattr(self.tree, 'set_contador'):
            self.tree.set_contador(total, total)
        if hasattr(self.tree, 'led_aem'):
            self.tree.led_aem.set_state("off")
        try:
            TallerPestMixin._actualizar_estilos(self, generos)
        except Exception as e:
            print(f"[AEM] Error actualizando estilos en Taller: {e}")
            if hasattr(self.tree, 'led_aem'):
                self.tree.led_aem.set_state("off")

    # ─── SELECTOR ↔ TABS ────────────────────────────────

    def _on_lateral_tab_selected(self, idx):
        tab_indices = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]  # taller, maleta, curaduria, dj, montaje, master, distrib, laboratorio, config, manual
        if idx < len(tab_indices):
            self.tabs.setCurrentIndex(tab_indices[idx])

    def _on_tab_changed(self, idx):
        """Sincroniza el selector con el tab widget."""
        if 0 <= idx <= 5 and hasattr(self.tree, '_on_tab_widget_changed'):
            self.tree._on_tab_widget_changed(idx)
        if idx == 2 and hasattr(self, '_actualizar_display_semilla'):
            self._actualizar_display_semilla()

    # --- REDIMENSIONAMIENTO ---
    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Notificar al ScaleManager para que todos los widgets se reajusten
        from utils.scale_manager import scale
        scale.update(self.width(), self.height())
        
        if hasattr(self, '_sidebar_ref') and self.width() > 100:
            nuevo = max(scale.size_px(15, 'w'), min(scale.size_px(25, 'w'), self.width() // 5))
            if self._sidebar_ref.width() != nuevo:
                self._sidebar_ref.setFixedWidth(nuevo)

    # --- CIERRE ---
    def closeEvent(self, event):
        print("[APP] Cerrando UFULU...")
        if hasattr(self, '_cleanup_dj'):
            self._cleanup_dj()
        if hasattr(self, '_detener_analisis'):
            self._detener_analisis()
        for attr in ["w", "w2", "w3", "w4", "_hilo_refinar"]:
            hilo = getattr(self, attr, None)
            if hilo and hasattr(hilo, "isRunning") and hilo.isRunning():
                try:
                    hilo.terminate()
                    hilo.wait(2000)
                except:
                    pass
        if hasattr(self, "db") and hasattr(self.db, "_conn"):
            try:
                self.db._conn.close()
            except:
                pass
        print("[APP] Cerrado limpio.")
        event.accept()

    # --- VENTANA FRAMELESS: ARRASTRE + REDIMENSIONADO ---
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
            borde = self._detectar_borde(event.position().toPoint())
            if borde and self.windowHandle():
                self.windowHandle().startSystemResize(self._borde_a_qt_edge(borde))
                return
        super().mousePressEvent(event)

    def _borde_a_qt_edge(self, borde):
        mapa = {
            "top": Qt.Edge.TopEdge, "bottom": Qt.Edge.BottomEdge,
            "left": Qt.Edge.LeftEdge, "right": Qt.Edge.RightEdge,
            "top_left": Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
            "top_right": Qt.Edge.TopEdge | Qt.Edge.RightEdge,
            "bottom_left": Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
            "bottom_right": Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        }
        return mapa.get(borde, Qt.Edge.TopEdge)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._drag_pos is not None:
            delta = event.globalPosition().toPoint() - self._drag_pos
            self.move(self.pos() + delta)
            self._drag_pos = event.globalPosition().toPoint()
        else:
            borde = self._detectar_borde(pos)
            if borde in ("top", "bottom"):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            elif borde in ("left", "right"):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif borde in ("top_left", "bottom_right"):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif borde in ("top_right", "bottom_left"):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.isMaximized():
                self.showNormal()
            else:
                self.showMaximized()
        super().mouseDoubleClickEvent(event)

    def _detectar_borde(self, pos):
        m = self._resize_margin
        w, h = self.width(), self.height()
        top = pos.y() <= m
        bottom = pos.y() >= h - m
        left = pos.x() <= m
        right = pos.x() >= w - m
        if top and left:     return "top_left"
        if top and right:    return "top_right"
        if bottom and left:  return "bottom_left"
        if bottom and right: return "bottom_right"
        if top:              return "top"
        if bottom:           return "bottom"
        if left:             return "left"
        if right:            return "right"
        return None

        # --- EXPLORADOR ---
    def init_explorador_ui(self):
        from core.explorar_features_pest import PestClustering
        from ui.lateral_panel import RackGroupBox
        # Scroll area con chasis
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        class _ChasisLab(QWidget):
            def paintEvent(self, ev):
                RackGroupBox._cargar_assets()
                if RackGroupBox._textura and not RackGroupBox._textura.isNull():
                    p = QPainter(self)
                    p.drawPixmap(0, 0, self.width(), self.height(), RackGroupBox._textura)
                    p.end()
                super().paintEvent(ev)
        
        chasis = _ChasisLab()
        scroll.setWidget(chasis)
        ly = QVBoxLayout(chasis)
        ly_main = QVBoxLayout(self.tab_explorar)
        ly_main.setContentsMargins(0, 0, 0, 0)
        ly_main.addWidget(scroll)
        
        self.pest_explorar = PestClustering(parent=self)
        self.pest_explorar.btn_cargar.setText("Cargar .npz de la suit")
        ly.addWidget(self.pest_explorar)

    # --- CACHE ---
    def cargar_cache_desde_db(self, pantalla_carga, callback_final=None):
        import traceback
        try:
            pool = self.db.get_inventory_existentes()
            for i, pista in enumerate(pool):
                if len(pista) >= 9:
                    nombre, bpm, funcion, iluminacion, estilo = pista[:5]
                    codigo_uf = str(pista[8]) if len(pista) > 8 and str(pista[8]).startswith("UF-") else ""
                else:
                    continue
                if not codigo_uf:
                    continue
                self.cache_metadatos[codigo_uf] = {
                    "nombre": str(nombre), "bpm": str(bpm),
                    "funcion": str(funcion), "iluminacion": str(iluminacion),
                    "estilo": str(estilo),
                    "energia": str(pista[5]) if len(pista) > 5 else "5",
                    "key_camelot": str(pista[6]) if len(pista) > 6 else "-",
                    "confidence": str(pista[7]) if len(pista) > 7 else "0",
                    "codigo_uf": codigo_uf,
                }
                if pantalla_carga and i % max(1, len(pool) // 20) == 0:
                    pct = int((i + 1) / max(len(pool), 1) * 100)
                    pantalla_carga.actualizar(f"Cargando metadatos... {i+1}/{len(pool)}", pct)
                    QApplication.processEvents()
            self._cache_cargado = True
            if pantalla_carga:
                pantalla_carga.actualizar("Coleccion cargada.", 100)
                QTimer.singleShot(300, pantalla_carga.accept)
            if callback_final:
                callback_final()
        except Exception as e:
            traceback.print_exc()
            if pantalla_carga:
                pantalla_carga.actualizar(f"Error: {e}", 0)

    def actualizar_cache(self, codigo_uf, datos):
        self.cache_metadatos[codigo_uf] = datos

    def invalidar_cache(self):
        self._cache_cargado = False
        self.cache_metadatos.clear()

    # --- INYECTAR BD -> TAGS ---
    def _inyectar_bd_a_tags(self):
        from widgets.ufulu_widgets import SplashForense
        splash = SplashForense(1, self)
        splash.setWindowTitle("INYECTAR BD -> TAGS")
        resultado = [None]
        error = [None]

        def actualizar(act, tot):
            splash.update_prog(act, tot)

        def hilo():
            try:
                resultado[0] = self._inyectar_bd_a_tags_hilo(actualizar)
            except Exception as e:
                error[0] = e
        import threading
        t = threading.Thread(target=hilo, daemon=True)
        t.start()

        def check():
            if error[0]:
                splash.reject()
            elif resultado[0]:
                splash.accept()
            else:
                QTimer.singleShot(100, check)
        QTimer.singleShot(100, check)
        splash.exec()
        if resultado[0]:
            r = resultado[0]
            QMessageBox.information(self, "INYECTAR BD -> TAGS",
                f"Inyeccion completada.\n\nOK: {r['ok']}\nNo encontrados: {r.get('revisar', 0)}\nErrores: {r['error']}\nTotal: {r['total']}")

    def _inyectar_bd_a_tags_hilo(self, actualizar):
        import core.tag_manager as tm
        pool = self.db.get_inventory_full()
        if not pool:
            return {"ok": 0, "error": 0, "total": 0}

        # ─── CONSTRUIR ÍNDICE UF → RUTA UNA SOLA VEZ ───
        indice_uf = {}
        for raiz, _, archs in os.walk(self.carpeta_raiz):
            for a in archs:
                if a.lower().endswith(('.mp3', '.flac', '.wav')):
                    path_candidato = os.path.join(raiz, a)
                    try:
                        tags_candidato = tm.leer_tags_completos(path_candidato)
                        if len(tags_candidato) > 5 and str(tags_candidato[5]).startswith("UF-"):
                            indice_uf[str(tags_candidato[5])] = path_candidato
                    except Exception as e:
                        print(f"[INYECCIÓN] Error leyendo tags de {path_candidato}: {e}")

        ok_c = 0
        err_c = 0
        revisar_c = 0

        for i, pista in enumerate(pool):
            if len(pista) < 9:
                err_c += 1
                continue
            nombre, bpm, funcion, iluminacion, estilo = pista[:5]
            codigo_uf = str(pista[8]) if len(pista) > 8 and str(pista[8]).startswith("UF-") else ""
            energia = pista[5] if len(pista) > 5 else "5"

            if not codigo_uf:
                revisar_c += 1
                actualizar(i + 1, len(pool))
                continue

            # Buscar en el índice (O(1) en vez de O(n * m))
            archivo_real = indice_uf.get(codigo_uf)

            if not archivo_real:
                revisar_c += 1
                actualizar(i + 1, len(pool))
                continue

            # Escribir tags
            try:
                tm.escribir_tags_ufulu(archivo_real, bpm=bpm, funcion=funcion,
                                       luz=iluminacion, estilo=estilo, cues=None,
                                       codigo_uf=codigo_uf)
                try:
                    import mutagen
                    audio = mutagen.File(archivo_real)
                    if audio:
                        if nombre: audio["title"] = str(nombre)
                        if bpm and str(bpm).replace(".","").isdigit(): audio["bpm"] = str(int(float(bpm)))
                        if estilo: audio["genre"] = str(estilo)
                        audio.save()
                except Exception as e:
                    print(f"[INYECCIÓN] Error guardando tags mutagen en {archivo_real}: {e}")
                ok_c += 1
            except Exception as e:
                print(f"[INYECCIÓN] Error escribiendo tags UFULU en {archivo_real}: {e}")
                err_c += 1

            actualizar(i + 1, len(pool))
        return {"ok": ok_c, "error": err_c, "revisar": revisar_c, "total": len(pool)}

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and os.path.isdir(url.toLocalFile()):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            ruta = url.toLocalFile()
            if os.path.isdir(ruta):
                self.tabs.setCurrentIndex(0)
                idx = self.model.index(ruta) if hasattr(self, 'model') else None
                if idx is not None and idx.isValid():
                    self.tree.scrollTo(idx)
                    self.tree.setCurrentIndex(idx)
                self.on_folder_open(self.model.index(ruta) if hasattr(self, 'model') else ruta)
                event.acceptProposedAction()
                return
        event.ignore()
