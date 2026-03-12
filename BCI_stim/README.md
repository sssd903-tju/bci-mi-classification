# BCI_stim/ —— 刺激呈现与同步

作用：运行实验范式，呈现视觉/听觉提示，并发送与EEG数据同步的标记（marker）。

## 关键文件

- **stim_presentation/psychopy_stim.py**：使用PsychoPy创建窗口，按照实验设计（如左右箭头）呈现提示，并记录提示开始时间。
- **trigger/lsl_marker.py**：通过LSL发送标记（如字符串 "left"、"right"），在线采集端可以接收这些标记以确定epoch起点。或者使用并行口发送TTL脉冲。
- **config/stim_params.py**：定义刺激呈现参数（如提示时长2s，间隔随机1-2s，类别数2等）。
- **main_stim.py**：运行刺激程序，通常与在线处理程序同时启动，但运行在不同的进程或终端。