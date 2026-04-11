import jieba

class DictionaryManager:
    def __init__(self, storage_engine):
        self.storage = storage_engine
        self.blacklist = set()
        self.whitelist = set()
        self.current_client_id = None
        self.tokenizer = jieba.Tokenizer()

    def load_dict(self, client_id):
        self.current_client_id = client_id
        self.blacklist = set()
        self.whitelist = set()
        self.tokenizer = jieba.Tokenizer()

        """从数据库加载词典到内存"""
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT word, word_type FROM ClinicalDict WHERE client_id = ?", (client_id,))
        rows = cursor.fetchall()
        conn.close()

        # 将白名单注入 jieba
        for word, w_type in rows:
            if w_type == 'blacklist':
                self.blacklist.add(word)
            else:
                self.whitelist.add(word)
                self.tokenizer.add_word(word, freq=20000)
        print(f">>>已经加载关于个案{client_id}的相关词典")

    def add_to_blacklist(self, word):
        """添加黑名单（停用词）"""
        self._save_to_db(word, 'blacklist')
        self.blacklist.add(word)

    def add_to_whitelist(self, word):
        """添加白名单（专业术语）"""
        self.whitelist.add(word)
        self.tokenizer.add_word(word, freq=20000)
        self._save_to_db(word, 'whitelist')

    def _save_to_db(self, word, word_type):
        """确保词汇存入 SQLite，不仅是内存"""
        try:
            conn = self.storage._get_connection()
            # 使用 INSERT OR REPLACE 确保词条唯一
            conn.execute("INSERT OR REPLACE INTO ClinicalDict (word, word_type, client_id) VALUES (?, ?, ?)", (word, word_type, self.current_client_id))
            conn.commit()
            conn.close()
            print(f">>> 词库已更新并存入磁盘: {word} ({word_type})")
        except Exception as e:
            print(f">>> 数据库写入失败: {e}")

    def force_token_modification(self, phrase, action="merge"):
        """
        深度逻辑：提供上下文感知的词语切分微调 (Stage 2.3.3)
        """
        if not phrase or not self.current_client_id:return

        if action == "merge":
            # 1. 动态添加到 jieba 内存树，赋予极高权重保证不被切分
            self.tokenizer.add_word(phrase, freq=20000)
            self.whitelist.add(phrase)
            # 2. 从黑名单移除（如果存在）
            self.blacklist.discard(phrase)
            # 3. 持久化到数据库
            self._save_to_db(phrase, 'whitelist')
            print(f">>> [词典微调] 已合并并强化词条: {phrase}")

        elif action == "split":
            self.whitelist.discard(phrase)
            self._delete_from_db(phrase)
            self.load_dict(self.current_client_id)
            print(f">>> [词典微调] 已拆分/移除词条: {phrase}")

    def _delete_from_db(self, word):
        """从 SQLite 中彻底删除某个词条"""
        if not self.current_client_id: return
        conn = self.storage._get_connection()
        conn.execute("DELETE FROM ClinicalDict WHERE word = ? AND client_id = ?", (word, self.current_client_id))
        conn.commit()
        conn.close()
