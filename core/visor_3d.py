# visor_3d.py
# Visor 3D interactivo con Plotly + QWebEngineView
# Permite: zoom, rotacion, hover, seleccion lasso, click en puntos

import os
import json
import tempfile
import shutil
import numpy as np
from collections import Counter
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot, QUrl, QObject
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineWidgets import QWebEngineView  # must be imported before QApplication


class _Bridge(QObject):
    """Puente entre JS (Plotly) y Python."""
    punto_clickeado = pyqtSignal(int)       # indice del punto
    puntos_seleccionados = pyqtSignal(list)  # lista de indices
    cluster_dibujado = pyqtSignal(dict)      # info del cluster dibujado

    def __init__(self):
        super().__init__()

    @pyqtSlot(int)
    def onClick(self, idx):
        self.punto_clickeado.emit(idx)

    @pyqtSlot('QVariantList')
    def onSelection(self, indices):
        self.puntos_seleccionados.emit(indices)

    @pyqtSlot(str)
    def onClusterDrawn(self, data_json):
        try:
            datos = json.loads(data_json)
            self.cluster_dibujado.emit(datos)
        except:
            pass


class Visor3DPlotly(QWidget):
    """
    Visor 3D interactivo basado en Plotly + QWebEngineView.

    Señales:
        punto_clickeado(indice)     - al hacer click en un punto
        puntos_seleccionados(lista) - al seleccionar con lasso
    """
    punto_clickeado = pyqtSignal(int)
    puntos_seleccionados = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._X = None
        self._labels = None
        self._nombres = None
        self._generos = None
        self._bridge = _Bridge()
        self._channel = QWebChannel()
        self._channel.registerObject("bridge", self._bridge)
        self.init_ui()
        self._conectar_puente()

    def init_ui(self):
        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 0, 0, 0)
        self.webview = QWebEngineView()
        self.webview.setStyleSheet("background: #1A2B1F; border: none;")
        ly.addWidget(self.webview)
        self.webview.page().setWebChannel(self._channel)
        self.setLayout(ly)
        self.webview.setHtml("<html><body style='background:#1A2B1F;margin:0;'></body></html>")

    def _conectar_puente(self):
        self._bridge.punto_clickeado.connect(lambda i: self.punto_clickeado.emit(i))
        self._bridge.puntos_seleccionados.connect(lambda lista: self.puntos_seleccionados.emit(lista))

    def set_datos(self, X_umap, labels, nombres=None, generos=None):
        self._X = np.asarray(X_umap)
        self._labels = np.asarray(labels) if labels is not None else None
        self._nombres = nombres if nombres is not None else [f"Tema {i}" for i in range(len(self._X))]
        self._generos = generos if generos is not None else ["" for _ in range(len(self._X))]
        self._renderizar()

    def _renderizar(self):
        if self._X is None or len(self._X) == 0:
            self.webview.setHtml("<html><body style='background:#1A2B1F;margin:0;'></body></html>")
            return

        X = self._X
        labels = self._labels if self._labels is not None else np.zeros(len(X), dtype=int)
        nombres = self._nombres
        generos = self._generos

        clusters_unicos = sorted(set(labels))
        # Paleta MONOCROMO VERDE LCD
        paleta_verde = [
            "#A6FF9E", "#4CFF88", "#2ECC71", "#1DB954", "#6BFF6B",
            "#80E880", "#3CB043", "#7CFC00", "#00FF7F", "#A8E4A0",
            "#5F9EA0", "#8FBC8F", "#66CDAA", "#90EE90", "#32CD32",
            "#228B22", "#00FA9A", "#ADFF2F", "#7FFF00", "#00FF00",
        ]
        color_map = {c: paleta_verde[i % len(paleta_verde)] for i, c in enumerate(clusters_unicos)}
        colores = [color_map.get(l, "#3CB043") for l in labels]

        hover_texts = []
        for i in range(len(X)):
            nombre = str(nombres[i]) if i < len(nombres) else f"Tema {i}"
            genero_str = str(generos[i]) if i < len(generos) else ""
            cluster = labels[i]
            lines = [
                f"<b>{nombre}</b>",
                f"Genero: {genero_str}",
                f"Cluster: {cluster}",
                f"x: {X[i,0]:.3f}",
                f"y: {X[i,1]:.3f}",
                f"z: {X[i,2]:.3f}"
            ]
            hover_texts.append("<br>".join(lines))

        puntos_json = []
        for i in range(len(X)):
            puntos_json.append({
                "x": float(X[i,0]), "y": float(X[i,1]), "z": float(X[i,2]),
                "color": colores[i], "hover": hover_texts[i], "idx": i,
                "nombre": str(nombres[i]), "genero": str(generos[i]), "cluster": int(labels[i])
            })
        datos_json = json.dumps(puntos_json)

        # Buscar plotly.min.js local o usar CDN
        plotly_js_src = ""
        try:
            import plotly as _p
            _pj = os.path.join(os.path.dirname(_p.__path__[0]), 'plotly', 'package_data', 'plotly.min.js')
            if not os.path.exists(_pj):
                _pj = os.path.join(os.path.dirname(_p.__file__), 'package_data', 'plotly.min.js')
            if os.path.exists(_pj):
                plotly_js_src = _pj
        except Exception:
            pass

        usar_cdn = True
        tmp_dir = None
        if plotly_js_src and os.path.exists(plotly_js_src):
            try:
                tmp_dir = tempfile.mkdtemp()
                shutil.copy2(plotly_js_src, os.path.join(tmp_dir, "plotly.min.js"))
                usar_cdn = False
            except Exception:
                pass

        if usar_cdn:
            script_tag = '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
        else:
            script_tag = '<script src="plotly.min.js"></script>'

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8"/>
    {script_tag}
    <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
    <style>
        body {{ margin:0; padding:0; overflow:hidden; background:#1A2B1F; }}
        #plot {{ width:100vw; height:100vh; }}
    </style>
</head>
<body>
<div id="plot"></div>
<script>
var bridge = null;
new QWebChannel(qt.webChannelTransport, function(channel) {{
    bridge = channel.objects.bridge;
}});
var datos = {datos_json};
var trace = {{
    x: datos.map(function(d) {{ return d.x; }}),
    y: datos.map(function(d) {{ return d.y; }}),
    z: datos.map(function(d) {{ return d.z; }}),
    mode: 'markers', type: 'scatter3d',
    marker: {{ size: 2, color: datos.map(function(d) {{ return d.color; }}), line: {{ color: '#0A1A0E', width: 0.2 }} }},
    text: datos.map(function(d) {{ return d.hover; }}), hoverinfo: 'text',
    customdata: datos.map(function(d) {{ return d.idx; }})
}};
var layout = {{
    paper_bgcolor: '#1A2B1F', plot_bgcolor: '#0A1A0E',
    margin: {{ l:0, r:0, b:0, t:0 }},
    scene: {{
        xaxis: {{ showticklabels: false, showgrid: false, zeroline: false, visible: false, title: '' }},
        yaxis: {{ showticklabels: false, showgrid: false, zeroline: false, visible: false, title: '' }},
        zaxis: {{ showticklabels: false, showgrid: false, zeroline: false, visible: false, title: '' }},
        bgcolor: '#0A1A0E',
        camera: {{ eye: {{ x: 1.5, y: 1.5, z: 1.5 }} }}
    }},
    dragmode: 'lasso', hovermode: 'closest', uirevision: 'true'
}};
var config = {{ displayModeBar: false, responsive: true, scrollZoom: true }};
Plotly.newPlot('plot', [trace], layout, config);
var plotDiv = document.getElementById('plot');
plotDiv.on('plotly_click', function(data) {{
    if (data.points && data.points.length > 0) {{
        var idx = data.points[0].customdata;
        if (bridge) bridge.onClick(idx);
    }}
}});
plotDiv.on('plotly_selected', function(data) {{
    if (data.points && data.points.length > 0) {{
        var indices = data.points.map(function(p) {{ return p.customdata; }});
        if (bridge) bridge.onSelection(indices);
    }} else {{
        if (bridge) bridge.onSelection([]);
    }}
}});
document.addEventListener('keydown', function(e) {{
    if (e.key === 'c' || e.key === 'C') {{
        Plotly.relayout('plot', {{ 'scene.camera': {{ eye: {{ x: 1.5, y: 1.5, z: 1.5 }} }} }});
    }}
}});
</script>
</body>
</html>"""

        try:
            if tmp_dir:
                html_path = os.path.join(tmp_dir, "viz.html")
                with open(html_path, "w", encoding="utf-8") as f:
                    f.write(html)
                self.webview.setUrl(QUrl.fromLocalFile(html_path))
            else:
                tmp = tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8')
                tmp.write(html)
                tmp_path = tmp.name
                tmp.close()
                self.webview.setUrl(QUrl.fromLocalFile(tmp_path))
        except Exception:
            self.webview.setHtml(html)

    def limpiar(self):
        self._X = None
        self._labels = None
        self._nombres = None
        self._generos = None
        self.webview.setHtml("<html><body style='background:#1A2B1F;'></body></html>")

    def actualizar_colores(self, labels):
        self._labels = np.asarray(labels) if labels is not None else self._labels
        self._renderizar()
