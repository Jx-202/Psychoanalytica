from PyQt6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QTextEdit, QListWidget, QLabel, QMenu, QSpinBox, QPushButton, QToolBar, QListWidgetItem, QLineEdit, QMessageBox
from PyQt6.QtCore import QThreadPool, Qt
from PyQt6.QtGui import QColor
from modules.analysis_worker import AnalysisWorker
from core.dictionary_manager import DictionaryManager
from modules.search_engine import SearchWorker
from modules.editor_component import ClinicalEditor
import time
import os

class MainWindow(QMainWindow):
    def __init__(self, storage_engine, master_key):
        super().__init__()
        self.storage = storage_engine
        self.key = master_key
        self.threadpool = QThreadPool() # 全局线程池

        from modules.tag_manager import TagManager
        self.tag_manager = TagManager(self.storage)
        self.tag_manager.rebuild_index()

        self.dict_manager = DictionaryManager(self.storage)
        self.analysis_cache = {}

        self.setWindowTitle("精神分析档案管理系统 - PsychoAnalytica")
        self.resize(1200, 800)
        
        self.init_ui()
        self.refresh_client_list()

    def _run_analysis_task(self):
        """启动后台线程的私有函数"""
        text = self.editor.toPlainText()
        if len(text) < 5: return

        # 如果有正在运行的任务，我们要通知它停止（这一步配合下一步的 Worker 修改）
        if hasattr(self, 'current_worker'):
            self.current_worker.cancel()

        worker = AnalysisWorker(text, self.dict_manager.blacklist, self.dict_manager.tokenizer, prev_block_cache = self.analysis_cache)
        worker.signals.finished.connect(self.update_stats)
        
        self.current_worker = worker # 记录当前活跃的 worker
        self.threadpool.start(worker)

    def init_ui(self):
        # 1. 创建中心挂件和主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 2. --- 集成工具栏逻辑 ---
        toolbar = self.addToolBar("工具栏")
        
        # 字体大小调节
        toolbar.addWidget(QLabel(" 字体大小: "))
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(10, 50)
        self.font_size_spin.setValue(14)
        self.font_size_spin.setFixedWidth(90)
        self.font_size_spin.valueChanged.connect(self.change_font_size)
        toolbar.addWidget(self.font_size_spin)

        spacer = QWidget()
        spacer.setFixedWidth(0)
        toolbar.addWidget(spacer)

        toolbar.addSeparator()

        #工具栏中添加引言按钮
        toolbar.addSeparator()
        
        self.quote_visible = True # 记录引言显示状态
        self.quote_toggle_btn = QPushButton("引言开启")
        self.quote_toggle_btn.setFixedWidth(80)
        self.quote_toggle_btn.setCheckable(True) # 设为可切换状态
        self.quote_toggle_btn.setChecked(True)
        self.quote_toggle_btn.clicked.connect(self.toggle_quote)
        toolbar.addWidget(self.quote_toggle_btn)

        # 主题切换按钮
        self.is_dark_mode = False
        self.theme_btn = QPushButton("切换到暗色模式")
        self.theme_btn.clicked.connect(self.toggle_theme)
        toolbar.addWidget(self.theme_btn)

        self.pw_btn = QPushButton("修改密码")
        self.pw_btn.clicked.connect(self.show_change_password_dialog)
        toolbar.addWidget(self.pw_btn)

        #添加微信聊天记录自动清洗功能
        toolbar.addSeparator()
        self.convert_tool_btn = QPushButton("微信聊天记录清洗")
        self.convert_tool_btn.clicked.connect(self.open_chat_converter)
        toolbar.addWidget(self.convert_tool_btn)

        # 3. 左侧边栏：来访者与标签
        #初始化标签管理器
        sidebar_layout = QVBoxLayout()
        
        # 增加标题和“新增”按钮
        sidebar_header = QHBoxLayout()
        sidebar_header.addWidget(QLabel("来访者列表"))
        self.add_client_btn = QPushButton("+")
        self.add_client_btn.setFixedWidth(30)
        self.add_client_btn.clicked.connect(self.show_add_client_dialog)
        sidebar_header.addWidget(self.add_client_btn)
        sidebar_layout.addLayout(sidebar_header)

        #全局安全搜索框 ---
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索 (Enter)...")
        self.search_input.setStyleSheet("""
            QLineEdit {
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background: rgba(255, 255, 255, 0.1);
            }
        """)
        # 监听回车键触发搜索
        self.search_input.returnPressed.connect(self.execute_secure_search)
        sidebar_layout.addWidget(self.search_input)

        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(200)

        # 绑定双击事件：双击切换个案
        self.sidebar.itemClicked.connect(self.on_client_selected) 
        sidebar_layout.addWidget(self.sidebar)

        self.sidebar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.sidebar.customContextMenuRequested.connect(self.show_sidebar_menu)
        
        main_layout.addLayout(sidebar_layout)
        
        # 4. 中间：Markdown 编辑区
        editor_layout = QVBoxLayout()
        self.editor = ClinicalEditor()
        self.editor.setPlaceholderText("在此输入临床记录...")
        
        # --- 拉康引言悬浮标签 ---
        self.quote_label = QLabel(self.editor.viewport()) # 将 parent 设为 editor，使其浮动在上面
        self.quote_label.setText(
            "“必须得说，作为精神分析师，除非你们自我鞭策一番，否则你们完全没有义务去时刻铭记：\n"
            "世界并非如每个人所想的那样，交织在你们所自认为熟知的机制之中的”\n"
            "\n"

            "————LACAN J. Le séminaire, livre III: Les psychoses[M].\n"
            "MILLER J-A, texte établi par. Paris: Seuil, 1981: 085"
        )

        self.quote_label.setWordWrap(True)
        self.quote_label.setFixedWidth(550)
        self.quote_label.setAlignment(Qt.AlignmentFlag.AlignRight)

        # 设置样式：浅灰色 (#bdc3c7)，半透明，字号小
        self.quote_label.setStyleSheet("""
            color: rgba(150, 150, 150, 100); 
            background-color: transparent;
            font-size: 13px;
            font-style: normal;
        """)
        self.quote_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.quote_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) # 允许鼠标点击穿透

        # 启动高亮
        from modules.clinical_highlighter import ClinicalHighlighter
        self.highlighter = ClinicalHighlighter(self.editor.document())

        self.editor.textChanged.connect(self.request_analysis) 
        self.editor.textChanged.connect(self.editor.update_anchors)

        # 1. 监听垂直滚动
        self.editor.verticalScrollBar().valueChanged.connect(self._reposition_quote)
        # 2. 监听水平滚动
        self.editor.horizontalScrollBar().valueChanged.connect(self._reposition_quote)
        # 3. 监听文字变化导致的布局伸缩（防止文字变多导致引言被顶走）
        self.editor.textChanged.connect(self._reposition_quote)

        tag_layout = QHBoxLayout()
        tag_layout.addWidget(QLabel("标签:"))
        self.tag_input = QLineEdit()
        self.tag_input.setPlaceholderText("输入标签并按Enter确认")
        self.tag_input.returnPressed.connect(self.add_tag_event)
        tag_layout.addWidget(self.tag_input)

        # ---日期修改器 ---
        tag_layout.addWidget(QLabel(" 记录日期:"))
        from PyQt6.QtWidgets import QDateEdit
        from PyQt6.QtCore import QDate
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate())
        tag_layout.addWidget(self.date_input, stretch=1)
        # ----------------------

        editor_layout.addLayout(tag_layout)

        editor_layout.addWidget(self.editor)
        main_layout.addLayout(editor_layout, stretch=4)

        # 5. 右侧：实时统计面板 (QVBoxLayout)
        stats_layout = QVBoxLayout()
        self.stats_label = QLabel("语言指标\nTTR: 0.0000\n总词数: 0")
        self.stats_label.setStyleSheet("font-weight: bold; color: #2980b9; padding: 10px;")
        stats_layout.addWidget(self.stats_label)

        self.stats_panel = QListWidget()
        # ... 原有的 stats_panel 配置 ...
        stats_layout.addWidget(self.stats_panel)
        main_layout.addLayout(stats_layout)

        # 6. 注册所有右键菜单
        self.stats_panel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.stats_panel.customContextMenuRequested.connect(self.show_stats_menu)

        self.editor.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.editor.customContextMenuRequested.connect(self.show_editor_menu)

        from PyQt6.QtCore import QTimer
        QTimer.singleShot(100, self._reposition_quote)

        # --- 分析防抖计时器 ---
        self.analysis_timer = QTimer()
        self.analysis_timer.setSingleShot(True) # 只触发一次
        self.analysis_timer.timeout.connect(self._run_analysis_task)

    def request_analysis(self):
        """每当文字改变的时候，重置计时器，等待计时器耗尽以启动线程"""
        self.analysis_timer.stop()
        self.analysis_timer.start(500)

    def update_stats(self, result):
        counts = result.get("word_counts",{})
        stats = result.get("stats", {"ttr":0, "total_tokens":0})

        # 更新看板
        self.stats_label.setText(
            f"语言指标\n"
            f"TTR: {stats['ttr']:.4f}\n"
            f"有效总词数: {stats['total_tokens']}\n"
            f"对话轮数: S1({stats.get('s1_frequency', 0)})/S2({stats.get('s2_frequency', 0)})"
        )
        
        # 更新列表
        self.stats_panel.clear()
        for word, freq in list(counts.items())[:30]:
            self.stats_panel.addItem(f"{word}: {freq}")

        if "cache" in result:
            self.analysis_cache = result["cache"]

    # --- 字体缩放逻辑 ---
    def change_font_size(self, size):
        """动态修改编辑器字体大小"""
        font = self.editor.font()
        font.setPointSize(size)
        self.editor.setFont(font)
        print(f">>> 字体大小已调整为: {size}")

    # --- 主题切换逻辑 ---
    def toggle_theme(self):
        """切换明/暗主题"""
        if not hasattr(self, 'is_dark_mode'): self.is_dark_mode = False
        
        self.is_dark_mode = not self.is_dark_mode
        if self.is_dark_mode:
            self.apply_dark_theme()
            self.theme_btn.setText("切换到明亮模式")
            # --- 联动高亮器 ---
            self.highlighter.set_theme(is_dark=True)
        else:
            self.apply_light_theme()
            self.theme_btn.setText("切换到暗色模式")
            # --- 联动高亮器 ---
            self.highlighter.set_theme(is_dark=False)

    def apply_light_theme(self):
        self.setStyleSheet("") # 恢复默认
        self.editor.setStyleSheet("QTextEdit { background-color: #ffffff; color: #000000; }")
        print(">>> 已切换至明亮模式")

    def apply_dark_theme(self):
        dark_qss = """
            QMainWindow, QWidget { background-color: #1e1e1e; color: #d4d4d4; }
            QTextEdit { background-color: #1e1e1e; color: #d4d4d4; border: 1px solid #333; }
            QListWidget { background-color: #252526; color: #cccccc; border: none; }
            QToolBar { background-color: #333333; border: none; color: white; }
            QPushButton { background-color: #3c3c3c; color: white; border: 1px solid #555; padding: 5px; }
            QSpinBox { background-color: #3c3c3c; color: white; border: 1px solid #555; }
            QLabel { color: #d4d4d4; }
        """
        self.setStyleSheet(dark_qss)
        self.editor.setStyleSheet("QTextEdit { background-color: #1e1e1e; color: #d4d4d4; }")
        print(">>> 已切换至暗色模式")

    def show_stats_menu(self, pos):
        """
        弹出右键菜单，支持将词汇加入黑名单或白名单
        """
        # --- 强制打印：只要右键点击了，终端就必须有这一行 ---
        print(f">>> 检测到右键点击，相对位置: {pos}")

        # 1. 尝试获取点击位置的 Item
        item = self.stats_panel.itemAt(pos)
        
        # 2. 增强逻辑：如果点偏了，尝试获取当前选中的项
        if not item:
            item = self.stats_panel.currentItem()
            print(">>> 未点准词条，尝试获取当前选中项")

        if not item:
            print(">>> 依然没有选中任何词条，放弃弹出菜单")
            return

        # 3. 提取词语
        try:
            full_text = item.text()
            word = full_text.split(":")[0].strip()
            print(f">>> 目标词语: {word}")
        except Exception as e:
            print(f">>> 提取词语失败: {e}")
            return

        # 4. 创建菜单并显示
        menu = QMenu(self) 
        action_blacklist = menu.addAction(f"屏蔽词汇: {word}")
        action_split = menu.addAction(f"拆分/移除此词汇：{word}")
        
        # 5. 坐标映射：确保菜单弹在鼠标位置
        # 使用 stats_panel 的 mapToGlobal 将局部坐标转为屏幕全局坐标
        global_pos = self.stats_panel.mapToGlobal(pos)
        action = menu.exec(self.stats_panel.viewport().mapToGlobal(pos))
        
        # 6. 处理点击
        if action == action_blacklist:
            print(f">>> [执行] 屏蔽: {word}")
            self.dict_manager.add_to_blacklist(word)
            self.request_analysis() 
            self.analysis_cache = {}
            self._run_analysis_task()

        elif action == action_split:
            self.dict_manager.force_token_modification(word, action="split")
            self.request_analysis()
            self.analysis_cache = {}
            self._run_analysis_task()

    def show_editor_menu(self, pos):
        """
        在编辑器中右键点击，将选中的文字直接设为专业术语
        """
        cursor = self.editor.textCursor()
        selected_text = cursor.selectedText().strip()
        
        # 获取编辑器原有的菜单（保留 Undo/Copy 等功能）
        menu = self.editor.createStandardContextMenu()
        
        if selected_text:
            menu.addSeparator()
            action_define = menu.addAction(f"强制合并分词词汇: «{selected_text}»")
            # 弹出菜单并获取点击结果
            action = menu.exec(self.editor.mapToGlobal(pos))
            
            if action == action_define:
                self.dict_manager.force_token_modification(selected_text, action="merge")
                self.analysis_cache = {}
                self._run_analysis_task()
        else:
            menu.exec(self.editor.mapToGlobal(pos))

    def show_add_client_dialog(self):

        # 1. 动态搜集已有的分类名
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT category FROM Clients")
        existing_cats = [row[0] for row in cursor.fetchall()]
        conn.close()

        """弹出对话框并保存新个案到数据库"""
        from modules.client_dialog import ClientDialog
        dialog = ClientDialog(self, existing_categories=existing_cats)

        if dialog.exec():
            new_name = dialog.result_name
            new_cat = dialog.result_category
            # 生成唯一的 Client ID
            client_id = f"CLNT_{int(time.time())}"
            
            # 核心逻辑：加密化名并存入数据库 (使用第一阶段的加密方法)
            # 注意：我们需要确保 MainWindow 能访问到 SecurityManager 实例
            enc_name = self.storage.security_manager.encrypt_data(new_name)
            
            conn = self.storage._get_connection()
            conn.execute("INSERT INTO Clients (id, enc_pseudonym, category, created_at) VALUES (?, ?, ?, ?)",
                         (client_id, enc_name, new_cat, time.time()))
            conn.commit()
            conn.close()
            
            self.refresh_client_list()

            # 在侧边栏寻找刚才新建的那个人名
            for i in range(self.sidebar.count()):
                item = self.sidebar.item(i)
                if item.text() == new_name:
                    # 选中该行并模拟点击
                    self.sidebar.setCurrentItem(item)
                    self.on_client_selected(item)
                    break

    def refresh_client_list(self):
        """解密并刷新左侧列表"""
        self.sidebar.clear()
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, enc_pseudonym, category FROM Clients ORDER BY category")
        rows = cursor.fetchall()
        current_category = None
        conn.close()

        for c_id, enc_name, cat in rows:
            # 解密化名以供显示
            if cat != current_category:
                current_category = cat
                # 插入一个醒目的分类标题行
                cat_item = QListWidgetItem(f"file:{current_category}")
                cat_item.setData(Qt.ItemDataRole.UserRole, "CATEGORY_HEADER")
                # 并在 ToolTipRole 里存下真实的分类名称
                cat_item.setData(Qt.ItemDataRole.ToolTipRole, current_category)
                # ------------------------------------------
                
                # 让标题行可以被右键选中，但保持视觉上的标题感
                cat_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                cat_item.setBackground(QColor("#ecf0f1"))
                self.sidebar.addItem(cat_item)

            try:
                real_name = self.storage.security_manager.decrypt_data(enc_name)
                # 列表项显示
                item = QListWidgetItem(f"  └ {real_name}") # 增加缩进增加层次感
                item.setData(Qt.ItemDataRole.UserRole, c_id)
                self.sidebar.addItem(item)
            except:
                self.sidebar.addItem(f"  └ 未知个案 ({c_id[:6]})")

        # 添加一个不可点击的分割线
        separator = QListWidgetItem("--- 标签索引 ---")
        separator.setFlags(separator.flags() & ~Qt.ItemFlag.ItemIsEnabled) # 禁用该项，使其变灰且不可选
        self.sidebar.addItem(separator)

        # 从倒排索引中提取所有已存在的标签名
        all_tags = sorted(self.tag_manager.inverted_index.keys())
        
        for tag_name in all_tags:
            item = QListWidgetItem(f"🏷️ {tag_name}")
            #设置一个特殊的标识符，告诉 on_client_selected 这是标签而非个案
            item.setData(Qt.ItemDataRole.UserRole, "TAG_FILTER") 
            item.setData(Qt.ItemDataRole.ToolTipRole, tag_name) # 将标签名存在 ToolTipRole 里
            self.sidebar.addItem(item)
            
    def on_client_selected(self, item):
        """
        切换个案时的核心逻辑：修复内存销毁导致的崩溃
        """
        # 1. 立即提取所有需要的数据，存入本地变量
        # 提取后，即便 item 所在的侧边栏被 clear()，这些变量依然安全
        data_type = item.data(Qt.ItemDataRole.UserRole)
        target_name = item.text()
        self.analysis_cache = {}
        
        if data_type != "TAG_FILTER":
            self.tag_input.clear()
            self.tag_input.setPlaceholderText("输入新标签并且回车确定")

        # 2. 处理标签过滤逻辑
        elif data_type == "TAG_FILTER":

            tag_name = item.data(Qt.ItemDataRole.ToolTipRole)
            record_ids = self.tag_manager.get_records_by_tag(tag_name)
            
            if not record_ids:
                return

            # 创建一个弹出菜单展示该标签下的所有记录
            menu = QMenu(self)
            menu.addSection(f"标记为 [{tag_name}] 的临床记录")
            
            conn = self.storage._get_connection()
            cursor = conn.cursor()
            
            seen_clients = set()
            for rid in record_ids:
                # 查询每条记录对应的个案化名和时间
                cursor.execute('''
                    SELECT Clients.id, Clients.enc_pseudonym, Records.timestamp FROM Records 
                    JOIN Clients ON Records.client_id = Clients.id 
                    WHERE Records.id = ?
                ''', (rid,))
                row = cursor.fetchone()
                if row:
                    real_id, enc_name, time_stamp = row
                    if real_id in seen_clients: continue
                    seen_clients.add(real_id)
                    p_name = self.storage.security_manager.decrypt_data(enc_name)
                    r_time = time.strftime('%Y-%m-%d', time.localtime(time_stamp))
                    # 添加菜单项，点击后可以跳转（此处可扩展跳转逻辑）
            
                    action = menu.addAction(f"跳转：{p_name} ({r_time})")
                    # 使用 lambda 闭包捕获 c_id 和 rid
                    action.triggered.connect(lambda checked, cid = real_id: self.load_specific_client(cid))

            conn.close()
            # 在鼠标位置弹出
            menu.exec(self.sidebar.mapToGlobal(self.sidebar.visualItemRect(item).bottomRight()))
            return

        target_client_id = data_type # 在你的代码中，Client ID 存放在 UserRole 里

        # 3. 避免重复点击同一个个案
        if hasattr(self, 'current_client_id') and self.current_client_id == target_client_id:
            return

        # 4. 【核心点】保存当前正在编辑的个案内容
        # 注意：此函数会触发侧边栏刷新并销毁原始 item 对象
        self.auto_save_current_record()

        # 5. 切换上下文（不再使用 item）
        self.dict_manager.load_dict(target_client_id)
        self.current_client_id = target_client_id
        self.analysis_cache = {}

        print(f">>> 切换至: {target_name}")

        # 6. 从数据库加载新个案的标签
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tag_name FROM RecordTags 
            JOIN Records ON RecordTags.record_id = Records.id 
            WHERE Records.client_id = ? 
            ORDER BY Records.timestamp DESC
        ''', (target_client_id,))
        tags = [row[0] for row in cursor.fetchall()]
        # 如果是空列表，join 后就是空字符串，实现自动清空
        self.tag_input.setText(", ".join(set(tags))) 

        # 7. 加载正文内容
        cursor.execute(
            "SELECT file_path FROM Records WHERE client_id = ? ORDER BY timestamp DESC LIMIT 1", 
            (target_client_id,)
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            file_path = os.path.join(self.storage.records_dir, row[0])
            try:
                with open(file_path, "rb") as f:
                    enc_data = f.read()
                content = self.storage.security_manager.decrypt_data(enc_data)
                self.editor.setPlainText(content)
            except:
                self.editor.setPlainText("无法解密旧记录。")
        else:
            self.editor.setPlainText(f"# {target_name} 的新记录\n\n在此开始会谈记录...")
        
        self.request_analysis()

    def auto_save_current_record(self):
        """
        深度逻辑：将当前编辑器的内容自动加密保存到数据库
        """
        # 如果当前没有选中任何个案，或者编辑器是空的，则不保存
        if not hasattr(self, 'current_client_id') or not self.current_client_id:
            return
            
        content = self.editor.toPlainText()
        if not content.strip():
            return

        print(f">>> 正在自动保存个案 [{self.current_client_id}] 的记录...")
        
        # 构造一个简单的标题（取前10个字或当前时间）
        title = content.split('\n')[0][:15] if content else "未命名会谈"
        
        tag_str = self.tag_input.text()
        raw_tags = tag_str.replace(",","，").split(",")
        tags = sorted(list(set([t.strip() for t in raw_tags if t.strip()])))
        self.storage.save_tags(self.current_client_id, tags)

        try:
            #先存正文记录，并接收返回的 record_id
            record_id = self.storage.commit_record_transaction(
                security_manager=self.storage.security_manager,
                client_id=self.current_client_id,
                title=content.split('\n')[0][:15],
                content=content,
                linguistic_meta={"last_edit": time.time()}
            )
            
            # 拿着刚生成的 record_id 去存标签
            if record_id:
                self.storage.save_tags(self.current_client_id, tags, record_id=record_id)

            # 4. 刷新索引和侧边栏
            self.tag_manager.rebuild_index()
            self.refresh_client_list()

        except Exception as e:
            print(f">>> 自动保存失败: {e}")

    def _reposition_quote(self):
        """精准定位引言函数"""
        if hasattr(self, 'quote_label'):
            # 留出 20 像素的间距
            margin_right = 20
            margin_bottom = 20
            
            # 使用 viewport 的真实可见宽度和高度进行计算
            # 这能保证无论是否全屏，计算的都是当前“看得到”的区域
            view_w = self.editor.viewport().width()
            view_h = self.editor.viewport().height()
            
            x = view_w - self.quote_label.width() - margin_right
            y = view_h - self.quote_label.height() - margin_bottom
            
            # 强制定位，并使用 max 函数防止计算出负数导致消失
            self.quote_label.move(max(0, int(x)), max(0, int(y)))
            # 关键：确保它永远处于最上层
            self.quote_label.raise_()

    def resizeEvent(self, event):
        """每当窗口缩放，同步调用定位函数"""
        super().resizeEvent(event)
        self._reposition_quote()

    def execute_secure_search(self):
        """执行后台加密搜索任务"""
        query = self.search_input.text().strip()
        if not query:
            return

        print(f">>> 启动全局安全搜索: {query}")
        
        # 禁用输入框防止二次触发
        self.search_input.setEnabled(False)
        self.search_input.setPlaceholderText("正在深度检索加密档案...")

        # 创建并启动 SearchWorker
        worker = SearchWorker(query, self.storage, self.storage.security_manager)
        worker.signals.results_found.connect(self.display_search_results)
        self.threadpool.start(worker)

    def display_search_results(self, results):
        """展示搜索结果列表"""
        self.search_input.setEnabled(True)
        self.search_input.setPlaceholderText("搜索 (回车开始)...")

        if not results:
            QMessageBox.information(self, "搜索结果", "未在所有加密记录中找到相关内容。")
            return

        # 创建一个简单的结果选择菜单
        menu = QMenu(self)
        menu.addSection(f"找到 {len(results)} 条匹配记录")
        
        for pseudonym, file_name, snippet in results:
            # snippet 是我们在 SearchWorker 中提取的上下文
            display_text = f"{pseudonym} \n 内容：{snippet}"
            action = menu.addAction(display_text)
            action.setData(file_name)
            # 这里可以进一步绑定：点击后直接跳转到该记录 (TODO)
            
        menu.exec(self.search_input.mapToGlobal(self.search_input.rect().bottomLeft()))

    def load_specific_client(self, client_id):
        """
        深度逻辑：根据 ID 强制切换左侧边栏选中项并加载
        """
        found = False
        for i in range(self.sidebar.count()):
            item = self.sidebar.item(i)
            # 匹配我们在 refresh_client_list 中存入 UserRole 的 ID
            if item.data(Qt.ItemDataRole.UserRole) == client_id:
                # 选中这一行
                self.sidebar.setCurrentItem(item)
                # 直接调用你那 97 行的 on_client_selected 逻辑进行加载
                # 此时由于 item 是存在的，逻辑会顺畅执行
                self.on_client_selected(item)
                found = True
                break
        if not found:
            print(f">>> 跳转失败：在侧边栏中未找到 ID {client_id}")

    def show_change_password_dialog(self):
        from PyQt6.QtWidgets import QInputDialog
        new_pw, ok = QInputDialog.getText(self, "修改主密码", "请输入新密码:", QLineEdit.EchoMode.Password)
        if ok and new_pw:
            # 1. 获取旧盐值（从数据库读取，简化处理可存为实例变量）
            meta = self.storage.load_vault_metadata()
            # 2. 执行 O(1) 密钥轮转
            new_meta = self.storage.security_manager.rotate_master_key("admin123", new_pw, meta['salt'])
            # 3. 持久化新元数据
            self.storage.save_vault_metadata(new_meta)
            QMessageBox.information(self, "成功", "主密码已更新，下次登录生效。")

    def toggle_quote(self):
        """切换引言的显示与隐藏"""
        self.quote_visible = not self.quote_visible
        if self.quote_visible:
            self.quote_label.show()
            self.quote_toggle_btn.setText("引言开启")
            # 重新计算一次位置，防止显示后位置错乱
            self._reposition_quote()
        else:
            self.quote_label.hide()
            self.quote_toggle_btn.setText("引言关闭")

    def add_tag_event(self):
        """
        [逻辑重构] 响应 Enter 键：独立保存单个标签
        """
        if not hasattr(self, 'current_client_id') or not self.current_client_id:
            QMessageBox.warning(self, "提醒", "请先选择一个来访者档案再添加标签。")
            return

        tag_text = self.tag_input.text().strip()
        if not tag_text:
            return

        # 1. 提取当前已有的标签（从侧边栏或数据库，为了简单直接从数据库追加）
        print(f">>> 正在为个案添加新标签: {tag_text}")
        
        # 2. 调用 storage 的方法。注意：这里我们传入一个只包含一个新词的列表
        # 但我们需要告诉 storage：这是“追加”而不是“覆盖”
        # 为了保险，我们先获取该记录的所有旧标签，合并后再存
        conn = self.storage._get_connection()
        cursor = conn.cursor()
        
        # 找到最新记录 ID
        cursor.execute("SELECT id FROM Records WHERE client_id = ? ORDER BY timestamp DESC LIMIT 1", (self.current_client_id,))
        row = cursor.fetchone()
        if row:
            record_id = row[0]
            # 执行存入逻辑
            self.storage.save_tags(self.current_client_id, [tag_text], record_id=record_id)
            
            # 3. 核心刷新：同步内存索引和侧边栏
            self.tag_manager.rebuild_index()
            self.refresh_client_list()
            
            # 4. 清空输入框，等待下一个标签输入
            self.tag_input.clear()
            self.statusBar().showMessage(f"标签 '{tag_text}' 已添加", 3000)
        else:
            QMessageBox.information(self, "提示", "请先在编辑器输入内容并切换保存后，再添加标签。")
        
        conn.close()

    def show_sidebar_menu(self, pos):
        """左侧边栏右键菜单：支持删除档案和删除标签分类"""
        item = self.sidebar.itemAt(pos)
        if not item: return

        data_type = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)

        if data_type == "CATEGORY_HEADER":
            category_name = item.data(Qt.ItemDataRole.ToolTipRole)
            
            rename_cat_action = menu.addAction(f"重命名文件夹：{category_name}")
            delete_cat_action = menu.addAction(f"删除整个文件夹")
            
            action = menu.exec(self.sidebar.mapToGlobal(pos))
            
            if action == rename_cat_action:
                self._execute_category_rename(category_name)
            elif action == delete_cat_action:
                self._execute_category_deletion(category_name)
            return # 处理完直接返回

        # 情况 B：点中的是标签索引
        elif data_type == "TAG_FILTER":
            tag_name = item.data(Qt.ItemDataRole.ToolTipRole)
            del_action = menu.addAction(f"删除标签：{tag_name}")
            
            action = menu.exec(self.sidebar.mapToGlobal(pos))
            if action == del_action:
                reply = QMessageBox.question(self, '确认删除', 
                    f"这将移除所有档案中关于 '{tag_name}' 的标记，确定吗？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                
                if reply == QMessageBox.StandardButton.Yes:
                    self._execute_tag_deletion(tag_name)

        # 情况 C：点中的是普通的来访者档案
        else:
            client_id = data_type
            del_client_action = menu.addAction(f"删除档案：{item.text()}")
            
            rename_action = menu.addAction(f"重命名：{item.text()}")
            action = menu.exec(self.sidebar.mapToGlobal(pos))

            if action == rename_action:
                self._execute_client_rename(client_id, item.text())

            elif action == del_client_action:
                reply = QMessageBox.question(self, '确认删除', 
                    f"将删除 [{item.text()}] 的所有记录且不可恢复，确定吗？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                
                if reply == QMessageBox.StandardButton.Yes:
                    self._execute_client_deletion(client_id)

    def _execute_tag_deletion(self, tag_name):
        """执行标签删除逻辑"""
        conn = self.storage._get_connection()
        try:
            conn.execute("DELETE FROM RecordTags WHERE tag_name = ?", (tag_name,))
            conn.execute("DELETE FROM Tags WHERE name = ?", (tag_name,))
            conn.commit()
            self.tag_manager.rebuild_index()
            self.refresh_client_list()
            self.statusBar().showMessage(f"标签 '{tag_name}' 已删除", 3000)
        finally:
            conn.close()

    def _execute_client_deletion(self, client_id):
        """执行个案销毁逻辑"""
        # 这里调用我们之前讨论的物理删除逻辑
        if self.storage.delete_client_data(client_id):
            self.current_client_id = None
            self.editor.clear()
            self.refresh_client_list()
            QMessageBox.information(self, "成功", "已删除。")

    def open_chat_converter(self):
        """弹出微信转换器，并在导入时自动建立新档案"""
        from modules.chat_converter import ChatConverterDialog
        dialog = ChatConverterDialog(self)
        
        if dialog.exec():
            converted_text = dialog.result_text
            if not converted_text: return

            # --- 核心改进：导入时触发新建档案逻辑 ---
            from PyQt6.QtWidgets import QInputDialog
            new_name, ok = QInputDialog.getText(
                self, "新建导入档案", 
                "清洗完成！请输入此对话记录的新档案名:",
                QLineEdit.EchoMode.Normal, "新导入个案"
            )

            if ok and new_name:
                # 1. 执行新建个案逻辑
                client_id = f"CLNT_{int(time.time())}"
                enc_name = self.storage.security_manager.encrypt_data(new_name)
                
                conn = self.storage._get_connection()
                conn.execute("INSERT INTO Clients (id, enc_pseudonym, created_at) VALUES (?, ?, ?)",
                             (client_id, enc_name, time.time()))
                conn.commit()
                conn.close()
                
                # 2. 刷新列表并跳转
                self.refresh_client_list()
                
                # 3. 自动选中并加载内容
                self.load_specific_client(client_id)
                self.editor.setPlainText(converted_text)
                
                # 4. 立即触发一次保存，确保导入的内容落地
                self.auto_save_current_record()
                QMessageBox.information(self, "成功", f"已为 '{new_name}' 建立档案并导入记录。")

    def _execute_client_rename(self, client_id, old_name):
        """执行档案重命名逻辑"""
        from PyQt6.QtWidgets import QInputDialog
        new_name, ok = QInputDialog.getText(
            self, "重命名档案", 
            f"请为 [{old_name}] 输入新档案名:",
            QLineEdit.EchoMode.Normal, old_name
        )
        
        if ok and new_name and new_name != old_name:
            try:
                # 1. 加密新名字
                enc_new_name = self.storage.security_manager.encrypt_data(new_name)
                
                # 2. 更新数据库
                conn = self.storage._get_connection()
                conn.execute("UPDATE Clients SET enc_pseudonym = ? WHERE id = ?", (enc_new_name, client_id))
                conn.commit()
                conn.close()
                
                # 3. 刷新 UI
                self.refresh_client_list()
                self.statusBar().showMessage(f"档案已重命名为: {new_name}", 3000)
                print(f">>> [重命名成功] {old_name} -> {new_name}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"重命名失败: {e}")

    def _execute_category_rename(self, old_cat_name):
        """执行文件夹重命名（批量修改 category 字段）"""
        from PyQt6.QtWidgets import QInputDialog
        new_cat, ok = QInputDialog.getText(self, "重命名分类", f"将分类 '{old_cat_name}' 修改为:", 
                                         QLineEdit.EchoMode.Normal, old_cat_name)
        if ok and new_cat and new_cat != old_cat_name:
            conn = self.storage._get_connection()
            # 批量更新该分类下所有个案的 category 字段
            conn.execute("UPDATE Clients SET category = ? WHERE category = ?", (new_cat, old_cat_name))
            conn.commit()
            conn.close()
            self.refresh_client_list()
            self.statusBar().showMessage(f"分类已重命名为: {new_cat}", 3000)

    def _execute_category_deletion(self, category_name):
        """执行文件夹删除（删除该分类下所有文档）"""
        reply = QMessageBox.question(self, '确认彻底删除', 
            f"警告：这将永久删除 '{category_name}' 下的所有档案及文件！\n此操作不可撤销，确定吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            
        if reply == QMessageBox.StandardButton.Yes:
            conn = self.storage._get_connection()
            cursor = conn.cursor()
            # 1. 查出该分类下所有的 client_id
            cursor.execute("SELECT id FROM Clients WHERE category = ?", (category_name,))
            client_ids = [row[0] for row in cursor.fetchall()]
            conn.close()

            # 2. 循环调用我们之前写好的 delete_client_data 逻辑
            for c_id in client_ids:
                self.storage.delete_client_data(c_id)
            
            self.refresh_client_list()
            self.editor.clear()
            QMessageBox.information(self, "成功", f"分类 '{category_name}' 及其档案已删除。")