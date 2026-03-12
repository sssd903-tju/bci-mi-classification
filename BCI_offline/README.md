# BCI_offline/ —— 离线训练与验证

作用：使用历史数据（如MOABB数据集或自采离线数据）训练分类模型，并进行交叉验证，确保模型性能。

## 关键文件

- **config/params.py**：定义所有预处理参数（如滤波频带 8-30 Hz、采样率 250 Hz、epoch窗口 [0, 4] s 等）。这些参数必须与在线系统完全一致，因此建议在 shared/config 中统一管理。
- **preprocessing/filters.py**：设计滤波器并保存系数（如 scipy.signal.butter 的 b, a），在线系统直接加载这些系数以保证滤波一致性。
- **features/csp.py**：训练CSP并保存投影矩阵（CSP对象本身可保存为pkl）。
- **models/**：保存训练好的完整管道（如 joblib.dump(pipeline, 'csp_lda_model.pkl')），包括CSP和LDA。对于深度学习，保存权重和结构。
- **evaluation/cross_val.py**：使用MOABB或sklearn进行离线评估，输出准确率、混淆矩阵等。
- **main_offline.py**：整合上述步骤，运行一次即可得到最终模型和评估报告。

## 详细实现

1. **共享配置文件 shared/config/global_params.py**：定义所有跨模块共用的参数，如采样率、滤波频带、epoch窗口等，确保离线与在线系统参数一致。

2. **离线训练脚本 main_offline.py**：
   - 加载指定受试者的数据（以受试者 1 为例）
   - 手动应用与在线系统一致的预处理（因果滤波、epoch 提取）
   - 训练 CSP+LDA 模型
   - 保存模型和滤波器系数

3. **评估脚本 evaluation/cross_val.py**：使用 MOABB 的 CrossSessionEvaluation 对 CSP+LDA 进行交叉验证，以验证模型性能。