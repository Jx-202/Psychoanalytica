import sqlite3
import os
import json
import time
from uuid import uuid4

class StorageEngine:
    def __init__(self, vault_path: str, security_manager):
        self.vault_path = vault_path
        self.security_manager = security_manager
        self.db_path = os.path.join(vault_path, "clinic_data.db")
        self.records_dir = os.path.join(vault_path, "records")
        
        # 确保存储目录存在
        if not os.path.exists(self.records_dir):
            os.makedirs(self.records_dir)

    def save_tags(self, client_id, tags, record_id = None):
        """
        深度逻辑：将标签持久化到数据库
        1. 找到该个案最近的一条记录 ID
        2. 为该记录建立标签关联
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            if not record_id:
                cursor.execute("SELECT id FROM Records WHERE client_id = ? ORDER BY timestamp DESC LIMIT 1", (client_id,))
                row = cursor.fetchone()
                if not row: return
                record_id = row[0]

            cursor.execute("DELETE FROM RecordTags WHERE record_id = ?", (record_id,))

            for tag in tags:
                tag = tag.strip()
                if not tag: continue
                # 插入总标签表（如果已存在则忽略）
                cursor.execute("INSERT OR IGNORE INTO Tags (name) VALUES (?)", (tag,))
                # 建立记录与标签的关联
                cursor.execute("INSERT INTO RecordTags (record_id, tag_name) VALUES (?, ?)", (record_id, tag))
            
            conn.commit()
            print(f">>> 标签已同步至数据库: {tags}")
        except Exception as e:
            print(f">>> 标签保存失败: {e}")
            conn.rollback()
        finally:
            conn.close()

    def _get_connection(self):
        """获取连接并强制执行 PRAGMA"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def initialize_vault(self):
        """核心初始化：一次性创建所有必要的表结构"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("ALTER TABLE Clieents ADD COLUMN category TEXT DEFAULT '未分类'")
            conn.commit()
            print(">>> 数据库补丁：已经成功为旧表添加category字段")
        except sqlite3.OperationalError:
            pass

        # 1. 存储双层密钥元数据
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS VaultMeta (
                key TEXT PRIMARY KEY,
                value BLOB
            )
        ''')
        
        # 2. 存储来访者基本信息 (存储加密后的化名)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS Clients (
                id TEXT PRIMARY KEY,
                enc_pseudonym BLOB,
                category TEXT DEFAULT '未分类',
                created_at REAL
            )
        ''')
        
        # 3. 存储会谈记录索引与 Hash (增加 file_hash 用于看门狗自检)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS Records (
                id TEXT PRIMARY KEY,
                client_id TEXT,
                enc_title BLOB,
                enc_linguistic_meta BLOB,
                file_path TEXT,
                file_hash TEXT, 
                timestamp REAL,
                FOREIGN KEY (client_id) REFERENCES Clients(id)
            )
        ''')
        
        # 4. 临床词典表 (存储白名单和黑名单词汇)
        # type: 'whitelist' (优先匹配) 或 'blacklist' (过滤掉)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ClinicalDict (
                word TEXT,
                word_type TEXT,
                client_id TEXT,
                PRIMARY KEY (word, client_id)
            )
        ''')

        # 5. 标签表 (存储所有已创建的标签)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS Tags (
                name TEXT PRIMARY KEY
            )
        ''')
        
        # 6. 记录与标签的关联表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS RecordTags (
                record_id TEXT,
                tag_name TEXT,
                FOREIGN KEY (record_id) REFERENCES Records(id),
                FOREIGN KEY (tag_name) REFERENCES Tags(name)
            )
        ''')

        marker_path = os.path.join(self.vault_path, ".clinic_vault")
        if not os.path.exists(marker_path):
            with open(marker_path, "w") as f: f.write("PSYCHO_VAULT_v1")

        conn.commit()
        conn.close()

    def save_vault_metadata(self, meta_dict):
        """将 salt, nonce, encrypted_dek 存入数据库"""
        conn = self._get_connection()
        for k, v in meta_dict.items():
            conn.execute("INSERT OR REPLACE INTO VaultMeta (key, value) VALUES (?, ?)", (k, v))
        conn.commit()
        conn.close()

    def load_vault_metadata(self):
        """读取元数据用于登录"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM VaultMeta")
        rows = cursor.fetchall()
        conn.close()
        return {row[0]: row[1] for row in rows} if rows else None
    
    def _write_intent_journal(self, action_data):
        """写入脏写日志"""
        journal_path = os.path.join(self.vault_path, ".journal")
        with open(journal_path, "w") as f:
            json.dump(action_data, f)

    def commit_record_transaction(self, security_manager, client_id, title, content, linguistic_meta=None):
        """
        深度逻辑：原子性提交事务
        """
        record_id = str(uuid4())
        file_name = f"{record_id}.enc"
        full_path = os.path.join(self.records_dir, file_name)
        
        temp_path = full_path + '.tmp' #使用临时文件

        # 记录意图
        self._write_intent_journal({"action": "save_record", "record_id": record_id, "file_path": file_name})
        
        try:
            # 1. 写入加密文件
            enc_content = security_manager.encrypt_data(content)
            # 计算 Hash (用于后续看门狗校验)
            import hashlib
            file_hash = hashlib.sha256(enc_content).hexdigest()
            
            with open(temp_path, "wb") as f:
                f.write(enc_content)
            
            os.replace(temp_path, full_path)

            # 2. 写入数据库
            enc_title = security_manager.encrypt_data(title)
            enc_meta = security_manager.encrypt_data(json.dumps(linguistic_meta or {}))
            
            conn = self._get_connection()
            conn.execute(
                "INSERT INTO Records (id, client_id, enc_title, enc_linguistic_meta, file_path, file_hash, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (record_id, client_id, enc_title, enc_meta, file_name, file_hash, time.time())
            )
            conn.commit()
            conn.close()
            
            # 3. 操作成功，删除日志
            os.remove(os.path.join(self.vault_path, ".journal"))
            return record_id
            
        except Exception as e:
            # 如果失败，清理现场
            if os.path.exists(full_path): os.remove(full_path)
            raise e
        
    def _resolve_journal_on_startup(self):
        """
        深度逻辑：启动时自检日志，处理断电引发的残余
        """
        journal_path = os.path.join(self.vault_path, ".journal")
        if os.path.exists(journal_path):
            try:
                with open(journal_path, "r") as f:
                    intent = json.load(f)
                
                # 如果发现上次存文件存到一半
                if intent["action"] == "save_record":
                    file_path = os.path.join(self.records_dir, intent["file_path"])
                    # 如果数据库里还没存入这一条，说明写入是不完整的，删除残留文件
                    conn = self._get_connection()
                    cursor = conn.cursor()
                    cursor.execute("SELECT id FROM Records WHERE id=?", (intent["record_id"],))
                    if not cursor.fetchone():
                        if os.path.exists(file_path):
                            os.remove(file_path)
                    conn.close()
                
                os.remove(journal_path) # 处理完毕，删除日志
                print(">>> 脏写日志处理完成，系统已恢复一致性。")
            except Exception as e:
                print(f">>> 日志恢复失败: {e}")

    def delete_client_data(self, client_id):
        """
        [底层加固] 彻底销毁个案数据：
        1. 物理删除磁盘上的所有加密记录文件 (.enc)
        2. 删除数据库中该个案的所有引用（标签、分词、记录、个案本身）
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            # 1. 查找该个案关联的所有加密文件路径
            cursor.execute("SELECT file_path FROM Records WHERE client_id = ?", (client_id,))
            records = cursor.fetchall()
            
            # 2. 物理删除磁盘文件
            for r in records:
                f_path = r[0]
                full_path = os.path.join(self.records_dir, f_path)
                if os.path.exists(full_path):
                    try:
                        os.remove(full_path)
                        print(f">>> 已删除: {f_path}")
                    except Exception as e:
                        print(f">>> 删除失败: {f_path}, 错误: {e}")

            # 3. 按照外键约束顺序删除数据库记录
            # A. 删除标签关联 (RecordTags)
            cursor.execute('''
                DELETE FROM RecordTags 
                WHERE record_id IN (SELECT id FROM Records WHERE client_id = ?)
            ''', (client_id,))
            
            # B. 删除会谈记录 (Records)
            cursor.execute("DELETE FROM Records WHERE client_id = ?", (client_id,))
            
            # C. 删除个案专属词典 (ClinicalDict)
            cursor.execute("DELETE FROM ClinicalDict WHERE client_id = ?", (client_id,))
            
            # D. 最后删除个案本身 (Clients)
            cursor.execute("DELETE FROM Clients WHERE id = ?", (client_id,))
            
            conn.commit()
            print(f">>> 已删除{client_id}")
            return True
            
        except Exception as e:
            conn.rollback()
            print(f">>> 删除失败，请重新安装软件或联系技术人员支持: {e}")
            return False
        finally:
            conn.close()