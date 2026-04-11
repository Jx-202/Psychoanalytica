import re
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTextEdit, 
                             QLineEdit, QPushButton, QLabel, QRadioButton, 
                             QButtonGroup, QMessageBox, QListWidget, QMenu, 
                             QSpinBox)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent

class ChatConverterDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("微信聊天记录自动转换工具")
        self.setMinimumSize(800, 600)
        self.result_text = ""
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self) # 改为左右布局

        # --- 左侧：配置区 ---
        left_panel = QVBoxLayout()
        
        # 1. 姓名管理区
        left_panel.addWidget(QLabel("第一步：管理聊天成员"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("输入姓名按回车添加...")
        self.name_input.returnPressed.connect(self.add_name)
        left_panel.addWidget(self.name_input)

        self.name_list = QListWidget()
        self.name_list.setToolTip("右键点击删除姓名")
        self.name_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.name_list.customContextMenuRequested.connect(self.show_name_menu)
        left_panel.addWidget(self.name_list)

        # 2. 聊天类型选择
        left_panel.addWidget(QLabel("第二步：选择聊天类型"))
        self.radio_2user = QRadioButton("两人私聊")
        self.radio_group = QRadioButton("群聊记录")
        self.radio_2user.setChecked(True)
        self.type_group = QButtonGroup()
        self.type_group.addButton(self.radio_2user)
        self.type_group.addButton(self.radio_group)
        left_panel.addWidget(self.radio_2user)
        left_panel.addWidget(self.radio_group)

        # 3. 转换动作
        self.convert_btn = QPushButton("执行清洗转换")
        self.convert_btn.setFixedHeight(50)
        self.convert_btn.setAutoDefault(False)
        self.convert_btn.setDefault(False)
        self.convert_btn.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        self.convert_btn.clicked.connect(self.process_conversion)
        left_panel.addWidget(self.convert_btn)

        layout.addLayout(left_panel, stretch=1)

        # --- 排版设置区 ---
        left_panel.addWidget(QLabel("第四步：设置排版间距"))
        layout_config = QHBoxLayout()
        layout_config.addWidget(QLabel("发言间空行数:"))
        self.line_spacing_spin = QSpinBox()
        self.line_spacing_spin.setRange(0, 5) # 0表示紧凑，1及以上表示宽松
        self.line_spacing_spin.setValue(1)    # 默认维持现状（1个空行）
        layout_config.addWidget(self.line_spacing_spin)
        left_panel.addLayout(layout_config)
        # ----------------------

        # --- 右侧：文本操作区 ---
        right_panel = QVBoxLayout()
        
        right_panel.addWidget(QLabel("第三步：粘贴原始文本 / 转换结果预览"))
        self.text_editor = QTextEdit()
        self.text_editor.setPlaceholderText("在此粘贴微信导出的原始文本...")
        right_panel.addWidget(self.text_editor)

        # 底部按钮
        btn_layout = QHBoxLayout()
        self.import_btn = QPushButton("确认并导入编辑器")
        self.import_btn.setAutoDefault(False)
        self.import_btn.setStyleSheet("font-weight: bold;")
        self.import_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.import_btn)
        btn_layout.addWidget(self.cancel_btn)
        right_panel.addLayout(btn_layout)

        layout.addLayout(right_panel, stretch=2)

    # --- 姓名列表交互逻辑 ---
    def add_name(self):
        name = self.name_input.text().strip()
        if name:
            # 检查重复
            if not self.name_list.findItems(name, Qt.MatchFlag.MatchExactly):
                self.name_list.addItem(name)
                self.name_input.clear()
            else:
                QMessageBox.warning(self, "提示", "姓名已存在")
        self.name_input.setFocus()

    def show_name_menu(self, pos):
        item = self.name_list.itemAt(pos)
        if not item: return
        menu = QMenu(self)
        del_action = menu.addAction(f"删除成员: {item.text()}")
        if menu.exec(self.name_list.mapToGlobal(pos)) == del_action:
            self.name_list.takeItem(self.name_list.row(item))

    # --- 核心清洗算法逻辑 ---
    def process_conversion(self):
        raw_text = self.text_editor.toPlainText().strip()
        
        # 从列表中提取所有姓名
        user_names = [self.name_list.item(i).text() for i in range(self.name_list.count())]

        if not raw_text:
            QMessageBox.warning(self, "提示", "请先粘贴原始文本。")
            return
        if not user_names:
            QMessageBox.warning(self, "提示", "请至少添加一个聊天成员姓名。")
            return

        print(f">>> 正在清洗文本，目标姓名: {user_names}")
        text = raw_text

        # 1. 清理已知噪声 (Section 2 & 4)
        header_pattern = r'["“].*?["”]和["“].*?["”]的聊天记录如下[:：]'
        text = re.sub(header_pattern, '', text)
        # 同时也适配群聊页眉：微信群"..."的聊天记录如下:
        group_header_pattern = r'微信群["“].*?["”]的聊天记录如下[:：]'
        text = re.sub(group_header_pattern, '', text)

        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # 如果这行包含特征字符，直接跳过（即删除）
            if "发送自我的" in line or "发自我的" in line or "发自我的 iPhone" in line:
                continue
            cleaned_lines.append(line)
        text = '\n'.join(cleaned_lines)
        
        text = re.sub(r'\d{1,2}:\d{2}(:\d{2})?', '', text)
        text = re.sub(r'Dear:', '', text)
        text = re.sub(r'\d{4}-\d{1,2}-\d{1,2}', '', text)
        text = re.sub(r'—+.*?—+', '', text)

        # 2. --- 核心修复：增强型姓名替换 ---
        # 按照长度倒序排列，防止“王五”匹配到“王五六”
        sorted_names = sorted(user_names, key=len, reverse=True)
        for name in sorted_names:
            idx = user_names.index(name) + 1
            # 使用正则匹配：姓名后接冒号或空白符，忽略大小写
            pattern = rf"^{re.escape(name)}\s*[:：]?"
            text = re.sub(pattern, f"Speaker{idx}:", text, flags=re.MULTILINE)

        # 3. --- 核心修复：鲁棒的合并算法 ---
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        simplified_lines = []
        last_speaker = None

        # 4. 连续发言合并与句号补偿 (Section 5 & 6)
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        simplified_lines = []
        last_speaker = None

        for line in lines:
            match = re.match(r"^(Speaker\d+):(.*)", line)
            if match:
                current_speaker = match.group(1)
                content = match.group(2).strip()
                
                if current_speaker == last_speaker:
                    if simplified_lines:
                        # 自动补全句号
                        if not simplified_lines[-1].endswith(("。", "？", "！", "…", "：")):
                            simplified_lines[-1] += "。"
                        simplified_lines[-1] += content
                else:
                    simplified_lines.append(f"{current_speaker}: {content}")
                    last_speaker = current_speaker
            else:
                # 无法识别为 Speaker 的行，附加到上一句
                if simplified_lines:
                    simplified_lines[-1] += " " + line
                else:
                    simplified_lines.append(line)

        spacing_count = self.line_spacing_spin.value()
        separator = "\n" * (spacing_count + 1)
        self.result_text = separator.join(simplified_lines)

        if self.result_text.strip():
            self.text_editor.setPlainText(self.result_text)
        elif not self.result_text:
            self.result_text = text

        # 将转换结果直接覆盖到右侧编辑器中，方便用户微调
        QMessageBox.information(self, "成功", "清洗完成，点击导入。")

    def keyPressEvent(self, event: QKeyEvent):
        # 如果按下的是回车键或小键盘回车
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # 如果当前焦点在姓名输入框，则执行添加姓名
            if self.name_input.hasFocus():
                self.add_name()
                return # 阻止事件继续传递
            # 否则，忽略回车键，不执行任何关闭窗口的动作
            return 
        super().keyPressEvent(event)