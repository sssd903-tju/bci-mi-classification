# BCI_online/processing/realtime_filter.py
"""
实时滤波器 - 使用离线保存的滤波器系数进行因果滤波
"""
import numpy as np
import scipy.signal as signal
import os

class RealtimeFilter:
    def __init__(self, filter_coeffs_path=None):
        """
        初始化实时滤波器

        Args:
            filter_coeffs_path: 滤波器系数文件路径（.npz格式）
        """
        self.filter_coeffs_path = filter_coeffs_path
        self.b = None  # 分子系数
        self.a = None  # 分母系数
        self.fs = None  # 采样率
        self.fmin = None  # 低频截止
        self.fmax = None  # 高频截止
        self.initial_conditions = None  # 滤波器初始状态

        if filter_coeffs_path:
            self.load_coefficients(filter_coeffs_path)

    def load_coefficients(self, coeffs_path):
        """
        加载滤波器系数

        Args:
            coeffs_path: 系数文件路径
        """
        if not os.path.exists(coeffs_path):
            raise FileNotFoundError(f"Filter coefficients file not found: {coeffs_path}")

        data = np.load(coeffs_path)
        self.b = data['b']
        self.a = data['a']
        self.fs = data['fs']
        self.fmin = data['fmin']
        self.fmax = data['fmax']

        print(f"Loaded filter coefficients: {self.fmin}-{self.fmax} Hz at {self.fs} Hz")

        # 初始化滤波器状态
        self.reset_filter_state()

    def reset_filter_state(self):
        """重置滤波器状态"""
        if self.b is not None and self.a is not None:
            # 为每个通道初始化滤波器状态
            n_channels = 1  # 会在实际滤波时根据数据确定
            self.initial_conditions = signal.lfilter_zi(self.b, self.a) * 0
        else:
            self.initial_conditions = None

    def filter_data(self, data, timestamps=None):
        """
        对数据进行实时因果滤波

        Args:
            data: 输入数据，形状为 (n_channels, n_samples) 或 (n_samples,)
            timestamps: 时间戳（可选，用于验证采样率）

        Returns:
            numpy.ndarray: 滤波后的数据，形状与输入相同
        """
        if self.b is None or self.a is None:
            raise ValueError("Filter coefficients not loaded. Call load_coefficients() first.")

        # 处理单通道数据
        if data.ndim == 1:
            data = data.reshape(1, -1)

        n_channels, n_samples = data.shape

        # 初始化或调整滤波器状态
        if self.initial_conditions is None or len(self.initial_conditions) != len(self.b) - 1:
            self.reset_filter_state()

        filtered_data = np.zeros_like(data)

        # 对每个通道分别滤波
        for ch in range(n_channels):
            channel_data = data[ch, :]

            # 应用因果滤波
            filtered_channel, self.initial_conditions = signal.lfilter(
                self.b, self.a, channel_data, zi=self.initial_conditions
            )

            filtered_data[ch, :] = filtered_channel

        return filtered_data

    def filter_chunk(self, data_chunk, timestamps=None):
        """
        滤波数据块（保持接口一致性）

        Args:
            data_chunk: 数据块
            timestamps: 时间戳

        Returns:
            滤波后的数据块
        """
        return self.filter_data(data_chunk, timestamps)

    def get_filter_info(self):
        """获取滤波器信息"""
        if self.b is None:
            return "Filter not initialized"

        return {
            'type': 'Butterworth IIR',
            'order': len(self.b) - 1,
            'band': f"{self.fmin}-{self.fmax} Hz",
            'fs': f"{self.fs} Hz",
            'causal': True
        }

class OnlineFilterBank:
    def __init__(self, filter_configs):
        """
        初始化滤波器组

        Args:
            filter_configs: 滤波器配置列表，每个配置包含路径和参数
        """
        self.filters = {}
        for config in filter_configs:
            name = config.get('name', 'default')
            path = config.get('coeffs_path')
            self.filters[name] = RealtimeFilter(path)

    def filter_data(self, data, filter_name='default'):
        """
        使用指定滤波器滤波数据

        Args:
            data: 输入数据
            filter_name: 滤波器名称

        Returns:
            滤波后的数据
        """
        if filter_name not in self.filters:
            raise ValueError(f"Filter '{filter_name}' not found")

        return self.filters[filter_name].filter_data(data)

    def reset_all(self):
        """重置所有滤波器状态"""
        for filter_obj in self.filters.values():
            filter_obj.reset_filter_state()