"""
BCI_stim 主程序 - 刺激呈现与数据采集
"""
import os
import sys
from pathlib import Path
import argparse
import time

# 添加项目路径
project_root = str(Path(__file__).parent.parent)
module_root = str(Path(__file__).parent)
for path in [project_root, module_root]:
    if path not in sys.path:
        sys.path.insert(0, path)

from stimulus_window import StimulusWindow, Mode, State, UIConfig
from paradigm_mi import MotorImageryParadigm, TrialConfig
from lsl_marker_sender import LSLMarkerSender


def run_mi_experiment(mode: Mode = Mode.DEMO, 
                      n_trials: int = 40,
                      subject_id: int = 1,
                      use_lsl: bool = True,
                      full_screen: bool = False):
    """
    运行运动想象实验
    
    Args:
        mode: 运行模式 (DEMO 或 RECORDING)
        n_trials: Trial 数量
        subject_id: 被试编号
        use_lsl: 是否使用 LSL 发送标记
        full_screen: 是否全屏显示
    """
    
    print(f"\n{'='*60}")
    print(f"BCI 运动想象实验")
    print(f"模式: {mode.value.upper()}")
    print(f"被试: {subject_id}")
    print(f"试次数: {n_trials}")
    print(f"{'='*60}\n")
    
    # 初始化窗口
    ui_config = UIConfig(full_screen=full_screen)
    window = StimulusWindow(mode=mode, config=ui_config)
    
    # 初始化范式
    trial_config = TrialConfig(cue_duration=0.5, task_duration=4.0, 
                               rest_duration=2.0)
    paradigm = MotorImageryParadigm(config=trial_config)
    
    # 生成刺激序列（均衡的左右手）
    stimulus_sequence = paradigm.generate_stimulus_sequence(n_trials, balanced=True)
    print(f"刺激序列已生成: {len(stimulus_sequence)} trials")
    print(f"左手: {stimulus_sequence.count('left_hand')}, 右手: {stimulus_sequence.count('right_hand')}\n")
    
    # 初始化 LSL 标记发送器
    marker_sender = None
    if mode == Mode.RECORDING and use_lsl:
        try:
            marker_sender = LSLMarkerSender(stream_name="StimulusMarkers")
            window.set_device_connected(True)
            print(f"✓ LSL 标记流已连接\n")
        except Exception as e:
            print(f"× LSL 连接失败: {e}")
            print(f"继续运行但不发送标记\n")
            marker_sender = None
            window.set_device_connected(False)
    
    # 设置回调函数
    def on_trial_start(trial_num):
        print(f"--- Trial {trial_num}/{n_trials} 开始 ---")
        stimulus = paradigm.start_trial(trial_num)
        if marker_sender:
            marker_sender.send_trial_start(trial_num, stimulus)
    
    def on_phase_change(phase, stimulus):
        print(f"  阶段: {phase}, 刺激: {stimulus}")
    
    window.on_trial_start = on_trial_start
    paradigm.on_phase_change = on_phase_change
    
    # 主循环
    try:
        print("按 SPACE 开始实验，Q 退出")
        print("实验开始，请关注屏幕...\n")
        
        running = True
        trial_active = False
        trial_started_time = None
        
        while running:
            # 处理事件
            running = window.handle_events()
            
            # 如果处于 DEMO 模式且未启动，显示"准备中"
            if not trial_active and window.state != State.RUNNING:
                window.render(stimulus_text="准备中\n按空格开始")
                window.clock.tick(window.fps)
                continue
            
            # 如果用户按下空格启动实验（DEMO 模式）
            if mode == Mode.DEMO and window.state != State.RUNNING and not trial_active:
                if window.state != State.RUNNING:
                    # 主动启动（模拟用户按下空格）
                    pass
            
            # 管理实验流程
            if window.state == State.RUNNING:
                if not trial_active:
                    # 开始新 trial
                    trial_active = True
                    trial_started_time = time.time()
                    
                    # 调用 on_trial_start 回调（会启动 paradigm）
                    if window.trial_count < n_trials:
                        window.next_trial()
                
                elif trial_active:
                    # 更新范式
                    phase_changed = paradigm.update()
                    
                    # 获取显示信息
                    phase_info = paradigm.get_current_phase_info()
                    display_text = phase_info.get('display_text', '')
                    
                    # 检查 trial 是否完成
                    if phase_changed == "trial_end":
                        trial_active = False
                        if marker_sender:
                            marker_sender.send_trial_end(window.trial_count)
                        print(f"- Trial {window.trial_count} 完成")
                        
                        # 检查是否完成所有 trials
                        if window.trial_count >= n_trials:
                            print(f"\n✓ 实验完成！共 {n_trials} trials")
                            window.stop_recording()
                            running = False
                    
                    # 显示当前刺激
                    window.render(stimulus_text=display_text)
            
            else:
                # 等待开始
                window.render(stimulus_text="按空格开始实验")
            
            window.clock.tick(window.fps)
    
    except KeyboardInterrupt:
        print("\n× 实验被中断")
    finally:
        window.quit()
        print(f"\n实验结束（被试 {subject_id}）")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="BCI 运动想象刺激呈现")
    
    parser.add_argument("--mode", choices=["demo", "recording"], 
                       default="demo",
                       help="运行模式 (default: demo)")
    parser.add_argument("--subject", type=int, default=1,
                       help="被试编号 (default: 1)")
    parser.add_argument("--trials", type=int, default=40,
                       help="试次数 (default: 40)")
    parser.add_argument("--no-lsl", action="store_true",
                       help="不使用 LSL 发送标记")
    parser.add_argument("--fullscreen", action="store_true",
                       help="全屏显示")
    
    args = parser.parse_args()
    
    # 转换模式
    mode = Mode.RECORDING if args.mode == "recording" else Mode.DEMO
    
    # 运行实验
    run_mi_experiment(
        mode=mode,
        n_trials=args.trials,
        subject_id=args.subject,
        use_lsl=not args.no_lsl,
        full_screen=args.fullscreen
    )


if __name__ == "__main__":
    main()
