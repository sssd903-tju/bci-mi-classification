"""
BCI 系统快速参考指南
===================

📌 最常用的命令
"""

# 1️⃣ 演示模式（最快体验）
python BCI_stim/main_stim.py --mode demo --trials 10

# 2️⃣ 生成测试数据
python scripts/generate_mock_xdf.py --trials 30

# 3️⃣ 使用 MOABB 数据进行离线训练
python BCI_offline/main_offline.py --subject 1

# 4️⃣ 使用自采数据进行离线训练
python BCI_offline/main_offline.py --subject 1 --xdf-file data/mock_subject_1_raw.fif

# 5️⃣ 在线实时处理（需要 EEG 设备）
python BCI_online/main_online.py --subject 1


🔑 关键文件位置
"""

全局参数配置:
  shared/config/global_params.py

训练好的模型:
  BCI_offline/models/subject_X_csp_lda.pkl

滤波器系数:
  BCI_offline/preprocessing/filter_coeffs_subjX.npz

测试数据:
  data/mock_subject_1_raw.fif
  data/mock_subject_1_raw-eve.fif


⌨️ 键盘快捷键 (刺激模块)
"""

Space      - 开始/停止实验
P          - 暂停/继续
Q          - 退出


🎯 完整工作流程
"""

Step 1: 测试刺激系统（演示模式）
  python BCI_stim/main_stim.py --mode demo --trials 20

Step 2: 生成或采集数据
  # 生成模拟数据
  python scripts/generate_mock_xdf.py --output data/subject_1_raw.fif --trials 40
  
  # 或在采集模式下采集真实数据
  python BCI_stim/main_stim.py --mode recording --subject 1 --trials 40
  # (需要 EEG 设备和 lsl_recorder 工具)

Step 3: 训练离线模型
  python BCI_offline/main_offline.py --subject 1 --xdf-file data/subject_1_raw.fif

Step 4: 运行在线分类 (需要 EEG 设备)
  python BCI_online/main_online.py --subject 1


📊 模块功能速查
"""

BCI_stim/main_stim.py
  用途: 显示刺激和采集数据
  输出: LSL 标记流（用于时间同步）
  参数:
    --mode demo/recording
    --subject <ID>
    --trials <数量>
    --fullscreen (可选)

BCI_offline/main_offline.py  
  用途: 离线训练 CSP-LDA 模型
  输出: 
    - models/subject_X_csp_lda.pkl (模型)
    - preprocessing/filter_coeffs_subjX.npz (滤波系数)
  参数:
    --subject <ID>
    --xdf-file <路径> (可选，自采数据)

BCI_online/main_online.py
  用途: 实时数据处理和分类
  需求: EEG 设备 + LSL 流
  输出: UDP/Serial 反馈
  参数:
    --subject <ID>
    --use-udp (可选)
    --use-serial (可选)


⚡ UI 状态指示
"""

绿色圆点 🟢   - 设备已连接
红色圆点 🔴   - 设备未连接
红色闪烁 REC  - 正在采集
Trials: X/Y   - 当前试次进度
运行时间      - hh:mm 格式


🐛 常见问题快速修复
"""

"LSL 连接失败"
→ pip install pylsl
→ 检查 EEG 设备是否开启
→ 尝试 --no-lsl 参数

"模块导入错误"  
→ python -c "from BCI_offline.main_offline import *"
→ 检查 sys.path 配置

"模型精度低"
→ 增加训练试次数（>40）
→ 检查信号质量
→ 尝试调整 F_MIN, F_MAX 参数


📌 重要参数设置
"""

所有核心参数位于:
  shared/config/global_params.py

常用调整:
  SFREQ = 250        # 采样率
  F_MIN = 8          # 滤波下限 (Hz)
  F_MAX = 30         # 滤波上限 (Hz)
  T_MIN = 0          # Epoch 起始 (秒)
  T_MAX = 4          # Epoch 结束 (秒)
  CSP_COMPONENTS = 8 # CSP 分量数


✨ 新增功能亮点
"""

✓ 完整的刺激呈现 UI（状态栏、进度显示）
✓ LSL 实时标记发送与同步
✓ 自采数据支持（XDF 格式）
✓ MOABB 公开数据集集成
✓ 实时信号处理与因果滤波
✓ 多格式模型支持（sklearn/PyTorch/TensorFlow）
✓ UDP 和 Serial 灵活输出
✓ 性能监控与延迟统计


📖 详细文档
"""

完整实现说明:  /IMPLEMENTATION_SUMMARY.md
BCI_stim 使用: /BCI_stim/USAGE_GUIDE.md
脚本说明:     /scripts/README.md
主项目说明:   /README.md


🚀 下一步建议
"""

1. 运行演示看实际效果:
   python BCI_stim/main_stim.py --mode demo --trials 20

2. 生成测试数据:
   python scripts/generate_mock_xdf.py --trials 40

3. 训练模型:
   python BCI_offline/main_offline.py --subject 1

4. 查看生成的模型文件:
   ls -lh BCI_offline/models/
   ls -lh BCI_offline/preprocessing/

5. 阅读详细文档:
   cat IMPLEMENTATION_SUMMARY.md

"""
