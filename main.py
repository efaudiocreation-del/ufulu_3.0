
"""
UFULU SUIT v1.0 - LANZADOR MODULAR
===================================
Punto de entrada unico. Orquesta la aplicacion.
Los modulos se encuentran en: core/, ui/, widgets/, analysis/, utils/
"""
import sys, os, threading

_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import utils.utils as utils_mod
from utils.i18n import _
from utils.ufulu_style import get_ufulu_stylesheet
from utils.ufulu_fonts import init_fonts
from widgets.ufulu_widgets import SplashWelcome
from core.collection_manager import CollectionManager
from core.data_paths import asegurar_archivos_data

if __name__ == "__main__":
    sys.excepthook = utils_mod.ufulu_error_handler
    from PyQt6.QtWebEngineWidgets import QWebEngineView  # must be before QApplication
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QTimer

    app = QApplication(sys.argv)
    db_master = CollectionManager()
    asegurar_archivos_data()
    p_val = db_master.get_default_path()
    p_clean = p_val if isinstance(p_val, str) else ""
    sw = SplashWelcome(p_clean, db_master=db_master)
    sw.show()
    # Cargar fuentes tras mostrar la ventana (no bloquea la UI)
    QTimer.singleShot(50, init_fonts)
    sys.exit(app.exec())

