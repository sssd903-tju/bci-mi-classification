# shared/config/global_params.py
"""
全局参数配置（离线、在线、刺激共用）
"""

# 数据参数
SFREQ = 250               # 采样率 (Hz) - 根据数据集 BNCI2014-001 设定
F_MIN = 8                  # 带通滤波下限 (Hz)
F_MAX = 30                 # 带通滤波上限 (Hz)
T_MIN = 0                   # epoch 起始时间 (s, 相对于事件)
T_MAX = 4                   # epoch 结束时间 (s)
BASELINE = None             # 基线校正时长 (s), None 表示不校正

# CSP 参数
CSP_COMPONENTS = 8          # CSP 成分数

# 在线系统参数
BUFFER_LEN = int(T_MAX * SFREQ)   # 实时缓冲区长度 (样本数)