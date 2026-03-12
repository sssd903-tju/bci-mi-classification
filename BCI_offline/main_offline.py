# BCI_offline/main_offline.py
import os
import sys
from pathlib import Path
import numpy as np
import scipy.signal as signal
import joblib
import mne
import argparse

import moabb
from moabb.datasets import BNCI2014_001
from mne import Epochs, find_events

try:
    import pyxdf
except ImportError:
    pyxdf = None

# 导入全局参数
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from shared.config.global_params import (
    SFREQ, F_MIN, F_MAX, T_MIN, T_MAX, BASELINE, CSP_COMPONENTS
)
print("Running the latest version of the code (with _ensure_raw)...")

def load_xdf_data(xdf_file: str, subject_id: int = 1):
    """
    从 XDF 文件加载自采数据
    
    Args:
        xdf_file: XDF 文件路径
        subject_id: 被试编号
    
    Returns:
        tuple: (X_train, y_train, X_test, y_test) 或抛出异常
    """
    if pyxdf is None:
        raise ImportError("pyxdf 未安装。请运行: pip install pyxdf")
    
    if not os.path.exists(xdf_file):
        raise FileNotFoundError(f"XDF 文件不存在: {xdf_file}")
    
    print(f"\n加载 XDF 文件: {xdf_file}")
    
    # 读取 XDF 文件
    streams, _ = pyxdf.load_xdf(xdf_file)
    
    # 查找 EEG 流和标记流
    eeg_stream = None
    marker_stream = None
    
    for stream in streams:
        if stream['info']['type'][0] == 'EEG':
            eeg_stream = stream
        elif stream['info']['type'][0] == 'Markers':
            marker_stream = stream
    
    if eeg_stream is None:
        raise ValueError("XDF 文件中未找到 EEG 流")
    
    if marker_stream is None:
        print("警告: XDF 文件中未找到标记流，将无法正确对齐数据")
    
    # 提取 EEG 数据
    eeg_data = eeg_stream['time_series'].T  # (channels, times)
    eeg_timestamps = eeg_stream['time_stamps']
    fs = float(eeg_stream['info']['nominal_srate'][0])
    
    print(f"EEG 数据: {eeg_data.shape} @ {fs} Hz")
    
    # 提取标记
    if marker_stream is not None:
        markers = marker_stream['time_series']
        marker_times = marker_stream['time_stamps']
        
        # 解析标记
        events = []
        for i, marker in enumerate(markers.flatten()):
            marker_str = str(marker)
            # 解析标记格式: "trial_start:1_left_hand" 或 "left_hand:1"
            if 'trial_start' in marker_str or 'left_hand' in marker_str or 'right_hand' in marker_str:
                # 确定事件 ID
                if 'left_hand' in marker_str or marker_str.count('1') > 0:
                    event_id = 1
                elif 'right_hand' in marker_str or marker_str.count('2') > 0:
                    event_id = 2
                else:
                    continue
                
                # 时间转换为样本号
                sample_num = int((marker_times[i] - eeg_timestamps[0]) * fs)
                if 0 <= sample_num < eeg_data.shape[1]:
                    events.append([sample_num, 0, event_id])
        
        events = np.array(events) if events else None
        print(f"检测到 {len(events) if events is not None else 0} 个标记")
    else:
        events = None
    
    if events is None or len(events) < 10:
        raise ValueError("标记数量不足，无法创建有效的 epochs")
    
    # 创建 MNE Raw 对象
    info = mne.create_info(
        ch_names=[f"Ch{i+1}" for i in range(eeg_data.shape[0])],
        sfreq=fs,
        ch_types='eeg'
    )
    raw = mne.io.RawArray(eeg_data, info)
    
    # 提取 epochs
    event_id_dict = {1: 'left_hand', 2: 'right_hand'}
    epochs = Epochs(raw, events, event_id_dict,
                   tmin=T_MIN, tmax=T_MAX,
                   baseline=None, preload=True, verbose=False)
    
    X = epochs.get_data()  # (trials, channels, times)
    y = epochs.events[:, -1] - 1  # 转为 0/1 标签
    
    print(f"提取 epochs: {X.shape[0]} trials")
    
    # 简单地将数据分为训练集和测试集（70/30 split）
    n_trials = X.shape[0]
    split_idx = int(n_trials * 0.7)
    
    X_train = X[:split_idx]
    y_train = y[:split_idx]
    X_test = X[split_idx:]
    y_test = y[split_idx:]
    
    print(f"训练集: {X_train.shape[0]}, 测试集: {X_test.shape[0]}\n")
    
    return X_train, y_train, X_test, y_test


def _ensure_raw(data, session_name=""):
    """
    将 session 数据统一为单个 Raw 对象。
    如果 data 已经是 Raw 对象，直接返回；
    如果 data 是包含多个 Raw 的字典（或类似对象），则合并它们。
    """
    print(f"    _ensure_raw: type(data) = {type(data)}")
    if isinstance(data, mne.io.BaseRaw):
        print(f"    _ensure_raw: data is already a Raw object.")
        return data
    # 检查是否具有 values 属性（如 dict 或 OrderedDict）
    if hasattr(data, 'values'):
        print(f"    _ensure_raw: data has .values(), trying to merge runs...")
        values = list(data.values())
        print(f"    _ensure_raw: number of items = {len(values)}")
        if values and all(isinstance(v, mne.io.BaseRaw) for v in values):
            print(f"    Session {session_name}: merging {len(values)} runs.")
            return mne.concatenate_raws(values)
    # 如果无法处理，抛出异常
    raise TypeError(f"Unsupported data type for session {session_name}: {type(data)}. "
                    "Expected Raw object or dict of Raw objects.")

def train_for_subject(subject_id, use_xdf: bool = False, xdf_file: str = None):
    """为单个受试者训练模型并保存"""
    print(f"\n===== Processing subject {subject_id} =====")

    # ---- 加载数据 ----
    if use_xdf and xdf_file:
        # 从 XDF 文件加载自采数据
        try:
            X_train, y_train, X_test, y_test = load_xdf_data(xdf_file, subject_id)
            fs = SFREQ
        except Exception as e:
            print(f"× XDF 加载失败: {e}")
            print("★ 切换到 MOABB 数据集...")
            use_xdf = False
    
    if not use_xdf:
        # 从 MOABB 加载公开数据集
        print("从 MOABB 加载公开数据集...")
        
        # 加载数据集（不尝试 merge_runs，后续手动合并）
        dataset = BNCI2014_001()
        raws = dataset.get_data(subjects=[subject_id])

        sessions = list(raws[subject_id].keys())
        print(f"Available sessions: {sessions}")

        # 将训练和测试 session 统一为 Raw 对象
        train_raw = _ensure_raw(raws[subject_id][sessions[0]], session_name=sessions[0])
        test_raw = _ensure_raw(raws[subject_id][sessions[1]], session_name=sessions[1])

        print(f"train_raw type after _ensure_raw: {type(train_raw)}")
        print(f"test_raw type after _ensure_raw: {type(test_raw)}")

        # ----- 查找刺激通道 -----
        stim_channel = None
        for ch in train_raw.ch_names:
            if 'STI' in ch.upper():
                stim_channel = ch
                break
        if stim_channel is None:
            raise ValueError("No stimulation channel found. Please check dataset.")
        print(f"Using stimulation channel: {stim_channel}")

        # ----- 提取事件并确认 ID -----
        events_train = find_events(train_raw, stim_channel=stim_channel)
        unique_ids = np.unique(events_train[:, -1])
        print(f"Unique event IDs in training data: {unique_ids}")
        # 假设最小的两个 ID 分别对应左手和右手
        if len(unique_ids) >= 2:
            id_left = unique_ids[0]
            id_right = unique_ids[1]
        else:
            raise ValueError("Not enough event types found.")
        event_id = {'left_hand': id_left, 'right_hand': id_right}
        print(f"Mapping events: left={id_left}, right={id_right}")

        # ----- 提取 epochs -----
        epochs_train = Epochs(train_raw, events_train, event_id,
                              tmin=T_MIN, tmax=T_MAX,
                              baseline=None, preload=True, verbose=False)
        X_train = epochs_train.get_data()  # (trials, channels, times)
        y_train = epochs_train.events[:, -1] - min(unique_ids)  # 转为 0/1 标签

        events_test = find_events(test_raw, stim_channel=stim_channel)
        epochs_test = Epochs(test_raw, events_test, event_id,
                             tmin=T_MIN, tmax=T_MAX,
                             baseline=None, preload=True, verbose=False)
        X_test = epochs_test.get_data()
        y_test = epochs_test.events[:, -1] - min(unique_ids)

        fs = train_raw.info['sfreq']

    print(f"Train trials: {X_train.shape[0]}, Test trials: {X_test.shape[0]}")

    # ----- 手动滤波（因果滤波，与在线系统一致） -----
    fs = train_raw.info['sfreq']  # 采样率
    b, a = signal.butter(5, [F_MIN, F_MAX], btype='band', fs=fs)

    # 保存滤波器系数供在线使用
    os.makedirs('preprocessing', exist_ok=True)
    filter_path = os.path.join('preprocessing', f'filter_coeffs_subj{subject_id}.npz')
    np.savez(filter_path, b=b, a=a, fs=fs, fmin=F_MIN, fmax=F_MAX)
    print(f"Filter coefficients saved to {filter_path}")

    # 对训练和测试数据进行因果滤波
    X_train_filt = np.array([signal.lfilter(b, a, x, axis=1) for x in X_train])
    X_test_filt = np.array([signal.lfilter(b, a, x, axis=1) for x in X_test])

    # ----- 可选：基线校正 -----
    if BASELINE is not None:
        baseline_samples = int(BASELINE * fs)
        baseline_mean_train = np.mean(X_train_filt[:, :, :baseline_samples], axis=2, keepdims=True)
        baseline_mean_test = np.mean(X_test_filt[:, :, :baseline_samples], axis=2, keepdims=True)
        X_train_filt -= baseline_mean_train
        X_test_filt -= baseline_mean_test
        print("Baseline correction applied.")

    # ----- 训练 CSP + LDA -----
    from sklearn.pipeline import make_pipeline
    from mne.decoding import CSP
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA

    csp = CSP(n_components=CSP_COMPONENTS, reg=None, log=True)
    lda = LDA()
    pipeline = make_pipeline(csp, lda)
    pipeline.fit(X_train_filt, y_train)

    # 评估测试集性能
    y_pred = pipeline.predict(X_test_filt)
    acc = np.mean(y_pred == y_test)
    print(f"Test accuracy: {acc:.4f}")

    # 保存完整 pipeline
    os.makedirs('models', exist_ok=True)
    model_path = os.path.join('models', f'subject_{subject_id}_csp_lda.pkl')
    joblib.dump(pipeline, model_path)
    print(f"Model saved to {model_path}")

    return pipeline, acc

if __name__ == "__main__":
    # 添加命令行参数支持
    parser = argparse.ArgumentParser(description="BCI 离线训练模块")
    parser.add_argument("--subject", type=int, default=1,
                       help="被试编号 (default: 1)")
    parser.add_argument("--xdf-file", type=str, default=None,
                       help="XDF 文件路径（用于自采数据）")
    parser.add_argument("--use-moabb", action="store_true", default=True,
                       help="使用 MOABB 公开数据集（default）")
    
    args = parser.parse_args()
    
    # 确保所需目录存在
    os.makedirs('models', exist_ok=True)
    os.makedirs('preprocessing', exist_ok=True)
    
    print("\n" + "="*70)
    print("BCI 离线训练模块")
    print("="*70 + "\n")
    
    # 决定数据来源
    use_xdf = args.xdf_file is not None
    
    if use_xdf:
        print(f"数据来源: XDF 文件")
        print(f"文件路径: {args.xdf_file}\n")
    else:
        print(f"数据来源: MOABB 公开数据集 (BNCI2014-001)\n")
    
    # 训练受试者
    subjects = [args.subject]
    for subj in subjects:
        try:
            train_for_subject(subj, use_xdf=use_xdf, xdf_file=args.xdf_file)
        except Exception as e:
            print(f"\n× 训练失败: {e}")