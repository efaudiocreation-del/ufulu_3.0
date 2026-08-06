#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
menu_bar.py - Mixin con la barra de menu y atajos de teclado v33.7
"""
from PyQt6.QtWidgets import QMenuBar, QMenu
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtCore import Qt
from PyQt6.QtMultimedia import QMediaPlayer
from utils.i18n import _


class MenuBarMixin:
    """Mixin para _build_menu_v337, _instalar_extensiones_v337 y helpers."""

    def _build_menu_v337(self):
        mb = self.menuBar()
        if mb is None:
            mb = QMenuBar(self)
            self.setMenuBar(mb)

        # TALLER
        m_tal = mb.addMenu(_("menu_taller"))
        if m_tal is not None:
            a_est = m_tal.addAction(_("menu_analyze_style"))
            if a_est is not None:
                a_est.setShortcut("Ctrl+Shift+E")
                a_est.triggered.connect(lambda: self._ejecutar_analisis([self.current_path]) if self.current_path else None)
            m_tal.addSeparator()
            am_tal = m_tal.addMenu(_("menu_autosegment"))
            if am_tal is not None:
                a_seg = am_tal.addAction(_("menu_autosegment"))
                if a_seg is not None:
                    a_seg.triggered.connect(self.auto_segmentar_handler)

        # MALETA
        m_mal = mb.addMenu(_("menu_maleta"))
        if m_mal is not None:
            from widgets.ufulu_widgets import abrir_diagnostico_salud, abrir_dashboard_estadisticas
            a_salud = m_mal.addAction(_("menu_salud"), lambda: abrir_diagnostico_salud(self, self.db))
            if a_salud is not None:
                a_salud.setShortcut("Ctrl+H")
            a_stats = m_mal.addAction(_("menu_stats"), lambda: abrir_dashboard_estadisticas(self, self.db))
            if a_stats is not None:
                a_stats.setShortcut("Ctrl+E")
            m_mal.addSeparator()

        # CURADURIA
        m_cur = mb.addMenu(_("menu_curaduria"))
        if m_cur is not None:
            a_gen = m_cur.addAction(_("menu_generate"), self._v337_generar)
            if a_gen is not None:
                a_gen.setShortcut("Ctrl+G")
            m_cur.addSeparator()
            from widgets.ufulu_widgets import abrir_dialogo_templates, abrir_dialogo_historico
            m_cur.addAction(_("menu_templates"), lambda: abrir_dialogo_templates(self, self.db))
            m_cur.addAction(_("menu_history"), lambda: abrir_dialogo_historico(self, self.db))

        # EXPORTAR
        m_exp = mb.addMenu(_("menu_export"))
        if m_exp is not None:
            from utils.playlist_exporters import exportar_nml_traktor, exportar_txt
            m_exp.addAction(_("menu_nml"), lambda: self._exportar_con_cues(exportar_nml_traktor, "NML", ".nml"))
            m_exp.addSeparator()
            m_exp.addAction(_("menu_txt"), lambda: exportar_txt(self.current_playlist_data, None))

        # AYUDA
        m_h = mb.addMenu(_("menu_help"))
        if m_h is not None:
            from widgets.ufulu_widgets import about_v337
            m_h.addAction(_("menu_about"), lambda: about_v337(self))
            m_h.addSeparator()
            a_salir = m_h.addAction("SALIR  Ctrl+Q")
            if a_salir is not None:
                a_salir.setShortcut("Ctrl+Q")
                a_salir.triggered.connect(self.close)

    def _instalar_extensiones_v337(self):
        self.setAcceptDrops(True)
        for k, fn in [("P", self._v337_play_pause), ("Space", self._v337_play_pause),
                      ("S", self._v337_stop), ("Ctrl+G", self._v337_generar)]:
            try:
                QShortcut(QKeySequence(k), self).activated.connect(fn)
            except:
                pass
        for i in range(3):
            try:
                QShortcut(QKeySequence(f"Ctrl+{i+1}"), self).activated.connect(
                    lambda idx=i: self.tabs.setCurrentIndex(idx))
            except:
                pass

    def _v337_play_pause(self):
        if hasattr(self, '_cur_player'):
            try:
                if self._cur_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                    self._cur_player.pause()
                else:
                    self._cur_player.play()
            except:
                pass

    def _v337_stop(self):
        if hasattr(self, '_cur_player'):
            try:
                self._cur_player.stop()
            except:
                pass

    def _v337_generar(self):
        if hasattr(self, 'btn_gen'):
            try:
                self.btn_gen.animateClick()
            except:
                pass

    def _exportar_con_cues(self, exportador, formato, extension):
        if not self.current_playlist_data:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "EXPORTAR", "No hay playlist para exportar.")
            return
        try:
            exportador(self.current_playlist_data, self)
        except Exception as e:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "ERROR", f"Error al exportar {formato}:\n{e}")
