import datetime
import html as html_lib
import math
import os
import re
import shutil
import threading
import time
from typing import Any, Callable, Dict, Optional

import psutil

from PyQt5.QtCore import QObject, Qt, QThread, QTimer, QUrl, QEvent, QSize, pyqtSignal
from PyQt5.QtGui import QColor, QDesktopServices, QFont, QIcon, QLinearGradient, QPalette, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QGraphicsDropShadowEffect,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton,
    QProgressBar, QScrollArea, QSizePolicy, QSpinBox, QTabWidget, QToolButton,
    QVBoxLayout, QWidget, QInputDialog
)

from ..branding import APP_NAME, APP_NAME_UPPER, APP_TUTORIAL_TITLE

# Importando nossos novos componentes modulares!
from .components.hud_widget import HudWidget
from .components.chat_components import ComposerEdit, MessageBubble


class _UiBridge(QObject):
    add_message = pyqtSignal(str, str, bool, object)
    show_typing = pyqtSignal()
    remove_typing = pyqtSignal()
    set_status = pyqtSignal(str)
    set_mic = pyqtSignal(bool)
    set_mic_btn_enabled = pyqtSignal(bool)
    bring_front = pyqtSignal()
    final_response = pyqtSignal(object)
    show_error = pyqtSignal(str)
    set_hud_state = pyqtSignal(str)
    set_hud_level = pyqtSignal(float)
    set_hud_responding = pyqtSignal(bool)


class DesktopUI(QMainWindow):
    def __init__(
        self,
        process_command: Callable[..., Dict[str, str]],
        speak_text: Callable[[str], None],
        on_audio_start: Callable[[], None],
        on_file_selected: Callable[[str], None],
        app_title: str = APP_NAME,
        continuous_listen_default: bool = True,
        on_toggle_startup: Optional[Callable[[], Optional[bool]]] = None,
        on_open_apps_register: Optional[Callable[[QWidget], None]] = None,
        on_open_remote_connect: Optional[Callable[[QWidget], None]] = None,
        on_open_llm_config: Optional[Callable[[QWidget], None]] = None,
        on_open_voice_config: Optional[Callable[[QWidget], None]] = None,
    ) -> None:
        self._qt_app = QApplication.instance() or QApplication([])
        super().__init__()
        self._process_command = process_command
        self._speak_text = speak_text
        self._on_audio_start = on_audio_start
        self._on_file_selected = on_file_selected
        self._on_toggle_startup = on_toggle_startup
        self._on_open_apps_register = on_open_apps_register
        self._on_open_remote_connect = on_open_remote_connect
        self._on_open_llm_config = on_open_llm_config
        self._on_open_voice_config = on_open_voice_config
        self._continuous_listen_enabled = bool(continuous_listen_default)
        self._bridge = _UiBridge()
        
        # Conexões da Bridge
        self._bridge.add_message.connect(self._adicionar_mensagem_impl)
        self._bridge.show_typing.connect(self._mostrar_digitando_impl)
        self._bridge.remove_typing.connect(self._remover_digitando_impl)
        self._bridge.set_status.connect(self._set_ia_status_impl)
        self._bridge.set_mic.connect(self._atualizar_botao_microfone_impl)
        self._bridge.set_mic_btn_enabled.connect(self._set_mic_button_enabled_impl)
        self._bridge.bring_front.connect(self._trazer_para_frente_impl)
        self._bridge.final_response.connect(self._finalizar_resposta_impl)
        self._bridge.show_error.connect(self._mostrar_erro_impl)
        self._bridge.set_hud_state.connect(self._set_hud_state_impl)
        self._bridge.set_hud_level.connect(self._set_hud_audio_level_impl)
        self._bridge.set_hud_responding.connect(self._set_hud_responding_impl)
        
        self._audio_starting = False
        self._typing_widget: Optional[QWidget] = None
        self._typing_label: Optional[QLabel] = None
        self._typing_timer: Optional[QTimer] = None
        self._typing_index = 0
        
        # Variáveis de Estado do HUD (agora lidas pelo HudWidget)
        self._hud_angle_main = 0.0
        self._hud_angle_inner = 0.0
        self._hud_grid_offset = 0.0
        self._blueprint_progress = 0.0
        self._blueprint_pulse_phase = 0.0
        self._blueprint_shimmer_phase = 0.0
        self._gear_spinning = False
        self._gear_spin_factor = 0.0
        self._processing_count = 0
        self._hud_last_tick = time.perf_counter()
        self._hud_dt_smoothed = 1.0 / 45.0
        self._hud_target_frame_ms = int(os.getenv("URIEL_HUD_FRAME_MS", "30"))
        self._hud_restore_hold_until = 0.0
        self._hud_was_iconic = False
        self._hud_state = "inactive"
        self._hud_mic_active = False
        self._hud_responding = False
        self._hud_audio_level = 0.0
        self._hud_audio_level_target = 0.0
        self._hud_response_wave = 0.0
        self._hud_wave_intensity = 0.18

        self._continuous_listen_running = False
        self._ptt_active = False
        self._macro_dialog = None

        self._apply_theme()
        self._build_ui(app_title)

        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._atualizar_status)
        self._status_timer.start(1000)

        self._hud_timer = QTimer(self)
        self._hud_timer.timeout.connect(self._animar_hud_visual)
        self._hud_timer.start(self._hud_target_frame_ms)
        self._atualizar_status()

        QTimer.singleShot(900, self._maybe_start_continuous_listen)

    def _apply_theme(self) -> None:
        self.setObjectName("urielWindow")
        self.setFont(QFont("Segoe UI", 10))
        
        self.setStyleSheet(
            """
            QMainWindow#urielWindow {
                background: #071018; 
            }
            QFrame#panel, QFrame#composerPanel {
                background: rgba(255, 255, 255, 0.03); 
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 24px;
            }
            QTextEdit {
                background: rgba(0, 0, 0, 0.2);
                color: #eef7ff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 16px;
                padding: 12px 16px;
                font-size: 11pt;
            }
            QTextEdit:focus {
                border: 1px solid rgba(57, 214, 200, 0.5); 
            }
            QLabel {
                color: #d9ecff;
            }
            QCheckBox {
                color: #d9ecff;
                spacing: 8px;
                font-size: 9.5pt;
            }
            QToolButton {
                background: rgba(255, 255, 255, 0.05);
                color: #eef7ff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 14px;
                padding: 8px;
            }
            QToolButton:hover { background: rgba(255, 255, 255, 0.1); border-color: rgba(57, 214, 200, 0.4); }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #39d6c8, stop:1 #4a8cff);
                color: #071018; 
                border: none;
                border-radius: 14px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 10pt;
            }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4ce5d8, stop:1 #5b99ff); }
            QPushButton:pressed { opacity: 0.8; }
            QPushButton:disabled { background: rgba(255, 255, 255, 0.05); color: rgba(255, 255, 255, 0.3); }
            QProgressBar {
                background: rgba(0, 0, 0, 0.3);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                height: 8px;
            }
            QProgressBar::chunk {
                border-radius: 6px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #39d6c8, stop:1 #4a8cff);
            }
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
                margin: 10px 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                border-radius: 3px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: rgba(57, 214, 200, 0.4); }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
            """
        )

        palette = QPalette()
        palette.setColor(QPalette.Window, QColor("#071018"))
        self._qt_app.setPalette(palette)
        self._qt_app.setStyle("Fusion")

    def _build_ui(self, app_title: str) -> None:
        self.setWindowTitle(app_title)
        self.resize(1760, 1020)
        self.setMinimumSize(1500, 900)

        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(8)
        root.addLayout(top_bar)

        self.btn_menu = QToolButton(self)
        self.btn_menu.setText("")
        self.btn_menu.setIcon(self._icon_pixmap("menu", 20))
        self.btn_menu.setIconSize(self.btn_menu.iconSize())
        self.btn_menu.setFixedSize(42, 42)
        self.btn_menu.setToolTip("Menu")
        self.btn_menu.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self)
        self._action_startup = menu.addAction("Iniciar com Windows")
        self._action_startup.setEnabled(self._on_toggle_startup is not None)
        self._action_startup.triggered.connect(self._alternar_startup)
        self._action_continuous_listen = menu.addAction("Escuta continua (ao iniciar)")
        self._action_continuous_listen.setCheckable(True)
        self._action_continuous_listen.setChecked(self._continuous_listen_enabled)
        self._action_continuous_listen.toggled.connect(self._toggle_continuous_listen)
        menu.addSeparator()
        menu.addAction("Adicionar Apps").triggered.connect(self._abrir_cadastro_apps)
        menu.addAction("Conexao remota").triggered.connect(self._abrir_conexao_remota)
        menu.addAction("API e modelos").triggered.connect(self._abrir_config_llm)
        menu.addAction("Voz").triggered.connect(self._abrir_config_voz)
        menu.setFont(QFont("Segoe UI", 11))
        menu.setStyleSheet(
            """
            QMenu {
                background: rgba(10, 15, 23, 245);
                color: #eef7ff;
                border: 1px solid rgba(110, 145, 198, 120);
                border-radius: 12px;
                padding: 6px;
            }
            QMenu::item {
                padding: 8px 22px;
                border-radius: 8px;
                font-size: 11pt;
            }
            QMenu::item:selected {
                background: rgba(57, 214, 200, 80);
            }
            """
        )
        self.btn_menu.setMenu(menu)
        top_bar.addWidget(self.btn_menu)

        logo = QLabel(self)
        logo.setPixmap(self._icon_pixmap("bot", 18).pixmap(18, 18))
        top_bar.addWidget(logo)

        title = QLabel(app_title, self)
        title.setStyleSheet("font: 500 15px 'Segoe UI'; color: #d4eeff; letter-spacing: 1px;")
        top_bar.addWidget(title)
        top_bar.addStretch(1)

        top_rule = QFrame(self)
        top_rule.setFrameShape(QFrame.HLine)
        top_rule.setStyleSheet("color: rgba(255, 255, 255, 0.1); background: rgba(255, 255, 255, 0.1);")
        top_rule.setFixedHeight(1)
        root.addWidget(top_rule)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        left = self._make_panel()
        left.setFixedWidth(304)
        body.addWidget(left, 0)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(18, 18, 18, 18)
        left_layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        gear_icon = QLabel(left)
        gear_icon.setPixmap(self._icon_pixmap("cpu", 16).pixmap(16, 16))
        header.addWidget(gear_icon)
        left_title = QLabel("SISTEMA", left)
        left_title.setStyleSheet("font: 700 13px 'Segoe UI'; color: #dbefff; letter-spacing: 1.1px;")
        header.addWidget(left_title)
        header.addStretch(1)
        left_layout.addLayout(header)

        def make_status_block(title_text, value_label, bar=None, status_label=None, icon_kind="gear"):
            block = QFrame(left)
            block.setObjectName("statusBlock")
            block.setStyleSheet(
                "QFrame#statusBlock { background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 14px; }"
            )
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(12, 10, 12, 10)
            block_layout.setSpacing(4)
            top = QHBoxLayout()
            top.setContentsMargins(0, 0, 0, 0)
            top.setSpacing(8)
            icon = QLabel(block)
            icon.setPixmap(self._icon_pixmap(icon_kind, 14).pixmap(14, 14))
            top.addWidget(icon)
            lbl_title = QLabel(title_text, block)
            lbl_title.setStyleSheet("font: 600 10.5px 'Segoe UI'; color: #cfe5f7;")
            top.addWidget(lbl_title)
            top.addStretch(1)
            value_label.setStyleSheet("font: 700 10.5px 'Segoe UI'; color: #39d6c8;")
            top.addWidget(value_label)
            block_layout.addLayout(top)
            if status_label is not None:
                status_label.setStyleSheet("font: 500 10px 'Segoe UI'; color: #a8cbe5;")
                block_layout.addWidget(status_label)
            if bar is not None:
                bar.setFixedHeight(9)
                block_layout.addWidget(bar)
            left_layout.addWidget(block)

        self.cpu_bar = self._progress_bar()
        self.cpu_label = QLabel("0.0%", left)
        self.cpu_status = QLabel("Estavel", left)
        make_status_block("CPU", self.cpu_label, self.cpu_bar, self.cpu_status, "cpu")

        self.ram_bar = self._progress_bar()
        self.ram_label = QLabel("0.0%", left)
        self.ram_status = QLabel("Moderado", left)
        make_status_block("MEMORIA", self.ram_label, self.ram_bar, self.ram_status, "ram")

        self.mic_status_label = QLabel("Inativo", left)
        self.mic_value_label = QLabel("VOZ / MICROFONE", left)
        make_status_block("VOZ / MICROFONE", self.mic_status_label, None, self.mic_value_label, "voice")

        self.ia_status_label = QLabel("Processando", left)
        self.ia_value_label = QLabel("IA", left)
        make_status_block("IA", self.ia_status_label, None, self.ia_value_label, "ia")

        macro_block = QFrame(left)
        macro_block.setObjectName("statusBlock")
        macro_block.setStyleSheet(
            "QFrame#statusBlock { background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 14px; }"
        )
        macro_l = QVBoxLayout(macro_block)
        macro_l.setContentsMargins(12, 10, 12, 10)
        macro_l.setSpacing(8)
        macro_top = QHBoxLayout()
        macro_top.setContentsMargins(0, 0, 0, 0)
        macro_top.setSpacing(8)
        macro_icon = QLabel(macro_block)
        macro_icon.setPixmap(self._icon_pixmap("terminal", 14).pixmap(14, 14))
        macro_top.addWidget(macro_icon)
        macro_title = QLabel("AUTOMACAO", macro_block)
        macro_title.setStyleSheet("font: 600 10.5px 'Segoe UI'; color: #cfe5f7;")
        macro_top.addWidget(macro_title)
        macro_top.addStretch(1)
        macro_l.addLayout(macro_top)

        self.btn_macro = QPushButton("Automatizar tarefas", macro_block)
        self.btn_macro.setCursor(Qt.PointingHandCursor)
        self.btn_macro.setFixedHeight(34)
        self.btn_macro.setStyleSheet(
            "QPushButton { background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.1); "
            "border-radius: 12px; color: #d8eeff; padding: 6px 12px; font: 700 10.2pt 'Segoe UI'; text-align: left; }"
            "QPushButton:hover { background: rgba(57, 214, 200, 0.15); border-color: rgba(57, 214, 200, 0.4); }"
        )
        self.btn_macro.clicked.connect(self._abrir_macro_menu)
        macro_l.addWidget(self.btn_macro)
        left_layout.addWidget(macro_block)
        left_layout.addStretch(1)

        center = self._make_panel()
        body.addWidget(center, 5)
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(14, 14, 14, 14)
        center_layout.setSpacing(10)

        self.hud_top_badge = QLabel("OUVINDO...", center)
        self.hud_top_badge.setAlignment(Qt.AlignCenter)
        self.hud_top_badge.setStyleSheet(
            "background: rgba(57, 214, 200, 0.1); border: 1px solid rgba(57, 214, 200, 0.4);"
            "border-radius: 18px; color: #39d6c8; font: 700 11pt 'Segoe UI'; padding: 8px 20px;"
        )
        self.hud_top_badge.setFixedWidth(220)
        center_layout.addWidget(self.hud_top_badge, 0, Qt.AlignHCenter)

        self.hud_widget = HudWidget(self)
        self.hud_widget.setMinimumSize(680, 580)
        center_layout.addWidget(self.hud_widget, 1)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(10)
        center_layout.addLayout(quick_row)
        for titulo, subtitulo in [
            ("Conversar", "Enviar mensagem"),
            ("Falar", "Ativar voz"),
            ("Comandos", "Executar acoes"),
            ("Sugestoes", "Ver exemplos"),
        ]:
            card = QFrame(center)
            card.setObjectName("quickCard")
            card.setStyleSheet(self._estilo_card_rapido(hover=False))
            card_l = QVBoxLayout(card)
            card_l.setContentsMargins(14, 10, 14, 10)
            card_l.setSpacing(4)
            kind = "chat"
            if titulo == "Falar": kind = "voice"
            elif titulo == "Comandos": kind = "terminal"
            elif titulo == "Sugestoes": kind = "bulb"
            ic = QLabel(card)
            ic.setPixmap(self._icon_pixmap(kind, 18).pixmap(18, 18))
            card_l.addWidget(ic, 0, Qt.AlignLeft)
            t = QLabel(titulo, card)
            t.setStyleSheet("font: 600 10.8pt 'Segoe UI'; color: #d8eeff;")
            s = QLabel(subtitulo, card)
            s.setStyleSheet("font: 500 10pt 'Segoe UI'; color: #8db3d3;")
            card_l.addWidget(t)
            card_l.addWidget(s)
            card.setCursor(Qt.PointingHandCursor)
            card.enterEvent = (lambda _event, c=card: c.setStyleSheet(self._estilo_card_rapido(hover=True)))
            card.leaveEvent = (lambda _event, c=card: c.setStyleSheet(self._estilo_card_rapido(hover=False)))
            card.mousePressEvent = (lambda _event, acao=titulo.lower(): self._acao_card_rapido(acao))
            quick_row.addWidget(card, 1)

        right = self._make_panel()
        right.setMinimumWidth(440)
        right.setMaximumWidth(520)
        body.addWidget(right, 3)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(14, 14, 14, 14)
        right_layout.setSpacing(10)

        chat_header = QHBoxLayout()
        chat_icon = QLabel(right)
        chat_icon.setPixmap(self._icon_pixmap("chat", 16).pixmap(16, 16))
        chat_header.addWidget(chat_icon)
        chat_title = QLabel("CONVERSA", right)
        chat_title.setStyleSheet("font: 700 12pt 'Segoe UI'; color: #dff2ff; letter-spacing: 0.8px;")
        chat_header.addWidget(chat_title)
        chat_header.addStretch(1)
        self.btn_limpar_chat = QToolButton(right)
        self.btn_limpar_chat.setText("Limpar conversa")
        self.btn_limpar_chat.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.btn_limpar_chat.setFixedHeight(30)
        self.btn_limpar_chat.clicked.connect(self._limpar_chat)
        chat_header.addWidget(self.btn_limpar_chat)
        right_layout.addLayout(chat_header)

        self.chat_scroll = QScrollArea(right)
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chat_scroll.setFrameShape(QFrame.NoFrame)
        self.chat_content = QWidget()
        self.chat_content.setStyleSheet("background: transparent;")
        self.chat_layout = QVBoxLayout(self.chat_content)
        self.chat_layout.setContentsMargins(0, 0, 0, 0)
        self.chat_layout.setSpacing(6)
        self.chat_layout.addStretch(1)
        self.chat_scroll.setWidget(self.chat_content)
        right_layout.addWidget(self.chat_scroll, 1)

        bottom = QFrame(right)
        bottom.setObjectName("composerPanel")
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(13, 13, 13, 13)
        bottom_layout.setSpacing(10)

        self.entry = ComposerEdit(bottom)
        self.entry.send_requested.connect(self._enviar)
        self.entry.setMinimumWidth(0)
        self.entry.setMaximumWidth(10000)
        self.entry.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        bottom_layout.addWidget(self.entry)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        bottom_layout.addLayout(actions_row)

        self.btn_attach = QToolButton(bottom)
        self.btn_attach.setText("+")
        self.btn_attach.setFixedSize(40, 40)
        self.btn_attach.setToolTip("Anexar arquivo")
        self.btn_attach.clicked.connect(self._selecionar_arquivo_envio)
        actions_row.addWidget(self.btn_attach)
        actions_row.addStretch(1)

        self.btn_send = QToolButton(bottom)
        self.btn_send.setText("")
        self.btn_send.setIcon(self._icon_pixmap("send", 20))
        self.btn_send.setFixedSize(42, 42)
        self.btn_send.setToolTip("Enviar mensagem")
        self.btn_send.clicked.connect(self._enviar)
        actions_row.addWidget(self.btn_send)

        self.btn_voz = QToolButton(bottom)
        self.btn_voz.setText("")
        self.btn_voz.setIcon(self._icon_pixmap("mic_record", 20))
        self.btn_voz.setFixedSize(40, 40)
        self.btn_voz.setToolTip("Iniciar audio")
        self.btn_voz.clicked.connect(self._iniciar_audio_seguro)
        self.btn_voz.setStyleSheet("background: #183040; border: 1px solid #294355; border-radius: 12px;")
        actions_row.addWidget(self.btn_voz)

        options_row = QHBoxLayout()
        options_row.setContentsMargins(2, 0, 2, 0)
        options_row.setSpacing(8)
        bottom_layout.addLayout(options_row)
        self.btn_falar = QToolButton(bottom)
        self.btn_falar.setCheckable(True)
        self.btn_falar.setChecked(True)
        self.btn_falar.setText("Voz: ligada")
        self.btn_falar.setIcon(self._icon_pixmap("mic_on", 16))
        self.btn_falar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_falar.setFixedHeight(32)
        self.btn_falar.toggled.connect(self._atualizar_botao_falar_impl)
        options_row.addWidget(self.btn_falar)
        options_row.addStretch(1)
        self._atualizar_botao_falar_impl(True)

        right_layout.addWidget(bottom, 0)
        self._atualizar_texto_startup()

        bottom_status = QFrame(self)
        bottom_status.setObjectName("composerPanel")
        bottom_status.setFixedHeight(46)
        bar_l = QHBoxLayout(bottom_status)
        bar_l.setContentsMargins(14, 6, 14, 6)
        bar_l.setSpacing(18)
        self.footer_datetime = QLabel("--/--/---- --:--", bottom_status)
        self.footer_datetime.setStyleSheet("font: 600 10.5pt 'Segoe UI'; color: #b9d9f1;")
        bar_l.addStretch(1)
        bar_l.addWidget(self.footer_datetime, 0, Qt.AlignRight)
        root.addWidget(bottom_status, 0)

    def _make_panel(self) -> QFrame:
        panel = QFrame(self)
        panel.setObjectName("panel")
        effect = QGraphicsDropShadowEffect(panel)
        effect.setBlurRadius(20)
        effect.setOffset(0, 8)
        effect.setColor(QColor(0, 0, 0, 160))
        panel.setGraphicsEffect(effect)
        return panel

    def _progress_bar(self) -> QProgressBar:
        bar = QProgressBar(self)
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        return bar

    @staticmethod
    def _icon_pixmap(kind: str, size: int = 22) -> QIcon:
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        pen = QPen(QColor("#eaf6ff"), max(2, size // 10))
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        c = size / 2

        if kind == "menu":
            for y in (c - size * 0.18, c, c + size * 0.18):
                painter.drawLine(int(size * 0.2), int(y), int(size * 0.8), int(y))
        elif kind == "bot":
            glow = QRadialGradient(QPointF(c, c), size * 0.46)
            glow.setColorAt(0.0, QColor(57, 214, 200, 230))
            glow.setColorAt(1.0, QColor(74, 140, 255, 80))
            painter.setBrush(glow)
            painter.setPen(QPen(QColor("#39d6c8"), max(2, size // 10)))
            painter.drawEllipse(QPointF(c, c), size * 0.34, size * 0.34)
            painter.setPen(QPen(QColor("#d8f6ff"), max(1, size // 14)))
            painter.drawEllipse(QPointF(c - size * 0.10, c - size * 0.03), size * 0.04, size * 0.04)
            painter.drawEllipse(QPointF(c + size * 0.10, c - size * 0.03), size * 0.04, size * 0.04)
        elif kind == "trash":
            pen_w = max(1, int(size * 0.08))
            painter.setPen(QPen(QColor("#eaf6ff"), pen_w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawLine(int(size * 0.28), int(size * 0.30), int(size * 0.72), int(size * 0.30))
            painter.drawLine(int(size * 0.40), int(size * 0.22), int(size * 0.60), int(size * 0.22))
            painter.drawLine(int(size * 0.46), int(size * 0.22), int(size * 0.46), int(size * 0.30))
            painter.drawLine(int(size * 0.54), int(size * 0.22), int(size * 0.54), int(size * 0.30))
            body = QRectF(size * 0.32, size * 0.33, size * 0.36, size * 0.50)
            painter.drawRoundedRect(body, size * 0.08, size * 0.08)
            painter.drawLine(int(size * 0.44), int(size * 0.40), int(size * 0.44), int(size * 0.76))
            painter.drawLine(int(size * 0.56), int(size * 0.40), int(size * 0.56), int(size * 0.76))
            painter.drawArc(int(c - size * 0.16), int(c - size * 0.02), int(size * 0.32), int(size * 0.22), 0, -180 * 16)
        elif kind == "cpu":
            painter.setPen(QPen(QColor("#4a8cff"), max(2, size // 11)))
            painter.drawRoundedRect(int(size * 0.27), int(size * 0.27), int(size * 0.46), int(size * 0.46), 3, 3)
            for k in (0.14, 0.86):
                painter.drawLine(int(size * k), int(size * 0.38), int(size * k), int(size * 0.62))
                painter.drawLine(int(size * 0.38), int(size * k), int(size * 0.62), int(size * k))
        elif kind == "ram":
            painter.setPen(QPen(QColor("#39d6c8"), max(2, size // 11)))
            painter.drawRoundedRect(int(size * 0.18), int(size * 0.34), int(size * 0.64), int(size * 0.32), 3, 3)
            for i in range(4):
                x = int(size * (0.25 + i * 0.13))
                painter.drawLine(x, int(size * 0.39), x, int(size * 0.61))
        elif kind == "voice":
            painter.setPen(QPen(QColor("#39e7b0"), max(2, size // 10)))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(int(size * 0.38), int(size * 0.14), int(size * 0.24), int(size * 0.42), int(size * 0.12), int(size * 0.12))
            painter.drawArc(int(size * 0.24), int(size * 0.30), int(size * 0.52), int(size * 0.44), 180 * 16, 180 * 16)
            painter.drawLine(int(c), int(size * 0.68), int(c), int(size * 0.90))
            painter.drawLine(int(size * 0.34), int(size * 0.92), int(size * 0.66), int(size * 0.92))
        elif kind == "ia":
            painter.setPen(QPen(QColor("#46a7ff"), max(2, size // 11)))
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(int(size * 0.20), int(size * 0.20), int(size * 0.60), int(size * 0.60), 0, 270 * 16)
            painter.drawEllipse(QPointF(c, c), size * 0.08, size * 0.08)
        elif kind == "chat":
            painter.setPen(QPen(QColor("#39d6c8"), max(2, size // 11)))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(int(size * 0.18), int(size * 0.22), int(size * 0.64), int(size * 0.44), 4, 4)
            painter.drawLine(int(size * 0.38), int(size * 0.66), int(size * 0.28), int(size * 0.84))
            painter.drawLine(int(size * 0.32), int(size * 0.42), int(size * 0.46), int(size * 0.42))
            painter.drawLine(int(size * 0.54), int(size * 0.42), int(size * 0.68), int(size * 0.42))
        elif kind == "terminal":
            painter.setPen(QPen(QColor("#4a8cff"), max(2, size // 11)))
            painter.drawRoundedRect(int(size * 0.16), int(size * 0.24), int(size * 0.68), int(size * 0.52), 4, 4)
            painter.drawLine(int(size * 0.28), int(size * 0.40), int(size * 0.40), int(size * 0.50))
            painter.drawLine(int(size * 0.28), int(size * 0.60), int(size * 0.40), int(size * 0.50))
            painter.drawLine(int(size * 0.48), int(size * 0.60), int(size * 0.66), int(size * 0.60))
        elif kind == "bulb":
            painter.setPen(QPen(QColor("#f2c33f"), max(2, size // 11)))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QPointF(c, size * 0.42), size * 0.2, size * 0.2)
            painter.drawLine(int(size * 0.42), int(size * 0.62), int(size * 0.58), int(size * 0.62))
            painter.drawLine(int(size * 0.45), int(size * 0.70), int(size * 0.55), int(size * 0.70))
        elif kind == "clip":
            painter.setPen(QPen(QColor("#eaf6ff"), max(2, size // 11)))
            path = QPainterPath()
            path.moveTo(c - size * 0.04, c - size * 0.22)
            path.cubicTo(c + size * 0.18, c - size * 0.22, c + size * 0.18, c + size * 0.20, c, c + size * 0.20)
            path.cubicTo(c - size * 0.10, c + size * 0.20, c - size * 0.10, c - size * 0.05, c - size * 0.01, c - size * 0.05)
            path.cubicTo(c + size * 0.08, c - size * 0.05, c + size * 0.08, c + size * 0.12, c, c + size * 0.12)
            painter.drawPath(path)
        elif kind == "attach":
            path = QPainterPath()
            path.moveTo(c - size * 0.18, c + size * 0.02)
            path.cubicTo(c - size * 0.05, c - size * 0.18, c + size * 0.1, c - size * 0.18, c + size * 0.1, c - size * 0.02)
            path.cubicTo(c + size * 0.1, c + size * 0.12, c - size * 0.05, c + size * 0.18, c - size * 0.18, c + size * 0.08)
            painter.drawPath(path)
        elif kind == "send":
            path = QPainterPath()
            path.moveTo(size * 0.18, c)
            path.lineTo(size * 0.78, size * 0.22)
            path.lineTo(size * 0.56, c)
            path.lineTo(size * 0.78, size * 0.78)
            path.closeSubpath()
            painter.setBrush(QColor("#eaf6ff"))
            painter.drawPath(path)
        elif kind == "mic":
            painter.setBrush(QColor("#eaf6ff"))
            painter.drawRoundedRect(int(size * 0.38), int(size * 0.18), int(size * 0.24), int(size * 0.42), int(size * 0.12), int(size * 0.12))
            painter.setBrush(Qt.NoBrush)
            painter.drawLine(int(c), int(size * 0.6), int(c), int(size * 0.82))
            painter.drawLine(int(size * 0.34), int(size * 0.82), int(size * 0.66), int(size * 0.82))
        elif kind == "mic_on":
            painter.setPen(QPen(QColor("#eef7ff"), max(2, size // 10)))
            painter.setBrush(QColor("#39d6c8"))
            painter.drawRoundedRect(int(size * 0.38), int(size * 0.18), int(size * 0.24), int(size * 0.42), int(size * 0.12), int(size * 0.12))
            painter.setPen(QPen(QColor("#eef7ff"), max(2, size // 12)))
            painter.setBrush(Qt.NoBrush)
            painter.drawLine(int(c), int(size * 0.6), int(c), int(size * 0.82))
            painter.drawLine(int(size * 0.34), int(size * 0.82), int(size * 0.66), int(size * 0.82))
        elif kind in {"mic_record", "mic_record_on"}:
            color = QColor("#0a0a0a") if kind == "mic_record" else QColor("#111111")
            mic_pen = QPen(color, max(2, size // 9))
            mic_pen.setCapStyle(Qt.RoundCap)
            mic_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(mic_pen)
            painter.setBrush(Qt.NoBrush)
            capsule = QRectF(size * 0.34, size * 0.10, size * 0.32, size * 0.48)
            painter.drawRoundedRect(capsule, size * 0.16, size * 0.16)
            arc = QRectF(size * 0.20, size * 0.30, size * 0.60, size * 0.52)
            painter.drawArc(arc, 180 * 16, 180 * 16)
            painter.drawLine(QPointF(c, size * 0.72), QPointF(c, size * 0.92))
            painter.drawLine(QPointF(size * 0.34, size * 0.94), QPointF(size * 0.66, size * 0.94))
        elif kind == "open":
            folder_pen = QPen(QColor("#f2fbff"), max(3, size // 8))
            folder_pen.setCapStyle(Qt.RoundCap)
            folder_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(folder_pen)
            painter.drawRoundedRect(int(size * 0.16), int(size * 0.36), int(size * 0.58), int(size * 0.38), 4, 4)
            painter.drawLine(int(size * 0.2), int(size * 0.36), int(size * 0.36), int(size * 0.24))
            painter.drawLine(int(size * 0.36), int(size * 0.24), int(size * 0.6), int(size * 0.24))
            arrow_pen = QPen(QColor("#8fd5ff"), max(3, size // 7))
            arrow_pen.setCapStyle(Qt.RoundCap)
            arrow_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(arrow_pen)
            painter.drawLine(int(size * 0.46), int(size * 0.18), int(size * 0.8), int(size * 0.18))
            painter.drawLine(int(size * 0.8), int(size * 0.18), int(size * 0.8), int(size * 0.52))
            painter.drawLine(int(size * 0.67), int(size * 0.39), int(size * 0.8), int(size * 0.52))
            painter.drawLine(int(size * 0.93), int(size * 0.39), int(size * 0.8), int(size * 0.52))
        elif kind == "download":
            down_pen = QPen(QColor("#f2fbff"), max(3, size // 8))
            down_pen.setCapStyle(Qt.RoundCap)
            down_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(down_pen)
            painter.drawLine(int(c), int(size * 0.16), int(c), int(size * 0.56))
            painter.drawLine(int(size * 0.3), int(size * 0.42), int(c), int(size * 0.62))
            painter.drawLine(int(size * 0.7), int(size * 0.42), int(c), int(size * 0.62))
            tray_pen = QPen(QColor("#8fd5ff"), max(3, size // 9))
            tray_pen.setCapStyle(Qt.RoundCap)
            tray_pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(tray_pen)
            painter.drawRoundedRect(int(size * 0.18), int(size * 0.72), int(size * 0.64), int(size * 0.14), 3, 3)
        else:
            painter.drawEllipse(QPointF(c, c), size * 0.2, size * 0.2)

        painter.end()
        return QIcon(pix)

    def _on_gui_thread(self) -> bool:
        return QThread.currentThread() == self.thread()

    def _insert_chat_widget(self, widget: QWidget) -> None:
        self.chat_layout.insertWidget(max(0, self.chat_layout.count() - 1), widget)
        widget.show()
        widget.adjustSize()
        self.chat_layout.activate()
        self.chat_content.adjustSize()
        QTimer.singleShot(0, self._scroll_chat_to_bottom)
        QTimer.singleShot(50, self._scroll_chat_to_bottom)

    def _scroll_chat_to_bottom(self) -> None:
        barra = self.chat_scroll.verticalScrollBar()
        barra.setValue(barra.maximum())

    def _add_message_widget(self, texto: str, autor: str = "ia", animar: bool = True, file_path: Optional[str] = None) -> QWidget:
        viewport_width = self.chat_scroll.viewport().width() or 1120
        bubble = MessageBubble(self.chat_content, viewport_width, texto, autor, file_path, self)
        self._insert_chat_widget(bubble)
        return bubble

    def _mostrar_digitando_impl(self) -> None:
        if self._typing_widget is not None:
            return
        container = QFrame(self.chat_content)
        container.setStyleSheet("background: transparent;")
        row = QHBoxLayout(container)
        row.setContentsMargins(10, 2, 10, 2)
        bubble = QFrame(container)
        bubble.setStyleSheet("QFrame { background: rgba(57, 214, 200, 0.1); border: 1px solid rgba(57, 214, 200, 0.2); border-radius: 18px; }")
        bubble_effect = QGraphicsDropShadowEffect(bubble)
        bubble_effect.setBlurRadius(15)
        bubble_effect.setOffset(0, 4)
        bubble_effect.setColor(QColor(0, 0, 0, 40))
        bubble.setGraphicsEffect(bubble_effect)
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(16, 10, 16, 10)
        self._typing_label = QLabel("...", bubble)
        self._typing_label.setStyleSheet("color: #39d6c8; font: 700 17px 'Segoe UI'; background: transparent;")
        bubble_layout.addWidget(self._typing_label)
        row.addWidget(bubble)
        row.addStretch(1)
        self._typing_widget = container
        self._insert_chat_widget(container)
        self._typing_index = 0
        self._typing_timer = QTimer(container)

        def tick() -> None:
            if not self._typing_label: return
            dots = ["...", "..", "."]
            self._typing_label.setText(dots[self._typing_index % 3])
            self._typing_index += 1

        self._typing_timer.timeout.connect(tick)
        self._typing_timer.start(400)
        tick()

    def _remover_digitando_impl(self) -> None:
        if self._typing_timer is not None:
            self._typing_timer.stop()
            self._typing_timer.deleteLater()
            self._typing_timer = None
        if self._typing_widget is not None:
            self._typing_widget.deleteLater()
            self._typing_widget = None
            self._typing_label = None

    def _set_ia_status_impl(self, texto: str) -> None:
        status_limpo = str(texto or "").replace("IA:", "").strip()
        self.ia_status_label.setText(status_limpo or "Pronta")
        if hasattr(self, "ia_value_label"):
            self.ia_value_label.setText("IA")

    @staticmethod
    def _estilo_card_rapido(hover: bool = False) -> str:
        if hover:
            return "QFrame#quickCard { background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(57, 214, 200, 0.4); border-radius: 14px; }"
        return "QFrame#quickCard { background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.05); border-radius: 14px; }"

    def _mostrar_tutorial_popup(self, titulo: str, texto: str) -> None:
        dlg = QDialog(self)
        dlg.setModal(True)
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        dlg.setAttribute(Qt.WA_TranslucentBackground, True)
        dlg.setGeometry(self.frameGeometry())

        root = QVBoxLayout(dlg)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        overlay = QFrame(dlg)
        overlay.setStyleSheet("background: rgba(2, 8, 16, 188);")
        root.addWidget(overlay)

        lay = QVBoxLayout(overlay)
        lay.setContentsMargins(32, 32, 32, 32)
        lay.addStretch(1)

        bubble = QFrame(overlay)
        bubble.setObjectName("tutorialBubble")
        bubble.setStyleSheet(
            "QFrame#tutorialBubble { background: rgba(8, 20, 36, 246); border: 1px solid rgba(57, 214, 200, 150); border-radius: 14px; }"
        )
        bubble.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Maximum)
        bubble.setMinimumWidth(560)
        bubble.setMaximumWidth(760)
        bubble_shadow = QGraphicsDropShadowEffect(bubble)
        bubble_shadow.setBlurRadius(28)
        bubble_shadow.setOffset(0, 10)
        bubble_shadow.setColor(QColor(0, 0, 0, 190))
        bubble.setGraphicsEffect(bubble_shadow)

        bubble_l = QVBoxLayout(bubble)
        bubble_l.setContentsMargins(22, 18, 22, 14)
        bubble_l.setSpacing(10)

        title_lbl = QLabel(titulo, bubble)
        title_lbl.setStyleSheet("font: 700 13pt 'Segoe UI'; color: #d6efff;")
        bubble_l.addWidget(title_lbl)

        scroll = QScrollArea(bubble)
        scroll.setObjectName("tutorialScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea#tutorialScroll { background: transparent; }"
            "QScrollBar:vertical { background: transparent; width: 10px; margin: 2px 0 2px 0; }"
            "QScrollBar::handle:vertical { background: rgba(57, 214, 200, 110); border-radius: 5px; min-height: 22px; }"
        )
        scroll_host = QWidget(scroll)
        scroll_host.setStyleSheet("background: transparent;")
        scroll_l = QVBoxLayout(scroll_host)
        scroll_l.setContentsMargins(0, 0, 0, 0)

        text_lbl = QLabel(texto, scroll_host)
        text_lbl.setWordWrap(True)
        text_lbl.setMaximumWidth(680)
        text_lbl.setStyleSheet("font: 500 10.5pt 'Segoe UI'; color: #a8cbe5;")
        scroll_l.addWidget(text_lbl)
        scroll.setWidget(scroll_host)

        scroll.setMaximumHeight(int(dlg.height() * 0.42))
        scroll.setMinimumHeight(140)
        bubble_l.addWidget(scroll)

        ok_row = QHBoxLayout()
        ok_row.addStretch(1)
        ok_btn = QPushButton("OK", bubble)
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setFixedSize(92, 34)
        ok_btn.setStyleSheet(
            "QPushButton { background: rgba(16, 22, 31, 220); border: 1px solid rgba(93, 112, 136, 85); border-radius: 10px; color: #eaf6ff; font: 700 10pt 'Segoe UI'; }"
            "QPushButton:hover { background: rgba(24, 31, 42, 228); border-color: rgba(57, 214, 200, 110); }"
        )
        ok_btn.clicked.connect(dlg.accept)
        ok_row.addWidget(ok_btn)
        bubble_l.addLayout(ok_row)

        lay.addWidget(bubble, 0, Qt.AlignHCenter)
        lay.addStretch(1)
        dlg.exec_()

    def _acao_card_rapido(self, acao: str) -> None:
        acao = (acao or "").strip().lower()
        if acao == "conversar":
            texto = "Para enviar mensagens, digite no campo de texto na parte inferior direita e clique no botao de enviar."
        elif acao == "falar":
            texto = f"O botao 'Voz: ligada' ativa ou desativa a fala do {APP_NAME} nas respostas. Quando desligado, ele responde apenas por texto."
        elif acao == "comandos":
            texto = (
                "Comandos disponiveis (com exemplos):\n\n"
                "Automatizar tarefas (macros):\n"
                "• executar tarefa NOME\n• rodar tarefa NOME 5x\n"
                "• (atalho) digite apenas o NOME da tarefa salva\n\n"
                "WhatsApp:\n"
                "• enviar mensagem para NOME dizendo TEXTO\n"
                "• enviar audio para NOME dizendo TEXTO\n\n"
                "Pesquisar e abrir:\n"
                "• pesquise por TEMA\n• abra NOME_DO_APP\n\n"
                "Matematica & Graficos:\n"
                "• derivada de x^2 + 3x\n• grafico de f(x)=x^2 - 3x + 2\n"
            )
        else:
            texto = "Sugestoes de comandos:\n• abrir calculadora\n• clima em Sao Paulo\n• grafico de x^3\n"
        self._mostrar_tutorial_popup(APP_TUTORIAL_TITLE, texto)

    def _limpar_chat(self) -> None:
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _resolver_estado_hud(self) -> str:
        if self._hud_responding: return "responding"
        if self._processing_count > 0: return "processing"
        if self._ptt_active: return "listening"
        return "inactive"

    def _set_hud_state_impl(self, estado: str) -> None:
        estado_norm = (estado or "").strip().lower()
        if estado_norm not in {"inactive", "listening", "processing", "responding"}:
            estado_norm = "inactive"
        self._hud_state = estado_norm

    def _set_hud_audio_level_impl(self, nivel: float) -> None:
        self._hud_audio_level_target = max(0.0, min(1.0, float(nivel) * 140.0))

    def _set_hud_responding_impl(self, ativo: bool) -> None:
        self._hud_responding = bool(ativo)
        self._hud_state = self._resolver_estado_hud()

    def _falar_com_estado(self, texto: str) -> None:
        self.set_hud_responding(True)
        try:
            self._speak_text(texto)
        finally:
            self.set_hud_responding(False)

    def _iniciar_audio_seguro(self) -> None:
        if self._ptt_active:
            self._ptt_active = False
            self._hud_mic_active = False
            self._hud_state = self._resolver_estado_hud()
            self._atualizar_ui_microfone()
            set_wake = self._get_set_wake_enabled()
            if callable(set_wake): set_wake(False)
            self.set_ia_status("IA: Voz desativada")

            if not getattr(self, "_continuous_listen_enabled", False):
                parar_loop_audio = self._get_parar_loop_audio()
                if callable(parar_loop_audio): parar_loop_audio()
            return

        self._ptt_active = True
        self._hud_mic_active = True
        self._hud_state = self._resolver_estado_hud()
        self._atualizar_ui_microfone()
        set_wake = self._get_set_wake_enabled()
        if callable(set_wake): set_wake(True)

        if not self._continuous_listen_running:
            self._start_audio_loop_background()
        else:
            self.set_ia_status("IA: Aguardando wake word...")

    def _start_audio_loop_background(self) -> None:
        if self._continuous_listen_running or self._audio_starting: return
        self._audio_starting = True
        self.btn_voz.setEnabled(False)
        self.set_ia_status("IA: Iniciando escuta...")

        def start_bg() -> None:
            try:
                self._on_audio_start()
            except Exception as exc:
                self._bridge.show_error.emit(f"Falha ao iniciar audio: {exc}")
            finally:
                self._audio_starting = False
                self._bridge.set_mic_btn_enabled.emit(True)

        threading.Thread(target=start_bg, daemon=True).start()

    def _get_parar_loop_audio(self):
        try:
            from uriel.core.audio_core import parar_loop_audio
            return parar_loop_audio
        except Exception: return None

    def _get_set_wake_enabled(self):
        try:
            from uriel.core.audio_core import set_wake_enabled
            return set_wake_enabled
        except Exception: return None

    # --- MÉTODOS BASE DE MACRO (Lidos pelo MacroDialog) ---
    def _macro_imports(self):
        try:
            from uriel.macro_cli import MacroPlayer, MacroRecorder, load_macro
            return MacroPlayer, MacroRecorder, load_macro
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc

    def _macro_dir(self) -> str:
        data_dir = os.path.abspath(os.getenv("URIEL_DATA_DIR", os.path.join(os.getcwd(), "data")))
        macro_dir = os.path.join(data_dir, "macros")
        os.makedirs(macro_dir, exist_ok=True)
        return macro_dir

    @staticmethod
    def _macro_sanitize_name(nome: str) -> str:
        nome = (nome or "").strip()
        nome = re.sub(r"\s+", " ", nome)
        safe = re.sub(r"[^0-9A-Za-z _\\-]", "", nome).strip()
        return safe.replace(" ", "_")[:64] or "tarefa"

    def _macro_find_saved_by_name(self, nome: str) -> str:
        nome = (nome or "").strip()
        if not nome: return ""
        alvo = self._macro_sanitize_name(nome).lower()
        macro_dir = self._macro_dir()
        try:
            for fn in os.listdir(macro_dir):
                if not fn.lower().endswith(".json"): continue
                base = os.path.splitext(fn)[0]
                if base.lower() == alvo:
                    return os.path.join(macro_dir, fn)
        except Exception: return ""
        return ""

    @staticmethod
    def _extrair_repeticoes(texto: str) -> int:
        t = (texto or "").strip().lower()
        m = re.search(r"\b(\d{1,3})\s*(?:x|vezes)\b", t) or re.search(r"\bx\s*(\d{1,3})\b", t) or re.search(r"\b(?:repetir|repita|repete)\s+(\d{1,3})\b", t)
        if m:
            try: return max(1, min(999, int(m.group(1))))
            except Exception: return 1
        return 1

    def _abrir_macro_menu(self) -> None:
        from .components.macro_dialog import MacroDialog
        if self._macro_dialog is None:
            self._macro_dialog = MacroDialog(self)
        self._macro_dialog.show()
        self._macro_dialog.raise_()
        self._macro_dialog.activateWindow()

    def _atualizar_botao_microfone_impl(self, ativo: bool) -> None:
        self._continuous_listen_running = bool(ativo)
        if not self._continuous_listen_running:
            self._ptt_active = False
            self._hud_mic_active = False
        self._hud_state = self._resolver_estado_hud()
        self._atualizar_ui_microfone()

    def _atualizar_ui_microfone(self) -> None:
        self.btn_voz.setText("")
        if self._ptt_active:
            self.btn_voz.setIcon(self._icon_pixmap("mic_record_on", 20))
            self.btn_voz.setStyleSheet("background: rgba(57, 214, 200, 0.2); border: 1px solid rgba(57, 214, 200, 0.6); border-radius: 12px;")
            self.btn_voz.setToolTip("Desativar audio")
            self.mic_status_label.setText("Ativo")
            if hasattr(self, "mic_value_label"): self.mic_value_label.setText("Escutando")
            return

        self.btn_voz.setIcon(self._icon_pixmap("mic_record", 20))
        if self._continuous_listen_running:
            self.btn_voz.setStyleSheet("background: rgba(255, 255, 255, 0.1); border: 1px solid rgba(255, 255, 255, 0.2); border-radius: 12px;")
            self.btn_voz.setToolTip("Ativar audio")
            self.mic_status_label.setText("Ativo")
            if hasattr(self, "mic_value_label"): self.mic_value_label.setText("Em espera")
        else:
            self.btn_voz.setStyleSheet("background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px;")
            self.btn_voz.setToolTip("Ativar audio")
            self.mic_status_label.setText("Inativo")
            if hasattr(self, "mic_value_label"): self.mic_value_label.setText("Aguardando")

    def _atualizar_botao_falar_impl(self, ativo: bool) -> None:
        self.btn_falar.setText("Voz: ligada" if ativo else "Voz: desligada")
        self.btn_falar.setIcon(self._icon_pixmap("mic_on" if ativo else "mic", 16))
        self.btn_falar.setToolTip("Desativar fala" if ativo else "Ativar fala")
        if ativo:
            self.btn_falar.setStyleSheet(
                "QToolButton { background: rgba(57, 214, 200, 0.15); color: #39d6c8; border: 1px solid rgba(57, 214, 200, 0.4); border-radius: 12px; padding: 6px 12px; font-weight: 700; }"
                "QToolButton:hover { background: rgba(57, 214, 200, 0.25); }"
            )
        else:
            self.btn_falar.setStyleSheet(
                "QToolButton { background: rgba(255, 255, 255, 0.05); color: #aab9c8; border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 6px 12px; font-weight: 600; }"
                "QToolButton:hover { background: rgba(255, 255, 255, 0.1); }"
            )

    def _atualizar_status(self) -> None:
        cpu = float(psutil.cpu_percent())
        ram = float(psutil.virtual_memory().percent)
        self.cpu_bar.setValue(int(round(cpu)))
        self.ram_bar.setValue(int(round(ram)))
        self.cpu_label.setText(f"{cpu:.1f}%")
        self.ram_label.setText(f"{ram:.1f}%")
        if hasattr(self, "cpu_status"):
            self.cpu_status.setText("Estavel" if cpu < 70 else ("Moderado" if cpu < 90 else "Alto"))
        if hasattr(self, "ram_status"):
            self.ram_status.setText("Estavel" if ram < 65 else ("Moderado" if ram < 85 else "Alto"))
        if hasattr(self, "footer_datetime"):
            self.footer_datetime.setText(datetime.datetime.now().strftime("%d/%m/%Y  %H:%M"))

    def _animar_hud_visual(self) -> None:
        now = time.perf_counter()
        dt = max(0.001, min(0.06, now - self._hud_last_tick))
        self._hud_last_tick = now
        self._hud_dt_smoothed = self._hud_dt_smoothed * 0.82 + dt * 0.18
        anim_dt = self._hud_dt_smoothed

        if self.isMinimized() or not self.isVisible():
            self._hud_was_iconic = True
            self._hud_restore_hold_until = max(self._hud_restore_hold_until, now + 0.25)
            return
        if self._hud_was_iconic:
            self._hud_was_iconic = False
            self._hud_restore_hold_until = max(self._hud_restore_hold_until, now + 0.25)
        if now < self._hud_restore_hold_until:
            return

        self._blueprint_progress = min(1.0, self._blueprint_progress + anim_dt * 0.06)
        self._blueprint_pulse_phase += anim_dt * 1.15
        self._blueprint_shimmer_phase += anim_dt * 0.42

        self._hud_state = self._resolver_estado_hud()
        if hasattr(self, "hud_top_badge"):
            state_map = {
                "inactive": ("INATIVO", "#9ab0c8", "rgba(255, 255, 255, 0.05)", "rgba(255, 255, 255, 0.1)"),
                "listening": ("OUVINDO...", "#39d6c8", "rgba(57, 214, 200, 0.15)", "rgba(57, 214, 200, 0.4)"),
                "processing": ("PROCESSANDO...", "#4a8cff", "rgba(74, 140, 255, 0.15)", "rgba(74, 140, 255, 0.4)"),
                "responding": ("RESPONDENDO...", "#39d6c8", "rgba(57, 214, 200, 0.15)", "rgba(57, 214, 200, 0.4)"),
            }
            txt, cor, bg, border = state_map.get(self._hud_state, state_map["inactive"])
            self.hud_top_badge.setText(txt)
            self.hud_top_badge.setStyleSheet(f"background: {bg}; border: 1px solid {border}; border-radius: 18px; color: {cor}; font: 700 11pt 'Segoe UI'; padding: 8px 20px;")

        target_level = max(0.0, min(1.0, self._hud_audio_level_target))
        attack = 1.0 - math.exp(-14.0 * anim_dt)
        release = 1.0 - math.exp(-4.8 * anim_dt)
        if target_level >= self._hud_audio_level:
            self._hud_audio_level += (target_level - self._hud_audio_level) * attack
        else:
            self._hud_audio_level += (target_level - self._hud_audio_level) * release
        if self._hud_state != "listening":
            self._hud_audio_level *= max(0.0, 1.0 - anim_dt * 3.2)
        if self._hud_audio_level < 0.002:
            self._hud_audio_level = 0.0
        self._hud_audio_level_target *= max(0.0, 1.0 - anim_dt * 4.4)
        if self._hud_audio_level_target < 0.002:
            self._hud_audio_level_target = 0.0

        wave_target = {"inactive": 0.16, "listening": 0.32, "processing": 0.54, "responding": 0.64}.get(self._hud_state, 0.20)
        wave_target += self._hud_audio_level * (0.35 if self._hud_state == "listening" else 0.10)
        wave_target = max(0.12, min(1.0, wave_target))
        wave_mix = 1.0 - math.exp(-3.8 * anim_dt)
        self._hud_wave_intensity += (wave_target - self._hud_wave_intensity) * wave_mix
        self._hud_wave_intensity = max(0.12, min(1.0, self._hud_wave_intensity))

        main_speed, inner_speed, grid_speed = {"inactive": (16.0, 22.0, 9.0), "listening": (36.0, 66.0, 13.0), "processing": (90.0, 150.0, 18.0), "responding": (52.0, 96.0, 15.0)}.get(self._hud_state, (16.0, 22.0, 9.0))
        level_boost = 1.0 + self._hud_audio_level * 0.9
        self._hud_angle_main = (self._hud_angle_main + anim_dt * main_speed * level_boost) % 360.0
        self._hud_angle_inner = (self._hud_angle_inner - anim_dt * inner_speed * level_boost) % 360.0
        self._hud_grid_offset += anim_dt * grid_speed

        if self._hud_state == "responding":
            self._hud_response_wave = (self._hud_response_wave + anim_dt * 0.95) % 1.0
        else:
            self._hud_response_wave = max(0.0, self._hud_response_wave - anim_dt * 0.75)
        self._gear_spinning = self._hud_state in {"processing", "responding"}
        self.hud_widget.update()

    def _trazer_para_frente_impl(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)

    def _finalizar_resposta_impl(self, resultado: Any) -> None:
        self._remover_digitando_impl()
        self._processing_count = max(0, self._processing_count - 1)
        self._gear_spinning = self._processing_count > 0
        self._hud_state = self._resolver_estado_hud()
        if isinstance(resultado, dict):
            texto = (resultado.get("visual") or resultado.get("fala") or "").strip()
            arquivo = resultado.get("file") or resultado.get("arquivo")
            self.adicionar_mensagem(texto, "ia", file_path=arquivo)
        else:
            self.adicionar_mensagem(str(resultado), "ia")
        self.set_ia_status("IA: Pronta")

    def _mostrar_erro_impl(self, erro: str) -> None:
        self._remover_digitando_impl()
        self._processing_count = max(0, self._processing_count - 1)
        self._gear_spinning = self._processing_count > 0
        self._hud_state = self._resolver_estado_hud()
        self.adicionar_mensagem(f"[ERRO]: {erro}", "ia")
        self.set_ia_status("IA: Erro")

    def _atualizar_texto_startup(self, ativo: Optional[bool] = None) -> None:
        texto = "Iniciar com Windows" if ativo is None else ("Desativar inicio com Windows" if ativo else "Iniciar com Windows")
        self._action_startup.setText(texto)

    def _alternar_startup(self) -> None:
        if not self._on_toggle_startup: return
        try: resultado = self._on_toggle_startup()
        except Exception: resultado = None
        if isinstance(resultado, bool): self._atualizar_texto_startup(resultado)

    def _abrir_cadastro_apps(self) -> None:
        if self._on_open_apps_register: self._on_open_apps_register(self)

    def _abrir_conexao_remota(self) -> None:
        if self._on_open_remote_connect: self._on_open_remote_connect(self)

    def _abrir_config_llm(self) -> None:
        if self._on_open_llm_config: self._on_open_llm_config(self)

    def _abrir_config_voz(self) -> None:
        if self._on_open_voice_config: self._on_open_voice_config(self)

    def _selecionar_arquivo_envio(self) -> None:
        caminho, _ = QFileDialog.getOpenFileName(self, "Selecione um arquivo")
        if not caminho: return
        self._on_file_selected(caminho)
        self.btn_attach.setToolTip(f"Anexar arquivo: {os.path.basename(caminho)}")

    def _enviar(self) -> None:
        comando = self.entry.toPlainText().strip()
        if not comando: return

        cmd_norm = comando.strip()
        cmd_norm_low = cmd_norm.lower()
        nome_tarefa = ""
        if cmd_norm_low.startswith("executar tarefa "): nome_tarefa = cmd_norm[15:].strip()
        elif cmd_norm_low.startswith("rodar tarefa "): nome_tarefa = cmd_norm[12:].strip()
        elif cmd_norm_low.startswith("reproduzir tarefa "): nome_tarefa = cmd_norm[16:].strip()

        repeticoes = self._extrair_repeticoes(cmd_norm)
        if not nome_tarefa: nome_tarefa = cmd_norm

        macro_path = self._macro_find_saved_by_name(nome_tarefa)
        if macro_path:
            self.adicionar_mensagem(comando, "usuario")
            self.entry.clear()
            self.set_ia_status("IA: Executando tarefa...")
            self._processing_count += 1
            self._hud_state = self._resolver_estado_hud()

            def run_macro_bg() -> None:
                try:
                    MacroPlayer, _, load_macro = self._macro_imports()
                    evs = load_macro(macro_path)
                    player = MacroPlayer(failsafe_corner=True)
                    player.play_macro(evs, repeticoes=int(repeticoes), velocidade=1.0, log=False)
                    self._bridge.add_message.emit(f"Tarefa executada: {os.path.splitext(os.path.basename(macro_path))[0].replace('_',' ')} ({repeticoes}x).", "ia", True, None)
                except Exception as exc:
                    self._bridge.show_error.emit(f"Falha ao executar tarefa: {exc}")
                finally:
                    def done():
                        self._processing_count = max(0, self._processing_count - 1)
                        self._hud_state = self._resolver_estado_hud()
                        self.set_ia_status("IA: Pronta")
                    QTimer.singleShot(0, done)

            self._bridge.add_message.emit(f"Executando tarefa: {os.path.splitext(os.path.basename(macro_path))[0].replace('_',' ')} ({repeticoes}x).\nAperte ESC para parar.", "ia", True, None)
            threading.Thread(target=run_macro_bg, daemon=True).start()
            return

        self.adicionar_mensagem(comando, "usuario")
        self.entry.clear()
        self.mostrar_digitando()
        self.set_ia_status("IA: Processando...")
        self._processing_count += 1
        self._gear_spinning = True
        self._hud_state = self._resolver_estado_hud()
        falar_resposta = bool(self.btn_falar.isChecked())

        def processar() -> None:
            try:
                resultado = self._process_command(comando) or {}
                self._bridge.final_response.emit(resultado)
                fala = resultado.get("fala", "")
                if falar_resposta and fala:
                    threading.Thread(target=self._falar_com_estado, args=(fala,), daemon=True).start()
            except Exception as exc:
                self._bridge.show_error.emit(str(exc))

        threading.Thread(target=processar, daemon=True).start()

    def adicionar_mensagem(self, texto, autor: str = "ia", animar: bool = True, file_path: Optional[str] = None) -> None:
        if not self._on_gui_thread():
            self._bridge.add_message.emit(str(texto), autor, animar, file_path)
            return
        self._adicionar_mensagem_impl(str(texto), autor, animar, file_path)

    def mostrar_digitando(self) -> None:
        if not self._on_gui_thread():
            self._bridge.show_typing.emit()
            return
        self._mostrar_digitando_impl()

    def remover_digitando(self) -> None:
        if not self._on_gui_thread():
            self._bridge.remove_typing.emit()
            return
        self._remover_digitando_impl()

    def set_ia_status(self, texto: str) -> None:
        if not self._on_gui_thread():
            self._bridge.set_status.emit(texto)
            return
        self._set_ia_status_impl(texto)

    def set_hud_state(self, estado: str) -> None:
        if not self._on_gui_thread():
            self._bridge.set_hud_state.emit(estado)
            return
        self._set_hud_state_impl(estado)

    def set_hud_audio_level(self, nivel: float) -> None:
        if not self._on_gui_thread():
            self._bridge.set_hud_level.emit(float(nivel))
            return
        self._set_hud_audio_level_impl(float(nivel))

    def set_hud_responding(self, ativo: bool) -> None:
        if not self._on_gui_thread():
            self._bridge.set_hud_responding.emit(bool(ativo))
            return
        self._set_hud_responding_impl(bool(ativo))

    def atualizar_botao_microfone(self, ativo: bool) -> None:
        if not self._on_gui_thread():
            self._bridge.set_mic.emit(ativo)
            return
        self._atualizar_botao_microfone_impl(ativo)

    def trazer_para_frente(self) -> None:
        if not self._on_gui_thread():
            self._bridge.bring_front.emit()
            return
        self._trazer_para_frente_impl()

    def atualizar_callback_voz(self, speak_text: Callable[[str], None]) -> None:
        self._speak_text = speak_text

    def copiar_texto_chat(self, texto: str) -> None:
        self._qt_app.clipboard().setText(str(texto))
        self.set_ia_status("IA: Texto copiado")
        QTimer.singleShot(1200, lambda: self.set_ia_status("IA: Pronta"))

    def run(self) -> None:
        self.showMaximized()
        self.raise_()
        self.activateWindow()
        self._qt_app.exec_()