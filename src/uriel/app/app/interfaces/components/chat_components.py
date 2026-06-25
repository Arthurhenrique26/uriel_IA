import os
import shutil
import html as html_lib
import re
from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal, QUrl
from PyQt5.QtGui import QColor, QDesktopServices, QFont, QTextOption, QPixmap
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy, 
    QGraphicsDropShadowEffect, QWidget, QToolButton, QFileDialog, QTextEdit
)

class ComposerEdit(QTextEdit):
    send_requested = pyqtSignal()

    MIN_HEIGHT = 56
    MAX_HEIGHT = 180

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("Digite uma mensagem... (Enter para enviar)")
        self.setAcceptRichText(False)
        self.setLineWrapMode(QTextEdit.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setTabChangesFocus(True)
        self.setMinimumHeight(self.MIN_HEIGHT)
        self.setMaximumHeight(self.MAX_HEIGHT)
        self.textChanged.connect(self._ajustar_altura)
        self._ajustar_altura()

    def _ajustar_altura(self) -> None:
        margem = self.frameWidth() * 2 + 22
        altura_texto = int(self.document().size().height()) + margem
        self.setFixedHeight(max(self.MIN_HEIGHT, min(self.MAX_HEIGHT, altura_texto)))

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not (event.modifiers() & Qt.ShiftModifier):
            self.send_requested.emit()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._ajustar_altura()


class MessageBubble(QFrame):
    def __init__(self, parent_content, viewport_width, texto, autor, file_path, parent_window):
        super().__init__(parent_content)
        self.setStyleSheet("background: transparent;")
        self._parent_window = parent_window
        
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(0)

        bubble = QFrame(self)
        bubble.setObjectName("messageBubble")
        bubble_width = max(260, min(620, viewport_width - 52))
        bubble.setMaximumWidth(bubble_width)
        bubble.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Minimum)

        if autor == "usuario":
            bubble.setStyleSheet(
                "QFrame#messageBubble { background: rgba(74, 140, 255, 0.1); border: 1px solid rgba(74, 140, 255, 0.2); border-radius: 16px; }"
            )
        else:
            bubble.setStyleSheet(
                "QFrame#messageBubble { background: rgba(57, 214, 200, 0.1); border: 1px solid rgba(57, 214, 200, 0.2); border-radius: 16px; }"
            )

        bubble_effect = QGraphicsDropShadowEffect(bubble)
        bubble_effect.setBlurRadius(15)
        bubble_effect.setOffset(0, 4)
        bubble_effect.setColor(QColor(0, 0, 0, 40))
        bubble.setGraphicsEffect(bubble_effect)

        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(14, 10, 14, 10)
        bubble_layout.setSpacing(4)

        label = QLabel(texto, bubble)
        label.setTextFormat(Qt.PlainText)
        label.setStyleSheet("background: transparent; border: none; color: #f4f8ff; font-size: 11pt;" if autor == "usuario" else "background: transparent; border: none; color: #f4f8ff; font-size: 11.2pt;")
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        label.setWordWrap(True)
        label.setFixedWidth(max(240, bubble_width - 28))
        label.adjustSize()
        bubble_layout.addWidget(label)

        if file_path and os.path.exists(file_path):
            media = self._render_media(file_path, label.width(), bubble)
            bubble_layout.addWidget(media)

        if autor == "usuario":
            row.addStretch(1)
            row.addWidget(bubble, 0, Qt.AlignRight)
        else:
            row.addWidget(bubble, 0, Qt.AlignLeft)
            row.addStretch(1)

    def _render_media(self, file_path: str, largura_max: int, parent: QWidget) -> QWidget:
        file_path = os.path.abspath(file_path)
        nome = os.path.basename(file_path)
        frame = QFrame(parent)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        preview = QLabel(nome, frame)
        preview.setWordWrap(True)
        preview.setStyleSheet("color: #d9ecff; font-size: 10.5pt;")
        layout.addWidget(preview)
        
        buttons = QHBoxLayout()
        layout.addLayout(buttons)

        def abrir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

        def download():
            destino, _ = QFileDialog.getSaveFileName(self._parent_window, "Salvar arquivo", nome, "Todos os arquivos (*)")
            if destino:
                try: shutil.copyfile(file_path, destino)
                except Exception: pass

        open_btn = QToolButton(frame)
        open_btn.setText("")
        open_btn.setIcon(self._parent_window._icon_pixmap("open", 18))
        open_btn.setToolTip("Abrir arquivo")
        open_btn.clicked.connect(abrir)
        open_btn.setFixedSize(38, 38)
        
        dl_btn = QToolButton(frame)
        dl_btn.setText("")
        dl_btn.setIcon(self._parent_window._icon_pixmap("download", 18))
        dl_btn.setToolTip("Salvar arquivo")
        dl_btn.setFixedSize(38, 38)
        dl_btn.clicked.connect(download)
        
        buttons.addWidget(open_btn)
        buttons.addWidget(dl_btn)
        buttons.addStretch(1)

        if os.path.splitext(nome)[1].lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            pix = QPixmap(file_path)
            if not pix.isNull():
                preview.setText("")
                preview.setPixmap(pix.scaled(largura_max, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                
        return frame