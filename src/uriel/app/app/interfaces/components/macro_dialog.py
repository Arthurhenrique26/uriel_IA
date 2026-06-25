import os
import time
import datetime
import threading
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QColor, QIcon
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QTabWidget, 
    QWidget, QPushButton, QSpinBox, QListWidget, QListWidgetItem, 
    QToolButton, QInputDialog, QLineEdit, QMessageBox, QGraphicsDropShadowEffect
)

class MacroDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._parent = parent  # Referência ao DesktopUI
        self._macro_recorder = None
        self._macro_recording = False
        self._macro_last_path = ""
        self._macro_esc_listener = None
        self._macro_player_thread = None
        
        self._macro_trash_show_until = 0.0
        self._macro_trash_hide_timer = QTimer(self)
        self._macro_trash_hide_timer.setSingleShot(True)
        self._macro_trash_hide_timer.timeout.connect(self._macro_hide_all_trash_buttons)

        self._setup_ui()
        self._macro_refresh_saved_list()

    def _setup_ui(self):
        self.setModal(False)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(560)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        overlay = QFrame(self)
        overlay.setStyleSheet("background: rgba(2, 8, 16, 188);")
        root.addWidget(overlay)

        lay = QVBoxLayout(overlay)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(0)
        lay.addStretch(1)

        box = QFrame(overlay)
        box.setObjectName("macroBox")
        box.setStyleSheet(
            "QFrame#macroBox { background: rgba(8, 20, 36, 246); border: 1px solid rgba(57, 214, 200, 150); border-radius: 14px; }"
        )
        box_shadow = QGraphicsDropShadowEffect(box)
        box_shadow.setBlurRadius(28)
        box_shadow.setOffset(0, 10)
        box_shadow.setColor(QColor(0, 0, 0, 190))
        box.setGraphicsEffect(box_shadow)
        lay.addWidget(box, 0, Qt.AlignHCenter)
        lay.addStretch(1)

        box_l = QVBoxLayout(box)
        box_l.setContentsMargins(18, 16, 18, 14)
        box_l.setSpacing(10)

        title = QLabel("Automatizar tarefas", box)
        title.setStyleSheet("font: 800 13pt 'Segoe UI'; color: #d6efff;")
        box_l.addWidget(title)

        tabs = QTabWidget(box)
        tabs.setStyleSheet(
            "QTabWidget::pane { border: 0; }"
            "QTabBar::tab { background: rgba(6, 12, 20, 230); color: rgba(210, 230, 245, 200); padding: 8px 14px; border-radius: 10px; margin-right: 8px; }"
            "QTabBar::tab:selected { background: rgba(30, 84, 150, 210); color: #eaf6ff; }"
        )
        box_l.addWidget(tabs)

        tab_record = QWidget(tabs)
        tab_saved = QWidget(tabs)
        tabs.addTab(tab_record, "Gravar")
        tabs.addTab(tab_saved, "Tarefas salvas")

        self._build_record_tab(tab_record)
        self._build_saved_tab(tab_saved)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_btn = QPushButton("Fechar", box)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setFixedSize(92, 34)
        close_btn.setStyleSheet(
            "QPushButton { background: rgba(16, 22, 31, 220); border: 1px solid rgba(93, 112, 136, 85); "
            "border-radius: 10px; color: #eaf6ff; font: 700 10pt 'Segoe UI'; }"
            "QPushButton:hover { background: rgba(24, 31, 42, 228); border-color: rgba(57, 214, 200, 110); }"
        )
        close_btn.clicked.connect(self.close)
        close_row.addWidget(close_btn)
        box_l.addLayout(close_row)

    def _build_record_tab(self, parent):
        rec_l = QVBoxLayout(parent)
        rec_l.setContentsMargins(0, 0, 0, 0)
        rec_l.setSpacing(10)

        self._macro_step = QLabel(
            "1. Clique em Iniciar gravacao e faça a tarefa.\n2. Clique em Parar gravacao (ou aperte ESC).", parent
        )
        self._macro_step.setWordWrap(True)
        self._macro_step.setStyleSheet("font: 500 10.5pt 'Segoe UI'; color: #a8cbe5;")
        rec_l.addWidget(self._macro_step)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self._macro_btn_start = QPushButton("Iniciar gravacao", parent)
        self._macro_btn_stop = QPushButton("Parar gravacao", parent)
        self._macro_btn_stop.setEnabled(False)
        
        for b in (self._macro_btn_start, self._macro_btn_stop):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(34)
            b.setStyleSheet(
                "QPushButton { background: rgba(30, 84, 150, 228); border: 1px solid rgba(74, 140, 255, 170); "
                "border-radius: 10px; color: #eaf6ff; font: 700 10pt 'Segoe UI'; padding: 0 14px; }"
                "QPushButton:hover { background: rgba(44, 104, 176, 236); border-color: rgba(57, 214, 200, 190); }"
                "QPushButton:disabled { background: rgba(18, 32, 48, 220); border-color: rgba(90, 120, 150, 80); color: rgba(200, 220, 238, 120); }"
            )
        
        self._macro_btn_start.clicked.connect(self._macro_start_recording)
        self._macro_btn_stop.clicked.connect(self._macro_stop_recording)
        
        btn_row.addWidget(self._macro_btn_start)
        btn_row.addWidget(self._macro_btn_stop)
        btn_row.addStretch(1)
        rec_l.addLayout(btn_row)

        rep_row = QHBoxLayout()
        rep_row.setSpacing(10)
        self._macro_rep_lbl = QLabel("Repetir:", parent)
        self._macro_rep_lbl.setStyleSheet("font: 700 10.5pt 'Segoe UI'; color: #cfe5f7;")
        self._macro_rep = QSpinBox(parent)
        self._macro_rep.setRange(1, 999)
        self._macro_rep.setValue(1)
        self._macro_rep.setFixedHeight(32)
        self._macro_rep.setStyleSheet(
            "QSpinBox { background: rgba(6, 12, 20, 230); color: #eaf6ff; border: 1px solid rgba(57, 214, 200, 110); border-radius: 10px; padding: 4px 10px; }"
        )
        self._macro_run = QPushButton("Executar", parent)
        self._macro_run.setCursor(Qt.PointingHandCursor)
        self._macro_run.setFixedHeight(34)
        self._macro_run.setEnabled(False)
        self._macro_run.setStyleSheet(
            "QPushButton { background: rgba(45, 150, 110, 210); border: 1px solid rgba(80, 220, 170, 180); "
            "border-radius: 10px; color: #eaf6ff; font: 800 10pt 'Segoe UI'; padding: 0 14px; }"
            "QPushButton:hover { background: rgba(52, 176, 128, 230); }"
            "QPushButton:disabled { background: rgba(18, 32, 48, 220); border-color: rgba(90, 120, 150, 80); color: rgba(200, 220, 238, 120); }"
        )
        self._macro_run.clicked.connect(self._macro_run_playback)
        
        rep_row.addWidget(self._macro_rep_lbl)
        rep_row.addWidget(self._macro_rep)
        rep_row.addStretch(1)
        rep_row.addWidget(self._macro_run)
        rec_l.addLayout(rep_row)

        self._macro_hint = QLabel("Dica: durante a execucao, aperte ESC para parar.", parent)
        self._macro_hint.setWordWrap(True)
        self._macro_hint.setStyleSheet("font: 500 10pt 'Segoe UI'; color: rgba(168, 203, 229, 190);")
        rec_l.addWidget(self._macro_hint)

    def _build_saved_tab(self, parent):
        sav_l = QVBoxLayout(parent)
        sav_l.setContentsMargins(0, 0, 0, 0)
        sav_l.setSpacing(10)

        self._macro_saved_list = QListWidget(parent)
        self._macro_saved_list.setStyleSheet(
            "QListWidget { background: rgba(6, 12, 20, 230); color: #eaf6ff; border: 1px solid rgba(57, 214, 200, 90); border-radius: 12px; padding: 6px; }"
            "QListWidget::item { padding: 8px 10px; border-radius: 10px; }"
            "QListWidget::item:selected { background: rgba(30, 84, 150, 200); }"
        )
        self._macro_saved_list.currentItemChanged.connect(lambda *_: self._macro_saved_run.setEnabled(bool(self._macro_selected_path())))
        sav_l.addWidget(self._macro_saved_list, 1)

        sav_row = QHBoxLayout()
        sav_row.setSpacing(10)
        sav_lbl = QLabel("Repetir:", parent)
        sav_lbl.setStyleSheet("font: 700 10.5pt 'Segoe UI'; color: #cfe5f7;")
        self._macro_saved_rep = QSpinBox(parent)
        self._macro_saved_rep.setRange(1, 999)
        self._macro_saved_rep.setValue(1)
        self._macro_saved_rep.setFixedHeight(32)
        self._macro_saved_rep.setStyleSheet(
            "QSpinBox { background: rgba(6, 12, 20, 230); color: #eaf6ff; border: 1px solid rgba(57, 214, 200, 110); border-radius: 10px; padding: 4px 10px; }"
        )
        self._macro_saved_run = QPushButton("Executar", parent)
        self._macro_saved_run.setCursor(Qt.PointingHandCursor)
        self._macro_saved_run.setFixedHeight(34)
        self._macro_saved_run.setEnabled(False)
        self._macro_saved_run.setStyleSheet(self._macro_run.styleSheet())
        self._macro_saved_run.clicked.connect(self._macro_run_saved)
        
        sav_row.addWidget(sav_lbl)
        sav_row.addWidget(self._macro_saved_rep)
        sav_row.addStretch(1)
        sav_row.addWidget(self._macro_saved_run)
        sav_l.addLayout(sav_row)

        self._macro_saved_info = QLabel("Dica: aperte ESC para parar a execucao.", parent)
        self._macro_saved_info.setWordWrap(True)
        self._macro_saved_info.setStyleSheet("font: 500 10pt 'Segoe UI'; color: rgba(168, 203, 229, 190);")
        sav_l.addWidget(self._macro_saved_info)

    # --- LÓGICA DO DIALOGO ---
    def _macro_selected_path(self) -> str:
        item = self._macro_saved_list.currentItem()
        return str(item.data(Qt.UserRole) or "") if item else ""
        
    def _macro_refresh_saved_list(self) -> None:
        if not self._parent: return
        self._macro_saved_list.clear()
        macro_dir = self._parent._macro_dir()
        try:
            paths = sorted([p for p in os.listdir(macro_dir) if p.lower().endswith(".json")])
        except Exception:
            paths = []
            
        for fn in paths:
            nome_base = os.path.splitext(fn)[0]
            path = os.path.join(macro_dir, fn)
            item = QListWidgetItem()
            item.setData(Qt.UserRole, path)
            item.setSizeHint(QSize(10, 38))
            self._macro_saved_list.addItem(item)
            
            row = QFrame(self._macro_saved_list)
            row.setObjectName("macroRow")
            row.setStyleSheet("QFrame#macroRow { background: transparent; border-radius: 10px; } QFrame#macroRow:hover { background: rgba(30, 84, 150, 70); }")
            row_l = QHBoxLayout(row)
            row_l.setContentsMargins(10, 6, 10, 6)
            row_l.setSpacing(10)
            
            lbl = QLabel(nome_base.replace("_", " "), row)
            lbl.setStyleSheet("font: 600 10.3pt 'Segoe UI'; color: #eaf6ff;")
            row_l.addWidget(lbl, 1)
            
            trash = QToolButton(row)
            trash.setObjectName("macroTrashBtn")
            trash.setCursor(Qt.PointingHandCursor)
            trash.setIcon(self._parent._icon_pixmap("trash", 16))
            trash.setFixedSize(30, 28)
            trash.setStyleSheet("QToolButton#macroTrashBtn { background: rgba(16, 22, 31, 160); border: 1px solid rgba(93, 112, 136, 80); border-radius: 10px; }")
            trash.clicked.connect(lambda _=False, p=path: self._macro_delete_task(p))
            row_l.addWidget(trash, 0, Qt.AlignRight)
            trash.setVisible(False)
            
            row.enterEvent = lambda _ev, b=trash: b.setVisible(True)
            row.leaveEvent = lambda _ev, b=trash: self._macro_hide_trash_if_not_forced(b)
            self._macro_saved_list.setItemWidget(item, row)
            
        self._macro_saved_run.setEnabled(self._macro_saved_list.count() > 0)

    def _macro_delete_task(self, path: str) -> None:
        if not path: return
        nome = os.path.splitext(os.path.basename(path))[0].replace("_", " ")
        resp = QMessageBox.question(self, "Apagar tarefa", f"Apagar a tarefa '{nome}'?\n\nEssa acao nao pode ser desfeita.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if resp == QMessageBox.Yes:
            try:
                os.remove(path)
                self._macro_refresh_saved_list()
            except Exception as exc:
                if self._parent: self._parent._mostrar_erro_impl(f"Falha ao apagar tarefa: {exc}")

    def _macro_start_recording(self) -> None:
        if not self._parent: return
        try:
            _MacroPlayer, MacroRecorder, _load_macro = self._parent._macro_imports()
            self._macro_recorder = MacroRecorder(record_moves=True, move_interval_s=0.03)
            self._macro_recorder.start_recording()
            self._macro_recording = True
            self._macro_btn_start.setEnabled(False)
            self._macro_btn_stop.setEnabled(True)
            self._macro_run.setEnabled(False)
            self._macro_step.setText("Gravando... faça a tarefa agora.\nAperte ESC ou clique em Parar gravacao para encerrar.")
            self._macro_start_esc_listener()
        except Exception as exc:
            self._parent._mostrar_erro_impl(f"Falha ao iniciar gravacao: {exc}")

    def _macro_stop_recording(self) -> None:
        if not self._macro_recording: return
        self._macro_recording = False
        self._macro_stop_esc_listener()

        try:
            events = self._macro_recorder.stop_recording() if self._macro_recorder else []
        except Exception:
            events = []

        if not events:
            self._macro_step.setText("Gravacao vazia. Clique em Iniciar gravacao e tente novamente.")
            self._macro_btn_start.setEnabled(True)
            self._macro_btn_stop.setEnabled(False)
            return

        sugestao = datetime.datetime.now().strftime("tarefa_%Y%m%d_%H%M%S")
        nome, ok = QInputDialog.getText(self, "Salvar tarefa", "Nome da tarefa automatizada:", QLineEdit.Normal, sugestao)
        
        if not ok:
            self._macro_step.setText("Gravacao encerrada. (Nao salva) Escolha as repeticoes e clique em Executar.")
            self._macro_last_path = ""
        else:
            safe = self._parent._macro_sanitize_name(nome)
            macro_path = os.path.join(self._parent._macro_dir(), f"{safe}.json")
            try:
                self._macro_recorder.save(macro_path)
                self._macro_last_path = macro_path
                self._macro_refresh_saved_list()
            except Exception as exc:
                self._parent._mostrar_erro_impl(f"Falha ao salvar macro: {exc}")
                self._macro_btn_start.setEnabled(True)
                self._macro_btn_stop.setEnabled(False)
                return

        self._macro_btn_start.setEnabled(True)
        self._macro_btn_stop.setEnabled(False)
        self._macro_run.setEnabled(True)
        self._macro_step.setText("Gravacao encerrada. Agora escolha quantas vezes repetir e clique em Executar.")

    def _macro_run_playback(self) -> None:
        if not self._macro_last_path:
            QMessageBox.information(self, "Automatizar tarefas", "Nenhuma tarefa gravada/salva ainda.")
            return
        self._execute_macro_thread(self._macro_last_path, int(self._macro_rep.value()), self._macro_btn_start, self._macro_run)

    def _macro_run_saved(self) -> None:
        path = self._macro_selected_path()
        if not path or not os.path.exists(path):
            QMessageBox.information(self, "Automatizar tarefas", "Selecione uma tarefa salva.")
            return
        self._execute_macro_thread(path, int(self._macro_saved_rep.value()), None, self._macro_saved_run)

    def _execute_macro_thread(self, path, rep, btn_start, btn_run):
        if btn_start: btn_start.setEnabled(False)
        if btn_run: btn_run.setEnabled(False)

        def play_bg():
            try:
                if self._parent:
                    MacroPlayer, _, load_macro = self._parent._macro_imports()
                    evs = load_macro(path)
                    player = MacroPlayer(failsafe_corner=True)
                    player.play_macro(evs, repeticoes=rep, velocidade=1.0, log=False)
            except Exception as exc:
                if self._parent: self._parent._bridge.show_error.emit(f"Falha ao reproduzir macro: {exc}")
            finally:
                QTimer.singleShot(0, lambda: btn_start.setEnabled(True) if btn_start else None)
                QTimer.singleShot(0, lambda: btn_run.setEnabled(True) if btn_run else None)

        self._macro_player_thread = threading.Thread(target=play_bg, daemon=True)
        self._macro_player_thread.start()

    def _macro_start_esc_listener(self) -> None:
        try:
            from pynput import keyboard
            self._macro_stop_esc_listener()
            self._macro_esc_listener = keyboard.Listener(on_press=lambda k: QTimer.singleShot(0, self._macro_stop_recording) if k == keyboard.Key.esc else None)
            self._macro_esc_listener.start()
        except Exception:
            pass

    def _macro_stop_esc_listener(self) -> None:
        if self._macro_esc_listener:
            try: self._macro_esc_listener.stop()
            except Exception: pass
            self._macro_esc_listener = None

    def _macro_hide_all_trash_buttons(self) -> None:
        if time.time() < self._macro_trash_show_until: return
        for i in range(self._macro_saved_list.count()):
            w = self._macro_saved_list.itemWidget(self._macro_saved_list.item(i))
            if w: 
                btn = w.findChild(QToolButton, "macroTrashBtn")
                if btn: btn.setVisible(False)

    def _macro_hide_trash_if_not_forced(self, btn) -> None:
        if time.time() < self._macro_trash_show_until: return
        try: btn.setVisible(False)
        except Exception: pass

    def closeEvent(self, event):
        self._macro_stop_esc_listener()
        if self._parent:
            self._parent._macro_dialog = None
        super().closeEvent(event)