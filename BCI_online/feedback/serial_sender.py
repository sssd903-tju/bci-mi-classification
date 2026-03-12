# BCI_online/feedback/serial_sender.py
"""
串口发送器 - 通过串口发送分类结果
"""
import serial
import json
import time
import threading

class SerialSender:
    def __init__(self, port='/dev/ttyUSB0', baudrate=115200, timeout=1.0, auto_reconnect=True):
        """
        初始化串口发送器

        Args:
            port: 串口设备路径
            baudrate: 波特率
            timeout: 超时时间
            auto_reconnect: 是否自动重连
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.auto_reconnect = auto_reconnect

        self.ser = None
        self.connected = False
        self.send_lock = threading.Lock()

        # 统计信息
        self.stats = {
            'total_sent': 0,
            'total_failed': 0,
            'last_send_time': None
        }

        self.connect()

    def connect(self):
        """建立串口连接"""
        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                write_timeout=self.timeout
            )
            self.connected = True
            print(f"Serial sender connected to {self.port} at {self.baudrate} baud")
            return True
        except Exception as e:
            print(f"Failed to connect to serial port {self.port}: {e}")
            self.connected = False
            return False

    def send_prediction(self, prediction_result):
        """
        发送预测结果

        Args:
            prediction_result: 预测结果字典

        Returns:
            bool: 发送是否成功
        """
        if not self.connected and self.auto_reconnect:
            self.connect()

        if not self.connected:
            self.stats['total_failed'] += 1
            return False

        try:
            with self.send_lock:
                # 准备发送数据
                data = self._format_prediction_data(prediction_result)
                json_data = json.dumps(data) + '\n'  # 添加换行符作为消息分隔符

                # 发送数据
                self.ser.write(json_data.encode('utf-8'))
                self.ser.flush()  # 确保数据发送完成

                self.stats['total_sent'] += 1
                self.stats['last_send_time'] = time.time()

                print(f"Sent prediction via serial: class {data['predicted_class']} (confidence: {data['confidence']:.3f})")
                return True

        except Exception as e:
            print(f"Failed to send serial data: {e}")
            self.stats['total_failed'] += 1
            self.connected = False
            return False

    def _format_prediction_data(self, prediction_result):
        """
        格式化预测数据为紧凑的发送格式

        Args:
            prediction_result: 原始预测结果

        Returns:
            dict: 格式化的数据
        """
        # 提取关键信息，使用简短的键名以减少传输数据量
        formatted_data = {
            't': prediction_result.get('timestamp', time.time()),
            'cls': prediction_result.get('predicted_class'),
            'conf': round(prediction_result.get('confidence', 0.0), 3),
            'ok': prediction_result.get('is_confident', False),
            'lat': round(prediction_result.get('latency', 0.0), 3),
            'marker': prediction_result.get('marker_value'),
            'success': prediction_result.get('success', True)
        }

        return formatted_data

    def send_simple_command(self, command, value=None):
        """
        发送简单命令

        Args:
            command: 命令字符串
            value: 命令值（可选）

        Returns:
            bool: 发送是否成功
        """
        if not self.connected and self.auto_reconnect:
            self.connect()

        if not self.connected:
            return False

        try:
            with self.send_lock:
                if value is not None:
                    message = f"{command}:{value}\n"
                else:
                    message = f"{command}\n"

                self.ser.write(message.encode('utf-8'))
                self.ser.flush()

                print(f"Sent serial command: {message.strip()}")
                return True

        except Exception as e:
            print(f"Failed to send serial command: {e}")
            return False

    def send_class_signal(self, class_id):
        """
        发送分类信号（简化格式）

        Args:
            class_id: 分类ID

        Returns:
            bool: 发送是否成功
        """
        return self.send_simple_command("CLASS", class_id)

    def send_ready_signal(self):
        """发送就绪信号"""
        return self.send_simple_command("READY")

    def send_error_signal(self):
        """发送错误信号"""
        return self.send_simple_command("ERROR")

    def read_response(self, timeout=1.0):
        """
        读取串口响应

        Args:
            timeout: 读取超时时间

        Returns:
            str: 响应字符串或None
        """
        if not self.connected:
            return None

        try:
            start_time = time.time()
            response = ""

            while time.time() - start_time < timeout:
                if self.ser.in_waiting > 0:
                    char = self.ser.read().decode('utf-8', errors='ignore')
                    if char == '\n':
                        return response.strip()
                    response += char

            return response.strip() if response else None

        except Exception as e:
            print(f"Error reading serial response: {e}")
            return None

    def get_stats(self):
        """获取发送统计信息"""
        stats = self.stats.copy()
        stats['connected'] = self.connected
        stats['port'] = self.port
        stats['baudrate'] = self.baudrate
        return stats

    def disconnect(self):
        """断开连接"""
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
            except:
                pass
        self.connected = False
        print("Serial sender disconnected")

    def __del__(self):
        """析构函数"""
        self.disconnect()