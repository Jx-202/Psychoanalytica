from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLineEdit, 
                             QPushButton, QLabel, QMessageBox)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QKeyEvent, QKeySequence
import ctypes

class LoginGateway(QWidget):
    # 定义一个信号，当登录成功并解锁密钥后，通知主程序
    login_success = pyqtSignal(bytes) 


    def init_ui(self):

        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().clear()
        QApplication.clipboard().dataChanged.connect(QApplication.clipboard().clear)

        self.setWindowTitle("临床记录系统 - 安全认证")
        self.setFixedSize(400, 200)
        
        layout = QVBoxLayout()

        self.label = QLabel("请输入您的主密码以解密数据库：")
        layout.addWidget(self.label)

        # 密码输入框安全加固
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        # 禁用输入法联想（防止密码被输入法记录）

        self.password_input.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.password_input.installEventFilter(self)

        self.password_input.setInputMethodHints(Qt.InputMethodHint.ImhHiddenText | 
                                               Qt.InputMethodHint.ImhNoPredictiveText)
        layout.addWidget(self.password_input)

        self.login_button = QPushButton("解锁系统")
        self.login_button.clicked.connect(self.handle_login)
        layout.addWidget(self.login_button)

        self.setLayout(layout)

    def closeEvent(self, event):
        """关闭窗口时清理剪贴板，防止泄露"""
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().clear()
        super().closeEvent(event)

    def __init__(self, security_manager, vault_metadata):
        super().__init__()
        self.sm = security_manager
        self.meta = vault_metadata #保存元数据用于解锁
        self.attempts = 0 # 尝试次数
        self.init_ui()

    def handle_login(self):
        if self.attempts >= 3:
            QMessageBox.critical(self, "锁定", "尝试次数过多，请稍后再试")
            return

        password = self.password_input.text()
    
        # 使用传入的元数据进行解锁
        success = self.sm.unlock_vault(
            password, 
            self.meta['salt'], 
            self.meta['nonce'], 
            self.meta['encrypted_dek']
        )
    
        if success:

            try:
                from PyQt6.QtWidgets import QApplication
                QApplication.clipboard().dataChanged.disconnect(QApplication.clipboard().clear)
            except (TypeError, RuntimeError):
                pass
            # 修改信号发射：因为定义时是 pyqtSignal(bytes)，
            # 我们可以发射解密后的 DEK 或仅仅是一个占位 bytes
            self.login_success.emit(b"success") 
            self.close()
            self.deleteLater()
        else:
            self.attempts += 1
            if self.attempts >= 3:
                self.login_button.setEnabled(False)
                # 保持 5 分钟锁定 (300,000 毫秒)
                QTimer.singleShot(300000, self.reset_attempts)
                QMessageBox.warning(self, "安全警报", "连续失败3次，系统已锁定5分钟")
            else:
                self.password_input.clear()
                QMessageBox.warning(self, "错误", f"密码错误（剩余尝试次数：{3-self.attempts}）")

    def reset_attempts(self):
        """锁定时间结束，重置状态"""
        self.attempts = 0
        self.login_button.setEnabled(True)
        self.label.setText("锁定已解除，请重新输入主密码：")

    def eventFilter(self, source, event):
        """拦截粘贴快捷键事件"""
        from PyQt6.QtGui import QKeyEvent
        if (event.type() == event.Type.KeyPress and source is self.password_input):
            # 拦截 Ctrl+V 和 Shift+Insert
            if event.matches(QKeySequence.StandardKey.Paste):
                return True # 拦截，不处理
        return super().eventFilter(source, event)