"""
LSL 标记发送器 - 发送刺激标记同步 EEG 采集
"""
from pylsl import StreamInfo, StreamOutlet
import time
from typing import Optional


class LSLMarkerSender:
    """
    通过 LSL 发送标记
    
    示例：
        marker_sender = LSLMarkerSender(stream_name="StimulusMarkers")
        marker_sender.send_marker("left_hand", 1)  # 发送左手标记
    """
    
    def __init__(self, stream_name: str = "StimulusMarkers",
                 stream_type: str = "Markers",
                 source_id: str = "BCI_STIM_001"):
        """
        初始化 LSL 标记发送器
        
        Args:
            stream_name: LSL 流名称
            stream_type: LSL 流类型
            source_id: 源 ID
        """
        self.stream_name = stream_name
        self.stream_type = stream_type
        self.source_id = source_id
        
        # 创建 LSL 流信息
        info = StreamInfo(
            name=stream_name,
            type=stream_type,
            channel_count=1,
            nominal_srate=0,  # 标记流不需要定义采样率
            channel_format="string",
            source_id=source_id
        )
        
        # 添加流描述
        desc = info.desc()
        desc.append_child_value("source", "BCI_stim_module")
        desc.append_child_value("version", "1.0")
        
        # 创建流输出
        self.outlet = StreamOutlet(info)
        self.last_send_time = 0
        print(f"✓ LSL 标记流已创建: {stream_name}")
    
    def send_marker(self, marker: str, marker_id: Optional[int] = None, 
                   timestamp: Optional[float] = None):
        """
        发送标记
        
        Args:
            marker: 标记字符串（例如 "left_hand"）
            marker_id: 标记 ID（可选，用于数值编码）
            timestamp: 时间戳（可选，默认使用当前时间）
        
        Example:
            sender.send_marker("left_hand", marker_id=1)
        """
        if timestamp is None:
            timestamp = time.time()
        
        # 构造标记信息
        if marker_id is not None:
            marker_str = f"{marker}:{marker_id}"
        else:
            marker_str = marker
        
        # 发送标记
        self.outlet.push_sample([marker_str], timestamp)
        self.last_send_time = time.time()
        print(f"Marker sent: {marker_str}")
    
    def send_event(self, event_type: str, event_value: str = ""):
        """
        发送事件标记
        
        Args:
            event_type: 事件类型（例如 "trial_start", "trial_end"）
            event_value: 事件值
        """
        marker = f"{event_type}:{event_value}" if event_value else event_type
        self.send_marker(marker)
    
    def send_trial_start(self, trial_num: int, stimulus: str):
        """
        发送 trial 开始标记
        
        Args:
            trial_num: Trial 号
            stimulus: 刺激类型（例如 "left_hand", "right_hand"）
        """
        marker = f"trial_start:{trial_num}_{stimulus}"
        self.send_marker(marker)
    
    def send_trial_end(self, trial_num: int):
        """
        发送 trial 结束标记
        
        Args:
            trial_num: Trial 号
        """
        self.send_marker(f"trial_end:{trial_num}")
    
    def send_feedback(self, feedback_type: str):
        """
        发送反馈标记
        
        Args:
            feedback_type: 反馈类型（例如 "correct", "incorrect"）
        """
        self.send_marker(f"feedback:{feedback_type}")
    
    def get_info(self) -> dict:
        """获取发送器信息"""
        return {
            "stream_name": self.stream_name,
            "stream_type": self.stream_type,
            "source_id": self.source_id,
            "last_send_time": self.last_send_time
        }
