import os
import shutil
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine
from core.watchdog_component import WatchdogComponent

def test_watchdog_detection():
    vault_path = "./watchdog_test_vault"
    if os.path.exists(vault_path): shutil.rmtree(vault_path)
    os.makedirs(vault_path)

    sm = SecurityManager()
    storage = StorageEngine(vault_path)
    storage.initialize_vault()
    dog = WatchdogComponent(storage)

    # 1. 准备：存入一条正常的加密记录
    meta = sm.initialize_new_vault("pass123")
    # 模拟 client_id 为 'C001'
    conn = storage._get_connection()
    conn.execute("INSERT INTO Clients (id, enc_pseudonym, created_at) VALUES (?,?,?)", ("C001", b"xxx", 0))
    conn.commit()
    
    print(">>> 正在存入正常记录...")
    rid = storage.commit_record_transaction(sm, "C001", "测试标题", "这是正常的临床文本内容")

    # 2. 验证：第一次检查应该是健康的
    is_ok, issues = dog.verify_vault_integrity()
    print(f"首次检查结果：{'健康' if is_ok else '损坏'}")

    # 3. 破坏：手动修改磁盘上的加密文件
    print(">>> 正在人为破坏磁盘文件...")
    file_path = os.path.join(storage.records_dir, f"{rid}.enc")
    with open(file_path, "ab") as f:
        f.write(b"tampered_data") # 在文件末尾追加垃圾数据，破坏 Hash

    # 4. 检测：看门狗再次巡检
    is_ok, issues = dog.verify_vault_integrity()
    if not is_ok:
        print(f"[成功] 看门狗发现了损坏！原因: {issues[0]['reason']}")
    else:
        print("[失败] 看门狗未能发现文件已被篡改。")

if __name__ == "__main__":
    test_watchdog_detection()