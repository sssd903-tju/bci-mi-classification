"""
生成模拟 XDF 文件用于测试
用于测试 BCI_offline 的 XDF 加载功能

注: 由于 pyxdf 只有加载功能，本脚本使用 MNE 生成 FIFF 格式的测试数据
可以手动转换或通过 lsl_recorder 工具录制真实 LSL 流来生成 XDF 文件
"""
import os
import sys
from pathlib import Path
import numpy as np

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from shared.config.global_params import SFREQ, F_MIN, F_MAX, T_MIN, T_MAX

try:
    import mne
    from mne import Epochs, create_info
    from mne.io import RawArray
except ImportError:
    print("× MNE 未安装。请运行: pip install mne")
    sys.exit(1)

try:
    import pyxdf
    HAS_PYXDF_SAVE = hasattr(pyxdf, 'save_xdf')
except ImportError:
    HAS_PYXDF_SAVE = False
    print("⚠ pyxdf 不支持保存功能，将使用 MNE FIFF 格式")


def generate_mock_data_fiff(output_file: str = "data/mock_subject_1_raw.fif",
                            n_trials: int = 40,
                            n_channels: int = 22,
                            sfreq: int = SFREQ,
                            noise_level: float = 1e-4):
    """
    生成模拟 FIFF 文件（MNE 格式）
    
    Args:
        output_file: 输出文件路径
        n_trials: Trial 数量
        n_channels: 通道数
        sfreq: 采样率（Hz）
        noise_level: 噪声水平
    """
    print(f"生成模拟 FIFF 文件: {output_file}")
    print(f"  Trial 数: {n_trials}")
    print(f"  通道数: {n_channels}")
    print(f"  采样率: {sfreq} Hz\n")
    
    # 创建输出目录
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    # ---- 生成 EEG 数据 ----
    trial_duration = (T_MAX - T_MIN) * sfreq  # 样本数
    rest_duration = int(2 * sfreq)  # 2 秒休息
    cue_duration = int(0.5 * sfreq)  # 0.5 秒提示
    
    total_samples = int(n_trials * (trial_duration + rest_duration + cue_duration))
    
    print("生成 EEG 数据...")
    eeg_data = np.random.randn(n_channels, total_samples) * noise_level
    
    # 在某些通道添加 alpha 活动特征
    alpha_freq = 10  # Hz
    t = np.arange(total_samples) / sfreq
    alpha_signal = 0.5e-4 * np.sin(2 * np.pi * alpha_freq * t)
    eeg_data[0, :] += alpha_signal  # 通道 1 添加 alpha
    
    # ---- 生成事件 ----
    print("生成事件标记...")
    events = []
    stimulus_sequence = np.random.choice([1, 2], size=n_trials)  # 1: 左手, 2: 右手
    
    sample_idx = 0
    for trial_idx, stimulus_id in enumerate(stimulus_sequence):
        # Trial 开始时的标记
        event_sample = int(sample_idx + cue_duration)
        events.append([event_sample, 0, stimulus_id])
        
        sample_idx += int(cue_duration + trial_duration + rest_duration)
    
    events = np.array(events) if events else None
    
    # ---- 创建 MNE Raw 对象 ----
    print("创建 MNE Raw 对象...")
    ch_names = [f"Ch{i+1}" for i in range(n_channels)]
    ch_types = ['eeg'] * n_channels
    
    info = create_info(ch_names=ch_names, sfreq=sfreq, ch_types=ch_types)
    raw = RawArray(eeg_data, info)
    
    # ---- 保存为 FIFF 文件 ----
    print(f"保存 FIFF 文件...")
    try:
        raw.save(output_file, overwrite=True)
        file_size_mb = os.path.getsize(output_file) / 1024 / 1024
        print(f"✓ FIFF 文件已保存: {output_file}")
        print(f"  文件大小: {file_size_mb:.1f} MB")
        
        # 保存事件信息
        if events is not None:
            events_file = output_file.replace('.fif', '-eve.fif')
            mne.write_events(events_file, events)
            print(f"✓ 事件标记已保存: {events_file}")
        
        print()
        return True
    except Exception as e:
        print(f"× 保存失败: {e}\n")
        return False


def generate_mock_xdf(output_file: str = "data/mock_subject_1.xdf",
                     n_trials: int = 40,
                     n_channels: int = 22,
                     sfreq: int = SFREQ):
    """
    生成模拟 XDF 文件（如果 pyxdf 支持）
    """
    if not HAS_PYXDF_SAVE:
        print("⚠ 您的 pyxdf 版本不支持保存 XDF 文件")
        print("  建议使用以下方法生成 XDF 数据:\n")
        print("  方法 1: 使用 lsl_recorder 工具录制 LSL 流")
        print("    1. python scripts/launch_lsl_simulator.py  # 启动 LSL 模拟器")
        print("    2. lsl_recorder  # 录制 LSL 流")
        print()
        return False
    
    # 如果 pyxdf 支持 save，则使用上面的代码
    # （但目前看起来不支持，所以这个分支不会执行）
    return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="生成模拟数据文件")
    parser.add_argument("--output", type=str, default="data/mock_subject_1_raw.fif",
                       help="输出文件路径 (default: data/mock_subject_1_raw.fif)")
    parser.add_argument("--trials", type=int, default=40,
                       help="Trial 数量 (default: 40)")
    parser.add_argument("--channels", type=int, default=22,
                       help="EEG 通道数 (default: 22)")
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("模拟数据文件生成工具")
    print("="*60 + "\n")
    
    success = generate_mock_data_fiff(
        output_file=args.output,
        n_trials=args.trials,
        n_channels=args.channels
    )
    
    if success:
        print("✓ 生成完成！\n")
        print("下一步可以:")
        print(f"  1. 使用 MNE 加载数据进行处理")
        print(f"  2. 将 FIFF 转换为其他格式使用")
        print(f"\n如需 XDF 格式，可以:")
        print(f"  1. 使用 lsl_recorder 录制真实 LSL 流")
        print(f"  2. 或在 MATLAB/Python 中手动转换")
        print()


if __name__ == "__main__":
    main()

