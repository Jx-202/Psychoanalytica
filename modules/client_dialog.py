from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLineEdit, QPushButton, QLabel, QHBoxLayout, QComboBox

class ClientDialog(QDialog):
    def __init__(self, parent=None, existing_categories = None):
        super().__init__(parent)
        self.setWindowTitle("新增档案")
        self.setFixedSize(400, 320)
        self.result_name = None
        self.result_category = '未分类'
        self.existing_categories = existing_categories or ["进行中","结案","完成论文","未完成论文","讨论记录","随笔"]
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(30,20,30,20)

        layout.addWidget(QLabel("请输入新的档案名："))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("例如：小王、A女士、新论文...")
        layout.addWidget(self.name_input)
        # 分类选择
        layout.addWidget(QLabel("<b>所属分类 (可直接输入新分类):</b>"))
        self.category_input = QComboBox()
        # 核心逻辑：允许用户直接在下拉框输入文字，实现自定义分类
        self.category_input.setEditable(True) 
        self.category_input.addItems(self.existing_categories)
        self.category_input.setFixedHeight(35)
        layout.addWidget(self.category_input)

        layout.addStretch()

        # 按钮区
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("创建档案")
        self.save_btn.setFixedHeight(40)
        self.save_btn.setStyleSheet("background-color: #2980b9; color: white; font-weight: bold; border-radius: 5px;")
        self.save_btn.clicked.connect(self.handle_save)
        
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def handle_save(self):
        self.result_name = self.name_input.text().strip()
        # 核心修改：获取当前下拉框内显示的文字（无论是选择的还是输入的）
        self.result_category = self.category_input.currentText().strip()
        
        if self.result_name:
            self.accept()