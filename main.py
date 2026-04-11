import sys
import os
from PyQt6.QtWidgets import QApplication, QMessageBox
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine
from core.login_gateway import LoginGateway
from modules.main_windows import MainWindow

class PsychoApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        # 初始化的路径 (实际应用中可以是用户选择的路径)
        self.vault_path = "./my_clinic_vault"
        if  not os.path.exists(self.vault_path):
            os.makedirs(self.vault_path)

        self.sm = SecurityManager()
        self.storage = StorageEngine(self.vault_path, self.sm)
        self.storage.initialize_vault()

        self.master_key = None
        self.main_station = None

    def run(self):
        """程序启动入口 - 增加了标志位判断逻辑"""
        vault_meta = self.storage.load_vault_metadata()
        
        # 即使数据库有内容（包含手册），如果没有这个标志文件，依然视为“首次运行”
        init_flag = os.path.join(self.vault_path, ".initialized")

        if not os.path.exists(init_flag):
            # 只有没有标志位时才弹出提示
            print(">>> 正在为新用户展示引导信息...")
            
            # 如果连元数据都没有，则进行物理初始化
            if not vault_meta:
                new_meta = self.sm.initialize_new_vault("admin123")
                self.storage.save_vault_metadata(new_meta)
                vault_meta = new_meta
            
            QMessageBox.information(None, "欢迎使用", 
                "系统检测到首次运行或重置。\n默认解锁密码为: admin123\n\n您可以在进入系统后修改密码。")
            
            # 创建标志位文件，防止下次启动再弹出
            with open(init_flag, "w") as f: f.write("done")

        # 正常启动登录窗口
        self.login_window = LoginGateway(self.sm, vault_meta)
        self.login_window.login_success.connect(self.on_authenticated)
        self.login_window.show()
        
        sys.exit(self.app.exec())

    def on_authenticated(self, key_token):
        """当用户通过身份验证（LoginGateway 发射信号）时触发"""
        print(">>> 身份验证通过，正在解锁临床数据库...")
        self.master_key = key_token
        
        # 5. 启动第二阶段完结版主窗口
        try:
            self.main_station = MainWindow(self.storage, self.master_key)
            self.main_station.show()
            print(f">>> 临床工作站已就绪。当前路径：{os.path.abspath(self.vault_path)}")
        except Exception as e:
            QMessageBox.critical(None, "启动错误", f"加载主界面失败: {str(e)}")
            sys.exit(1)

if __name__ == "__main__":
    from PyQt6.QtWidgets import QMessageBox
    gui_app = PsychoApp()
    gui_app.run()