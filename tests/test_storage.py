import os
import shutil
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine

def test_vault_system():
    # 1. 准备测试环境
    test_vault = "test_clinic_vault"
    if os.path.exists(test_vault):
        shutil.rmtree(test_vault)
    os.makedirs(test_vault)
    
    sm = SecurityManager()
    storage = StorageEngine(test_vault)
    storage.initialize_vault()
    
    # 2. 模拟密钥派生
    key = sm.derive_key("analyst_password_2026", b"fixed_salt_for_test")
    
    # 3. 创建一个模拟来访者 (先手动在DB插入一个ID)
    import sqlite3
    conn = sqlite3.connect(os.path.join(test_vault, "clinic_data.db"))
    conn.execute("INSERT INTO Clients (id, enc_pseudonym, created_at) VALUES (?, ?, ?)", 
                 ("client_001", b"some_encrypted_data", 12345.6))
    conn.commit()
    conn.close()
    
    # 4. 测试保存记录
    print("正在测试加密存储记录...")
    title = "第一次会谈：关于梦境的联想"
    content = "来访者描述了一个关于飞行的梦，情绪焦虑..."
    
    try:
        rid = storage.save_record(sm, key, "client_001", title, content)
        print(f"[成功] 记录已保存，ID: {rid}")
        
        # 验证文件是否存在
        record_file = os.path.join(test_vault, "records", f"{rid}.enc")
        if os.path.exists(record_file):
            print(f"[成功] 加密文件已生成在磁盘。")
            
    except Exception as e:
        print(f"[错误] 存储失败: {e}")

if __name__ == "__main__":
    test_vault_system()