# BCI_online/main_online.py
"""
在线MI分类系统主程序
"""
import os
import sys
from pathlib import Path
import time
import threading
import signal
import argparse

# 添加项目根目录和当前模块目录到路径
project_root = str(Path(__file__).parent.parent)
module_root = str(Path(__file__).parent)
for path in [project_root, module_root]:
    if path not in sys.path:
        sys.path.insert(0, path)

# 导入全局参数
from shared.config.global_params import (
    SFREQ, F_MIN, F_MAX, T_MIN, T_MAX, BASELINE, CSP_COMPONENTS, BUFFER_LEN
)

# 导入各模块
from acquisition.lsl_receiver import LSLReceiver
from acquisition.marker_receiver import MarkerReceiver
from processing.buffer import CircularBuffer
from processing.realtime_filter import RealtimeFilter
from processing.epoch_creator import EpochCreator
from classification.predictor import Predictor
from feedback.udp_sender import UDPSender
from feedback.serial_sender import SerialSender
from utils.timing import LatencyMonitor, PerformanceTimer
from utils.logger import Logger

class OnlineBCISystem:
    def __init__(self, subject_id=1, use_udp=True, use_serial=False,
                 udp_host='localhost', udp_port=12345,
                 serial_port='/dev/ttyUSB0'):
        """
        初始化在线BCI系统

        Args:
            subject_id: 受试者ID
            use_udp: 是否使用UDP反馈
            use_serial: 是否使用串口反馈
            udp_host: UDP主机地址
            udp_port: UDP端口
            serial_port: 串口设备路径
        """
        self.subject_id = subject_id
        self.running = False

        # 初始化延迟监控
        self.latency_monitor = LatencyMonitor()

        # 初始化日志
        self.logger = Logger("online_bci.log")

        # 模型路径
        self.model_path = os.path.join('..', 'BCI_offline', 'models', f'subject_{subject_id}_csp_lda.pkl')
        self.filter_path = os.path.join('..', 'BCI_offline', 'preprocessing', f'filter_coeffs_subj{subject_id}.npz')

        # 初始化各模块
        self._init_modules(use_udp, use_serial, udp_host, udp_port, serial_port)

        # 性能计时器
        self.timer = PerformanceTimer()

        print("Online BCI system initialized")

    def _init_modules(self, use_udp, use_serial, udp_host, udp_port, serial_port):
        """初始化各个模块"""
        try:
            # 数据采集
            self.eeg_receiver = LSLReceiver(stream_name='EEG', stream_type='EEG')
            self.marker_receiver = MarkerReceiver(stream_name='StimulusMarkers', stream_type='Markers')

            # 数据处理
            self.buffer = CircularBuffer(n_channels=22, buffer_length_samples=BUFFER_LEN, sfreq=SFREQ)
            self.filter = RealtimeFilter(self.filter_path)
            self.epoch_creator = EpochCreator(
                epoch_length_samples=int(T_MAX * SFREQ),
                baseline_samples=int(BASELINE * SFREQ) if BASELINE else None,
                sfreq=SFREQ
            )

            # 分类器
            self.predictor = Predictor(self.model_path, model_type='sklearn')

            # 反馈模块
            self.feedback_modules = []
            if use_udp:
                self.udp_sender = UDPSender(host=udp_host, port=udp_port)
                self.feedback_modules.append(self.udp_sender)

            if use_serial:
                self.serial_sender = SerialSender(port=serial_port)
                self.feedback_modules.append(self.serial_sender)

            print("All modules initialized successfully")

        except Exception as e:
            print(f"Failed to initialize modules: {e}")
            raise

    def connect_streams(self):
        """连接LSL流"""
        print("Connecting to LSL streams...")

        # 连接EEG流
        if not self.eeg_receiver.connect():
            raise ConnectionError("Failed to connect to EEG stream")

        # 连接标记流
        if not self.marker_receiver.connect():
            print("Warning: Failed to connect to marker stream. Will work without markers.")

        return True

    def start(self):
        """启动在线BCI系统"""
        if self.running:
            print("System already running")
            return

        print("Starting Online BCI System...")
        self.running = True

        # 连接流
        self.connect_streams()

        # 发送就绪信号
        self._send_ready_signal()

        # 启动主循环
        try:
            self._main_loop()
        except KeyboardInterrupt:
            print("\nInterrupted by user")
        except Exception as e:
            print(f"Error in main loop: {e}")
            self.logger.log_error(f"Main loop error: {e}")
        finally:
            self.stop()

    def _main_loop(self):
        """主处理循环"""
        print("Entering main processing loop...")

        last_marker_check = time.time()
        marker_check_interval = 0.01  # 10ms检查一次标记

        while self.running:
            current_time = time.time()

            # 1. 接收EEG数据
            data, timestamps = self.eeg_receiver.pull_chunk()
            if data is not None and data.shape[1] > 0:
                # 添加到缓冲区
                self.buffer.append_data(data, timestamps)

                # 实时滤波
                filtered_data = self.filter.filter_data(data)
                self.buffer.append_data(filtered_data, timestamps)  # 这里应该用不同的缓冲区，暂时简化

            # 2. 检查新标记（定期检查以避免过于频繁）
            if current_time - last_marker_check >= marker_check_interval:
                marker, marker_time = self.marker_receiver.get_latest_marker()
                if marker is not None:
                    self._process_marker(marker, marker_time)
                last_marker_check = current_time

            # 3. 检查是否有待处理的epoch
            completed_epochs = self.epoch_creator.check_pending_epochs(
                self.buffer.get_data()[0], self.buffer.get_data()[1]
            )

            for epoch_data, epoch_info in completed_epochs:
                self._process_epoch(epoch_data, epoch_info)

            # 4. 小延迟避免CPU占用过高
            time.sleep(0.001)

    def _process_marker(self, marker, marker_time):
        """处理接收到的标记"""
        print(f"Processing marker: {marker} at {marker_time}")

        # 记录标记接收时间
        self.latency_monitor.record_latency('acquisition', time.time() - marker_time, marker_time)

        # 根据标记创建epoch
        buffer_data, buffer_timestamps = self.buffer.get_data()
        epoch_data, epoch_info = self.epoch_creator.create_epoch_from_marker(
            buffer_data, buffer_timestamps, marker, marker_time
        )

        if epoch_data is not None:
            self._process_epoch(epoch_data, epoch_info)

    def _process_epoch(self, epoch_data, epoch_info):
        """处理epoch数据"""
        processing_start = time.time()

        try:
            # 进行预测
            prediction_result = self.predictor.predict_epoch(epoch_data, epoch_info)

            # 记录处理延迟
            processing_latency = time.time() - processing_start
            self.latency_monitor.record_latency('processing', processing_latency)

            # 发送反馈
            self._send_feedback(prediction_result)

            # 记录总延迟（从刺激到反馈）
            if 'marker_timestamp' in prediction_result:
                total_latency = time.time() - prediction_result['marker_timestamp']
                self.latency_monitor.record_total_latency(
                    prediction_result['marker_timestamp'], time.time()
                )

            # 记录到日志
            self.logger.log_prediction(prediction_result)

            # 打印结果
            self._print_prediction_result(prediction_result)

        except Exception as e:
            print(f"Error processing epoch: {e}")
            self.logger.log_error(f"Epoch processing error: {e}")

    def _send_feedback(self, prediction_result):
        """发送反馈"""
        feedback_start = time.time()

        for feedback_module in self.feedback_modules:
            try:
                if hasattr(feedback_module, 'send_prediction'):
                    feedback_module.send_prediction(prediction_result)
                elif hasattr(feedback_module, 'send_class_signal'):
                    # 对于串口，使用简化信号
                    class_id = prediction_result.get('predicted_class', 0)
                    feedback_module.send_class_signal(class_id)
            except Exception as e:
                print(f"Feedback error: {e}")

        # 记录反馈延迟
        feedback_latency = time.time() - feedback_start
        self.latency_monitor.record_latency('feedback', feedback_latency)

    def _send_ready_signal(self):
        """发送就绪信号"""
        for feedback_module in self.feedback_modules:
            try:
                if hasattr(feedback_module, 'send_ready_signal'):
                    feedback_module.send_ready_signal()
                elif hasattr(feedback_module, 'send_heartbeat'):
                    feedback_module.send_heartbeat()
            except Exception as e:
                print(f"Ready signal error: {e}")

    def _print_prediction_result(self, result):
        """打印预测结果"""
        if not result.get('success', False):
            print(f"Prediction failed: {result.get('error', 'Unknown error')}")
            return

        predicted_class = result.get('predicted_class')
        confidence = result.get('confidence', 0.0)
        latency = result.get('latency', 0.0)
        marker = result.get('marker_value')

        status = "✓" if result.get('is_confident', False) else "⚠"

        print(f"{status} Class: {predicted_class} | Conf: {confidence:.3f} | "
              f"Latency: {latency:.3f}s | Marker: {marker}")

    def get_system_status(self):
        """获取系统状态"""
        return {
            'running': self.running,
            'eeg_connected': self.eeg_receiver.is_connected(),
            'marker_connected': self.marker_receiver.is_connected(),
            'buffer_info': self.buffer.get_buffer_info(),
            'latency_stats': self.latency_monitor.get_all_stats(),
            'prediction_stats': self.predictor.get_prediction_stats(),
            'feedback_stats': [module.get_stats() for module in self.feedback_modules]
        }

    def stop(self):
        """停止系统"""
        if not self.running:
            return

        print("Stopping Online BCI System...")
        self.running = False

        # 断开连接
        self.eeg_receiver.disconnect()
        self.marker_receiver.disconnect()

        for module in self.feedback_modules:
            module.disconnect()

        # 导出延迟数据
        self.latency_monitor.export_data("latency_data.json")

        print("System stopped")

def main():
    parser = argparse.ArgumentParser(description='Online MI BCI Classification System')
    parser.add_argument('--subject', type=int, default=1, help='Subject ID')
    parser.add_argument('--udp-host', default='localhost', help='UDP feedback host')
    parser.add_argument('--udp-port', type=int, default=12345, help='UDP feedback port')
    parser.add_argument('--serial-port', default='/dev/ttyUSB0', help='Serial port for feedback')
    parser.add_argument('--use-udp', action='store_true', default=True, help='Use UDP feedback')
    parser.add_argument('--use-serial', action='store_true', default=False, help='Use serial feedback')

    args = parser.parse_args()

    # 创建系统实例
    system = OnlineBCISystem(
        subject_id=args.subject,
        use_udp=args.use_udp,
        use_serial=args.use_serial,
        udp_host=args.udp_host,
        udp_port=args.udp_port,
        serial_port=args.serial_port
    )

    # 设置信号处理
    def signal_handler(sig, frame):
        print("\nReceived signal to stop...")
        system.stop()

    signal.signal(signal.SIGINT, signal_handler)

    # 启动系统
    system.start()

if __name__ == "__main__":
    main()