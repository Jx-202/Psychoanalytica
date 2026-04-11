import hashlib
import os
import time

class WatchdogComponent:
    def __init__(self, storage_engine):
        self.storage = storage_engine

    def verify_vault_integrity(self):
        """
        深度逻辑：比对数据库记录与磁盘文件的 Hash
        返回：(bool, list) - (是否全部健康, 损坏的文件列表)
        """
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        
        # 1. 从数据库读取所有文件的路径和预存的 Hash
        cursor.execute("SELECT id, file_path, file_hash FROM Records")
        records = cursor.fetchall()
        conn.close()

        corrupted_files = []

        for r_id, f_path, expected_hash in records:
            full_path = os.path.join(self.storage.records_dir, f_path)
            
            # 2. 检查文件物理是否存在
            if not os.path.exists(full_path):
                corrupted_files.append({"id": r_id, "reason": "MISSING"})
                continue
            
            # 3. 重新计算磁盘文件的实际 Hash
            with open(full_path, "rb") as f:
                actual_hash = hashlib.sha256(f.read()).hexdigest()
            
            # 4. 比对 Hash
            if actual_hash != expected_hash:
                corrupted_files.append({"id": r_id, "reason": "CORRUPTED"})
        
        return len(corrupted_files) == 0, corrupted_files

    def check_inactivity(self, last_action_time, timeout_seconds=900):
        """
        深度逻辑：检查用户是否长时间未操作（默认 15 分钟）
        """
        current_time = time.time()
        if current_time - last_action_time > timeout_seconds:
            return True # 应该锁定
        return False