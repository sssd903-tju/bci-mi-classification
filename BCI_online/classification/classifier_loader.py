# BCI_online/classification/classifier_loader.py
"""
分类器加载器 - 加载离线训练好的模型
"""
import os
import joblib
try:
    import torch
except ImportError:
    torch = None
import numpy as np

class ClassifierLoader:
    def __init__(self, model_path, model_type='sklearn'):
        """
        初始化分类器加载器

        Args:
            model_path: 模型文件路径
            model_type: 模型类型 ('sklearn', 'pytorch', 'tensorflow')
        """
        self.model_path = model_path
        self.model_type = model_type
        self.model = None
        self.device = None

        self.load_model()

    def load_model(self):
        """加载模型"""
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Model file not found: {self.model_path}")

        print(f"Loading {self.model_type} model from {self.model_path}")

        if self.model_type == 'sklearn':
            self.model = joblib.load(self.model_path)
            print("Sklearn model loaded successfully")

        elif self.model_type == 'pytorch':
            self.model = torch.load(self.model_path, map_location='cpu')
            self.model.eval()  # 设置为评估模式

            # 确定设备
            if torch.cuda.is_available():
                self.device = torch.device('cuda')
                self.model.to(self.device)
                print("PyTorch model loaded on GPU")
            else:
                self.device = torch.device('cpu')
                print("PyTorch model loaded on CPU")

        elif self.model_type == 'tensorflow':
            # TensorFlow/Keras模型加载
            import tensorflow as tf
            self.model = tf.keras.models.load_model(self.model_path)
            print("TensorFlow model loaded successfully")

        else:
            raise ValueError(f"Unsupported model type: {self.model_type}")

    def predict(self, X):
        """
        进行预测

        Args:
            X: 输入数据，形状根据模型类型而定

        Returns:
            预测结果
        """
        if self.model is None:
            raise ValueError("Model not loaded")

        if self.model_type == 'sklearn':
            # sklearn模型期望 (n_samples, n_features) 或 (n_epochs, n_channels, n_times)
            return self._predict_sklearn(X)

        elif self.model_type == 'pytorch':
            return self._predict_pytorch(X)

        elif self.model_type == 'tensorflow':
            return self._predict_tensorflow(X)

    def _predict_sklearn(self, X):
        """sklearn模型预测"""
        # 处理不同输入形状
        original_shape = X.shape

        if len(original_shape) == 3:  # (n_epochs, n_channels, n_times)
            # 对于CSP+LDA，需要展平为 (n_epochs, n_features)
            n_epochs, n_channels, n_times = original_shape
            X_flat = X.reshape(n_epochs, -1)
            predictions = self.model.predict(X_flat)
            probabilities = self.model.predict_proba(X_flat) if hasattr(self.model, 'predict_proba') else None

        elif len(original_shape) == 2:  # (n_channels, n_times) - 单epoch
            X_flat = X.reshape(1, -1)
            predictions = self.model.predict(X_flat)
            probabilities = self.model.predict_proba(X_flat) if hasattr(self.model, 'predict_proba') else None

        else:
            raise ValueError(f"Unsupported input shape for sklearn model: {original_shape}")

        return {
            'predictions': predictions,
            'probabilities': probabilities,
            'input_shape': original_shape
        }

    def _predict_pytorch(self, X):
        """PyTorch模型预测"""
        # 转换为tensor
        if isinstance(X, np.ndarray):
            X_tensor = torch.from_numpy(X).float()
        else:
            X_tensor = X

        # 添加批次维度如果需要
        if X_tensor.dim() == 2:  # (n_channels, n_times)
            X_tensor = X_tensor.unsqueeze(0)  # (1, n_channels, n_times)
        elif X_tensor.dim() == 3:  # (n_epochs, n_channels, n_times)
            pass  # 已经是正确的形状

        X_tensor = X_tensor.to(self.device)

        with torch.no_grad():
            outputs = self.model(X_tensor)

            # 处理不同输出格式
            if isinstance(outputs, torch.Tensor):
                if outputs.dim() == 1:  # 单样本
                    predictions = torch.argmax(outputs).item()
                    probabilities = torch.softmax(outputs, dim=0).cpu().numpy()
                else:  # 多样本
                    predictions = torch.argmax(outputs, dim=1).cpu().numpy()
                    probabilities = torch.softmax(outputs, dim=1).cpu().numpy()
            else:
                # 处理其他可能的输出格式
                predictions = outputs
                probabilities = None

        return {
            'predictions': predictions,
            'probabilities': probabilities,
            'input_shape': X.shape
        }

    def _predict_tensorflow(self, X):
        """TensorFlow模型预测"""
        # 确保输入形状正确
        if len(X.shape) == 2:  # (n_channels, n_times)
            X = X[np.newaxis, ...]  # 添加批次维度

        predictions = self.model.predict(X)

        # 处理预测结果
        if predictions.shape[-1] > 1:  # 多类别概率
            pred_classes = np.argmax(predictions, axis=-1)
            probabilities = predictions
        else:  # 二分类概率
            pred_classes = (predictions > 0.5).astype(int).flatten()
            probabilities = predictions

        return {
            'predictions': pred_classes,
            'probabilities': probabilities,
            'input_shape': X.shape
        }

    def get_model_info(self):
        """获取模型信息"""
        info = {
            'model_type': self.model_type,
            'model_path': self.model_path,
            'loaded': self.model is not None
        }

        if self.model_type == 'sklearn':
            info['model_class'] = str(type(self.model).__name__)
            if hasattr(self.model, 'classes_'):
                info['classes'] = self.model.classes_.tolist()

        elif self.model_type == 'pytorch':
            info['device'] = str(self.device)
            info['model_class'] = str(type(self.model).__name__)

        return info