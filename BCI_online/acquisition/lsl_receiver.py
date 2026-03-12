# BCI_online/acquisition/lsl_receiver.py
"""
LSL数据接收器 - 从EEG设备实时接收数据流
"""
import time
import numpy as np
from pylsl import StreamInlet, resolve_streams

class LSLReceiver:
    def __init__(self, stream_name='EEG', stream_type='EEG'):
        """
        初始化LSL接收器

        Args:
            stream_name: LSL流名称
            stream_type: LSL流类型
        """
        self.stream_name = stream_name
        self.stream_type = stream_type
        self.inlet = None
        self.connected = False

    def connect(self, timeout=5.0):
        """
        连接到LSL流

        Args:
            timeout: 连接超时时间（秒）

        Returns:
            bool: 连接是否成功
        """
        print(f"Looking for LSL stream: {self.stream_name} ({self.stream_type})")

        # 解析可用流
        streams = resolve_streams('type', self.stream_type, timeout=timeout)

        if not streams:
            print(f"No {self.stream_type} streams found!")
            return False

        # 选择匹配名称的流
        target_stream = None
        for stream in streams:
            if stream.name() == self.stream_name:
                target_stream = stream
                break

        if target_stream is None:
            print(f"Stream '{self.stream_name}' not found. Available streams:")
            for stream in streams:
                print(f"  - {stream.name()} ({stream.type()})")
            return False

        # 创建入口
        self.inlet = StreamInlet(target_stream)
        self.connected = True

        # 获取流信息
        info = self.inlet.info()
        self.n_channels = info.channel_count()
        self.sfreq = info.nominal_srate()
        self.channel_names = []

        # 获取通道名称
        ch = info.desc().child("channels").child("channel")
        for i in range(self.n_channels):
            self.channel_names.append(ch.child_value("label") or f"Ch{i+1}")
            ch = ch.next_sibling()

        print(f"Connected to {self.stream_name}:")
        print(f"  Channels: {self.n_channels} ({', '.join(self.channel_names)})")
        print(f"  Sampling rate: {self.sfreq:.1f} Hz")
        return True

    def pull_chunk(self, timeout=0.0):
        """
        拉取数据块

        Args:
            timeout: 超时时间（秒），0表示非阻塞

        Returns:
            tuple: (data, timestamps) 或 (None, None) 如果无数据
        """
        if not self.connected or self.inlet is None:
            return None, None

        try:
            # 拉取所有可用数据
            data, timestamps = self.inlet.pull_chunk(timeout=timeout)

            if data:
                # 转换为numpy数组并转置为 (channels, samples)
                data = np.array(data).T
                timestamps = np.array(timestamps)
                return data, timestamps
            else:
                return None, None

        except Exception as e:
            print(f"Error pulling data: {e}")
            return None, None

    def pull_sample(self):
        """
        拉取单个样本（用于低延迟应用）

        Returns:
            tuple: (sample, timestamp) 或 (None, None)
        """
        if not self.connected or self.inlet is None:
            return None, None

        try:
            sample, timestamp = self.inlet.pull_sample(timeout=0.0)
            if sample is not None:
                return np.array(sample), timestamp
            else:
                return None, None
        except Exception as e:
            print(f"Error pulling sample: {e}")
            return None, None

    def disconnect(self):
        """断开连接"""
        if self.inlet:
            self.inlet.close_stream()
        self.connected = False
        print("Disconnected from LSL stream")

    def is_connected(self):
        """检查连接状态"""
        return self.connected