# BCI_online/feedback/udp_sender.py
"""
UDP发送器 - 通过UDP发送分类结果
"""
import socket
import json
import time
import threading

class UDPSender:
    def __init__(self, host='localhost', port=12345, auto_reconnect=True):
        """
        初始化UDP发送器

        Args:
            host: 目标主机地址
            port: 目标端口
            auto_reconnect: 是否自动重连
        """
        self.host = host
        self.port = port
        self.auto_reconnect = auto_reconnect

        self.sock = None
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
        """建立UDP连接"""
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # 设置非阻塞模式
            self.sock.setblocking(False)
            self.connected = True
            print(f"UDP sender connected to {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"Failed to create UDP socket: {e}")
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
                json_data = json.dumps(data)

                # 发送数据
                self.sock.sendto(json_data.encode('utf-8'), (self.host, self.port))

                self.stats['total_sent'] += 1
                self.stats['last_send_time'] = time.time()

                print(f"Sent prediction: class {data['predicted_class']} (confidence: {data['confidence']:.3f})")
                return True

        except Exception as e:
            print(f"Failed to send UDP data: {e}")
            self.stats['total_failed'] += 1
            self.connected = False
            return False

    def _format_prediction_data(self, prediction_result):
        """
        格式化预测数据为发送格式

        Args:
            prediction_result: 原始预测结果

        Returns:
            dict: 格式化的数据
        """
        # 提取关键信息
        formatted_data = {
            'timestamp': prediction_result.get('timestamp', time.time()),
            'predicted_class': prediction_result.get('predicted_class'),
            'confidence': prediction_result.get('confidence'),
            'is_confident': prediction_result.get('is_confident', False),
            'latency': prediction_result.get('latency', 0.0),
            'marker_value': prediction_result.get('marker_value'),
            'success': prediction_result.get('success', True)
        }

        # 添加概率分布（如果有）
        if 'probabilities' in prediction_result and prediction_result['probabilities'] is not None:
            formatted_data['probabilities'] = prediction_result['probabilities']

        return formatted_data

    def send_custom_message(self, message_dict):
        """
        发送自定义消息

        Args:
            message_dict: 消息字典

        Returns:
            bool: 发送是否成功
        """
        if not self.connected and self.auto_reconnect:
            self.connect()

        if not self.connected:
            return False

        try:
            with self.send_lock:
                # 添加时间戳
                message_dict['timestamp'] = time.time()
                json_data = json.dumps(message_dict)

                self.sock.sendto(json_data.encode('utf-8'), (self.host, self.port))
                return True

        except Exception as e:
            print(f"Failed to send custom UDP message: {e}")
            return False

    def send_heartbeat(self):
        """发送心跳包"""
        heartbeat_data = {
            'type': 'heartbeat',
            'sender': 'BCI_online',
            'timestamp': time.time()
        }
        return self.send_custom_message(heartbeat_data)

    def get_stats(self):
        """获取发送统计信息"""
        stats = self.stats.copy()
        stats['connected'] = self.connected
        stats['target'] = f"{self.host}:{self.port}"
        return stats

    def disconnect(self):
        """断开连接"""
        if self.sock:
            try:
                self.sock.close()
            except:
                pass
        self.connected = False
        print("UDP sender disconnected")

    def __del__(self):
        """析构函数"""
        self.disconnect()