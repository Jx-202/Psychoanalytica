import jieba
import hashlib
import re
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject

class AnalysisSignals(QObject):
    """用于异步线程与主界面通信的信号"""
    finished = pyqtSignal(dict) # 返回统计结果：{词语: 频率}

class AnalysisWorker(QRunnable):
    def __init__(self, text, blacklist, tokenizer, prev_block_cache = None):
        super().__init__()
        self.text = text
        self.blacklist = blacklist
        self.tokenizer = tokenizer
        self.signals = AnalysisSignals()
        self.prev_block_cache = prev_block_cache or {}
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):

        try:
            if self._is_cancelled:return

            blocks = self.text.split("\n")
            total_counts = {}
            total_tokens = 0
            new_block_cache = {}
            hard_filter = [":",",","：","，","\n","\r","\t"," ",""]

            for block in blocks:
                if self._is_cancelled:return
                if not block.strip(): continue

                block_hash = hashlib.md5(block.encode('utf-8')).hexdigest()

                if block_hash in self.prev_block_cache:
                    block_counts = self.prev_block_cache[block_hash]
                else:
                    words = self.tokenizer.lcut(block)
                    block_counts = {}
                    for w in words:
                        w = w.strip()
                        if w in hard_filter:
                            continue
                        if w and w not in self.blacklist:
                            block_counts[w] = block_counts.get(w, 0) + 1
                new_block_cache[block_hash] = block_counts
                for w, count in block_counts.items():
                    total_counts[w] = total_counts.get(w, 0) + count
                    total_tokens += count

            # 计算 TTR (词汇丰富度)
            unique_types = len(total_counts)
            ttr = unique_types / total_tokens if total_tokens > 0 else 0
            
            s1_count = len(re.findall(r"^Speaker1:", self.text, re.MULTILINE))
            s2_count = len(re.findall(r"^Speaker2:", self.text, re.MULTILINE))

            import time; time.sleep(1)

            if self._is_cancelled:
                return

            sorted_counts = dict(sorted(total_counts.items(), key=lambda item: item[1], reverse=True))
            
            # 返回结果中增加统计元数据
            result = {
                "word_counts": sorted_counts,
                "stats": {
                    "total_tokens": total_tokens,
                    "unique_types": unique_types,
                    "ttr": round(ttr, 4),
                    "s1_frequency": s1_count,
                    "s2_frequency": s2_count
                },
                "cache": new_block_cache
            }

            print(f">>> 后台分析完成：总次数 = {total_tokens}, TTR = {ttr}")
            result["cache"] = new_block_cache
            self.signals.finished.emit(result)

        except Exception as e:
            print(f">>> 分析线程出错：{e}")