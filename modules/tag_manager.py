class TagManager:
    """
    内存倒排索引管理器 (Stage 2.4.1)
    结构：{ "Tag_Name": [Record_ID_1, Record_ID_2, ...] }
    """
    def __init__(self, storage_engine):
        self.storage = storage_engine
        self.inverted_index = {} # 核心倒排索引

    def rebuild_index(self):
        """
        深度逻辑：从数据库全量加载标签关系到内存
        通常在系统启动或登录成功后调用一次
        """
        self.inverted_index = {}
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        
        # 查询所有的标签与记录关联
        # 结果集形式：[('梦', 'rec_001'), ('阻抗', 'rec_001'), ('梦', 'rec_002')]
        cursor.execute("SELECT tag_name, record_id FROM RecordTags")
        rows = cursor.fetchall()
        conn.close()

        for tag_name, record_id in rows:
            if tag_name not in self.inverted_index:
                self.inverted_index[tag_name] = []
            self.inverted_index[tag_name].append(record_id)
        
        print(f">>> 倒排索引构建完成：共加载 {len(self.inverted_index)} 个唯一标签")

    def get_records_by_tag(self, tag_name):
        """
        O(1) 复杂度的检索
        """
        return self.inverted_index.get(tag_name, [])

    def add_to_index(self, record_id, tags):
        """
        当用户保存新记录时，增量更新内存索引
        """
        for tag in tags:
            if tag not in self.inverted_index:
                self.inverted_index[tag] = []
            if record_id not in self.inverted_index[tag]:
                self.inverted_index[tag].append(record_id)