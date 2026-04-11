import os
import shutil
import time
import json
import sqlite3
import hashlib
from PyQt6.QtWidgets import QApplication
from core.security_manager import SecurityManager
from core.storage_engine import StorageEngine
from core.login_gateway import LoginGateway
from core.watchdog_component import WatchdogComponent
from core.backup_manager import BackupManager

def print_step(msg):
    print(f"\n{'='*20}\n[测试阶段] {msg}\n{'='*20}")

def run_master_test():
    # 0. 清理环境
    vault_path = "./master_test_vault"
    if os.path.exists(vault_path): shutil.rmtree(vault_path)
    os.makedirs(vault_path)

    sm = SecurityManager()
    storage = StorageEngine(vault_path)
    
    # --- 阶段 1: 初始化与标识文件 (文档 3.1) ---
    print_step("阶段 1: 仓库初始化")
    storage.initialize_vault()
    if os.path.exists(os.path.join(vault_path, ".clinic_vault")):
        print("[成功] .clinic_vault 标识文件已创建")
    
    # --- 阶段 2: 双层密钥架构 (文档 2.1 - 2.4) ---
    print_step("阶段 2: 双层密钥架构与持久化")
    password = "analyst_secret_2026"
    init_meta = sm.initialize_new_vault(password)
    storage.save_vault_metadata(init_meta)
    print("[成功] KEK/DEK 已生成并持久化到数据库")

    # --- 阶段 3: 模拟正常临床记录保存 (文档 3.2) ---
    print_step("阶段 3: 正常保存记录 (原子性测试)")
    # 模拟创建一个来访者
    conn = storage._get_connection()
    conn.execute("INSERT INTO Clients (id, enc_pseudonym, created_at) VALUES (?, ?, ?)", 
                 ("C001", b"EncryptedName", time.time()))
    conn.commit()
    conn.close()
    
    content = "来访者表现出明显的转移现象..."
    rid = storage.commit_record_transaction(sm, "C001", "周二午后会谈", content)
    print(f"[成功] 记录已通过事务提交，ID: {rid}")

    # --- 阶段 4: 脏写日志与灾难恢复 (文档 3.3, 2.4) ---
    print_step("阶段 4: 模拟系统崩溃与启动恢复")
    # 手动制造一个“幽灵文件”和“残留日志”
    ghost_id = "ghost_123"
    ghost_file = os.path.join(storage.records_dir, f"{ghost_id}.enc")
    with open(ghost_file, "w") as f: f.write("Unfinished Data")
    
    journal_path = os.path.join(vault_path, ".journal")
    with open(journal_path, "w") as f:
        json.dump({"action": "save_record", "record_id": ghost_id, "file_path": f"{ghost_id}.enc"}, f)
    
    print(">>> 模拟重启自检...")
    storage._resolve_journal_on_startup()
    if not os.path.exists(ghost_file):
        print("[成功] 脏写日志已发现不一致并删除了幽灵文件")

    # --- 阶段 5: 看门狗完整性校验 (文档 4.1) ---
    print_step("阶段 5: 完整性自检 (Hash 校验)")
    # 人为破坏刚才存入的正常文件
    real_file = os.path.join(storage.records_dir, f"{rid}.enc")
    with open(real_file, "ab") as f: f.write(b"damage")
    
    dog = WatchdogComponent(storage)
    is_ok, issues = dog.verify_vault_integrity()
    if not is_ok:
        print(f"[成功] 看门狗准确识别出受损文件: {issues[0]['id']}")

    # --- 阶段 6: 密钥轮转 (文档 2.4) ---
    print_step("阶段 6: 密钥轮转 (O(1) 修改密码)")
    new_password = "new_password_2026"
    # 注意：此时 sm 内存中已经有 DEK 才能轮转
    new_meta = sm.rotate_master_key(password, new_password, init_meta['salt'])
    storage.save_vault_metadata(new_meta)
    
    # 尝试用新密码解锁
    sm_new = SecurityManager()
    success = sm_new.unlock_vault(new_password, new_meta['salt'], new_meta['nonce'], new_meta['encrypted_dek'])
    if success:
        print("[成功] 密码已修改，数据解密依然正常")

    # --- 阶段 7: UI 锁定与剪贴板 (文档 1.1 - 1.2) ---
    print_step("阶段 7: UI 与隐私交互测试")
    print(">>> 将启动登录界面，请验证：")
    print("1. 故意输错3次观察是否锁定")
    print("2. 窗口打开时，尝试在外部复制文字，看剪贴板是否被清空")
    
    app = QApplication([])
    # 模拟此时数据库里的最新元数据
    gateway = LoginGateway(sm_new, new_meta)
    gateway.show()
    app.exec()

if __name__ == "__main__":
    run_master_test()