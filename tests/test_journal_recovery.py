import os
import json
import shutil
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine

def test_crash_recovery():
    vault_path = "./crash_test_vault"
    if os.path.exists(vault_path): shutil.rmtree(vault_path)
    os.makedirs(vault_path)

    sm = SecurityManager()
    storage = StorageEngine(vault_path)
    storage.initialize_vault()

    # 1. 准备环境
    sm.initialize_new_vault("pass123")
    
    # 2. 【核心】模拟系统在 commit_record_transaction 中途崩溃
    # 模拟步骤：写入了文件和日志，但在写入数据库前程序“死亡”
    print(">>> 正在模拟系统崩溃...")
    fake_record_id = "ghost_id_999"
    fake_file_name = f"{fake_record_id}.enc"
    full_path = os.path.join(storage.records_dir, fake_file_name)
    
    # 写入一个幽灵文件
    with open(full_path, "wb") as f:
        f.write(b"some_encrypted_content")
        
    # 写入对应的脏写日志
    journal_data = {
        "action": "save_record",
        "record_id": fake_record_id,
        "file_path": fake_file_name
    }
    with open(os.path.join(vault_path, ".journal"), "w") as f:
        json.dump(journal_data, f)
    
    print(f">>> 此时：幽灵文件存在，日志存在，但数据库中没有记录。")

    # 3. 模拟重启：创建新的存储引擎实例并运行恢复
    print(">>> 模拟系统重启，执行 _resolve_journal_on_startup...")
    new_storage = StorageEngine(vault_path)
    new_storage._resolve_journal_on_startup()

    # 4. 验证结果：幽灵文件应该被自动删除
    if not os.path.exists(full_path):
        print("[成功] 系统已自动清理了不一致的幽灵文件！")
    else:
        print("[失败] 幽灵文件依然存在，恢复逻辑失效。")

if __name__ == "__main__":
    test_crash_recovery()