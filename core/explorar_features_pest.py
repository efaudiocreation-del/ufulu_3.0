# explorar_features_pest.py
# Pestahas reutilizables para la suit UFULU
# Workers ahora en workers.py
from .workers import (
    WorkerExtraer,
    WorkerUmap,
    WorkerJerarquico,
    WorkerConsenso,
    WorkerFijarGeneros,
    resumir_diferencias_features_por_cluster,
)
import os, sys, json, warnings, random
import numpy as np
import librosa
import soundfile as sf
from collections import Counter
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSpinBox, QTextEdit, QFileDialog, QApplication,
    QCheckBox, QSplitter, QTableWidget, QTableWidgetItem,
    QInputDialog, QMessageBox, QGroupBox, QDialog, QHeaderView, QFrame
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor
import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt
import soundfile as sf
import librosa
warnings.filterwarnings("ignore")
from .data_paths import (
    get_data_dir, get_genre_definitions_path,
    get_features_npz_path, get_feature_names_path,
    get_clustering_path
)
from widgets.ufulu_widgets import PlasticLedButton
from utils.ufulu_fonts import get_console_font, get_serigraphy_font, get_console_css, get_serigraphy_css
from utils.scale_manager import scale
from ui.lateral_panel import RackGroupBox

# --- Intentar importar visor 3D Plotly ---
HAY_VISOR_3D = False
try:
    from .visor_3d import Visor3DPlotly
    HAY_VISOR_3D = True
except ImportError:
    try:
        from core.visor_3d import Visor3DPlotly
        HAY_VISOR_3D = True
    except ImportError:
        pass

# Traducciones de features técnicas a nombres legibles
FEATURE_TRADUCCIONES = {
    "mfcc_mean": "Tono medio",
    "mfcc_std": "Variación tonal",
    "mfcc_min": "Tono mínimo",
    "mfcc_max": "Tono máximo",
    "delta_mean": "Cambio tonal medio",
    "delta_std": "Variación de cambio tonal",
    "delta2_mean": "Aceleración tonal",
    "delta2_std": "Variación de aceleración",
    "chroma_mean": "Armonía media",
    "chroma_std": "Variación armónica",
    "contrast_mean": "Contraste espectral",
    "contrast_std": "Variación de contraste",
    "contrast_min": "Contraste mínimo",
    "contrast_max": "Contraste máximo",
    "tonnetz_mean": "Centro tonal",
    "tonnetz_std": "Variación tonal",
    "poly_mean": "Forma espectral",
    "poly_std": "Variación de forma",
    "tempo": "Tempo (BPM)",
    "onset_mean": "Ataque medio",
    "onset_std": "Variación de ataque",
    "onset_max": "Ataque máximo",
    "beat_regularity": "Regularidad rítmica",
    "n_beats": "Cantidad de golpes",
    "pulse_mean": "Pulso medio",
    "pulse_std": "Variación de pulso",
    "spec_centroid_mean": "Brillo espectral",
    "spec_centroid_std": "Variación de brillo",
    "spec_bandwidth_mean": "Ancho de banda",
    "spec_bandwidth_std": "Variación de ancho",
    "rolloff_mean": "Frecuencia de corte",
    "rolloff_std": "Variación de corte",
    "zcr_mean": "Tasa de cruces",
    "zcr_std": "Variación de cruces",
    "rms_mean": "Presión sonora",
    "rms_std": "Variación de presión",
    "rms_min": "Presión mínima",
    "rms_max": "Presión máxima",
    "amplitude_mean": "Amplitud media",
    "amplitude_std": "Variación de amplitud",
    "amplitude_max": "Amplitud máxima",
    "pad": "Relleno"
}

GRUPOS = [
    ("MFCC Media", 0, 40),
    ("MFCC Desv", 40, 80),
    ("MFCC Min", 80, 120),
    ("MFCC Max", 120, 160),
    ("Delta Media", 160, 200),
    ("Delta Desv", 200, 240),
    ("Delta2 Media", 240, 280),
    ("Delta2 Desv", 280, 320),
    ("Chroma", 320, 344),
    ("Contraste", 344, 372),
    ("Tonnetz", 372, 384),
    ("Poly", 384, 390),
    ("Ritmo/Espectral", 390, 413),
    ("Relleno", 413, 512)
]

FEATURE_NAMES = None
ruta_names = get_feature_names_path()
if os.path.exists(ruta_names):
    with open(ruta_names, "r", encoding="utf-8") as f:
        FEATURE_NAMES = json.load(f)

class Lienzo(FigureCanvas):
    def __init__(self):
        self.fig = Figure(figsize=(8,5), dpi=100, facecolor="#1A2B1F")
        self.ax = self.fig.add_subplot(111, facecolor="#0A1A0E")
        self.ax.tick_params(colors="#A6FF9E", labelsize=7)
        for spine in self.ax.spines.values():
            spine.set_color("#4CFF88")
        self.ax.xaxis.label.set_color("#A6FF9E")
        self.ax.yaxis.label.set_color("#A6FF9E")
        self.ax.title.set_color("#A6FF9E")
        super().__init__(self.fig)
        self.fig.tight_layout()
        self.setStyleSheet("background: #1A2B1F; border: none;")

    def draw(self):
        super().draw()

# ==================== VENTANA 3D ====================
class VentanaExplorador3D(QDialog):
    def __init__(self, X_umap, labels, paths, y, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Explorador 3D - Clusters")
        self.setGeometry(100, 100, 1200, 700)
        self.setStyleSheet("background:#1e1e1e; color:#cfd2d4;")
        self.X_umap = X_umap
        self.labels = labels
        self.paths = paths
        self.y = y
        self.init_ui()

    def init_ui(self):
        ly = QHBoxLayout(self)

        # --- Lienzo 3D ---
        canvas_w = QWidget()
        canvas_ly = QVBoxLayout(canvas_w)
        self.fig = Figure(figsize=(7,6), dpi=100, facecolor="#1e1e1e")
        self.ax = self.fig.add_subplot(111, projection='3d', facecolor="#2d2d2d")
        self.ax.xaxis.set_pane_color((0.1, 0.1, 0.1, 1.0))
        self.ax.yaxis.set_pane_color((0.1, 0.1, 0.1, 1.0))
        self.ax.zaxis.set_pane_color((0.1, 0.1, 0.1, 1.0))
        for axis in [self.ax.xaxis, self.ax.yaxis, self.ax.zaxis]:
            axis.label.set_color("white")
            axis.line.set_color("white")
        self.ax.tick_params(colors="white", labelsize=7)
        self.canvas = FigureCanvas(self.fig)
        self.fig.tight_layout()
        canvas_ly.addWidget(self.canvas)
        ly.addWidget(canvas_w, 2)

        # --- Panel derecho: info de clusters ---
        panel = QWidget()
        panel_ly = QVBoxLayout(panel)

        lbl_titulo = QLabel("TOP 10 TEMAS POR CLUSTER")
        lbl_titulo.setStyleSheet("font-weight:bold; font-size:12px; padding:5px;")
        panel_ly.addWidget(lbl_titulo)

        self.tabla_clusters = QTableWidget()
        self.tabla_clusters.setAlternatingRowColors(True)
        self.tabla_clusters.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla_clusters.setStyleSheet("""
            QTableWidget { background:#252525; color:#cfd2d4; font-size:9pt; }
            QHeaderView::section { background:#1e2a36; color:#E0A83A; font-weight:bold; padding:4px; }
        """)
        panel_ly.addWidget(self.tabla_clusters)

        ly.addWidget(panel, 1)

        self._pintar_3d()
        self._llenar_tabla()

    def _pintar_3d(self):
        self.ax.clear()
        labels = self.labels
        if labels is None:
            self.ax.set_title("Sin datos de clusters", color="white")
            self.canvas.draw()
            return
        n_clusters = len(set(labels))
        cm = plt.cm.tab10(np.linspace(0, 1, n_clusters))
        for lab in sorted(set(labels)):
            m = labels == lab
            c = cm[lab % 10] if lab >= 0 else (0.5, 0.5, 0.5)
            self.ax.scatter(
                self.X_umap[m, 0], self.X_umap[m, 1], self.X_umap[m, 2],
                c=[c], label=f"Cluster {lab}", alpha=0.6, s=12
            )
        self.ax.set_title("UMAP 3D - Clusters", color="white")
        self.ax.legend(fontsize=7, loc="upper left")
        self.canvas.draw()

    def _llenar_tabla(self):
        from collections import Counter
        labels = self.labels
        if labels is None or self.paths is None:
            return

        clusters_ordenados = sorted(set(labels))
        # Cabeceras: Cluster | Genero mayoritario | Top 10 temas
        self.tabla_clusters.setColumnCount(3)
        self.tabla_clusters.setHorizontalHeaderLabels(["Cluster", "Genero", "Top 10 temas"])
        self.tabla_clusters.setRowCount(len(clusters_ordenados))

        for row, lab in enumerate(clusters_ordenados):
            mask = labels == lab
            cnt = Counter(self.y[mask])
            genero_mayor = cnt.most_common(1)[0][0]
            n_total = sum(mask)

            # Cluster label
            item_cluster = QTableWidgetItem(f"Cluster {lab} ({n_total})")
            item_cluster.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            self.tabla_clusters.setItem(row, 0, item_cluster)

            # Genero mayoritario
            item_gen = QTableWidgetItem(genero_mayor)
            self.tabla_clusters.setItem(row, 1, item_gen)

            # Top 10 paths del cluster
            paths_cluster = self.paths[mask]
            top10 = []
            for i, p in enumerate(paths_cluster):
                if i >= 10:
                    break
                nombre = os.path.basename(str(p))
                # quitar extension
                nombre = os.path.splitext(nombre)[0]
                genero = str(self.y[mask][i]) if i < len(self.y[mask]) else ""
                top10.append(f"{i+1}. {nombre} [{genero}]")
            item_top = QTableWidgetItem("\n".join(top10))
            item_top.setFont(QFont("Consolas", 7))
            self.tabla_clusters.setItem(row, 2, item_top)

        self.tabla_clusters.resizeColumnsToContents()
        self.tabla_clusters.horizontalHeader().setStretchLastSection(True)

# ==================== PestExtraer ====================

class PestExtraer(QWidget):
    senal_progreso = pyqtSignal(str)
    senal_avance = pyqtSignal(int)
    senal_activo = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        self.init_ui()

    def init_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(20, 20, 20, 20)
        self.setStyleSheet("QCheckBox { color: #ecedee; background: transparent; }")
        b = QHBoxLayout()
        b.addWidget(QLabel("Carpeta musica:"))
        self.ruta_musica = QLineEdit("C:\\yt-dlp\\yt-dlp-master\\music")
        self.ruta_musica.setMinimumWidth(400)
        b.addWidget(self.ruta_musica)
        self.btn_sel = QPushButton("...")
        self.btn_sel.setToolTip("Seleccionar carpeta de música")
        self.btn_sel.clicked.connect(self._sel)
        b.addWidget(self.btn_sel)
        self.btn_go = QPushButton("EXTRAER FEATURES")
        self.btn_go.setToolTip("Extraer características acústicas de todos los archivos de audio en la carpeta seleccionada")
        self.btn_go.setStyleSheet("background:#2196F3;color:white;font-weight:bold;padding:8px")
        self.btn_go.clicked.connect(self.extraer)
        b.addWidget(self.btn_go)
        ly.addLayout(b)
        self.info = QLabel("Listo")
        self.info.setStyleSheet("font-weight:bold")
        ly.addWidget(self.info)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Max por clase:"))
        self.sp_max = QSpinBox()
        self.sp_max.setToolTip("Número máximo de muestras por clase durante la extracción")
        self.sp_max.setRange(10, 200)
        self.sp_max.setValue(50)
        hb.addWidget(self.sp_max)
        hb.addStretch()
        ly.addLayout(hb)
        self.txt = QTextEdit()
        self.txt.setReadOnly(True)
        self.txt.setStyleSheet("font-family:Consolas;font-size:9pt")
        ly.addWidget(self.txt)

    def _sel(self):
        r = QFileDialog.getExistingDirectory(self, "Carpeta", "C:\\yt-dlp\\yt-dlp-master\\music")
        if r:
            self.ruta_musica.setText(r)

    def extraer(self):
        raiz = self.ruta_musica.text().strip()
        if not os.path.isdir(raiz):
            return
        max_por = self.sp_max.value()
        self.btn_go.setEnabled(False)
        self.txt.setText("Iniciando extraccion en segundo plano...\n")
        self.worker = WorkerExtraer(raiz, max_por)
        self.worker.progreso.connect(self._on_progreso_extraer)
        self.worker.avance.connect(self.senal_avance)
        self.worker.activo.connect(self._on_activo_extraer)
        self.worker.finished.connect(self._on_fin_extraer)
        self.worker.start()

    def _on_progreso_extraer(self, texto):
        self.txt.append(texto)

    def _on_activo_extraer(self, activo):
        self.senal_activo.emit(activo)
        if not activo:
            self.btn_go.setEnabled(True)

    def _on_fin_extraer(self):
        if self.worker and hasattr(self.worker, 'resultado'):
            X, y, paths, clases, salida = self.worker.resultado
            self.info.setText(f"{len(X)} muestras en {salida}")
            QMessageBox.information(
                self, "Extraccion",
                "Features extraidas.\nGuardado en features_africa.npz"
            )
        self.worker = None


# ==================== PestClustering ====================

class PestClustering(QWidget):
    senal_progreso = pyqtSignal(str)
    senal_avance = pyqtSignal(int)
    senal_activo = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_app = parent  # Referencia a MainApp para usar splash
        self.X = None
        self.y = None
        self.paths = None
        self.clases = []
        self.umap_model = None
        self.labels = None
        self.X_umap = None
        self.cooc_labels = None
        self.labels_umap = None
        self.labels_jerarquico = None
        self.labels_consenso = None
        self.worker = None
        self.visor_3d = None
        self.feature_diffs = None
        self.init_ui()

    def init_ui(self):
        """Nuevo layout:
        Columna izquierda vertical: Carga | Métodos (con chk_bpm + sp_k) | Definición géneros | Visor texto LCD
        Resto del espacio: Visor 3D interactivo con estilo LCD verde / retro.
        Outliers eliminado.
        """
        layout_principal = QHBoxLayout(self)
        layout_principal.setContentsMargins(8, 8, 8, 8)
        layout_principal.setSpacing(8)

        # ====================================================================
        # COLUMNA IZQUIERDA (paneles de control apilados verticalmente)
        # ====================================================================
        col_izq = QWidget()
        col_izq.setFixedWidth(260)
        self.col_izq = col_izq
        col_izq_ly = QVBoxLayout(col_izq)
        col_izq_ly.setContentsMargins(0, 0, 0, 0)
        col_izq_ly.setSpacing(6)

        ESTILO_GROUPBOX = "QGroupBox { color:#E0A83A; font-weight:bold; border:1px solid #E0A83A; border-radius:4px; margin-top:10px; } QGroupBox::title { subcontrol-origin:margin; left:10px; padding:0 5px; }"
        grp_carga = RackGroupBox("CARGA")
        gc_ly = QVBoxLayout()
        gc_ly.setContentsMargins(5, 8, 5, 5)
        gc_ly.setSpacing(4)

        self.btn_cargar = PlasticLedButton("Cargar .npz", led_color="#4488FF", size="small")
        self.btn_cargar.setToolTip("Cargar archivo de features extraídas (.npz)")
        self.btn_cargar.clicked.connect(self.cargar)
        gc_ly.addWidget(self.btn_cargar, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_cargar_bd = PlasticLedButton("Cargar BD", led_color="#44AA44", size="small")
        self.btn_cargar_bd.setToolTip("Cargar features directamente desde la base de datos SQLite")
        self.btn_cargar_bd.clicked.connect(self.cargar_desde_bd)
        gc_ly.addWidget(self.btn_cargar_bd, alignment=Qt.AlignmentFlag.AlignCenter)

        self.info = QLabel("Sin datos")
        self.info.setStyleSheet(f"color:#00ff41; font-weight:bold; padding:2px 0; {get_console_css('9px')}")
        gc_ly.addWidget(self.info)

        grp_carga.setLayout(gc_ly)
        col_izq_ly.addWidget(grp_carga)

                # ---- GRUPO MÉTODOS ----
        grp_metodos = RackGroupBox("MÉTODOS")
        gm_ly = QVBoxLayout()
        gm_ly.setContentsMargins(5, 8, 5, 5)
        gm_ly.setSpacing(4)

        fila_opts = QHBoxLayout()
        fila_opts.setSpacing(6)
        self.chk_bpm = PlasticLedButton("BPM", led_color="#44FF44", size="xsmall")
        self.chk_bpm.setToolTip("Incluir tempo (BPM) como feature en el clustering")
        self.chk_bpm.setCheckable(True)
        self.chk_bpm.setChecked(True)
        fila_opts.addWidget(self.chk_bpm)
        fila_opts.addWidget(QLabel("K="))
        self.sp_k = QSpinBox()
        self.sp_k.setToolTip("Número de clusters K (0 = automático)")
        self.sp_k.setRange(0, 30)
        self.sp_k.setValue(0)
        self.sp_k.setFixedWidth(55)
        fila_opts.addWidget(self.sp_k)
        fila_opts.addStretch()
        gm_ly.addLayout(fila_opts)

        self.btn_umap = PlasticLedButton("UMAP+KMeans", led_color="#44FF44", size="small")
        self.btn_umap.setToolTip("Reducción dimensional UMAP + clustering K-Means")
        self.btn_umap.clicked.connect(self.clustering_umap)
        self.btn_umap.setEnabled(False)
        gm_ly.addWidget(self.btn_umap, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_dendro = PlasticLedButton("Jerárquico", led_color="#FFAA44", size="small")
        self.btn_dendro.setToolTip("Clustering jerárquico aglomerativo (dendrograma)")
        self.btn_dendro.clicked.connect(self.clustering_jerarquico)
        self.btn_dendro.setEnabled(False)
        gm_ly.addWidget(self.btn_dendro, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_consenso = PlasticLedButton("Excitación campos", led_color="#4488FF", size="small")
        self.btn_consenso.setToolTip("Clustering por excitación de campos semánticos")
        self.btn_consenso.clicked.connect(self.clustering_consenso)
        self.btn_consenso.setEnabled(False)
        gm_ly.addWidget(self.btn_consenso, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_firmas = PlasticLedButton("Firmas de estilo", led_color="#FF44FF", size="small")
        self.btn_firmas.setToolTip("Extraer firmas acústicas de estilo por cluster")
        self.btn_firmas.clicked.connect(self.firmas_estilo)
        self.btn_firmas.setEnabled(False)
        gm_ly.addWidget(self.btn_firmas, alignment=Qt.AlignmentFlag.AlignCenter)

        grp_metodos.setLayout(gm_ly)
        col_izq_ly.addWidget(grp_metodos)

                # ---- GRUPO DEFINICIÓN DE GÉNEROS ----
        grp_generos = RackGroupBox("DEFINICIÓN DE GÉNEROS")
        gg_ly = QVBoxLayout()
        gg_ly.setContentsMargins(5, 8, 5, 5)
        gg_ly.setSpacing(4)

        self.btn_renombrar = PlasticLedButton("Renombrar clusters", led_color="#FFAA44", size="small")
        self.btn_renombrar.setToolTip("Asignar nombres personalizados a los clusters")
        self.btn_renombrar.clicked.connect(self.renombrar_cluster)
        self.btn_renombrar.setEnabled(False)
        gg_ly.addWidget(self.btn_renombrar, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_ree = PlasticLedButton("Re-etiquetar", led_color="#4488FF", size="small")
        self.btn_ree.setToolTip("Re-etiquetar clusters con nombres de género")
        self.btn_ree.clicked.connect(self.reetiquetar)
        self.btn_ree.setEnabled(False)
        gg_ly.addWidget(self.btn_ree, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_fijar = PlasticLedButton("Fijar nombres", led_color="#44FF44", size="small")
        self.btn_fijar.setToolTip("Guardar definiciones de género en archivo JSON")
        self.btn_fijar.clicked.connect(self.fijar_generos)
        self.btn_fijar.setEnabled(False)
        gg_ly.addWidget(self.btn_fijar, alignment=Qt.AlignmentFlag.AlignCenter)

        grp_generos.setLayout(gg_ly)
        col_izq_ly.addWidget(grp_generos)

                # ---- VISOR DE TEXTO (MonochromeScreen) ----
        grp_visor_txt = RackGroupBox("VISOR")
        vt_ly = QVBoxLayout()
        vt_ly.setContentsMargins(4, 4, 4, 4)

        self.txt_resultados = QTextEdit()
        self.txt_resultados.setReadOnly(True)
        self.txt_resultados.setStyleSheet(f"""
            QTextEdit {{
                background: transparent; color: #00ff41;
                border: none;
                {get_console_css('9px')}
            }}
        """)
        from utils.ufulu_style import MonochromeScreen
        scr_visor = MonochromeScreen(scanlines=True, titulo="LOG")
        scr_visor.setWidget(self.txt_resultados)
        vt_ly.addWidget(scr_visor)

        grp_visor_txt.setLayout(vt_ly)
        col_izq_ly.addWidget(grp_visor_txt, 1)  # se estira

        # ====================================================================
        # ZONA PRINCIPAL: VISOR 3D o 2D dentro de MonochromeScreen
        # ====================================================================
        visor_contenido = QWidget()
        visor_contenido.setStyleSheet("background: transparent;")
        visor_ly = QVBoxLayout(visor_contenido)
        visor_ly.setContentsMargins(0, 0, 0, 0)
        visor_ly.setSpacing(4)

        if HAY_VISOR_3D:
            self.visor_3d = Visor3DPlotly()
            self.visor_3d.setStyleSheet("background: transparent; border: none;")
            visor_ly.addWidget(self.visor_3d, 1)
        else:
            self.lienzo_umap = Lienzo()
            visor_ly.addWidget(self.lienzo_umap, 1)

            btn_bar = QHBoxLayout()
            btn_bar.setSpacing(6)
            self.btn_por_cluster = QPushButton("◆ CLUSTER")
            self.btn_por_cluster.setToolTip("Visualizar puntos coloreados por cluster")
            self.btn_por_cluster.setFixedHeight(22)
            self.btn_por_cluster.clicked.connect(self.graficar_clusters)
            self.btn_por_genero = QPushButton("◆ GENERO")
            self.btn_por_genero.setToolTip("Visualizar puntos coloreados por género")
            self.btn_por_genero.setFixedHeight(22)
            self.btn_por_genero.clicked.connect(self.graficar_generos)
            self.btn_por_consenso = QPushButton("◆ CONSENSO")
            self.btn_por_consenso.setToolTip("Visualizar puntos coloreados por consenso")
            self.btn_por_consenso.setFixedHeight(22)
            self.btn_por_consenso.clicked.connect(self.graficar_consenso)
            for b in [self.btn_por_cluster, self.btn_por_genero, self.btn_por_consenso]:
                b.setStyleSheet("""
                    QPushButton {
                        background: #1A2B1F;
                        color: #A6FF9E;
                        border: 1px solid #4CFF88;
                        font-family: 'Consolas', monospace;
                        font-size: 8px;
                        font-weight: bold;
                        letter-spacing: 2px;
                        padding: 2px 8px;
                        border-radius: 2px;
                    }
                    QPushButton:hover {
                        background: #2D4B3F;
                        border: 1px solid #A6FF9E;
                    }
                    QPushButton:pressed {
                        background: #4CFF88;
                        color: #0D1F12;
                    }
                """)
            btn_bar.addStretch()
            btn_bar.addWidget(self.btn_por_cluster)
            btn_bar.addWidget(self.btn_por_genero)
            btn_bar.addWidget(self.btn_por_consenso)
            btn_bar.addStretch()
            visor_ly.addLayout(btn_bar)

        self._lbl_progreso_visor = QLabel("")
        self._lbl_progreso_visor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_progreso_visor.setWordWrap(True)
        self._lbl_progreso_visor.setStyleSheet("""
            color: #00ff41;
            background: transparent;
            font-family: "Workbench", monospace;
            font-size: 14px;
            padding: 30px;
        """)
        self._lbl_progreso_visor.hide()
        visor_ly.addWidget(self._lbl_progreso_visor, 1)

        scr_visor_3d = MonochromeScreen(scanlines=True, titulo="CLUSTERING 3D")
        scr_visor_3d.setWidget(visor_contenido)

        layout_principal.addWidget(col_izq)
        layout_principal.addWidget(scr_visor_3d, 1)

        scale.scale_changed.connect(self._resize_lab)

    def _resize_lab(self):
        if hasattr(self, 'col_izq'):
            self.col_izq.setFixedWidth(max(200, scale.size_px(20.0, 'w')))

        # ================== BLOQUEO UI DURANTE WORKERS ==================
        # ================== BLOQUEO UI DURANTE WORKERS ==================

    def _bloquear_ui(self, bloqueado):
        btns = [self.btn_cargar, self.btn_cargar_bd, self.btn_umap,
                self.btn_dendro, self.btn_consenso,
                self.btn_ree, self.btn_renombrar, self.btn_firmas]
        # Añadir botones de coloreado 2D si existen
        for attr in ['btn_por_cluster', 'btn_por_genero', 'btn_por_consenso']:
            if hasattr(self, attr):
                btns.append(getattr(self, attr))
        for btn in btns:
            if btn is not None:
                btn.setEnabled(not bloqueado)
        self.chk_bpm.setEnabled(not bloqueado)

    def cargar(self):
        r, _ = QFileDialog.getOpenFileName(self, "Abrir .npz", get_data_dir(), "NPZ (*.npz)")
        if not r:
            return
        d = np.load(r, allow_pickle=True)
        self.X = d["X"]
        self.y = d["y"]
        self.paths = d["paths"]
        self.clases = sorted(set(list(self.y)))
        self.info.setText(f"{len(self.X)} muestras | {len(set(self.y))} clases")
        self.btn_umap.setEnabled(True)
        self.btn_dendro.setEnabled(True)
        self.btn_consenso.setEnabled(True)
        self.txt_resultados.setText("Datos cargados. Elige metodo de clustering.")

    def cargar_desde_bd(self):
        if self.main_app and hasattr(self.main_app, '_ejecutar_con_splash'):
            self.main_app._ejecutar_con_splash(
                total_items=0,
                procesador=lambda actualizar: self._cargar_desde_bd_hilo(actualizar),
                callback_final=lambda r: self._cargar_desde_bd_final(r),
                titulo="CARGAR BD"
            )
        else:
            self._cargar_desde_bd_directo()

    def _cargar_desde_bd_hilo(self, actualizar):
        from core.collection_manager import CollectionManager
        db = CollectionManager()
        rows = db._conn.cursor().execute(
            "SELECT notas, filename, estilo, bpm, wave_data FROM tracks WHERE wave_data IS NOT NULL"
        ).fetchall()
        if not rows:
            return {"X": None, "y": None, "paths": None, "clases": [], "total": 0}

        X = []
        y = []
        paths = []
        skipped = []
        total = len(rows)
        for i, row in enumerate(rows):
            notas = row["notas"] or ""
            filename = row["filename"] or ""
            estilo = row["estilo"] or "Sin genero"
            try:
                import json
                adn = json.loads(row["wave_data"]) if isinstance(row["wave_data"], str) else row["wave_data"]
            except Exception as exc:
                skipped.append(f"{filename or notas or f'track_{i+1}'}: wave_data inválido ({exc})")
                continue
            feat_excitacion = adn.get("feat_excitacion", []) if isinstance(adn, dict) else []
            if not isinstance(feat_excitacion, (list, tuple, np.ndarray)):
                skipped.append(f"{filename or notas or f'track_{i+1}'}: feat_excitacion no es una lista válida")
                continue
            if len(feat_excitacion) != 512:
                skipped.append(f"{filename or notas or f'track_{i+1}'}: feat_excitacion={len(feat_excitacion)} (se esperaba 512)")
                continue
            feat = np.array(feat_excitacion, dtype=np.float32)
            X.append(feat)
            y.append(estilo)
            ident = notas if (notas and str(notas).startswith("UF-")) else (filename if filename else f"track_{len(X)}")
            paths.append(ident)
            if i % 10 == 0:
                actualizar(i + 1, total)

        resultado = {
            "X": np.array(X).astype(np.float32) if X else None,
            "y": np.array(y) if y else None,
            "paths": np.array(paths) if paths else None,
            "clases": sorted(set(y)) if y else [],
            "total": len(X),
            "skipped": skipped,
            "skipped_count": len(skipped)
        }
        return resultado

    def _cargar_desde_bd_final(self, r):
        if r["X"] is None or r["total"] == 0:
            self.txt_resultados.append("No hay tracks con wave_data.\n")
            return
        self.X = r["X"]
        self.y = r["y"]
        self.paths = r["paths"]
        self.clases = r["clases"]
        self.info.setText(f"BD: {r['total']} tracks | {len(self.clases)} estilos")
        self.btn_umap.setEnabled(True)
        self.btn_dendro.setEnabled(True)
        self.btn_consenso.setEnabled(True)
        self.txt_resultados.append(f"\n{r['total']} tracks cargados desde BD.\n")
        skipped_count = r.get("skipped_count", 0)
        if skipped_count:
            self.txt_resultados.append(f"Se omitieron {skipped_count} tracks por datos incompletos o inválidos.\n")
            for item in r.get("skipped", [])[:10]:
                self.txt_resultados.append(f"  - {item}\n")
            if skipped_count > 10:
                self.txt_resultados.append(f"  ... y {skipped_count - 10} más\n")

    def _cargar_desde_bd_directo(self):
        """Fallback sin splash."""
        try:
            from core.collection_manager import CollectionManager
        except ImportError:
            QMessageBox.warning(self, "Error", "No se encuentra collection_manager.py")
            return
        self.txt_resultados.setText("Cargando desde BD...\n")
        db = CollectionManager()
        rows = db._conn.cursor().execute(
            "SELECT notas, filename, estilo, bpm, wave_data FROM tracks WHERE wave_data IS NOT NULL"
        ).fetchall()
        if not rows:
            self.txt_resultados.append("No hay tracks con wave_data.\n")
            return
        X = []
        y = []
        paths = []
        skipped = []
        import json
        for row in rows:
            notas = row["notas"] or ""
            filename = row["filename"] or ""
            estilo = row["estilo"] or "Sin genero"
            try:
                adn = json.loads(row["wave_data"]) if isinstance(row["wave_data"], str) else row["wave_data"]
            except Exception as exc:
                skipped.append(f"{filename or notas or f'track_{len(X)+1}'}: wave_data inválido ({exc})")
                continue
            feat_excitacion = adn.get("feat_excitacion", []) if isinstance(adn, dict) else []
            if not isinstance(feat_excitacion, (list, tuple, np.ndarray)):
                skipped.append(f"{filename or notas or f'track_{len(X)+1}'}: feat_excitacion no es una lista válida")
                continue
            if len(feat_excitacion) != 512:
                skipped.append(f"{filename or notas or f'track_{len(X)+1}'}: feat_excitacion={len(feat_excitacion)} (se esperaba 512)")
                continue
            feat = np.array(feat_excitacion, dtype=np.float32)
            X.append(feat)
            y.append(estilo)
            ident = notas if (notas and str(notas).startswith("UF-")) else (filename or f"track_{len(X)}")
            paths.append(ident)
        if not X:
            return
        self.X = np.array(X).astype(np.float32)
        self.y = np.array(y)
        self.paths = np.array(paths)
        self.clases = sorted(set(self.y))
        self.info.setText(f"BD: {len(self.X)} tracks | {len(self.clases)} estilos")
        self.btn_umap.setEnabled(True)
        self.btn_dendro.setEnabled(True)
        self.btn_consenso.setEnabled(True)
        self.txt_resultados.append(f"\n{len(self.X)} tracks cargados desde BD.\n")
        if skipped:
            self.txt_resultados.append(f"Se omitieron {len(skipped)} tracks por datos incompletos o inválidos.\n")
            for item in skipped[:10]:
                self.txt_resultados.append(f"  - {item}\n")
            if len(skipped) > 10:
                self.txt_resultados.append(f"  ... y {len(skipped) - 10} más\n")

    def clustering_umap(self):
        if self.X is None:
            return
        if self.worker is not None:
            return
        X_uso = self._X_sin_bpm()
        if X_uso is None:
            return
        self._deshabilitar_clustering()
        self._mostrar_overlay_progreso()
        self._lbl_progreso_visor.setText("")
        self.txt_resultados.setText("UMAP reduciendo a 2D...\n")
        self.worker = WorkerUmap(self.X, X_uso, k_forzado=self.sp_k.value())
        self.worker.progreso.connect(self._append_progreso)
        self.worker.activo.connect(self._on_umap_finalizado)
        self.worker.start()

    def _on_umap_finalizado(self, activo):
        if activo:
            return
        worker = self.sender()
        umap_model, X_umap, labels, mejor_k, mejor_s, feature_diffs = worker.resultado
        self.umap_model = umap_model
        self.X_umap = X_umap
        self.labels = labels
        self.cooc_labels = None
        self.labels_umap = labels.copy()
        self.labels_jerarquico = None
        self.labels_consenso = None
        self._mostrar_diferencias_features(labels, feature_diffs, "UMAP+KMeans")
        self.mostrar_resultados(labels, "UMAP+KMeans")
        self._lbl_progreso_visor.setText(self._lbl_progreso_visor.text() + "\n\nClustering completado.")
        self._habilitar_clustering()
        self.worker = None
        self._finalizar_visor(labels)

    def clustering_jerarquico(self):
        if self.X is None:
            return
        if self.worker is not None:
            return
        X_uso = self._X_sin_bpm()
        if X_uso is None:
            return
        self._deshabilitar_clustering()
        self._mostrar_overlay_progreso()
        self._lbl_progreso_visor.setText("")
        self.txt_resultados.setText("Calculando dendrograma...\n")
        self.worker = WorkerJerarquico(self.X, X_uso, k_forzado=self.sp_k.value())
        self.worker.progreso.connect(self._append_progreso)
        self.worker.activo.connect(self._on_jerarquico_finalizado)
        self.worker.start()

    def _on_jerarquico_finalizado(self, activo):
        if activo:
            return
        worker = self.sender()
        Z, labels, X_umap, mejor_k, mejor_s, feature_diffs = worker.resultado
        self.labels = labels
        self.X_umap = X_umap
        self.cooc_labels = None
        self.labels_jerarquico = labels.copy()
        self.labels_umap = None
        self.labels_consenso = None
        self._mostrar_diferencias_features(labels, feature_diffs, "Jerárquico")
        self.mostrar_resultados(labels, "Jerarquico")
        self._lbl_progreso_visor.setText(self._lbl_progreso_visor.text() + "\n\nClustering completado.")
        self._habilitar_clustering()
        self.worker = None
        self._finalizar_visor(labels)

    def clustering_consenso(self):
        if self.X is None:
            return
        if self.worker is not None:
            return
        X_uso = self._X_sin_bpm()
        if X_uso is None:
            return
        self._deshabilitar_clustering()
        self._mostrar_overlay_progreso()
        self._lbl_progreso_visor.setText("")
        self.txt_resultados.setText("Clustering por excitacion de campos...\n")
        self.worker = WorkerConsenso(self.X, X_uso, k_forzado=self.sp_k.value())
        self.worker.progreso.connect(self._append_progreso)
        self.worker.activo.connect(self._on_consenso_finalizado)
        self.worker.start()

    def _on_consenso_finalizado(self, activo):
        if activo:
            return
        worker = self.sender()
        cooc_labels, X_umap, umap_model, mejor_k, mejor_s, feature_diffs, field_firma = worker.resultado
        self.umap_model = umap_model
        self.X_umap = X_umap
        self.cooc_labels = cooc_labels
        self.labels = cooc_labels
        self.labels_consenso = cooc_labels.copy()
        self.labels_umap = None
        self.labels_jerarquico = None
        self._mostrar_diferencias_features(cooc_labels, feature_diffs, "Excitación", field_firma=field_firma)
        self.mostrar_resultados(cooc_labels, "Excitacion")
        self._lbl_progreso_visor.setText(self._lbl_progreso_visor.text() + "\n\nClustering completado.")
        self._habilitar_clustering()
        self.worker = None
        self._finalizar_visor(cooc_labels)

    def _mostrar_overlay_progreso(self):
        """Oculta el visor 3D/2D y muestra el label de progreso."""
        if hasattr(self, 'visor_3d') and self.visor_3d is not None:
            self.visor_3d.hide()
        if hasattr(self, 'lienzo_umap'):
            self.lienzo_umap.hide()
        self._lbl_progreso_visor.show()

    def _finalizar_visor(self, labels):
        """Oculta el overlay de progreso y renderiza el visor con los resultados."""
        self._lbl_progreso_visor.hide()
        self._render_visor(labels)

    def _deshabilitar_clustering(self):
        self.btn_umap.setEnabled(False)
        self.btn_dendro.setEnabled(False)
        self.btn_consenso.setEnabled(False)
        self.btn_ree.setEnabled(False)
        self.btn_firmas.setEnabled(False)
        self.btn_renombrar.setEnabled(False)
        self.btn_fijar.setEnabled(False)

    def _habilitar_clustering(self):
        self.btn_umap.setEnabled(True)
        self.btn_dendro.setEnabled(True)
        self.btn_consenso.setEnabled(True)
        self.btn_ree.setEnabled(True)
        self.btn_firmas.setEnabled(True)
        self.btn_renombrar.setEnabled(True)
        self.btn_fijar.setEnabled(True)

    def mostrar_resultados(self, labels, metodo):
        """Solo texto — no renderiza el visor (eso lo hace _render_visor)."""
        self.txt_resultados.append(f"\nCOMPOSICION DE CLUSTERS ({metodo}):\n")

        for lab in sorted(set(labels)):
            mask = labels == lab
            clases = self.y[mask]
            cnt = Counter(clases)
            mayor = cnt.most_common(1)[0]
            pct = mayor[1] / sum(mask) * 100
            self.txt_resultados.append(
                f"\nCluster {lab} ({sum(mask)} muestras) - "
                f"Mayoria: {mayor[0]} ({pct:.0f}%)"
            )
            for cls, n in cnt.most_common(5):
                self.txt_resultados.append(f"    {cls}: {n}")

                out_rows = []
        for lab in sorted(set(labels)):
            mask = labels == lab
            clases_en_cluster = self.y[mask]
            if sum(mask) < 2:
                continue
            clase_mayor = Counter(clases_en_cluster).most_common(1)[0][0]
            outliers = np.where((labels == lab) & (self.y != clase_mayor))[0]
            for idx in outliers:
                out_rows.append((
                    os.path.basename(str(self.paths[idx])),
                    str(self.y[idx]),
                    f"Cluster {lab} ({clase_mayor})"
                ))

        self.txt_resultados.append(f"\nTotal outliers: {len(out_rows)}")
        if out_rows:
            self.txt_resultados.append("OUTLIERS DETECTADOS:\n")
            for arch, etiq, clus in out_rows[:30]:
                self.txt_resultados.append(f"  {arch}: etiquetado '{etiq}' -> {clus}\n")
            if len(out_rows) > 30:
                self.txt_resultados.append(f"  ... y {len(out_rows)-30} más\n")

    def _mostrar_diferencias_features(self, labels, feature_diffs, metodo, field_firma=None):
        """Escribe en el log y en el panel visual la firma de campo de cada cluster."""
        self.feature_diffs = feature_diffs or []
        self.txt_resultados.append(f"\nDIFERENCIAS DE FEATURES ({metodo}):\n")
        if not feature_diffs:
            self.txt_resultados.append("  No se encontraron diferencias significativas en el espacio de features.\n")
            self._render_panel_firmas(metodo, [])
            return

        agrupadas = {}
        for item in feature_diffs:
            agrupadas.setdefault(int(item["cluster"]), []).append(item)

        for lab in sorted(agrupadas):
            items = agrupadas[lab]
            self.txt_resultados.append(f"\nCluster {lab}:")
            for item in items[:20]:
                self.txt_resultados.append(
                    f"  {item['feature_name']} ({item['feature_index']}): "
                    f"{item['direction']} {item['delta_sigma']:.3f}σ "
                    f"(cluster={item['cluster_mean']:.4f}, global={item['global_mean']:.4f})"
                )
            if len(items) > 20:
                self.txt_resultados.append(f"  ... y {len(items) - 20} features más")

        self._render_panel_firmas(metodo, feature_diffs, field_firma=field_firma)

    def _render_panel_firmas(self, metodo, feature_diffs, field_firma=None):
        if not hasattr(self, 'txt_resultados') or self.txt_resultados is None:
            return

        self.txt_resultados.append(f"\n=== FIRMA DE CAMPO ({metodo.upper()}) ===\n")
        if not feature_diffs:
            self.txt_resultados.append("SIN FIRMAS\nNo se encontraron diferencias significativas en el espacio de features.\n")
            return

        resumen = resumir_diferencias_features_por_cluster(feature_diffs, max_items=6, umbral_sigma=0.6)
        if not resumen and not field_firma:
            self.txt_resultados.append("SIN FIRMAS RELEVANTES\n")
            return

        for lab in sorted(set(list(resumen.keys()) + list((field_firma or {}).keys()))):
            self.txt_resultados.append(f"CLUSTER {lab}\n")
            if field_firma and lab in field_firma:
                self.txt_resultados.append("  PATRON INTERNO:\n")
                for item in field_firma[lab][:4]:
                    self.txt_resultados.append(
                        f"    {item['feature_name']} [{item['feature_index']}] "
                        f"{float(item['delta_sigma']):.2f}σ\n"
                    )
            if lab in resumen:
                self.txt_resultados.append("  DIFERENCIA VS GLOBAL:\n")
                for item in resumen[lab][:3]:
                    self.txt_resultados.append(
                        f"    {item['feature_name']} [{item['feature_index']}] "
                        f"{item['direction']} {float(item['delta_sigma']):.2f}σ\n"
                    )
            self.txt_resultados.append("\n")

    def _render_visor(self, labels):
        """Renderiza el visor 3D o 2D con los labels dados."""
        if hasattr(self, 'visor_3d') and self.visor_3d is not None and self.X_umap is not None:
            try:
                if self.X_umap.shape[1] < 3:
                    X_uso = self._X_sin_bpm()
                    if X_uso is not None:
                        import umap
                        umap_3d = umap.UMAP(n_components=3, random_state=42, n_neighbors=15, min_dist=0.1)
                        X_3d = umap_3d.fit_transform(X_uso)
                    else:
                        X_3d = None
                else:
                    X_3d = self.X_umap[:, :3]

                if X_3d is not None:
                    self.visor_3d.set_datos(
                        X_3d, labels,
                        nombres=[os.path.basename(str(p)) for p in self.paths],
                        generos=list(self.y)
                    )
                    self.visor_3d.show()
            except Exception as e:
                self.txt_resultados.append(f"  (visor 3D: {e})\n")
        elif hasattr(self, 'lienzo_umap'):
            self.lienzo_umap.show()
            self.graficar_clusters()

    def _append_progreso(self, texto):
        """Actualiza el log de texto y, para líneas relevantes, el overlay del visor."""
        self.txt_resultados.append(texto)
        t = texto.strip()
        if not t:
            return
        # Solo mostrar en el overlay líneas con información significativa
        if any(kw in t for kw in ['K=', 'UMAP', 'Mejor K', 'Dendrograma', 'Matriz',
                                   'Clustering', 'Features', 'Calculando', 'Buscando']):
            current = self._lbl_progreso_visor.text()
            lines = current.split('\n') if current else []
            lines.append(t)
            # Mantener solo las últimas 15 líneas para no saturar el QLabel
            if len(lines) > 15:
                lines = lines[-15:]
            self._lbl_progreso_visor.setText('\n'.join(lines))

    def graficar_clusters(self):
        if self.X_umap is None:
            return
        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            return
        self.lienzo_umap.ax.clear()
        n_clusters = len(set(labels))
        paleta_verde = ["#A6FF9E","#4CFF88","#2ECC71","#1DB954","#6BFF6B",
                        "#80E880","#3CB043","#7CFC00","#00FF7F","#A8E4A0",
                        "#5F9EA0","#8FBC8F","#66CDAA","#90EE90","#32CD32",
                        "#228B22","#00FA9A","#ADFF2F","#7FFF00","#00FF00"]
        cm = [paleta_verde[i % len(paleta_verde)] for i in range(n_clusters)]
        for lab in sorted(set(labels)):
            m = labels == lab
            c = cm[lab % len(cm)] if lab >= 0 else "#3CB043"
            self.lienzo_umap.ax.scatter(
                self.X_umap[m, 0], self.X_umap[m, 1],
                c=c, label=f"Cluster {lab}", alpha=0.7, s=15
            )
        self.lienzo_umap.ax.legend(fontsize=7, labelcolor="#A6FF9E")
        self.lienzo_umap.ax.set_title("PCA - Coloreado por cluster", color="#A6FF9E")
        self.lienzo_umap.draw()

    def graficar_generos(self):
        if self.X_umap is None:
            return
        self.lienzo_umap.ax.clear()
        paleta_verde = ["#A6FF9E","#4CFF88","#2ECC71","#1DB954","#6BFF6B",
                        "#80E880","#3CB043","#7CFC00","#00FF7F","#A8E4A0"]
        cm = [paleta_verde[i % len(paleta_verde)] for i in range(len(self.clases))]
        for i, cls in enumerate(self.clases):
            m = self.y == cls
            self.lienzo_umap.ax.scatter(
                self.X_umap[m, 0], self.X_umap[m, 1],
                c=cm[i], label=cls, alpha=0.7, s=15
            )
        self.lienzo_umap.ax.legend(fontsize=7, labelcolor="#A6FF9E")
        self.lienzo_umap.ax.set_title("PCA - Coloreado por genero original", color="#A6FF9E")
        self.lienzo_umap.draw()

    def graficar_consenso(self):
        if self.X_umap is None or self.cooc_labels is None:
            self.txt_resultados.append("Primero ejecuta 'Excitacion de campos'\n")
            return
        self.lienzo_umap.ax.clear()
        labels = self.cooc_labels
        n_clusters = len(set(labels))
        paleta_verde = ["#A6FF9E","#4CFF88","#2ECC71","#1DB954","#6BFF6B",
                        "#80E880","#3CB043","#7CFC00","#00FF7F","#A8E4A0",
                        "#5F9EA0","#8FBC8F","#66CDAA","#90EE90","#32CD32",
                        "#228B22","#00FA9A","#ADFF2F","#7FFF00","#00FF00"]
        cm = [paleta_verde[i % len(paleta_verde)] for i in range(n_clusters)]
        for lab in sorted(set(labels)):
            m = labels == lab
            c = cm[lab % len(cm)] if lab >= 0 else "#3CB043"
            self.lienzo_umap.ax.scatter(
                self.X_umap[m, 0], self.X_umap[m, 1],
                c=c, label=f"Consenso {lab}", alpha=0.7, s=15
            )
        self.lienzo_umap.ax.legend(fontsize=7, labelcolor="#A6FF9E")
        self.lienzo_umap.ax.set_title("PCA - Coloreado por consenso (512 dims)", color="#A6FF9E")
        self.lienzo_umap.draw()

    def renombrar_cluster(self):
        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            self.txt_resultados.append("Primero ejecuta clustering.\n")
            return

        clusters = sorted(set(labels))
        cluster_sel, ok = QInputDialog.getItem(
            self, "Renombrar cluster", "Selecciona cluster:",
            [f"Cluster {c}" for c in clusters], 0, False
        )
        if not ok:
            return
        lab = int(cluster_sel.split()[1])

        nuevo_nombre, ok = QInputDialog.getText(
            self, "Nuevo nombre", f"Nuevo nombre para Cluster {lab}:"
        )
        if not ok or not nuevo_nombre.strip():
            return

        nuevo_nombre = nuevo_nombre.strip().title()
        mask = labels == lab
        viejos = Counter(self.y[mask])
        self.y[mask] = nuevo_nombre

        self.txt_resultados.append(f"\n=== RENOMBRAR CLUSTER {lab} ===\n")
        self.txt_resultados.append(
            f"Cluster {lab}: {dict(viejos)} -> {nuevo_nombre}\n"
        )
        self.mostrar_resultados(labels, "Renombrado")
    def reetiquetar(self):
        """Asigna los nombres actuales de los clusters a los archivos en BD.
        NO toca genre_definitions ni el clasificador."""
        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            self.txt_resultados.append("Primero ejecuta clustering.\n")
            return

        self.txt_resultados.append(f"\n=== RE-ETIQUETAR (BD) ===\n")

        # Usar la conexión existente de la app, no abrir una nueva
        db_conn = None
        if hasattr(self, 'main_app') and hasattr(self.main_app, 'db') and hasattr(self.main_app.db, '_conn'):
            db_conn = self.main_app.db._conn
        if db_conn is None:
            self.txt_resultados.append("ERROR: No se pudo acceder a la base de datos.\n")
            return

        cursor = db_conn.cursor()
        cambios = 0
        total_pendientes = 0
        for lab in sorted(set(labels)):
            mask = labels == lab
            paths_cluster = self.paths[mask]
            generos_cluster = Counter(self.y[mask])
            genero = generos_cluster.most_common(1)[0][0]

            for path in paths_cluster:
                codigo_uf = str(path).strip()
                if not codigo_uf.startswith("UF-"):
                    continue
                total_pendientes += 1
                try:
                    cursor.execute(
                        "UPDATE tracks SET estilo=? WHERE notas=?",
                        (genero, codigo_uf)
                    )
                    if cursor.rowcount > 0:
                        cambios += 1
                except Exception as e:
                    self.txt_resultados.append(f"  Error actualizando UF {codigo_uf}: {e}\n")

            self.txt_resultados.append(
                f"Cluster {lab} -> '{genero}' ({sum(mask)} tracks)\n"
            )
            QApplication.processEvents()

        db_conn.commit()
        self.txt_resultados.append(f"\nPendientes: {total_pendientes} | Actualizados: {cambios}\n")
        QMessageBox.information(self, "Re-etiquetar",
            f"{cambios} de {total_pendientes} tracks actualizados en BD.\n"
            "Los cambios se aplicarán al recargar.")
    def fijar_generos(self):
        """Fija los nombres actuales como géneros oficiales.
        Actualiza genre_definitions, .npz, clasificador y crea carpetas."""
        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            self.txt_resultados.append("Primero ejecuta clustering.\n")
            return
        if self.X is None or self.y is None:
            self.txt_resultados.append("No hay datos cargados.\n")
            return

        self.txt_resultados.append("\n=== FIJAR GENEROS ===\n")

        # ── Detectar si los clusters ya fueron renombrados manualmente ──
        renombrado_manual = True
        for lab in sorted(set(labels)):
            mask = labels == lab
            if len(set(self.y[mask])) > 1:
                renombrado_manual = False
                break

        # ── Asignar nombres únicos por cluster ──
        if renombrado_manual:
            self.txt_resultados.append("Clusters renombrados manualmente — usando nombres asignados.\n")
            generos_asignados = []
            for lab in sorted(set(labels)):
                mask = labels == lab
                genero = Counter(self.y[mask]).most_common(1)[0][0]
                generos_asignados.append(genero)
        else:
            self.txt_resultados.append("Asignando nombres automáticos por eliminación competitiva...\n")
            candidatos = []
            for lab in sorted(set(labels)):
                mask = labels == lab
                for genero, cnt in Counter(self.y[mask]).most_common():
                    candidatos.append((lab, genero, cnt))
            candidatos.sort(key=lambda x: x[2], reverse=True)

            generos_asignados = [None] * len(set(labels))
            generos_usados = set()
            clusters_asignados = set()

            for lab, genero, cnt in candidatos:
                if lab in clusters_asignados:
                    continue
                if genero in generos_usados:
                    continue
                generos_asignados[lab] = genero
                generos_usados.add(genero)
                clusters_asignados.add(lab)
                self.txt_resultados.append(
                    f"  Cluster {lab} -> '{genero}' ({cnt} tracks)\n"
                )

            for lab in sorted(set(labels)):
                if generos_asignados[lab] is None:
                    mask = labels == lab
                    fallback = Counter(self.y[mask]).most_common(1)[0][0]
                    genero_unico = f"{fallback} #{lab}"
                    generos_asignados[lab] = genero_unico
                    self.txt_resultados.append(
                        f"  Cluster {lab} -> '{genero_unico}' (fallback)\n"
                    )

            for lab in sorted(set(labels)):
                mask = labels == lab
                self.y[mask] = generos_asignados[lab]

        self.txt_resultados.append(f"\nGéneros finales: {generos_asignados}\n")

        self._deshabilitar_clustering()
        self.worker = WorkerFijarGeneros(self.X, self.y.copy(), self.paths, labels, generos_asignados, self.main_app.db)
        self.worker.progreso.connect(self.txt_resultados.append)
        self.worker.activo.connect(self._on_fijar_finalizado)
        self.worker.start()

    def _on_fijar_finalizado(self, activo):
        if activo:
            return
        worker = self.sender()
        self._habilitar_clustering()
        self.worker = None
        QMessageBox.information(self, "Fijar géneros",
            f"{len(worker.generos_asignados)} géneros fijados.\n"
            f"{worker.actualizados_bd} tracks actualizados en BD.\n"
            f"genre_definitions.py, .npz y clasificador actualizados.\n"
            f"Carpetas creadas en la raiz de maleta.")
    def _X_sin_bpm(self):
        """Devuelve X con la columna 384 (tempo) anulada si el checkbox está desmarcado."""
        if self.X is None:
            return None
        if self.chk_bpm.isChecked():
            return self.X
        X_mod = self.X.copy()
        X_mod[:, 384] = 0.0
        return X_mod

    def _recalcular_activo(self):
        """Al cambiar el checkbox, si hay labels activos, recalcula el método activo."""
        if self.X is None:
            return
        if self.labels_consenso is not None:
            self.clustering_consenso()
        elif self.labels_jerarquico is not None:
            self.clustering_jerarquico()
        elif self.labels_umap is not None:
            self.clustering_umap()

    def abrir_explorador_3d(self):
        """Abre ventana modal con scatter 3D y top 10 de cada cluster."""
        if self.X_umap is None or self.X_umap.shape[1] < 2:
            self.txt_resultados.append("No hay datos 2D. Ejecuta primero un clustering.\n")
            return
        # Reducir a 3D con UMAP si solo tenemos 2D, o usar PCA para la 3ra dimensión
        if self.X_umap.shape[1] == 2:
            X_uso = self._X_sin_bpm()
            if X_uso is None:
                return
            # Calcular 3 componentes con UMAP
            try:
                import umap
                self.txt_resultados.append("Calculando UMAP 3D para visualización...\n")
                umap_3d = umap.UMAP(n_components=3, random_state=42, n_neighbors=15, min_dist=0.1)
                X_3d = umap_3d.fit_transform(X_uso)
            except Exception as e:
                self.txt_resultados.append(f"Error en UMAP 3D: {e}. Usando PCA 3D.\n")
                from sklearn.decomposition import PCA
                pca_3d = PCA(n_components=3, random_state=42)
                X_3d = pca_3d.fit_transform(X_uso)
        else:
            X_3d = self.X_umap[:, :3]

        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            self.txt_resultados.append("Primero ejecuta un clustering.\n")
            return

        self.txt_resultados.append("Abriendo explorador 3D...\n")
        win = VentanaExplorador3D(X_3d, labels, self.paths, self.y, self)
        win.exec()
    def firmas_estilo(self):
        labels = self.cooc_labels if self.cooc_labels is not None else self.labels
        if labels is None:
            self.txt_resultados.append("Primero ejecuta clustering.\n")
            return
        if self.X is None:
            self.txt_resultados.append("Carga primero los datos.\n")
            return

        self.txt_resultados.append("\n=== FIRMAS DE ESTILO ===\n")

        X_uso = self._X_sin_bpm()
        if X_uso is None:
            X_uso = self.X

        nombres_local = FEATURE_NAMES
        if nombres_local is None:
            nombres_local = [f"f{i}" for i in range(X_uso.shape[1])]

        media_global = np.mean(X_uso, axis=0)
        std_global = np.std(X_uso, axis=0) + 1e-10

        for lab in sorted(set(labels)):
            mask = labels == lab
            if sum(mask) < 2:
                continue

            X_cluster = X_uso[mask]
            media_cluster = np.mean(X_cluster, axis=0)
            excitacion = np.abs(media_cluster - media_global) / std_global
            indices = np.argsort(excitacion)[::-1]
            indices_sig = indices[excitacion[indices] > 1.5]

            cnt = Counter(self.y[mask])
            genero = cnt.most_common(1)[0][0]
            top3 = cnt.most_common(3)
            top3_str = ", ".join([f"{g}({n})" for g, n in top3])

            self.txt_resultados.append(
                f"\nCluster {lab} - {genero} ({sum(mask)} tracks):\n"
                f"  Top generos: {top3_str}"
            )

            if len(indices_sig) == 0:
                self.txt_resultados.append(f"  (ninguna feature supera 1.5 sigma)\n")
                continue

            for fidx in indices_sig:
                nombre = nombres_local[fidx] if fidx < len(nombres_local) else f"f{fidx}"
                grupo = "Otros"
                for g, lo, hi in GRUPOS:
                    if lo <= fidx < hi:
                        grupo = g
                        break
                val_media = media_cluster[fidx]
                val_global = media_global[fidx]
                exc = excitacion[fidx]
                direc = "ALTA" if media_cluster[fidx] > media_global[fidx] else "BAJA"

                self.txt_resultados.append(
                    f"  #{fidx} {nombre} ({grupo}): "
                    f"{val_media:.4f} (global: {val_global:.4f}) - "
                    f"{exc:.2f}sigma - {direc}"
                )

        self.txt_resultados.append("\n")        
