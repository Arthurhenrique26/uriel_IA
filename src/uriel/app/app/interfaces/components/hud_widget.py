import math
from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QColor, QLinearGradient, QPainter, QPainterPath, 
    QPen, QRadialGradient, QFont
)
from PyQt5.QtWidgets import QWidget, QSizePolicy

from ...branding import APP_NAME_UPPER

class HudWidget(QWidget):
    def __init__(self, owner) -> None:
        super().__init__(owner)
        self._owner = owner
        self.setMinimumSize(320, 320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    @staticmethod
    def _mix_color(color_a: str, color_b: str, factor: float) -> str:
        factor = max(0.0, min(1.0, factor))
        ra, ga, ba = int(color_a[1:3], 16), int(color_a[3:5], 16), int(color_a[5:7], 16)
        rb, gb, bb = int(color_b[1:3], 16), int(color_b[3:5], 16), int(color_b[5:7], 16)
        r = int(ra + (rb - ra) * factor)
        g = int(ga + (gb - ga) * factor)
        b = int(ba + (bb - ba) * factor)
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def _gear_points(cx: float, cy: float, r_root: float, r_tip: float, teeth: int, angle_deg: float = 0.0, tooth_ratio: float = 0.58):
        points = []
        base = math.radians(angle_deg)
        pitch = (2.0 * math.pi) / max(teeth, 1)
        flat = pitch * max(0.35, min(0.8, tooth_ratio))
        flank = (pitch - flat) / 2.0
        for i in range(teeth):
            start = base + i * pitch
            a0, a1, a2, a3 = start, start + flank, start + flank + flat, start + pitch
            points.extend([cx + math.cos(a0) * r_root, cy + math.sin(a0) * r_root])
            points.extend([cx + math.cos(a1) * r_root, cy + math.sin(a1) * r_root])
            points.extend([cx + math.cos(a1) * r_tip, cy + math.sin(a1) * r_tip])
            points.extend([cx + math.cos(a2) * r_tip, cy + math.sin(a2) * r_tip])
            points.extend([cx + math.cos(a2) * r_root, cy + math.sin(a2) * r_root])
            points.extend([cx + math.cos(a3) * r_root, cy + math.sin(a3) * r_root])
        return points

    def _gear_path_qt(self, cx: float, cy: float, r_root: float, r_tip: float, teeth: int, angle_deg: float, tooth_ratio: float):
        pontos = self._gear_points(cx, cy, r_root, r_tip, teeth, angle_deg=angle_deg, tooth_ratio=tooth_ratio)
        if not pontos:
            return None
        path = QPainterPath(QPointF(pontos[0], pontos[1]))
        for i in range(2, len(pontos), 2):
            path.lineTo(QPointF(pontos[i], pontos[i + 1]))
        path.closeSubpath()
        return path

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setRenderHint(QPainter.TextAntialiasing, True)
            self._paint_hud(painter, self.width(), self.height())
        finally:
            if painter.isActive():
                painter.end()

    def _paint_hud(self, painter: QPainter, w: int, h: int) -> None:
        owner = self._owner
        painter.fillRect(0, 0, w, h, QColor("#071018"))
        p = max(0.0, min(1.0, owner._blueprint_progress))
        pulse = 0.5 + 0.5 * math.sin(owner._blueprint_pulse_phase)
        shimmer = 0.5 + 0.5 * math.sin(owner._blueprint_shimmer_phase)

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#0a1218"))
        bg.setColorAt(1.0, QColor("#05090e"))
        painter.fillRect(0, 0, w, h, bg)

        step = 38
        offset_x = owner._hud_grid_offset % step
        offset_y = (owner._hud_grid_offset * 0.5) % step
        sweep_x = int(w * min(1.0, p * 1.1))
        sweep_y = int(h * min(1.0, p * 1.1))
        
        for x in range(-step, w + step, step):
            xx = x + offset_x
            if (sweep_x - xx) <= -step: continue
            major = (x // step) % 5 == 0
            a = int((88 if major else 52) + 18 * pulse)
            painter.setPen(QPen(QColor(58, 90, 118, a), 2 if major else 1))
            painter.drawLine(int(round(xx)), 0, int(round(xx)), h)
            
        for y in range(-step, h + step, step):
            yy = y + offset_y
            if (sweep_y - yy) <= -step: continue
            major = (y // step) % 5 == 0
            a = int((88 if major else 52) + 18 * pulse)
            painter.setPen(QPen(QColor(58, 90, 118, a), 2 if major else 1))
            painter.drawLine(0, int(round(yy)), w, int(round(yy)))

        center_x, center_y = w / 2, h / 2
        base = min(w, h) * 0.24

        def draw_gear_layer(cx, cy, r_root, r_tip, teeth, angle, grad_a, grad_b, rim_color, shadow_dx=8.0, shadow_dy=10.0, outer_glow=False):
            r_root = max(12.0, r_root)
            r_tip = max(r_root * 1.03, min(r_tip, r_root * 1.07))
            path = self._gear_path_qt(cx, cy, r_root, r_tip, teeth, angle, 0.22)
            if path is None: return
            
            shadow = self._gear_path_qt(cx + shadow_dx, cy + shadow_dy, r_root, r_tip, teeth, angle, 0.22)
            if shadow is not None:
                painter.fillPath(shadow, QColor(5, 12, 20, 145))

            grad = QRadialGradient(QPointF(cx - r_root * 0.25, cy - r_root * 0.3), max(r_tip, r_root) * 1.35)
            grad.setColorAt(0.0, grad_a)
            grad.setColorAt(0.45, QColor(self._mix_color(grad_a.name(), grad_b.name(), 0.35)))
            grad.setColorAt(1.0, grad_b)
            painter.fillPath(path, grad)
            painter.setPen(QPen(rim_color, 2))
            painter.drawPath(path)

            if outer_glow:
                painter.setPen(QPen(QColor(160, 220, 255, 70), 1))
                painter.drawPath(path)

            painter.setPen(QPen(QColor(210, 225, 236, 55), 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawArc(int(cx - r_tip * 1.05), int(cy - r_tip * 1.05), int(r_tip * 2.1), int(r_tip * 2.1), 16 * 40, int(16 * 95))

        painter.setPen(QPen(QColor(84, 116, 138, 36), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawArc(int(center_x - base * 2.05), int(center_y - base * 2.05), int(base * 4.1), int(base * 4.1), 16 * 20, int(16 * 220 * (0.38 + 0.48 * shimmer)))
        painter.drawArc(int(center_x - base * 1.52), int(center_y - base * 1.52), int(base * 3.04), int(base * 3.04), 16 * 220, int(16 * 92))
        painter.drawLine(int(center_x - base * 2.0), int(center_y), int(center_x - base * 1.32), int(center_y))
        painter.drawLine(int(center_x + base * 1.32), int(center_y), int(center_x + base * 2.0), int(center_y))

        draw_gear_layer(center_x, center_y + 10, base + 12, base + 34, 22, owner._hud_angle_main * 0.85, QColor("#d4ebff"), QColor("#6a8a9c"), QColor("#9dbad0"), shadow_dx=12, shadow_dy=14, outer_glow=True)
        draw_gear_layer(center_x + base * 1.16, center_y - base * 0.30, base * 0.34, base * 0.44, 14, -owner._hud_angle_main * 1.45, QColor("#c6d6e1"), QColor("#4a6374"), QColor("#86a3b5"), shadow_dx=8, shadow_dy=9)
        draw_gear_layer(center_x - base * 1.04, center_y + base * 0.40, base * 0.30, base * 0.40, 12, owner._hud_angle_main * 1.6, QColor("#b6c9d5"), QColor("#394b59"), QColor("#768b99"), shadow_dx=7, shadow_dy=8)

        inner = self._gear_path_qt(center_x, center_y, base - 58, base - 18, 16, owner._hud_angle_inner, 0.20)
        if inner is not None:
            inner_grad = QRadialGradient(QPointF(center_x - base * 0.10, center_y - base * 0.10), base * 0.92)
            inner_grad.setColorAt(0.0, QColor("#d4f1ff"))
            inner_grad.setColorAt(0.48, QColor("#7f9bb0"))
            inner_grad.setColorAt(1.0, QColor("#17212a"))
            painter.fillPath(inner, inner_grad)
            painter.setPen(QPen(QColor("#aee6ff"), 2))
            painter.drawPath(inner)

        self._draw_ai_core_overlay(painter, center_x, center_y, base)

        if p > 0:
            scan_y = int((p * 1.4 % 1.0) * (h + 12)) - 6
            painter.setPen(QPen(QColor(120, 200, 255, 140), 1))
            painter.drawLine(0, scan_y, w, scan_y)

    def _draw_ai_core_overlay(self, painter: QPainter, cx: float, cy: float, base: float) -> None:
        owner = self._owner
        state = owner._hud_state
        level = max(0.0, min(1.0, owner._hud_audio_level))
        phase = owner._blueprint_pulse_phase
        wave_phase = owner._blueprint_shimmer_phase

        bg_halo = QRadialGradient(QPointF(cx, cy), base * 1.42)
        bg_halo.setColorAt(0.0, QColor(57, 214, 200, 40)) 
        bg_halo.setColorAt(0.42, QColor(57, 214, 200, 15))
        bg_halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(bg_halo)
        painter.drawEllipse(QPointF(cx, cy), base * 1.42, base * 1.42)

        palette = {
            "inactive": QColor(154, 176, 200),
            "listening": QColor(57, 214, 200),
            "processing": QColor(74, 140, 255),
            "responding": QColor(57, 214, 200),
        }
        core_color = palette.get(state, QColor(92, 164, 212))

        outer_ring = base * 0.90
        inner_ring = base * 0.68
        ring_glow = QPen(QColor(core_color.red(), core_color.green(), core_color.blue(), 96), 2)
        painter.setPen(ring_glow)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), outer_ring, outer_ring)
        painter.setPen(QPen(QColor(core_color.red(), core_color.green(), core_color.blue(), 70), 1))
        painter.drawEllipse(QPointF(cx, cy), inner_ring, inner_ring)
        painter.setPen(QPen(QColor(core_color.red(), core_color.green(), core_color.blue(), 40), 1))
        for k in (1.22, 1.45, 1.72):
            painter.drawEllipse(QPointF(cx, cy), outer_ring * k, outer_ring * k)

        line_len = base * 1.92
        bars = 84
        base_gain = max(0.12, min(1.0, owner._hud_wave_intensity))
        mic_gain = level * (0.75 if state == "listening" else 0.20)
        gain = max(0.12, min(1.0, base_gain + mic_gain))

        for i in range(bars + 1):
            t = (i / bars) * 2.0 - 1.0
            x = cx + t * line_len
            envelope = max(0.06, 1.0 - abs(t) ** 1.6)
            movement = abs(math.sin(wave_phase * 2.9 + i * 0.31))
            tone = 0.56 + 0.44 * abs(math.sin(phase * 2.1 + i * 0.14))
            h = base * 0.64 * envelope * gain * (0.33 + movement * 0.67) * tone
            h = max(2.0, h)

            a = int(74 + 146 * envelope)
            left = QColor(128, 84, 255, a)
            right = QColor(52, 246, 226, a)
            mix = (t + 1.0) * 0.5
            r = int(left.red() + (right.red() - left.red()) * mix)
            g = int(left.green() + (right.green() - left.green()) * mix)
            b = int(left.blue() + (right.blue() - left.blue()) * mix)
            pen = QPen(QColor(r, g, b, a), 2)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(x, cy - h), QPointF(x, cy + h))

        painter.setPen(QPen(QColor(core_color.red(), core_color.green(), core_color.blue(), 130), 1))
        painter.drawLine(QPointF(cx - line_len, cy), QPointF(cx + line_len, cy))

        core_r = base * 0.42
        core_grad = QRadialGradient(QPointF(cx - core_r * 0.20, cy - core_r * 0.24), core_r * 1.12)
        core_grad.setColorAt(0.0, QColor(130, 196, 255, 230))
        core_grad.setColorAt(0.34, QColor(32, 102, 190, 240))
        core_grad.setColorAt(0.78, QColor(8, 24, 58, 245))
        core_grad.setColorAt(1.0, QColor(4, 12, 32, 250))
        painter.setPen(QPen(QColor(126, 206, 255, 205), 2))
        painter.setBrush(core_grad)
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)

        painter.setFont(QFont("Segoe UI", max(16, int(base * 0.12)), QFont.Bold))
        painter.setPen(QColor(103, 226, 255))
        painter.drawText(QRectF(cx - core_r, cy - 28, core_r * 2, 56), int(Qt.AlignCenter), APP_NAME_UPPER)