import sys
import os
import sqlite3
import time

# 将项目根目录加入环境路径，确保模块导入正常
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication
from modules.main_windows import MainWindow
from core.security_manager import SecurityManager

# 模拟一个空的 StorageEngine，防止初始化报错
class MockStorage:
    def __init__(self, security_manager):
        self.vault_path = "./test_vault"
        self.security_manager = security_manager
        self.records_dir = os.path.join(self.vault_path, "records")
        if not os.path.exists(self.records_dir):
            os.makedirs(self.records_dir)

        # 初始化一个测试数据库，这样 DictionaryManager 才能运行
        self.db_path = os.path.join(self.vault_path, "clinic_data.db")
        conn = sqlite3.connect(self.db_path)
        # 确保表结构完整
        conn.execute("CREATE TABLE IF NOT EXISTS ClinicalDict (word TEXT, word_type TEXT, client_id TEXT, PRIMARY KEY (word, client_id))")
        conn.execute("CREATE TABLE IF NOT EXISTS Clients (id TEXT PRIMARY KEY, enc_pseudonym BLOB, created_at REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS Records (id TEXT PRIMARY KEY, client_id TEXT, enc_title BLOB, enc_linguistic_meta BLOB, file_path TEXT, file_hash TEXT, timestamp REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS Tags (name TEXT PRIMARY KEY)")
        conn.execute("CREATE TABLE IF NOT EXISTS RecordTags (record_id TEXT, tag_name TEXT)")
        conn.commit()
        conn.close()

    def save_tags(self, client_id, tags, record_id = None):
        """模拟保存标签的逻辑"""
        print(f">>> [Mock 模式] 正在为个案 {client_id} 记录标签: {tags}")

        # 在 Mock 环境下，我们只需保证不报错即可，也可以简单存入数据库
        conn = self._get_connection()
        cursor = conn.cursor()

        # 如果没传 record_id，尝试找最新的
        if not record_id:
            cursor.execute("SELECT id FROM Records WHERE client_id = ? ORDER BY timestamp DESC LIMIT 1",(client_id,))
            row = cursor.fetchone()
            if row: record_id = row[0]

        if record_id:
            # 修正：表名 RecordTags 中间不能有空格
            cursor.execute("DELETE FROM RecordTags WHERE record_id = ?", (record_id,))
            for tag in tags:
                conn.execute("INSERT OR IGNORE INTO Tags (name) VALUES (?)", (tag,))
                # 修正：这里也是 RecordTags
                conn.execute("INSERT INTO RecordTags (record_id, tag_name) VALUES (?, ?)", (record_id, tag))
            conn.commit()
            print(f">>> [MOCK] 已为记录 {record_id} 保存标签：{tags}")
        conn.close()
        
    def commit_record_transaction(self, security_manager, client_id, title, content, linguistic_meta=None):
        """
        在 Mock 环境中执行真实的保存逻辑
        """
        import uuid
        import time
        
        record_id = str(uuid.uuid4())
        file_name = f"{record_id}.enc"
        full_path = os.path.join(self.records_dir, file_name)
        
        try:
            # 1. 执行真实的加密 (使用传入的 sm)
            enc_content = security_manager.encrypt_data(content)
            
            # 2. 写入物理文件 (供搜索引擎读取)
            with open(full_path, "wb") as f:
                f.write(enc_content)
            
            # 3. 记录到数据库 (供切换个案时查询)
            conn = self._get_connection()
            enc_title = security_manager.encrypt_data(title)
            # 这里简单模拟，不处理 meta 加密
            conn.execute('''
                INSERT INTO Records (id, client_id, enc_title, file_path, timestamp) 
                VALUES (?, ?, ?, ?, ?)
            ''', (record_id, client_id, enc_title, file_name, time.time()))
            conn.commit()
            conn.close()
            
            print(f">>> [Mock 成功] 已保存加密档案至: {file_name}")
            return record_id
        except Exception as e:
            print(f">>> [Mock 失败] 保存过程出错: {e}")
            return None

    def _get_connection(self):
        """实现 DictionaryManager 所需的连接接口"""
        conn = sqlite3.connect(self.db_path)
        # 保持与真实引擎一致的 PRAGMA 设置
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

def test_ui():
    app = QApplication(sys.argv)
    
    sm = SecurityManager()
    sm.initialize_new_vault("test_pass")

    # 模拟登录成功后的状态
    mock_storage = MockStorage(sm)
    mock_key = b"mock_master_key_32_bytes_len____"
    
    print(">>> 正在启动主界面集成测试...")
    window = MainWindow(mock_storage, mock_key)
    window.show()
    
    print(">>> 提示：请在中间编辑框输入一段中文（如：来访者今天谈到了关于父亲的梦...）")
    print(">>> 观察右侧统计面板是否实时更新词频。")
    
    sys.exit(app.exec())

    # 在 MockStorage 类内部
    def save_tags(self, client_id, tags, record_id=None):
        print(f">>> [Mock] 记录标签: {tags} 到 ID: {record_id}")
        # 在模拟环境下，我们只要保证能跑通并打印即可

if __name__ == "__main__":
    test_ui()