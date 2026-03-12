# BCI_online/ —— 实时在线处理

作用：接收实时EEG数据流，根据刺激标记或固定时间窗口提取epoch，调用离线训练好的模型进行分类，并输出反馈。

## 关键文件

- **acquisition/lsl_receiver.py**：使用 pylsl 接收设备数据流。通常返回一个缓冲区，每次拉取最新的一小段数据（如0.1秒）。
- **processing/buffer.py**：维护一个环形缓冲区或列表，不断追加新数据，并根据需要提取滑动窗口。
- **processing/realtime_filter.py**：加载离线保存的滤波器系数，对缓冲区数据进行因果滤波（scipy.signal.lfilter），注意不能使用 filtfilt。
- **classification/classifier_loader.py**：加载离线保存的模型（如 joblib.load 或 torch.load），并确保模型处于eval模式。
- **classification/predictor.py**：将处理好的epoch（形状 (1, channels, time)）送入模型，获得预测结果。
- **feedback/**：根据预测结果发送UDP/串口指令，或直接在屏幕上显示（如用PsychoPy的简单文本）。
- **utils/timing.py**：记录每个epoch的处理时间，确保延迟在可接受范围内。
- **main_online.py**：初始化采集、处理、分类、反馈模块，进入主循环（不断拉取数据、更新缓冲区、当epoch就绪时分类）。