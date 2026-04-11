import os
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine

def test_persistence_flow():
    vault_path = "./real_test_vault"
    if not os.path.exists(vault_path): os.makedirs(vault_path)
    
    sm = SecurityManager()
    storage = StorageEngine(vault_path)
    storage.initialize_vault()
    
    # 1. 模拟第一次初始化（比如设置密码为 "safe_pass"）
    print(">>> 正在初始化保险柜元数据...")
    meta = sm.initialize_new_vault("safe_pass")
    # 把元数据存进数据库
    storage.save_vault_metadata(meta)
    
    # 2. 模拟重启：从数据库读取元数据
    print(">>> 模拟重启：从数据库读取元数据...")
    saved_meta = storage.load_vault_metadata()
    
    # 3. 使用读取到的元数据解锁
    success = sm.unlock_vault(
        "safe_pass", 
        saved_meta['salt'], 
        saved_meta['nonce'], 
        saved_meta['encrypted_dek'] # 注意这里要对应你存入时的键名
    )
    
    if success:
        print("[成功] 系统已利用持久化元数据完成解锁！")
        # 4. 测试密钥轮转
        print(">>> 正在测试修改密码...")
        new_meta = sm.rotate_master_key("safe_pass", "new_secure_pass", saved_meta['salt'])
        storage.save_vault_metadata(new_meta)
        print("[成功] 密码修改已持久化。")
    else:
        print("[失败] 持久化解锁失败。")

if __name__ == "__main__":
    test_persistence_flow()