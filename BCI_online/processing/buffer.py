# BCI_online/processing/buffer.py
"""
实时缓冲区管理 - 维护滑动窗口数据
"""
import numpy as np
import time
from collections import deque

class CircularBuffer:
    def __init__(self, n_channels, buffer_length_samples, sfreq):
        """
        初始化循环缓冲区

        Args:
            n_channels: 通道数
            buffer_length_samples: 缓冲区长度（样本数）
            sfreq: 采样率
        """
        self.n_channels = n_channels
        self.buffer_length_samples = buffer_length_samples
        self.sfreq = sfreq

        # 使用deque实现高效的循环缓冲区
        self.buffer = deque(maxlen=buffer_length_samples)
        self.timestamps = deque(maxlen=buffer_length_samples)

        # 初始化为空缓冲区
        self._initialize_empty()

    def _initialize_empty(self):
        """初始化空缓冲区"""
        empty_data = np.zeros((self.n_channels, 0))
        empty_timestamps = np.array([])
        self.buffer.append(empty_data)
        self.timestamps.append(empty_timestamps)

    def append_data(self, data, timestamps):
        """
        追加新数据到缓冲区

        Args:
            data: 新数据，形状为 (n_channels, n_samples)
            timestamps: 时间戳数组，形状为 (n_samples,)
        """
        if data.shape[0] != self.n_channels:
            raise ValueError(f"Data channels ({data.shape[0]}) don't match buffer channels ({self.n_channels})")

        # 合并到现有数据
        if len(self.buffer) > 0:
            current_data = self.buffer[-1]
            current_timestamps = self.timestamps[-1]

            # 连接数据
            combined_data = np.concatenate([current_data, data], axis=1)
            combined_timestamps = np.concatenate([current_timestamps, timestamps])

            # 如果超过缓冲区长度，保留最新的部分
            if combined_data.shape[1] > self.buffer_length_samples:
                start_idx = combined_data.shape[1] - self.buffer_length_samples
                combined_data = combined_data[:, start_idx:]
                combined_timestamps = combined_timestamps[start_idx:]

            # 更新缓冲区
            self.buffer[-1] = combined_data
            self.timestamps[-1] = combined_timestamps
        else:
            self.buffer.append(data)
            self.timestamps.append(timestamps)

    def get_data(self, n_samples=None):
        """
        获取缓冲区中的数据

        Args:
            n_samples: 要获取的样本数，None表示获取所有可用数据

        Returns:
            tuple: (data, timestamps)
        """
        if len(self.buffer) == 0:
            return np.zeros((self.n_channels, 0)), np.array([])

        data = self.buffer[-1]
        timestamps = self.timestamps[-1]

        if n_samples is not None and data.shape[1] > n_samples:
            # 返回最新的n_samples个样本
            start_idx = data.shape[1] - n_samples
            data = data[:, start_idx:]
            timestamps = timestamps[start_idx:]

        return data.copy(), timestamps.copy()

    def get_latest_samples(self, duration_seconds):
        """
        获取最近几秒的数据

        Args:
            duration_seconds: 时间长度（秒）

        Returns:
            tuple: (data, timestamps)
        """
        n_samples = int(duration_seconds * self.sfreq)
        return self.get_data(n_samples)

    def clear(self):
        """清空缓冲区"""
        self.buffer.clear()
        self.timestamps.clear()
        self._initialize_empty()

    def is_full(self):
        """检查缓冲区是否已满"""
        return len(self.buffer) > 0 and self.buffer[-1].shape[1] >= self.buffer_length_samples

    def get_buffer_info(self):
        """获取缓冲区信息"""
        if len(self.buffer) == 0:
            return {
                'n_channels': self.n_channels,
                'buffer_length_samples': self.buffer_length_samples,
                'current_samples': 0,
                'duration_seconds': 0.0,
                'is_full': False
            }

        current_samples = self.buffer[-1].shape[1]
        duration = current_samples / self.sfreq

        return {
            'n_channels': self.n_channels,
            'buffer_length_samples': self.buffer_length_samples,
            'current_samples': current_samples,
            'duration_seconds': duration,
            'is_full': self.is_full()
        }

class SlidingWindowBuffer:
    def __init__(self, n_channels, window_length_samples, step_samples, sfreq):
        """
        初始化滑动窗口缓冲区

        Args:
            n_channels: 通道数
            window_length_samples: 窗口长度（样本数）
            step_samples: 步长（样本数）
            sfreq: 采样率
        """
        self.n_channels = n_channels
        self.window_length_samples = window_length_samples
        self.step_samples = step_samples
        self.sfreq = sfreq

        # 主缓冲区
        self.main_buffer = CircularBuffer(n_channels, window_length_samples * 2, sfreq)

        # 窗口历史
        self.window_history = []

    def append_data(self, data, timestamps):
        """
        追加数据并检查是否有新的完整窗口

        Args:
            data: 新数据
            timestamps: 时间戳

        Returns:
            list: 新生成的窗口列表，每个窗口为 (data, timestamps) 元组
        """
        self.main_buffer.append_data(data, timestamps)

        new_windows = []

        # 检查是否可以生成新的窗口
        buffer_data, buffer_timestamps = self.main_buffer.get_data()

        if buffer_data.shape[1] >= self.window_length_samples:
            # 计算可以生成的窗口数量
            max_start_idx = buffer_data.shape[1] - self.window_length_samples

            # 从上一个窗口位置开始
            if self.window_history:
                last_window_end = self.window_history[-1][1][-1]  # 最后一个窗口的结束时间戳
                # 找到对应的索引
                last_end_idx = np.searchsorted(buffer_timestamps, last_window_end)
                start_idx = last_end_idx - self.window_length_samples + self.step_samples
            else:
                start_idx = 0

            # 生成新窗口
            while start_idx <= max_start_idx:
                end_idx = start_idx + self.window_length_samples

                window_data = buffer_data[:, start_idx:end_idx]
                window_timestamps = buffer_timestamps[start_idx:end_idx]

                new_windows.append((window_data, window_timestamps))
                self.window_history.append((window_data.copy(), window_timestamps.copy()))

                start_idx += self.step_samples

        return new_windows

    def get_latest_window(self):
        """
        获取最新的完整窗口

        Returns:
            tuple: (data, timestamps) 或 (None, None)
        """
        if self.window_history:
            return self.window_history[-1]
        return None, None

    def clear(self):
        """清空缓冲区"""
        self.main_buffer.clear()
        self.window_history.clear()