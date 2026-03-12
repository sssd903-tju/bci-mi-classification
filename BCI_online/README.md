# BCI_online/ —— 实时在线处理

作用：接收实时EEG数据流，根据刺激标记或固定时间窗口提取epoch，调用离线训练好的模型进行分类，并输出反馈。

## 关键文件

- **acquisition/lsl_receiver.py**：使用 pylsl 接收设备数据流。通常返回一个缓冲区，每次拉取最新的一小段数据（如0.1秒）。
- **acquisition/marker_receiver.py**：接收刺激标记，用于同步EEG数据和刺激。
- **processing/buffer.py**：维护一个环形缓冲区，不断追加新数据，并根据需要提取滑动窗口。
- **processing/realtime_filter.py**：加载离线保存的滤波器系数，对缓冲区数据进行因果滤波（scipy.signal.lfilter）。
- **processing/epoch_creator.py**：根据标记或时间窗口生成epoch，支持基线校正。
- **classification/classifier_loader.py**：加载离线保存的模型（如 joblib.load 或 torch.load），并确保模型处于eval模式。
- **classification/predictor.py**：对实时epoch进行预测，计算置信度和延迟。
- **feedback/udp_sender.py**：通过UDP发送分类结果，支持JSON格式传输。
- **feedback/serial_sender.py**：通过串口发送分类结果，支持紧凑的命令格式。
- **utils/timing.py**：记录每个epoch的处理时间，确保延迟在可接受范围内。
- **utils/logger.py**：实时日志记录，包括预测结果、错误和系统事件。
- **main_online.py**：初始化各模块，启动主循环（不断拉取数据、更新缓冲区、当epoch就绪时分类）。

## 详细实现

### 1. 数据采集模块
- **LSLReceiver**: 连接到EEG数据流，支持实时数据拉取
- **MarkerReceiver**: 接收刺激标记，支持多种标记格式

### 2. 实时信号处理
- **CircularBuffer**: 高效的循环缓冲区，支持滑动窗口提取
- **RealtimeFilter**: 加载离线滤波器系数，进行因果滤波
- **EpochCreator**: 根据标记创建epoch，支持基线校正和延迟处理

### 3. 分类与预测
- **ClassifierLoader**: 支持sklearn、PyTorch、TensorFlow模型加载
- **Predictor**: 批量预测、置信度评估、性能统计

### 4. 反馈输出
- **UDPSender**: JSON格式UDP传输，支持心跳包
- **SerialSender**: 紧凑串口命令，支持简单分类信号

### 5. 工具与监控
- **LatencyMonitor**: 多维度延迟测量和统计
- **Logger**: 结构化日志记录，支持搜索和统计

### 6. 主程序
- **main_online.py**: 完整的在线BCI系统，集成所有模块，支持命令行参数配置