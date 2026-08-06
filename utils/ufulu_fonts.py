#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ufulu_fonts.py - Fuentes tipograficas centralizadas para UFULU SUIT.
Usa pyfonts (matplotlib) para descargar Google Fonts:
  - Workbench: consolas/monospace (pantallas CRT, logs, tablas)
  - Gabriela: serigrafia (titulos de grupo, cabeceras, labels decorativos)"""

import os
from PyQt6.QtGui import QFont, QFontDatabase

# ===================================================================
# CONFIGURACION DE FUENTES
# ===================================================================
# Nombres de familias
CONSOLE_FAMILY = "Workbench"
SERIGRAPHY_FAMILY = "Gabriela"
BUTTON_FAMILY = "Genos"

# Cache de objetos QFont
_console_font_cache = {}
_serigraphy_font_cache = {}
_button_font_cache = {}
_fonts_initialized = False


def _download_font_via_pyfonts(family: str) -> str:
    """Descarga una fuente de Google Fonts usando pyfonts y devuelve la ruta TTF."""
    from pyfonts import load_google_font
    fp = load_google_font(family, subset="latin")
    return fp.get_file()


def init_fonts():
    """Inicializa las fuentes: descarga (si es primera vez) y registra en Qt."""
    global _fonts_initialized

    if _fonts_initialized:
        return

    # Intentar cargar Workbench (consolas)
    print("[FONTS] Cargando Workbench...")
    try:
        ttf_path = _download_font_via_pyfonts(CONSOLE_FAMILY)
        font_id = QFontDatabase.addApplicationFont(ttf_path)
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                print(f"[FONTS] Workbench registrada OK: {families[0]}")
            else:
                print(f"[FONTS] Workbench registrada (id={font_id}) pero sin familias")
        else:
            print(f"[FONTS] Error registrando Workbench (id={font_id})")
    except Exception as e:
        print(f"[FONTS] No se pudo cargar Workbench: {e}")

    # Intentar cargar Gabriela (serigrafia)
    print("[FONTS] Cargando Gabriela...")
    try:
        ttf_path = _download_font_via_pyfonts(SERIGRAPHY_FAMILY)
        font_id = QFontDatabase.addApplicationFont(ttf_path)
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                print(f"[FONTS] Gabriela registrada OK: {families[0]}")
        else:
            print(f"[FONTS] Error registrando Gabriela (id={font_id})")
    except Exception as e:
        print(f"[FONTS] No se pudo cargar Gabriela: {e}")

    # Intentar cargar Genos (botones)
    print("[FONTS] Cargando Genos...")
    try:
        ttf_path = _download_font_via_pyfonts(BUTTON_FAMILY)
        font_id = QFontDatabase.addApplicationFont(ttf_path)
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                print(f"[FONTS] Genos registrada OK: {families[0]}")
        else:
            print(f"[FONTS] Error registrando Genos (id={font_id})")
    except Exception as e:
        print(f"[FONTS] No se pudo cargar Genos: {e}")

    _fonts_initialized = True


# ===================================================================
# FUNCIONES PUBLICAS
# ===================================================================


def get_button_font(size: int = None, bold: bool = True) -> QFont:
    """Devuelve un QFont configurado con Genos para botones PlasticLedButton.

    Si size es None, se calcula como 1.0% del alto del viewport (~11pt en 1080p).
    Si size es int, se usa directamente (compatibilidad hacia atrás).
    """
    global _fonts_initialized
    if not _fonts_initialized:
        init_fonts()

    if size is None:
        from utils.scale_manager import scale
        size = scale.font_px(1.0)

    key = (size, bold)
    if key in _button_font_cache:
        return _button_font_cache[key]

    font = QFont(BUTTON_FAMILY, size)
    font.setBold(bold)
    _button_font_cache[key] = font
    return font


def get_button_css(size: str = None) -> str:
    """Devuelve el CSS font-family para usar en QSS de botones.
    Si size es None, se calcula como 1.0% del alto del viewport."""
    if size is None:
        from utils.scale_manager import scale
        size = scale.css_font_size(1.0)
    return f'font-family: "{BUTTON_FAMILY}", sans-serif; font-size: {size};'


def get_console_font(size: int = None, bold: bool = False, pct_h: float = None) -> QFont:
    """Devuelve un QFont configurado con Workbench para texto de consola/CRT.

    Si size es None, se calcula automáticamente:
    - Si pct_h es float, usa ese % del alto del viewport.
    - Si pct_h es None, usa 1.2% por defecto (~13pt en 1080p).
    Si size es int, se usa directamente (compatibilidad hacia atrás).
    """
    global _fonts_initialized
    if not _fonts_initialized:
        init_fonts()

    if size is None:
        from utils.scale_manager import scale
        _pct = pct_h if pct_h is not None else 1.2
        size = scale.font_px(_pct)

    key = (size, bold)
    if key in _console_font_cache:
        return _console_font_cache[key]

    font = QFont(CONSOLE_FAMILY, size)
    font.setBold(bold)
    font.setStyleHint(QFont.StyleHint.Monospace)
    _console_font_cache[key] = font
    return font


def get_serigraphy_font(size: int = None, bold: bool = True, pct_h: float = None) -> QFont:
    """Devuelve un QFont configurado con Gabriela para serigrafia/titulos.

    Si size es None, se calcula automáticamente:
    - Si pct_h es float, usa ese % del alto del viewport.
    - Si pct_h es None, usa 1.1% por defecto (~12pt en 1080p).
    Si size es int, se usa directamente (compatibilidad hacia atrás).
    """
    global _fonts_initialized
    if not _fonts_initialized:
        init_fonts()

    if size is None:
        from utils.scale_manager import scale
        _pct = pct_h if pct_h is not None else 1.1
        size = scale.font_px(_pct)

    key = (size, bold)
    if key in _serigraphy_font_cache:
        return _serigraphy_font_cache[key]

    font = QFont(SERIGRAPHY_FAMILY, size)
    font.setBold(bold)
    _serigraphy_font_cache[key] = font
    return font


def get_console_css_size(pct_h: float = None) -> str:
    """Devuelve tamaño de fuente CSS dinámico para pantallas CRT/consola.
    Si pct_h es None, usa 0.9% del alto del viewport (~10px en 1080p).
    Ideal para paneles laterales estrechos."""
    from utils.scale_manager import scale
    _pct = pct_h if pct_h is not None else 0.9
    return f"{scale.font_px(_pct)}px"


def get_console_css(size: str = None) -> str:
    """Devuelve el CSS font-family para usar en QSS de widgets de consola.
    Si size es None, se calcula como 1.2% del alto del viewport."""
    if size is None:
        from utils.scale_manager import scale
        size = scale.css_font_size(1.2)
    return f'font-family: "{CONSOLE_FAMILY}", monospace; font-size: {size};'


def get_serigraphy_css(size: str = None) -> str:
    """Devuelve el CSS font-family para usar en QSS de titulos/serigrafia.
    Si size es None, se calcula como 1.1% del alto del viewport."""
    if size is None:
        from utils.scale_manager import scale
        size = scale.css_font_size(1.1)
    return f'font-family: "{SERIGRAPHY_FAMILY}", sans-serif; font-size: {size}; letter-spacing: 2px;'
