"""
BCI 项目脚本说明

本目录包含各种辅助脚本用于数据处理、测试等任务。

========================================
脚本列表
========================================

1. generate_mock_xdf.py
   用途: 生成模拟 XDF 文件用于测试离线模块的 XDF 加载功能
   使用: python scripts/generate_mock_xdf.py --trials 40 --output data/mock.xdf
   
   参数:
   --output FILE      输出文件路径
   --trials N         Trial 数量
   --channels N       EEG 通道数


========================================
工作流程
========================================

📌 完整实验流程：

1. 测试刺激模块（演示模式）
   python BCI_stim/main_stim.py --mode demo --trials 10

2. 生成模拟数据（X平测试）
   python scripts/generate_mock_xdf.py --output data/test_subject_1.xdf

3. 使用模拟数据训练模型
   python BCI_offline/main_offline.py --subject 1 --xdf-file data/test_subject_1.xdf

4. 离线评估模型
   python BCI_offline/evaluation/cross_val.py

5. 实时测试（需要 LSL 设备）
   python BCI_online/main_online.py --subject 1


========================================
说明
========================================

所有脚本都支持 --help 参数查看详细帮助信息。

示例:
  python scripts/generate_mock_xdf.py --help
"""
