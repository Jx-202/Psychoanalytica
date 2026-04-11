from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QRadialGradient
from PyQt6.QtCore import QTimer, Qt, QPointF
import math

class OceanView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(200)
        self.particles = []
        
        # 动画定时器 (60 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_simulation)
        self.timer.start(16)
        
        self.setMouseTracking(True)
        self.mouse_pos = QPointF(0, 0)

    def update_simulation(self):
        for p in self.particles:
            # 1. 模拟鼠标斥力（当鼠标靠近时，光点会避开）
            dx = p.pos.x() - self.mouse_pos.x()
            dy = p.pos.y() - self.mouse_pos.y()
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < 100:
                force = QPointF(dx, dy)
                force /= (dist + 1) # 距离越近力越大
                p.apply_force(force * 0.5)
            
            p.update()
        self.update() # 触发重绘

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 绘制背景
        painter.fillRect(self.rect(), QColor("#1e1e1e")) # 深色海洋背景

        for p in self.particles:
            # 计算呼吸效应
            p.phase += p.pulse_speed
            pulse = math.sin(p.phase) * 2
            
            # 创建发光渐变效果
            gradient = QRadialGradient(p.pos, p.radius + pulse)
            color = QColor("#3498db") # 临床蓝
            color.setAlpha(150)
            gradient.setColorAt(0, color)
            gradient.setColorAt(1, Qt.GlobalColor.transparent)
            
            painter.setBrush(gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(p.pos, p.radius + pulse, p.radius + pulse)

    def mouseMoveEvent(self, event):
        self.mouse_pos = event.position()