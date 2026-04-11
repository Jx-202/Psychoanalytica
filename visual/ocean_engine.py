import random
import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QRadialGradient, QPen
from PyQt6.QtCore import QTimer, Qt, QPointF, pyqtSignal

class CaseNode:
    def __init__(self, client_id, name, tags=None, ttr=0.5):
        self.client_id = client_id
        self.name = name
        self.tags = set(tags) if tags else set()
        
        # 初始位置随机
        self.pos = QPointF(random.uniform(50, 150), random.uniform(50, 250))
        self.velocity = QPointF(0, 0)
        self.radius = 10 + (ttr * 10)
        self.phase = random.uniform(0, math.pi * 2)

    def apply_force(self, force):
        self.velocity += force

    def update(self, width, height):
        self.velocity *= 0.92 # 摩擦力
        self.pos += self.velocity
        # 边界约束
        if self.pos.x() < 10: self.pos.setX(10); self.velocity.setX(0)
        if self.pos.x() > width - 10: self.pos.setX(width - 10); self.velocity.setX(0)
        if self.pos.y() < 10: self.pos.setY(10); self.velocity.setY(0)
        if self.pos.y() > height - 10: self.pos.setY(height - 10); self.velocity.setY(0)

class OceanView(QWidget):
    # 定义信号：当某个个案被点击时，通知主窗口跳转
    client_clicked = pyqtSignal(str) 

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nodes = []
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.compute_physics)
        self.timer.start(30)
        self.setMouseTracking(True)

    def add_or_update_node(self, client_id, name, tags, ttr=0.5):
        """同步数据库中的个案状态"""
        for node in self.nodes:
            if node.client_id == client_id:
                node.tags = set(tags)
                node.radius = 10 + (ttr * 10)
                return
        self.nodes.append(CaseNode(client_id, name, tags, ttr))

    def compute_physics(self):
        w, h = self.width(), self.height()
        for i, n1 in enumerate(self.nodes):
            # 1. 斥力：防止节点堆在一起
            for j, n2 in enumerate(self.nodes):
                if i == j: continue
                dx = n1.pos.x() - n2.pos.x()
                dy = n1.pos.y() - n2.pos.y()
                dist = math.sqrt(dx*dx + dy*dy) + 0.1
                if dist < 100:
                    force = QPointF(dx, dy) / (dist * 0.5)
                    n1.apply_force(force * 0.2)

            # 2. 引力：拥有相同标签的节点互相吸引
            for j, n2 in enumerate(self.nodes):
                if i == j: continue
                if n1.tags & n2.tags: # 如果有交集标签
                    dx = n2.pos.x() - n1.pos.x()
                    dy = n2.pos.y() - n1.pos.y()
                    n1.apply_force(QPointF(dx, dy) * 0.005)
            
            n1.update(w, h)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#1e1e1e")) # 灰黑色背景

        # 1. 绘制连接线
        pen = QPen(QColor(52, 152, 219, 60)) # 半透明蓝色
        pen.setWidth(1)
        painter.setPen(pen)
        for i, n1 in enumerate(self.nodes):
            for n2 in self.nodes[i+1:]:
                if n1.tags & n2.tags:
                    painter.drawLine(n1.pos, n2.pos)

        # 2. 绘制节点
        for n in self.nodes:
            n.phase += 0.05
            pulse = math.sin(n.phase) * 2
            
            grad = QRadialGradient(n.pos, n.radius + pulse)
            color = QColor("#3498db") # 临床蓝
            color.setAlpha(180)
            grad.setColorAt(0, color)
            grad.setColorAt(1, Qt.GlobalColor.transparent)
            
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(n.pos, n.radius + pulse, n.radius + pulse)
            
            # 绘制化名
            painter.setPen(QColor(255, 255, 255, 150))
            painter.drawText(int(n.pos.x() + n.radius), int(n.pos.y()), n.name[:3])

    def mousePressEvent(self, event):
        """点击节点跳转逻辑"""
        for n in self.nodes:
            dx = n.pos.x() - event.position().x()
            dy = n.pos.y() - event.position().y()
            if math.sqrt(dx*dx + dy*dy) < n.radius + 5:
                self.client_clicked.emit(n.client_id)
                break