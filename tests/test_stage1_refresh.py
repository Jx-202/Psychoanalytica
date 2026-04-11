import sys
from PyQt6.QtWidgets import QApplication
from core.security_manager import SecurityManager
from core.login_gateway import LoginGateway

def test_full_security_flow():
    app = QApplication(sys.argv)
    sm = SecurityManager()
    
    # 1. 模拟用户注册/初始化保险柜
    print("--- 步骤1：初始化保险柜 (设置密码为 'abc') ---")
    vault_meta = sm.initialize_new_vault("abc")
    
    # 2. 验证加密逻辑 (此时DEK已在内存)
    test_str = "临床案例：小王"
    secret_blob = sm.encrypt_data(test_str)
    print(f"数据加密成功: {secret_blob.hex()[:20]}...")

    # 3. 启动登录界面进行“防爆破”和“解密”测试
    print("\n--- 步骤2：启动登录界面测试 ---")
    print("提示：请尝试输入 3 次错误密码观察锁定，最后输入正确密码 'abc'")
    
    gateway = LoginGateway(sm, vault_meta)
    
    def on_success():
        print("\n--- 步骤3：登录成功，验证 DEK 是否正确还原 ---")
        try:
            decrypted = sm.decrypt_data(secret_blob)
            print(f"解密成功: {decrypted}")
            if decrypted == test_str:
                print(">>> 结论：双层密钥架构验证通过！")
            app.quit()
        except Exception as e:
            print(f">>> 结论：验证失败，DEK 还原有误: {e}")
            app.quit()

    gateway.login_success.connect(on_success)
    gateway.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    test_full_security_flow()