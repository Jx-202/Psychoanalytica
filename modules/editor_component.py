from PyQt6.QtWidgets import QPlainTextEdit
from PyQt6.QtCore import Qt

class ClinicalEditor(QPlainTextEdit):
    """
    精简版临床编辑器 (针对事后文本导出优化)
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        # 仅记录对谈主体的行号映射
        self.anchor_index = {
            "s1": [], # Speaker1 (分析师)
            "s2": []  # Speaker2 (来访者)
        }
        
        self.setPlaceholderText("在此粘贴访谈录或输入笔记...")
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)

    def update_anchors(self):
        """
        深度逻辑：捕捉对话主体的锚点
        为后续计算“话语权比重”和“对谈密度”提供数据支持
        """
        # 重置索引
        self.anchor_index = {"s1": [], "s2": []}
        
        doc = self.document()
        for i in range(doc.blockCount()):
            text = doc.findBlockByNumber(i).text().strip()
            
            # 仅识别你在文档中定义的标准标识符
            if text.startswith("Speaker1:"):
                self.anchor_index["s1"].append(i)
            elif text.startswith("Speaker2:"):
                self.anchor_index["s2"].append(i)

    def get_clinical_rhythm_data(self):
        """
        返回对话节奏的基础指标
        """
        s1_total = len(self.anchor_index["s1"])
        s2_total = len(self.anchor_index["s2"])
        total_turns = s1_total + s2_total
        
        return {
            "s1_turns": s1_total,
            "s2_turns": s2_total,
            "intervention_ratio": s1_total / total_turns if total_turns > 0 else 0
        }