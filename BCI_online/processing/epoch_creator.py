# BCI_online/processing/epoch_creator.py
"""
Epoch创建器 - 根据标记或时间窗口生成epoch
"""
import numpy as np
import time

class EpochCreator:
    def __init__(self, epoch_length_samples, baseline_samples=None, sfreq=None):
        """
        初始化Epoch创建器

        Args:
            epoch_length_samples: epoch长度（样本数）
            baseline_samples: 基线校正样本数，None表示不校正
            sfreq: 采样率（用于时间转换）
        """
        self.epoch_length_samples = epoch_length_samples
        self.baseline_samples = baseline_samples
        self.sfreq = sfreq

        # 存储待处理的标记
        self.pending_epochs = []
        self.baseline_data = None

    def create_epoch_from_marker(self, buffer_data, buffer_timestamps, marker_value, marker_timestamp):
        """
        根据标记创建epoch

        Args:
            buffer_data: 缓冲区数据，形状为 (n_channels, n_samples)
            buffer_timestamps: 缓冲区时间戳
            marker_value: 标记值
            marker_timestamp: 标记时间戳

        Returns:
            tuple: (epoch_data, epoch_info) 或 (None, None)
        """
        if buffer_data.shape[1] == 0:
            return None, None

        # 找到标记时间戳在缓冲区中的位置
        marker_idx = np.searchsorted(buffer_timestamps, marker_timestamp)

        if marker_idx >= buffer_data.shape[1]:
            # 标记时间戳晚于缓冲区最新数据，暂时存储
            self.pending_epochs.append({
                'marker_value': marker_value,
                'marker_timestamp': marker_timestamp,
                'buffer_length_at_marker': buffer_data.shape[1]
            })
            return None, None

        # 计算epoch的开始和结束索引
        epoch_start_idx = marker_idx
        epoch_end_idx = marker_idx + self.epoch_length_samples

        # 检查是否有足够的数据
        if epoch_end_idx > buffer_data.shape[1]:
            # 数据不够，暂时存储
            self.pending_epochs.append({
                'marker_value': marker_value,
                'marker_timestamp': marker_timestamp,
                'buffer_length_at_marker': buffer_data.shape[1]
            })
            return None, None

        # 提取epoch数据
        epoch_data = buffer_data[:, epoch_start_idx:epoch_end_idx]
        epoch_timestamps = buffer_timestamps[epoch_start_idx:epoch_end_idx]

        # 基线校正
        if self.baseline_samples is not None and epoch_data.shape[1] >= self.baseline_samples:
            baseline_data = epoch_data[:, :self.baseline_samples]
            baseline_mean = np.mean(baseline_data, axis=1, keepdims=True)
            epoch_data = epoch_data - baseline_mean

        # 创建epoch信息
        epoch_info = {
            'marker_value': marker_value,
            'marker_timestamp': marker_timestamp,
            'epoch_start_time': epoch_timestamps[0],
            'epoch_end_time': epoch_timestamps[-1],
            'epoch_duration': epoch_timestamps[-1] - epoch_timestamps[0],
            'n_samples': epoch_data.shape[1],
            'baseline_corrected': self.baseline_samples is not None
        }

        return epoch_data, epoch_info

    def check_pending_epochs(self, buffer_data, buffer_timestamps):
        """
        检查是否有待处理的epoch现在可以创建了

        Args:
            buffer_data: 当前缓冲区数据
            buffer_timestamps: 当前缓冲区时间戳

        Returns:
            list: 可以创建的epoch列表，每个元素为 (epoch_data, epoch_info)
        """
        completed_epochs = []

        # 检查每个待处理的epoch
        remaining_pending = []
        for pending in self.pending_epochs:
            marker_timestamp = pending['marker_timestamp']
            marker_idx = np.searchsorted(buffer_timestamps, marker_timestamp)

            if marker_idx < buffer_data.shape[1]:
                epoch_end_idx = marker_idx + self.epoch_length_samples

                if epoch_end_idx <= buffer_data.shape[1]:
                    # 现在有足够的数据了
                    epoch_data = buffer_data[:, marker_idx:epoch_end_idx]
                    epoch_timestamps = buffer_timestamps[marker_idx:epoch_end_idx]

                    # 基线校正
                    if self.baseline_samples is not None and epoch_data.shape[1] >= self.baseline_samples:
                        baseline_data = epoch_data[:, :self.baseline_samples]
                        baseline_mean = np.mean(baseline_data, axis=1, keepdims=True)
                        epoch_data = epoch_data - baseline_mean

                    epoch_info = {
                        'marker_value': pending['marker_value'],
                        'marker_timestamp': marker_timestamp,
                        'epoch_start_time': epoch_timestamps[0],
                        'epoch_end_time': epoch_timestamps[-1],
                        'epoch_duration': epoch_timestamps[-1] - epoch_timestamps[0],
                        'n_samples': epoch_data.shape[1],
                        'baseline_corrected': self.baseline_samples is not None
                    }

                    completed_epochs.append((epoch_data, epoch_info))
                else:
                    # 仍然不够数据
                    remaining_pending.append(pending)
            else:
                # 标记仍然晚于缓冲区数据
                remaining_pending.append(pending)

        self.pending_epochs = remaining_pending
        return completed_epochs

    def create_epoch_from_time(self, buffer_data, buffer_timestamps, start_time=None):
        """
        根据时间窗口创建epoch（用于无标记的情况）

        Args:
            buffer_data: 缓冲区数据
            buffer_timestamps: 缓冲区时间戳
            start_time: 开始时间，None表示使用最新数据

        Returns:
            tuple: (epoch_data, epoch_info) 或 (None, None)
        """
        if buffer_data.shape[1] < self.epoch_length_samples:
            return None, None

        if start_time is None:
            # 使用最新的epoch
            start_idx = buffer_data.shape[1] - self.epoch_length_samples
            end_idx = buffer_data.shape[1]
        else:
            # 找到指定时间的索引
            start_idx = np.searchsorted(buffer_timestamps, start_time)
            end_idx = start_idx + self.epoch_length_samples

            if end_idx > buffer_data.shape[1]:
                return None, None

        epoch_data = buffer_data[:, start_idx:end_idx]
        epoch_timestamps = buffer_timestamps[start_idx:end_idx]

        # 基线校正
        if self.baseline_samples is not None and epoch_data.shape[1] >= self.baseline_samples:
            baseline_data = epoch_data[:, :self.baseline_samples]
            baseline_mean = np.mean(baseline_data, axis=1, keepdims=True)
            epoch_data = epoch_data - baseline_mean

        epoch_info = {
            'marker_value': 'time_window',
            'marker_timestamp': epoch_timestamps[0] if start_time else buffer_timestamps[-1] - (self.epoch_length_samples / self.sfreq),
            'epoch_start_time': epoch_timestamps[0],
            'epoch_end_time': epoch_timestamps[-1],
            'epoch_duration': epoch_timestamps[-1] - epoch_timestamps[0],
            'n_samples': epoch_data.shape[1],
            'baseline_corrected': self.baseline_samples is not None
        }

        return epoch_data, epoch_info

    def clear_pending(self):
        """清空待处理的epoch"""
        self.pending_epochs.clear()

    def get_pending_count(self):
        """获取待处理epoch数量"""
        return len(self.pending_epochs)