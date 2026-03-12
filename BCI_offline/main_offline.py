# BCI_offline/main_offline.py
import os
import sys
from pathlib import Path
import numpy as np
import scipy.signal as signal
import joblib

import moabb
from moabb.datasets import BNCI2014_001
from mne import Epochs, find_events

# 导入全局参数 - 添加项目根目录到 sys.path 用于运行
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from shared.config.global_params import (
    SFREQ, F_MIN, F_MAX, T_MIN, T_MAX, BASELINE, CSP_COMPONENTS
)

def train_for_subject(subject_id):
    """为单个受试者训练模型并保存"""
    print(f"\n===== Processing subject {subject_id} =====")

    # 加载数据集
    dataset = BNCI2014_001()
    raws = dataset.get_data(subjects=[subject_id])

    # 查看可用的 sessions
    sessions = list(raws[subject_id].keys())
    print(f"Available sessions: {sessions}")

    # 假设第一个 session 用于训练，第二个用于测试（可根据需要调整）
    train_raw = raws[subject_id][sessions[0]]
    test_raw = raws[subject_id][sessions[1]]

    # 动态查找刺激通道
    stim_channel = None
    for ch in train_raw.ch_names:
        if 'STI' in ch.upper():
            stim_channel = ch
            break
    if stim_channel is None:
        raise ValueError("No stimulation channel found. Please check dataset.")
    print(f"Using stimulation channel: {stim_channel}")

    # 定义事件 ID（需根据数据集实际情况确认，这里假设左右手分别为 1,2）
    event_id = {'left_hand': 1, 'right_hand': 2}

    # 从训练 raw 中提取 epochs
    events_train = find_events(train_raw, stim_channel=stim_channel)
    epochs_train = Epochs(train_raw, events_train, event_id,
                          tmin=T_MIN, tmax=T_MAX,
                          baseline=None, preload=True, verbose=False)
    X_train = epochs_train.get_data()  # (trials, channels, times)
    y_train = epochs_train.events[:, -1] - 1  # 转为 0/1 标签

    # 从测试 raw 中提取 epochs
    events_test = find_events(test_raw, stim_channel=stim_channel)
    epochs_test = Epochs(test_raw, events_test, event_id,
                         tmin=T_MIN, tmax=T_MAX,
                         baseline=None, preload=True, verbose=False)
    X_test = epochs_test.get_data()
    y_test = epochs_test.events[:, -1] - 1

    print(f"Train trials: {X_train.shape[0]}, Test trials: {X_test.shape[0]}")

    # ---- 手动滤波（与在线系统完全一致） ----
    fs = train_raw.info['sfreq']  # 采样率
    # 设计 Butterworth 带通滤波器（5阶）
    b, a = signal.butter(5, [F_MIN, F_MAX], btype='band', fs=fs)

    # 保存滤波器系数供在线使用
    np.savez(os.path.join('preprocessing', f'filter_coeffs_subj{subject_id}.npz'),
             b=b, a=a, fs=fs, fmin=F_MIN, fmax=F_MAX)
    print("Filter coefficients saved.")

    # 对训练和测试数据进行因果滤波（与实时使用的 lfilter 一致）
    X_train_filt = np.array([signal.lfilter(b, a, x, axis=1) for x in X_train])
    X_test_filt = np.array([signal.lfilter(b, a, x, axis=1) for x in X_test])

    # 可选：基线校正（如果 BASELINE 不为 None）
    if BASELINE is not None:
        baseline_samples = int(BASELINE * fs)
        # 对每个 trial 减去基线段的均值
        baseline_mean_train = np.mean(X_train_filt[:, :, :baseline_samples], axis=2, keepdims=True)
        baseline_mean_test = np.mean(X_test_filt[:, :, :baseline_samples], axis=2, keepdims=True)
        X_train_filt -= baseline_mean_train
        X_test_filt -= baseline_mean_test
        print("Baseline correction applied.")

    # ---- 训练 CSP + LDA ----
    from sklearn.pipeline import make_pipeline
    from mne.decoding import CSP
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA

    csp = CSP(n_components=CSP_COMPONENTS, reg=None)
    lda = LDA()
    pipeline = make_pipeline(csp, lda)
    pipeline.fit(X_train_filt, y_train)

    # 评估测试集性能
    y_pred = pipeline.predict(X_test_filt)
    acc = np.mean(y_pred == y_test)
    print(f"Test accuracy: {acc:.4f}")

    # 保存完整 pipeline
    model_path = os.path.join('models', f'subject_{subject_id}_csp_lda.pkl')
    joblib.dump(pipeline, model_path)
    print(f"Model saved to {model_path}")

    return pipeline, acc

if __name__ == "__main__":
    # 确保所需目录存在
    os.makedirs('models', exist_ok=True)
    os.makedirs('preprocessing', exist_ok=True)

    # 可以在这里指定要训练的受试者列表
    subjects = [1]  # 先训练受试者 1，后续可扩展
    for subj in subjects:
        train_for_subject(subj)