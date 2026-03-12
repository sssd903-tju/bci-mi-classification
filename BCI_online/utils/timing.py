# BCI_online/utils/timing.py
"""
延迟测量工具 - 记录和分析系统延迟
"""
import time
import numpy as np
import threading
from collections import deque

class LatencyMonitor:
    def __init__(self, max_samples=1000):
        """
        初始化延迟监控器

        Args:
            max_samples: 保留的最大样本数
        """
        self.max_samples = max_samples
        self.latencies = deque(maxlen=max_samples)
        self.timestamps = deque(maxlen=max_samples)

        # 延迟类型
        self.latency_types = {
            'total': deque(maxlen=max_samples),      # 总延迟（刺激到反馈）
            'acquisition': deque(maxlen=max_samples), # 数据采集延迟
            'processing': deque(maxlen=max_samples),  # 数据处理延迟
            'classification': deque(maxlen=max_samples), # 分类延迟
            'feedback': deque(maxlen=max_samples)     # 反馈延迟
        }

        self.lock = threading.Lock()

    def record_latency(self, latency_type, latency_value, timestamp=None):
        """
        记录延迟

        Args:
            latency_type: 延迟类型
            latency_value: 延迟值（秒）
            timestamp: 时间戳，None表示当前时间
        """
        if timestamp is None:
            timestamp = time.time()

        with self.lock:
            if latency_type in self.latency_types:
                self.latency_types[latency_type].append(latency_value)
                self.timestamps.append(timestamp)
            else:
                print(f"Unknown latency type: {latency_type}")

    def record_total_latency(self, stimulus_time, feedback_time):
        """
        记录总延迟

        Args:
            stimulus_time: 刺激开始时间
            feedback_time: 反馈完成时间
        """
        total_latency = feedback_time - stimulus_time
        self.record_latency('total', total_latency, feedback_time)

    def record_processing_latency(self, start_time, end_time):
        """
        记录处理延迟

        Args:
            start_time: 处理开始时间
            end_time: 处理结束时间
        """
        processing_latency = end_time - start_time
        self.record_latency('processing', processing_latency, end_time)

    def get_latency_stats(self, latency_type='total'):
        """
        获取延迟统计信息

        Args:
            latency_type: 延迟类型

        Returns:
            dict: 统计信息
        """
        with self.lock:
            if latency_type not in self.latency_types:
                return None

            latencies = list(self.latency_types[latency_type])

            if not latencies:
                return {
                    'count': 0,
                    'mean': 0.0,
                    'std': 0.0,
                    'min': 0.0,
                    'max': 0.0,
                    'median': 0.0
                }

            latencies_array = np.array(latencies)

            return {
                'count': len(latencies),
                'mean': float(np.mean(latencies_array)),
                'std': float(np.std(latencies_array)),
                'min': float(np.min(latencies_array)),
                'max': float(np.max(latencies_array)),
                'median': float(np.median(latencies_array)),
                'p95': float(np.percentile(latencies_array, 95)),
                'p99': float(np.percentile(latencies_array, 99))
            }

    def get_all_stats(self):
        """获取所有延迟类型的统计信息"""
        stats = {}
        for latency_type in self.latency_types.keys():
            stats[latency_type] = self.get_latency_stats(latency_type)
        return stats

    def check_latency_threshold(self, latency_type='total', threshold=0.2):
        """
        检查延迟是否超过阈值

        Args:
            latency_type: 延迟类型
            threshold: 阈值（秒）

        Returns:
            dict: 检查结果
        """
        stats = self.get_latency_stats(latency_type)
        if stats is None or stats['count'] == 0:
            return {'valid': False, 'exceeded': False}

        exceeded = stats['mean'] > threshold
        return {
            'valid': True,
            'exceeded': exceeded,
            'current_mean': stats['mean'],
            'threshold': threshold,
            'margin': stats['mean'] - threshold if exceeded else threshold - stats['mean']
        }

    def get_recent_latencies(self, latency_type='total', n_recent=10):
        """
        获取最近的延迟值

        Args:
            latency_type: 延迟类型
            n_recent: 返回最近多少个值

        Returns:
            list: 最近的延迟值
        """
        with self.lock:
            if latency_type not in self.latency_types:
                return []

            latencies = list(self.latency_types[latency_type])
            return latencies[-n_recent:] if latencies else []

    def clear_data(self):
        """清空所有延迟数据"""
        with self.lock:
            for latency_deque in self.latency_types.values():
                latency_deque.clear()
            self.timestamps.clear()

    def export_data(self, filepath):
        """
        导出延迟数据到文件

        Args:
            filepath: 输出文件路径
        """
        import json

        with self.lock:
            data = {
                'timestamps': list(self.timestamps),
                'latencies': {}
            }

            for latency_type, latency_deque in self.latency_types.items():
                data['latencies'][latency_type] = list(latency_deque)

            try:
                with open(filepath, 'w') as f:
                    json.dump(data, f, indent=2)
                print(f"Latency data exported to {filepath}")
            except Exception as e:
                print(f"Failed to export latency data: {e}")

class PerformanceTimer:
    def __init__(self):
        self.start_time = None
        self.checkpoints = {}

    def start(self):
        """开始计时"""
        self.start_time = time.time()
        self.checkpoints = {}
        return self.start_time

    def checkpoint(self, name):
        """
        记录检查点

        Args:
            name: 检查点名称

        Returns:
            float: 从开始到此检查点的时间
        """
        if self.start_time is None:
            raise ValueError("Timer not started")

        current_time = time.time()
        elapsed = current_time - self.start_time
        self.checkpoints[name] = {
            'time': current_time,
            'elapsed': elapsed
        }
        return elapsed

    def get_checkpoint(self, name):
        """获取检查点时间"""
        return self.checkpoints.get(name)

    def get_all_checkpoints(self):
        """获取所有检查点"""
        return self.checkpoints.copy()

    def reset(self):
        """重置计时器"""
        self.start_time = None
        self.checkpoints = {}