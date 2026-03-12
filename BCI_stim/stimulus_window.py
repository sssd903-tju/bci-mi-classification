"""
刺激呈现窗口 - 使用 pygame 实现
支持 Demo 模式（仅展示）和 Recording 模式（采集数据）
"""
import pygame
import time
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Callable


class Mode(Enum):
    """系统运行模式"""
    DEMO = "demo"           # 仅展示刺激流程
    RECORDING = "recording" # 连接设备并采集数据


class State(Enum):
    """系统状态"""
    IDLE = "idle"              # 空闲状态
    WAITING = "waiting"        # 等待中
    RUNNING = "running"        # 运行中
    PAUSED = "paused"          # 暂停
    STOPPED = "stopped"        # 停止


@dataclass
class UIConfig:
    """UI 配置"""
    screen_width: int = 1920
    screen_height: int = 1080
    full_screen: bool = True
    bg_color: tuple = (0, 0, 0)  # 黑色背景
    
    # 颜色定义
    color_connected: tuple = (0, 255, 0)    # 绿色：已连接
    color_disconnected: tuple = (255, 0, 0) # 红色：未连接
    color_waiting: tuple = (255, 255, 0)    # 黄色：等待
    color_text: tuple = (255, 255, 255)     # 白色：文本
    color_rec: tuple = (255, 0, 0)          # 红色：REC 文字
    
    # 字体大小
    font_status: int = 24
    font_stimulus: int = 120
    font_info: int = 18
    
    # UI 区域位置
    status_bar_height: int = 60


class StimulusWindow:
    """
    主刺激呈现窗口
    
    Attributes:
        mode: 运行模式 (Demo 或 Recording)
        state: 当前系统状态
        config: UI 配置
    """
    
    def __init__(self, mode: Mode = Mode.DEMO, config: Optional[UIConfig] = None):
        """
        初始化刺激窗口
        
        Args:
            mode: 运行模式
            config: UI 配置
        """
        self.mode = mode
        self.state = State.IDLE
        self.config = config or UIConfig()
        
        # 初始化 pygame
        pygame.init()
        flags = pygame.FULLSCREEN if self.config.full_screen else 0
        self.screen = pygame.display.set_mode(
            (self.config.screen_width, self.config.screen_height),
            flags
        )
        pygame.display.set_caption("BCI 刺激呈现系统")
        
        # 字体
        self.font_status = pygame.font.Font(None, self.config.font_status)
        self.font_stimulus = pygame.font.Font(None, self.config.font_stimulus)
        self.font_info = pygame.font.Font(None, self.config.font_info)
        
        # 状态变量
        self.is_device_connected = False
        self.trial_count = 0
        self.total_trials = 0
        self.start_time = None
        self.rec_blink = False  # REC 文字闪烁状态
        self.rec_blink_time = 0
        self.clock = pygame.time.Clock()
        self.fps = 60
        
        # 回调函数
        self.on_trial_start: Optional[Callable] = None
        self.on_trial_end: Optional[Callable] = None
        self.on_state_change: Optional[Callable] = None
    
    def set_device_connected(self, connected: bool):
        """设置设备连接状态"""
        self.is_device_connected = connected
    
    def start_recording(self, total_trials: int = 40):
        """
        开始采集
        
        Args:
            total_trials: 总 trial 数
        """
        self.state = State.RUNNING
        self.total_trials = total_trials
        self.trial_count = 0
        self.start_time = time.time()
        if self.on_state_change:
            self.on_state_change(self.state)
    
    def stop_recording(self):
        """停止采集"""
        self.state = State.STOPPED
        if self.on_state_change:
            self.on_state_change(self.state)
    
    def pause_recording(self):
        """暂停采集"""
        self.state = State.PAUSED
        if self.on_state_change:
            self.on_state_change(self.state)
    
    def next_trial(self):
        """进入下一个 trial"""
        if self.state == State.RUNNING:
            self.trial_count += 1
            if self.on_trial_start:
                self.on_trial_start(self.trial_count)
    
    def get_elapsed_time(self) -> str:
        """获取运行时间"""
        if self.start_time is None:
            return "00:00"
        elapsed = int(time.time() - self.start_time)
        minutes, seconds = divmod(elapsed, 60)
        return f"{minutes:02d}:{seconds:02d}"
    
    def _draw_status_bar(self):
        """绘制顶部状态栏"""
        bar_height = self.config.status_bar_height
        
        # 绘制状态栏背景
        pygame.draw.rect(self.screen, (30, 30, 30), 
                        (0, 0, self.config.screen_width, bar_height))
        
        # 绘制左侧：连接状态
        conn_color = (self.config.color_connected if self.is_device_connected 
                     else self.config.color_disconnected)
        pygame.draw.circle(self.screen, conn_color, (20, 20), 8)
        
        conn_text = "设备已连接" if self.is_device_connected else "未连接设备"
        conn_label = self.font_status.render(conn_text, True, conn_color)
        self.screen.blit(conn_label, (35, 10))
        
        # 绘制中央：Trial 计数
        if self.mode == Mode.RECORDING and self.state == State.RUNNING:
            trial_text = f"Trials: {self.trial_count}/{self.total_trials}"
            trial_label = self.font_status.render(trial_text, True, 
                                                  self.config.color_text)
            trial_x = (self.config.screen_width // 2) - (trial_label.get_width() // 2)
            self.screen.blit(trial_label, (trial_x, 10))
        
        # 绘制右侧：运行时间和 REC 文字
        time_text = self.get_elapsed_time()
        time_label = self.font_status.render(time_text, True, 
                                             self.config.color_text)
        
        right_x = self.config.screen_width - time_label.get_width() - 100
        self.screen.blit(time_label, (right_x, 10))
        
        # 绘制 REC 指示（采集状态下闪烁）
        if self.mode == Mode.RECORDING and self.state == State.RUNNING:
            # 每 500ms 闪烁一次
            if (time.time() * 2) % 2 < 1:
                rec_label = self.font_status.render("●REC●", True, 
                                                    self.config.color_rec)
                rec_x = self.config.screen_width - rec_label.get_width() - 20
                self.screen.blit(rec_label, (rec_x, 10))
    
    def _draw_stimulus_area(self, stimulus_text: str = "准备中"):
        """
        绘制刺激区域（屏幕中央）
        
        Args:
            stimulus_text: 显示的刺激文本
        """
        # 绘制中央刺激区域
        center_x = self.config.screen_width // 2
        center_y = self.config.screen_height // 2
        
        # 刺激文本
        stimulus = self.font_stimulus.render(stimulus_text, True, 
                                            self.config.color_text)
        stim_rect = stimulus.get_rect(center=(center_x, center_y))
        self.screen.blit(stimulus, stim_rect)
        
        # 在采集状态下显示微小的状态提示
        if self.mode == Mode.RECORDING and self.state == State.RUNNING:
            status_hint = "数据流正常 ✓" if self.is_device_connected else "等待设备连接..."
            hint_color = self.config.color_connected if self.is_device_connected else self.config.color_waiting
            hint_label = self.font_info.render(status_hint, True, hint_color)
            hint_x = center_x - hint_label.get_width() // 2
            hint_y = center_y + 100
            self.screen.blit(hint_label, (hint_x, hint_y))
    
    def _draw_bottom_info(self):
        """绘制底部信息（模式、说明等）"""
        mode_text = f"模式: {'采集' if self.mode == Mode.RECORDING else '演示'}"
        mode_label = self.font_info.render(mode_text, True, 
                                          self.config.color_text)
        self.screen.blit(mode_label, (20, self.config.screen_height - 40))
        
        # 显示快捷键提示
        tips_text = "空格: 开始/停止 | P: 暂停 | Q: 退出"
        tips_label = self.font_info.render(tips_text, True, 
                                          (100, 100, 100))  # 灰色
        tips_x = self.config.screen_width - tips_label.get_width() - 20
        self.screen.blit(tips_label, (tips_x, self.config.screen_height - 40))
    
    def render(self, stimulus_text: str = "准备中"):
        """
        渲染窗口
        
        Args:
            stimulus_text: 显示的刺激文本
        """
        self.screen.fill(self.config.bg_color)
        
        # 绘制各区域
        self._draw_status_bar()
        self._draw_stimulus_area(stimulus_text)
        self._draw_bottom_info()
        
        pygame.display.flip()
    
    def handle_events(self) -> bool:
        """
        处理事件
        
        Returns:
            bool: 如果应该退出返回 False，否则返回 True
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q:  # Q: 退出
                    return False
                elif event.key == pygame.K_SPACE:  # 空格: 开始/停止
                    if self.state == State.RUNNING:
                        self.pause_recording()
                    else:
                        self.start_recording(self.total_trials)
                elif event.key == pygame.K_p:  # P: 暂停
                    if self.state == State.RUNNING:
                        self.pause_recording()
        
        return True
    
    def quit(self):
        """关闭窗口"""
        pygame.quit()
