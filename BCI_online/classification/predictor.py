# BCI_online/classification/predictor.py
"""
预测器 - 对实时epoch进行预测并处理结果
"""
import numpy as np
import time
from .classifier_loader import ClassifierLoader

class Predictor:
    def __init__(self, model_path, model_type='sklearn', confidence_threshold=0.5):
        """
        初始化预测器

        Args:
            model_path: 模型路径
            model_type: 模型类型
            confidence_threshold: 置信度阈值
        """
        self.classifier = ClassifierLoader(model_path, model_type)
        self.confidence_threshold = confidence_threshold

        # 预测历史
        self.prediction_history = []
        self.max_history = 100  # 保留最近100个预测

        # 性能统计
        self.stats = {
            'total_predictions': 0,
            'avg_latency': 0.0,
            'latencies': []
        }

    def predict_epoch(self, epoch_data, epoch_info=None):
        """
        对单个epoch进行预测

        Args:
            epoch_data: epoch数据，形状为 (n_channels, n_times)
            epoch_info: epoch信息字典

        Returns:
            dict: 预测结果
        """
        start_time = time.time()

        try:
            # 进行预测
            result = self.classifier.predict(epoch_data)

            # 计算延迟
            latency = time.time() - start_time
            self.stats['total_predictions'] += 1
            self.stats['latencies'].append(latency)
            self.stats['avg_latency'] = np.mean(self.stats['latencies'][-100:])  # 最近100个的平均值

            # 处理预测结果
            prediction_result = self._process_prediction_result(result, epoch_info, latency)

            # 添加到历史
            self.prediction_history.append(prediction_result)
            if len(self.prediction_history) > self.max_history:
                self.prediction_history.pop(0)

            return prediction_result

        except Exception as e:
            error_result = {
                'success': False,
                'error': str(e),
                'timestamp': time.time(),
                'latency': time.time() - start_time
            }
            print(f"Prediction error: {e}")
            return error_result

    def _process_prediction_result(self, raw_result, epoch_info, latency):
        """
        处理原始预测结果

        Args:
            raw_result: 原始预测结果
            epoch_info: epoch信息
            latency: 预测延迟

        Returns:
            dict: 处理后的预测结果
        """
        predictions = raw_result['predictions']
        probabilities = raw_result['probabilities']

        # 处理单样本预测
        if np.isscalar(predictions):
            predictions = np.array([predictions])
            if probabilities is not None:
                probabilities = np.array([probabilities])

        # 获取预测类别和置信度
        predicted_class = predictions[0] if len(predictions) > 0 else None
        confidence = None

        if probabilities is not None and len(probabilities) > 0:
            if probabilities.ndim == 1:
                # 单样本概率分布
                confidence = np.max(probabilities)
                predicted_class = np.argmax(probabilities)
            else:
                # 多样本概率分布
                confidence = np.max(probabilities[0])
                predicted_class = np.argmax(probabilities[0])

        # 判断是否置信
        is_confident = confidence >= self.confidence_threshold if confidence is not None else True

        # 构建结果字典
        result = {
            'success': True,
            'predicted_class': int(predicted_class) if predicted_class is not None else None,
            'confidence': float(confidence) if confidence is not None else None,
            'is_confident': is_confident,
            'probabilities': probabilities.tolist() if probabilities is not None else None,
            'timestamp': time.time(),
            'latency': latency,
            'input_shape': raw_result.get('input_shape')
        }

        # 添加epoch信息
        if epoch_info:
            result.update({
                'marker_value': epoch_info.get('marker_value'),
                'marker_timestamp': epoch_info.get('marker_timestamp'),
                'epoch_start_time': epoch_info.get('epoch_start_time'),
                'epoch_end_time': epoch_info.get('epoch_end_time'),
                'baseline_corrected': epoch_info.get('baseline_corrected', False)
            })

        return result

    def predict_batch(self, epoch_batch, epoch_infos=None):
        """
        批量预测多个epoch

        Args:
            epoch_batch: epoch批次，形状为 (n_epochs, n_channels, n_times)
            epoch_infos: epoch信息列表

        Returns:
            list: 预测结果列表
        """
        results = []

        for i, epoch_data in enumerate(epoch_batch):
            epoch_info = epoch_infos[i] if epoch_infos and i < len(epoch_infos) else None
            result = self.predict_epoch(epoch_data, epoch_info)
            results.append(result)

        return results

    def get_recent_predictions(self, n_recent=10):
        """
        获取最近的预测结果

        Args:
            n_recent: 返回最近多少个预测

        Returns:
            list: 最近的预测结果
        """
        return self.prediction_history[-n_recent:] if self.prediction_history else []

    def get_prediction_stats(self):
        """
        获取预测统计信息

        Returns:
            dict: 统计信息
        """
        if not self.stats['latencies']:
            return self.stats

        latencies = np.array(self.stats['latencies'])

        stats = self.stats.copy()
        stats.update({
            'min_latency': float(np.min(latencies)),
            'max_latency': float(np.max(latencies)),
            'median_latency': float(np.median(latencies)),
            'latency_std': float(np.std(latencies)),
            'recent_avg_latency': float(np.mean(latencies[-20:])) if len(latencies) >= 20 else stats['avg_latency']
        })

        return stats

    def clear_history(self):
        """清空预测历史"""
        self.prediction_history.clear()
        self.stats = {
            'total_predictions': 0,
            'avg_latency': 0.0,
            'latencies': []
        }

    def set_confidence_threshold(self, threshold):
        """
        设置置信度阈值

        Args:
            threshold: 新的阈值
        """
        self.confidence_threshold = threshold
        print(f"Confidence threshold set to {threshold}")