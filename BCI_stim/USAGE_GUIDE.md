"""
BCI_stim 模块使用指南

本模块实现了运动想象范式的刺激呈现窗口，支持两种模式：
1. 演示模式 (Demo): 仅展示刺激流程，不连接设备
2. 采集模式 (Recording): 连接 EEG 设备并通过 LSL 发送标记

========================================
快速开始
========================================

1. 演示模式（最快体验）：
   python BCI_stim/main_stim.py --mode demo --trials 10

2. 采集模式（需要 LSL 设备）：
   python BCI_stim/main_stim.py --mode recording --subject 1 --trials 40

3. 全屏显示：
   python BCI_stim/main_stim.py --mode demo --fullscreen

========================================
模块说明
========================================

📁 BCI_stim/
├── stimulus_window.py         # 刺激呈现窗口核心类
├── lsl_marker_sender.py       # LSL 标记发送器
├── paradigm_mi.py            # 运动想象范式实现
└── main_stim.py              # 主程序入口


1️⃣ stimulus_window.py
---
核心类: StimulusWindow

主要功能：
✓ 管理 UI 显示（状态栏、刺激区、控制按钮）
✓ 支持两种运行模式（Demo/Recording）
✓ 实时显示系统状态（连接状态、Trial 计数、运行时间）
✓ 处理用户输入（键盘控制）

UI 设计特点：
- 顶部状态栏：设备连接状态、REC 闪烁提示、运行时间
- 中央刺激区：清晰显示刺激内容（箭头、文本等）
- 底部信息：运行模式、操作提示


2️⃣ lsl_marker_sender.py
---
核心类: LSLMarkerSender

主要功能：
✓ 创建 LSL 标记流
✓ 发送各类标记（trial 开始/结束、反馈等）
✓ 与 EEG 采集系统时间同步

标记类型：
- trial_start:N_stimulus      # Trial 开始
- trial_end:N                 # Trial 结束  
- feedback:type               # 反馈信息


3️⃣ paradigm_mi.py
---
核心类: MotorImageryParadigm

范式流程：
┌─────────────┬─────────────┬─────────────┬─────────────┐
│  Cue (0.5s) │ Task (4.0s) │ Feedback (1s)│ Rest (2.0s) │
└─────────────┴─────────────┴─────────────┴─────────────┘

主要功能：
✓ 生成均衡刺激序列
✓ 管理 trial 流程
✓ 提供当前阶段信息


========================================
命令行参数
========================================

main_stim.py:

  --mode {demo,recording}    运行模式（默认: demo）
  --subject N                被试编号（默认: 1）
  --trials N                 试次数（默认: 40）
  --no-lsl                  不使用 LSL 发送标记
  --fullscreen               全屏显示


========================================
键盘控制
========================================

空格 (Space)     开始/停止实验
P                暂停
Q                退出


========================================
与离线模块集成
========================================

📋 完整数据采集-训练流程：

1. 运行刺激模块采集数据
   python BCI_stim/main_stim.py --mode recording --subject 1 --trials 40
   (通过 lsl_recorder 或其他工具保存 XDF 文件)

2. 加载自采数据进行离线训练
   python BCI_offline/main_offline.py --subject 1 --xdf-file data/subject_1.xdf

3. 使用训练的模型进行在线实时分类
   python BCI_online/main_online.py --subject 1


========================================
UI 状态指示说明
========================================

📊 设备连接状态（左上角）：
  🟢 设备已连接    (绿色圆点 + 文字)
  🔴 未连接        (红色圆点 + 文字)

📊 采集状态指示：
  ● REC ●          (红色闪烁，仅在采集时显示)
  Trials: 12/40    (当前 trial 计数)
  运行时间          (hh:mm 格式)

📊 数据流状态（刺激区下方）：
  ✓ 数据流正常      (绿色，采集模式)
  ⚠ 等待设备连接    (黄色，采集模式但设备未连接)


========================================
故障排除
========================================

❌ "无法连接 LSL 流"
✓ 确少是否有 EEG 设备运行并发送 LSL 流
✓ 检查网络连接
✓ 尝试 --no-lsl 参数进行演示

❌ "Pygame 显示问题"
✓ 检查图形驱动程序
✓ 尝试 --no-fullscreen 参数

❌ 标记信息错误
✓ 检查 LSL 流的名称和类型
✓ 确认 LSL 网络配置


========================================
代码示例
========================================

# 示例 1: 自定义 trial 配置
from BCI_stim.paradigm_mi import MotorImageryParadigm, TrialConfig

config = TrialConfig(
    cue_duration=0.5,       # 提示 0.5 秒
    task_duration=4.0,      # 任务 4.0 秒
    feedback_duration=1.0,  # 反馈 1.0 秒
    rest_duration=2.0       # 休息 2.0 秒
)

paradigm = MotorImageryParadigm(config)
stimulus_seq = paradigm.generate_stimulus_sequence(40, balanced=True)


# 示例 2: 发送自定义标记
from BCI_stim.lsl_marker_sender import LSLMarkerSender

sender = LSLMarkerSender()
sender.send_marker("my_event")
sender.send_event("custom_type", "value")


# 示例 3: 自定义窗口配置
from BCI_stim.stimulus_window import StimulusWindow, Mode, UIConfig

config = UIConfig(
    screen_width=1920,
    screen_height=1080,
    full_screen=True,
    font_status=24
)

window = StimulusWindow(mode=Mode.DEMO, config=config)


========================================
性能优化建议
========================================

✓ 使用全屏模式以获得最佳显示效果
✓ 关闭不必要的后台程序以保证流畅度
✓ 录制重要实验时使用独立 lsl_recorder 工具
✓ 定期检查 XDF 文件大小（可能很大，持续 1 小时 ~ 数 GB）


========================================
版权和许可
========================================

本模块遵循项目 LICENSE 许可证。


========================================
联系和支持
========================================

有任何问题或建议，欢迎提交 Issue 或 Pull Request。
"""
