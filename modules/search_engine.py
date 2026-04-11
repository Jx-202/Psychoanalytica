import os
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject

class SearchSignals(QObject):
    # 返回结果列表：[(client_name, record_id, snippet), ...]
    results_found = pyqtSignal(list)

class SearchWorker(QRunnable):
    def __init__(self, query, storage, security_manager):
        super().__init__()
        self.query = query
        self.storage = storage
        self.sm = security_manager
        self.signals = SearchSignals()

    def run(self):
        results = []
        # 1. 遍历所有加密记录
        record_files = [f for f in os.listdir(self.storage.records_dir) if f.endswith(".enc")]
        
        for file_name in record_files:
            file_path = os.path.join(self.storage.records_dir, file_name)
            try:
                # 2. 解密到内存缓冲区
                with open(file_path, "rb") as f:
                    encrypted_data = f.read()
                
                plaintext = self.sm.decrypt_data(encrypted_data)
                
                # 3. 执行搜索匹配
                if self.query in plaintext:

                    idx = plaintext.find(self.query)
                    start = max(0, idx-20)
                    end = min(len(plaintext), idx + len(self.query) + 20)
                    snippet = plaintext[start:end].replace("\n", "")

                    # 查询数据库，找到该文件对应的来访者化名
                    conn = self.storage._get_connection()
                    cursor = conn.cursor()
                    cursor.execute('''
                        SELECT Clients.enc_pseudonym FROM Records 
                        JOIN Clients ON Records.client_id = Clients.id 
                        WHERE Records.file_path = ?
                    ''', (file_name,))
                    row = cursor.fetchone()
                    
                    pseudonym = "未知个案"
                    if row:
                        # 解密化名
                        pseudonym = self.sm.decrypt_data(row[0])
                    
                    conn.close()
                    results.append((pseudonym, file_name, snippet))
                
                plaintext_bytes = bytearray(plaintext.encode('utf-8'))
                self.sm.secure_memory_wipe(plaintext)

                del plaintext
                del plaintext_bytes
                
            except Exception as e:
                print(f">>> 搜索记录 {file_name} 时出错: {e}")
        
        self.signals.results_found.emit(results)