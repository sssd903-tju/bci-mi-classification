# BCI_online/utils/logger.py
"""
实时日志记录器
"""
import os
import json
import time
import threading
from datetime import datetime

class Logger:
    def __init__(self, log_file="bci_online.log", max_file_size=10*1024*1024):  # 10MB
        """
        初始化日志记录器

        Args:
            log_file: 日志文件路径
            max_file_size: 最大文件大小（字节）
        """
        self.log_file = log_file
        self.max_file_size = max_file_size
        self.lock = threading.Lock()

        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)

        # 日志缓冲区
        self.buffer = []
        self.buffer_size = 100  # 缓冲区大小

        print(f"Logger initialized: {log_file}")

    def log_prediction(self, prediction_result):
        """
        记录预测结果

        Args:
            prediction_result: 预测结果字典
        """
        log_entry = {
            'type': 'prediction',
            'timestamp': prediction_result.get('timestamp', time.time()),
            'data': prediction_result
        }
        self._log_entry(log_entry)

    def log_error(self, error_message, error_type='general'):
        """
        记录错误信息

        Args:
            error_message: 错误消息
            error_type: 错误类型
        """
        log_entry = {
            'type': 'error',
            'timestamp': time.time(),
            'error_type': error_type,
            'message': str(error_message)
        }
        self._log_entry(log_entry)

    def log_system_event(self, event_type, event_data=None):
        """
        记录系统事件

        Args:
            event_type: 事件类型
            event_data: 事件数据
        """
        log_entry = {
            'type': 'system_event',
            'timestamp': time.time(),
            'event_type': event_type,
            'data': event_data or {}
        }
        self._log_entry(log_entry)

    def log_performance(self, performance_data):
        """
        记录性能数据

        Args:
            performance_data: 性能数据字典
        """
        log_entry = {
            'type': 'performance',
            'timestamp': time.time(),
            'data': performance_data
        }
        self._log_entry(log_entry)

    def _log_entry(self, entry):
        """
        记录日志条目

        Args:
            entry: 日志条目字典
        """
        with self.lock:
            self.buffer.append(entry)

            # 如果缓冲区满了，写入文件
            if len(self.buffer) >= self.buffer_size:
                self._flush_buffer()

    def _flush_buffer(self):
        """将缓冲区内容写入文件"""
        if not self.buffer:
            return

        try:
            # 检查文件大小，如果过大则重命名
            if os.path.exists(self.log_file):
                file_size = os.path.getsize(self.log_file)
                if file_size > self.max_file_size:
                    self._rotate_log_file()

            # 追加写入日志文件
            with open(self.log_file, 'a', encoding='utf-8') as f:
                for entry in self.buffer:
                    json_line = json.dumps(entry, ensure_ascii=False)
                    f.write(json_line + '\n')

            # 清空缓冲区
            self.buffer.clear()

        except Exception as e:
            print(f"Failed to write log: {e}")

    def _rotate_log_file(self):
        """轮转日志文件"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = f"{self.log_file}.{timestamp}.bak"

            if os.path.exists(self.log_file):
                os.rename(self.log_file, backup_file)
                print(f"Log file rotated: {backup_file}")

        except Exception as e:
            print(f"Failed to rotate log file: {e}")

    def get_recent_logs(self, n_entries=50, log_type=None):
        """
        获取最近的日志条目

        Args:
            n_entries: 返回的条目数量
            log_type: 日志类型过滤，None表示所有类型

        Returns:
            list: 日志条目列表
        """
        self._flush_buffer()  # 确保缓冲区已写入

        try:
            logs = []
            with open(self.log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        if log_type is None or entry.get('type') == log_type:
                            logs.append(entry)
                    except json.JSONDecodeError:
                        continue

            return logs[-n_entries:] if logs else []

        except Exception as e:
            print(f"Failed to read logs: {e}")
            return []

    def search_logs(self, query, log_type=None, start_time=None, end_time=None):
        """
        搜索日志

        Args:
            query: 搜索查询（在消息中搜索）
            log_type: 日志类型过滤
            start_time: 开始时间
            end_time: 结束时间

        Returns:
            list: 匹配的日志条目
        """
        self._flush_buffer()

        try:
            matches = []
            with open(self.log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())

                        # 类型过滤
                        if log_type and entry.get('type') != log_type:
                            continue

                        # 时间过滤
                        entry_time = entry.get('timestamp', 0)
                        if start_time and entry_time < start_time:
                            continue
                        if end_time and entry_time > end_time:
                            continue

                        # 内容搜索
                        if query.lower() in json.dumps(entry).lower():
                            matches.append(entry)

                    except json.JSONDecodeError:
                        continue

            return matches

        except Exception as e:
            print(f"Failed to search logs: {e}")
            return []

    def get_log_stats(self):
        """获取日志统计信息"""
        self._flush_buffer()

        try:
            stats = {
                'total_entries': 0,
                'types': {},
                'size_bytes': 0,
                'last_modified': None
            }

            if os.path.exists(self.log_file):
                stats['size_bytes'] = os.path.getsize(self.log_file)
                stats['last_modified'] = datetime.fromtimestamp(os.path.getmtime(self.log_file)).isoformat()

                with open(self.log_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            entry = json.loads(line.strip())
                            stats['total_entries'] += 1

                            entry_type = entry.get('type', 'unknown')
                            stats['types'][entry_type] = stats['types'].get(entry_type, 0) + 1

                        except json.JSONDecodeError:
                            continue

            return stats

        except Exception as e:
            print(f"Failed to get log stats: {e}")
            return {}

    def clear_logs(self):
        """清空日志文件"""
        try:
            with open(self.log_file, 'w') as f:
                f.write("")
            self.buffer.clear()
            print("Logs cleared")
        except Exception as e:
            print(f"Failed to clear logs: {e}")

    def __del__(self):
        """析构函数，确保缓冲区被写入"""
        self._flush_buffer()