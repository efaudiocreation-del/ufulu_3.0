"""
scale_manager.py - Sistema de escalado viewport-relative para UFULU v4
========================================================================
Sin resolución de referencia fija. Cada elemento calcula su tamaño
como porcentaje del ancho/alto real de la ventana principal.
Ejemplo: un botón que ocupa 4% del alto -> en 720p mide ~29px, en 4K ~86px.
"""

from PyQt6.QtCore import QObject, pyqtSignal


class ScaleManager(QObject):
    """Singleton que expone el tamaño del viewport y factores de escala."""

    scale_changed = pyqtSignal()  # Se emite cuando cambia el viewport

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._w = 1920
            cls._instance._h = 1080
        return cls._instance

    def update(self, width: int, height: int):
        """Actualiza las dimensiones del viewport y notifica a los widgets."""
        if width != self._w or height != self._h:
            self._w = width
            self._h = height
            self.scale_changed.emit()

    # --- MÉTODOS PÚBLICOS ---

    @property
    def viewport_w(self) -> int:
        return self._w

    @property
    def viewport_h(self) -> int:
        return self._h

    def font_px(self, pct_h: float) -> int:
        """Tamaño de fuente en puntos basado en % del alto del viewport.
        pct_h=1.2 -> fuente ocupa 1.2% del alto. En 1080p: 13pt, en 720p: 9pt."""
        return max(6, int(self._h * pct_h / 100))

    def size_px(self, pct: float, axis: str = "min") -> int:
        """Tamaño de widget en píxeles basado en % del viewport.
        axis='min' -> usa min(ancho, alto) · pct%  (knobs, iconos cuadrados)
        axis='w'   -> usa ancho · pct%             (barras horizontales)
        axis='h'   -> usa alto · pct%              (barras verticales, alturas)"""
        ref = {"min": min(self._w, self._h), "w": self._w, "h": self._h}[axis]
        return max(8, int(ref * pct / 100))

    def css_font_size(self, pct_h: float) -> str:
        """Devuelve string CSS tipo '13px' basado en % del alto."""
        return f"{self.font_px(pct_h)}px"

    def scaled(self, base_pct_1080: float, axis: str = "min") -> int:
        """Calcula un tamaño escalado a partir de un porcentaje base pensado para 1080p.
        Internamente convierte: tamaño_en_1080 = 1080 * base_pct_1080 / 100
        Luego escala proporcionalmente al viewport actual.
        Útil para migrar valores hardcodeados existentes."""
        ref_1080 = {"min": 1080, "w": 1920, "h": 1080}[axis]
        base_px_1080 = int(ref_1080 * base_pct_1080 / 100)
        ref_actual = {"min": min(self._w, self._h), "w": self._w, "h": self._h}[axis]
        return max(6, int(base_px_1080 * ref_actual / ref_1080))


# --- Singleton global ---
scale = ScaleManager()