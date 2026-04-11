from PyQt6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont
from PyQt6.QtCore import QRegularExpression, Qt

class ClinicalHighlighter(QSyntaxHighlighter):
    def __init__(self, parent):
        super().__init__(parent)
        self.highlight_rules = []
        # 初始化默认主题（明亮）
        self.set_theme(is_dark=False)

    def set_theme(self, is_dark=False):
        """
        根据模式切换两套配色方案
        """
        self.highlight_rules = [] # 清空当前规则，准备重写

        # --- 调色盘定义 ---
        if is_dark:
            # VS Code 风格暗色模式配色
            color_analyst = "#4EC9B0"   # 霓虹青色
            color_client = "#CE9178"    # 浅棕橙（VS Code 字符串色）
            color_header = "#DCDCAA"    # 金黄色（VS Code 函数色）
            color_header_bg = "#333333" # 深灰背景
            color_speech = "#9CDCFE"    # 浅蓝色
            color_meta = "#C586C0"      # 紫罗兰色
            color_date = "#6A9955"      # 草绿色（VS Code 注释色）
        else:
            # 经典明亮临床配色
            color_analyst = "#16a085"   # 深青
            color_client = "#e67e22"    # 暖橙
            color_header = "#c0392b"    # 深红
            color_header_bg = "#fdf2f2" # 浅红背景
            color_speech = "#7e5d1f"    # 柔和棕
            color_meta = "#2980b9"      # 临床蓝
            color_date = "#95a5a6"      # 灰色

        def create_format(color, bold=False, italic=False, bg=None):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if bold: fmt.setFontWeight(QFont.Weight.Bold)
            if italic: fmt.setFontItalic(True)
            if bg: fmt.setBackground(QColor(bg))
            return fmt

        fmt_date = create_format(color_date)
        fmt_analyst = create_format(color_analyst, bold=True)
        fmt_client = create_format(color_client, bold=True)
        fmt_speech = create_format(color_speech, italic=True)
        fmt_meta = create_format(color_meta, bold=True)
        fmt_header = create_format(color_header, bold=True, bg=color_header_bg)

        # --- 3. 规则添加 (严格顺序：从通用到特殊) ---

        # [最低优先级] 1. 通用日期 (会被后面的标题规则覆盖)
        self.highlight_rules.append((QRegularExpression(r"\d{4}年(\d{1,2}月)?"), fmt_date))

        # [中等优先级] 2. 角色标识
        self.highlight_rules.append((QRegularExpression(r"^Speaker1:"), fmt_analyst))
        self.highlight_rules.append((QRegularExpression(r"^Speaker2:"), fmt_client))

        # [中等优先级] 3. 原始言说与括号标注
        self.highlight_rules.append((QRegularExpression(r"“[^“”]*”"), fmt_speech))
        self.highlight_rules.append((QRegularExpression(r"\[\[.+?\]\]"), fmt_meta))
        self.highlight_rules.append((QRegularExpression(r"（.+?）"), fmt_meta))
        self.highlight_rules.append((QRegularExpression(r"\((\(.+?\)\))"), fmt_meta))

        # [最高优先级] 4. 各类标题 (包含你提到的时间线标题)
        # 只要符合标题定义的，就强制覆盖之前的所有着色
        self.highlight_rules.append((QRegularExpression(r"^[一二三四五六七八九十]、.+"), fmt_header))
        self.highlight_rules.append((QRegularExpression(r"^[^“（(\s].+[:：]$"), fmt_header))
        
        # 深度逻辑：针对 2013年/一年级/6岁 结构的顶级规则
        timeline_pattern = r"^\d{4}年/.+?/\d+岁.*"
        self.highlight_rules.append((QRegularExpression(timeline_pattern), fmt_header))

        # 立即重绘
        self.rehighlight()

    def highlightBlock(self, text):
        for pattern, format in self.highlight_rules:
            expression = QRegularExpression(pattern)
            it = expression.globalMatch(text)
            while it.hasNext():
                match = it.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), format)