import random
import math
from PyQt6.QtCore import QPointF

class CaseParticle:
    def __init__(self, client_id, name, ttr=0.5):
        self.client_id = client_id
        self.name = name
        
        # 物理属性
        self.pos = QPointF(random.uniform(0, 300), random.uniform(0, 500))
        self.velocity = QPointF(random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5))
        self.acceleration = QPointF(0, 0)
        
        # 视觉属性：半径由 TTR 决定（丰富度越高，光点越饱满）
        self.radius = 5 + (ttr * 15) 
        # 呼吸效果参数
        self.phase = random.uniform(0, math.pi * 2)
        self.pulse_speed = 0.02 + (random.uniform(0, 0.03))

    def apply_force(self, force):
        self.acceleration += force

    def update(self):
        """物理迭代：位置 + 速度 + 阻尼"""
        self.velocity += self.acceleration
        # 模拟液体阻尼 (阻力)
        self.velocity *= 0.98 
        self.pos += self.velocity
        self.acceleration *= 0 # 重置加速度
        
        # 保持在边界内（轻微回弹）
        if self.pos.x() < 0 or self.pos.x() > 300: self.velocity.setX(self.velocity.x() * -1)
        if self.pos.y() < 0 or self.pos.y() > 800: self.velocity.setY(self.velocity.y() * -1)