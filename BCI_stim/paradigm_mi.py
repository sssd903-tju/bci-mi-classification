"""
运动想象（Motor Imagery）范式实现
"""
import time
from enum import Enum
from typing import List, Optional, Callable
from dataclasses import dataclass


class ArrowDirection(Enum):
    """箭头方向"""
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


@dataclass
class TrialConfig:
    """Trial 配置"""
    cue_duration: float = 0.5   # 提示持续时间（秒）
    task_duration: float = 4.0  # 任务持续时间（秒）
    rest_duration: float = 2.0  # 休息持续时间（秒）
    feedback_duration: float = 1.0  # 反馈持续时间（秒）


class MotorImageryParadigm:
    """
    运动想象范式
    
    流程：
    1. 提示期（Cue）: 显示箭头指示想象哪个动作（左手/右手）
    2. 任务期（Task): 受试者执行想象任务
    3. 反馈期（Feedback）: 显示分类结果
    4. 休息期（Rest): 准备下一个 trial
    """
    
    def __init__(self, config: Optional[TrialConfig] = None):
        """
        初始化 MI 范式
        
        Args:
            config: Trial 配置
        """
        self.config = config or TrialConfig()
        self.current_phase = None
        self.phase_start_time = None
        self.trial_num = 0
        self.current_stimulus = None  # 当前刺激类型
        
        # 刺激序列
        self.stimulus_sequence: List[str] = []  # ["left", "right", "left", ...]
        self.stimulus_index = 0
        
        # 回调函数
        self.on_phase_change: Optional[Callable] = None
        self.on_stimulus_change: Optional[Callable] = None
    
    def generate_stimulus_sequence(self, n_trials: int, balanced: bool = True) -> List[str]:
        """
        生成刺激序列
        
        Args:
            n_trials: Trial 数量
            balanced: 是否均衡（左右数量相等）
        
        Returns:
            刺激序列
        """
        import random
        
        if balanced:
            # 均衡序列：确保左右数量相等
            left_count = n_trials // 2
            right_count = n_trials - left_count
            sequence = ["left_hand"] * left_count + ["right_hand"] * right_count
            random.shuffle(sequence)
        else:
            # 随机序列
            sequence = [random.choice(["left_hand", "right_hand"]) 
                       for _ in range(n_trials)]
        
        self.stimulus_sequence = sequence
        self.stimulus_index = 0
        return sequence
    
    def start_trial(self, trial_num: int) -> str:
        """
        开始一个新的 trial
        
        Args:
            trial_num: Trial 号
        
        Returns:
            当前刺激类型
        """
        self.trial_num = trial_num
        self.stimulus_index = trial_num % len(self.stimulus_sequence)
        self.current_stimulus = self.stimulus_sequence[self.stimulus_index]
        
        # 开始提示期
        self._enter_phase("cue_phase")
        
        return self.current_stimulus
    
    def _enter_phase(self, phase_name: str):
        """进入新阶段"""
        self.current_phase = phase_name
        self.phase_start_time = time.time()
        if self.on_phase_change:
            self.on_phase_change(phase_name, self.current_stimulus)
    
    def get_current_phase_info(self) -> dict:
        """
        获取当前阶段信息
        
        Returns:
            dict: {
                'phase': 阶段名称,
                'stimulus': 当前刺激,
                'elapsed': 已用时间,
                'remaining': 剩余时间,
                'progress': 进度百分比
            }
        """
        if self.current_phase is None or self.phase_start_time is None:
            return {}
        
        elapsed = time.time() - self.phase_start_time
        
        # 获取当前阶段的持续时间
        if self.current_phase == "cue_phase":
            phase_duration = self.config.cue_duration
            display_text = self._get_stimulus_text()
        elif self.current_phase == "task_phase":
            phase_duration = self.config.task_duration
            display_text = "执行想象任务..."
        elif self.current_phase == "feedback_phase":
            phase_duration = self.config.feedback_duration
            display_text = "反馈信息"
        elif self.current_phase == "rest_phase":
            phase_duration = self.config.rest_duration
            display_text = "休息中..."
        else:
            phase_duration = 0
            display_text = ""
        
        remaining = max(0, phase_duration - elapsed)
        progress = min(100, int(elapsed / phase_duration * 100)) if phase_duration > 0 else 0
        
        return {
            'phase': self.current_phase,
            'stimulus': self.current_stimulus,
            'elapsed': elapsed,
            'remaining': remaining,
            'progress': progress,
            'display_text': display_text,
            'phase_duration': phase_duration
        }
    
    def update(self) -> Optional[str]:
        """
        更新范式状态，检查是否需要切换阶段
        
        Returns:
            新阶段名称，如果没有阶段切换则返回 None
        """
        if self.current_phase is None:
            return None
        
        elapsed = time.time() - self.phase_start_time
        
        # 检查是否需要进入下一阶段
        if self.current_phase == "cue_phase":
            if elapsed >= self.config.cue_duration:
                self._enter_phase("task_phase")
                return "task_phase"
        
        elif self.current_phase == "task_phase":
            if elapsed >= self.config.task_duration:
                self._enter_phase("feedback_phase")
                return "feedback_phase"
        
        elif self.current_phase == "feedback_phase":
            if elapsed >= self.config.feedback_duration:
                self._enter_phase("rest_phase")
                return "rest_phase"
        
        elif self.current_phase == "rest_phase":
            if elapsed >= self.config.rest_duration:
                # Trial 结束
                return "trial_end"
        
        return None
    
    def _get_stimulus_text(self) -> str:
        """获取刺激显示文本"""
        if self.current_stimulus == "left_hand":
            return "← 左手"
        elif self.current_stimulus == "right_hand":
            return "右手 →"
        else:
            return ""
    
    def get_display_stimulus(self) -> str:
        """获取用于显示的刺激文本"""
        phase_info = self.get_current_phase_info()
        return phase_info.get('display_text', '')
    
    def get_trial_progress(self) -> str:
        """获取试次进度文本"""
        phase_info = self.get_current_phase_info()
        progress = phase_info.get('progress', 0)
        return f"进度: {progress}%"
    
    def get_cue_arrow(self) -> Optional[str]:
        """
        获取提示箭头方向
        
        Returns:
            箭头方向（仅在 cue_phase 返回）
        """
        if self.current_phase == "cue_phase":
            if self.current_stimulus == "left_hand":
                return "←"
            elif self.current_stimulus == "right_hand":
                return "→"
        return None
