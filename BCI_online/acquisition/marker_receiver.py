# BCI_online/acquisition/marker_receiver.py
"""
标记接收器 - 接收刺激标记用于同步
"""
import time
import numpy as np
from pylsl import StreamInlet, resolve_streams

class MarkerReceiver:
    def __init__(self, stream_name='StimulusMarkers', stream_type='Markers'):
        """
        初始化标记接收器

        Args:
            stream_name: LSL标记流名称
            stream_type: LSL流类型
        """
        self.stream_name = stream_name
        self.stream_type = stream_type
        self.inlet = None
        self.connected = False
        self.last_marker_time = None
        self.pending_markers = []  # 存储待处理的标记

    def connect(self, timeout=5.0):
        """
        连接到标记流

        Args:
            timeout: 连接超时时间（秒）

        Returns:
            bool: 连接是否成功
        """
        print(f"Looking for marker stream: {self.stream_name} ({self.stream_type})")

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
            print(f"Marker stream '{self.stream_name}' not found. Available streams:")
            for stream in streams:
                print(f"  - {stream.name()} ({stream.type()})")
            return False

        self.inlet = StreamInlet(target_stream)
        self.connected = True
        print(f"Connected to marker stream: {self.stream_name}")
        return True

    def pull_markers(self):
        """
        拉取所有待处理的标记

        Returns:
            list: 标记列表，每个标记为 (marker_value, timestamp) 元组
        """
        if not self.connected or self.inlet is None:
            return []

        markers = []

        try:
            # 拉取所有可用标记
            while True:
                marker, timestamp = self.inlet.pull_sample(timeout=0.0)
                if marker is None:
                    break

                # 处理标记值（可能是字符串或数字）
                if isinstance(marker, list) and len(marker) == 1:
                    marker_value = marker[0]
                else:
                    marker_value = marker

                markers.append((marker_value, timestamp))
                print(f"Received marker: {marker_value} at {timestamp}")

        except Exception as e:
            print(f"Error pulling markers: {e}")

        return markers

    def get_latest_marker(self):
        """
        获取最新的标记

        Returns:
            tuple: (marker_value, timestamp) 或 (None, None)
        """
        markers = self.pull_markers()
        if markers:
            return markers[-1]  # 返回最新的标记
        return None, None

    def wait_for_marker(self, target_markers=None, timeout=10.0):
        """
        等待特定标记

        Args:
            target_markers: 要等待的标记值列表，None表示等待任何标记
            timeout: 超时时间（秒）

        Returns:
            tuple: (marker_value, timestamp) 或 (None, None) 如果超时
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            marker, timestamp = self.get_latest_marker()
            if marker is not None:
                if target_markers is None or marker in target_markers:
                    return marker, timestamp
            time.sleep(0.01)  # 小延迟避免CPU占用过高

        print(f"Timeout waiting for marker after {timeout} seconds")
        return None, None

    def disconnect(self):
        """断开连接"""
        if self.inlet:
            self.inlet.close_stream()
        self.connected = False
        print("Disconnected from marker stream")

    def is_connected(self):
        """检查连接状态"""
        return self.connected