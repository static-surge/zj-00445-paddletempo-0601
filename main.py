#!/usr/bin/env python3
"""龙舟比赛节奏分析工具 - 主程序入口"""

import sys
import os
import argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dragonboat_analyzer.data_cleaner import DataCleaner
from dragonboat_analyzer.rhythm_analyzer import RhythmAnalyzer
from dragonboat_analyzer.metrics_calculator import MetricsCalculator
from dragonboat_analyzer.comparison import TeamComparator, TrainingAdvisor, MultiRoundComparator
from dragonboat_analyzer.report_generator import ReportGenerator
from dragonboat_analyzer.sample_data import SampleDataGenerator
from dragonboat_analyzer.data_loader import DataLoader, DataLoaderError
from dragonboat_analyzer.training_replay import TrainingReplayAnalyzer
from dragonboat_analyzer.models import RaceType


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="🚣 龙舟比赛节奏分析系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 使用内置样例数据分析，输出到终端和默认文件
  python main.py

  # 分析指定JSON数据文件，输出报告到指定路径
  python main.py --input ./race_data.json --output ./reports/result.txt

  # 只输出到终端，不生成文件
  python main.py --input ./race_data.json --no-file

  # 使用样例数据，保存到指定位置
  python main.py --output ./sample_report.txt
        """
    )

    parser.add_argument(
        "--input", "-i",
        type=str,
        default=None,
        help="比赛数据文件路径（支持JSON格式）。不指定则使用内置样例数据。"
    )

    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="报告输出文件路径。不指定则使用默认路径 './analysis_report.txt'。"
    )

    parser.add_argument(
        "--no-file",
        action="store_true",
        help="只在终端输出报告，不生成文件。"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细的处理过程信息。"
    )

    return parser.parse_args()


def analyze_single_team(team_data):
    """分析单支队伍数据"""
    cleaner = DataCleaner()
    rhythm_analyzer = RhythmAnalyzer()
    metrics_calc = MetricsCalculator()
    advisor = TrainingAdvisor()
    replay_analyzer = TrainingReplayAnalyzer()

    cleaned = cleaner.clean(team_data)
    segments = rhythm_analyzer.analyze(cleaned)
    metrics = metrics_calc.calculate(cleaned, segments)
    suggestions = advisor.generate_suggestions(cleaned, segments, metrics)
    cause_analysis = advisor.analyze_performance_causes(metrics)
    training_priorities = advisor.generate_training_priorities(segments, metrics)
    training_replay = replay_analyzer.generate_replay(cleaned, segments, metrics)

    return cleaned, segments, metrics, suggestions, cause_analysis, training_priorities, training_replay


def load_team_data(args, verbose=False):
    """
    加载队伍数据

    优先使用用户指定文件，没有文件则使用内置样例
    """
    if args.input:
        if verbose:
            print(f"📂 正在从文件加载数据: {args.input}")

        loader = DataLoader()
        try:
            teams = loader.load(args.input)
            if loader.warnings:
                print()
                for w in loader.warnings:
                    print(f"  ⚠️  {w}")
                print()
            if verbose:
                print(f"✅ 成功加载 {len(teams)} 组比赛记录")
            return teams, args.input, "用户提供数据文件"
        except DataLoaderError as e:
            print(f"\n❌ 数据加载失败:")
            print(f"   {e}")
            print(f"\n💡 如需使用内置样例数据，请不要指定 --input 参数。")
            sys.exit(1)
    else:
        if verbose:
            print("📂 未指定输入文件，使用内置样例数据...")

        generator = SampleDataGenerator(seed=42)
        all_teams = generator.generate_all_samples()

        if verbose:
            print(f"✅ 生成样例数据: 共{len(all_teams)}组比赛记录")
            print(f"   队伍: 东村队、南村队、西村队")
            print(f"   赛事: 预赛、正赛")

        return all_teams, None, "内置样例数据"


def run_analysis(args):
    """执行完整的分析流程"""
    teams, input_file, data_source = load_team_data(args, args.verbose)

    reporter = ReportGenerator()
    comparator = TeamComparator()
    multi_round_comparator = MultiRoundComparator()

    all_report_parts = []

    header = reporter.generate_report_header(
        title="龙舟比赛节奏分析综合报告（含多轮对比+环境修正）",
        input_file=input_file,
        data_source=data_source,
    )
    all_report_parts.append(header)

    team_names = sorted(list(set(t.team_name for t in teams)))
    round_types = sorted(list(set(t.race_type for t in teams)), key=lambda rt: rt.value)

    round_name_map = {rt: rt.value for rt in round_types}

    # ====== 第一部分：各队伍各轮次详细分析 ======
    all_team_results = {}

    for team_name in team_names:
        team_races = [t for t in teams if t.team_name == team_name]
        team_races_sorted = sorted(team_races, key=lambda t: list(round_name_map.keys()).index(t.race_type) if t.race_type in round_name_map else 999)

        team_results_for_rounds = {}

        for team_data in team_races_sorted:
            race_name = round_name_map.get(team_data.race_type, team_data.race_type.value)

            race_header = f"\n{'=' * 70}\n"
            race_header += f"{' ' * 18}🏆 {team_name} - {race_name} 🏆\n"
            race_header += "=" * 70
            all_report_parts.append(race_header)
            if args.verbose:
                print(race_header)

            cleaned, segments, metrics, suggestions, cause_analysis, training_priorities, training_replay = analyze_single_team(team_data)
            pattern = comparator._analyze_rhythm_pattern(segments, metrics)

            team_results_for_rounds[team_data.race_type] = (cleaned, segments, metrics)

            team_report = reporter.generate_full_report(
                cleaned, segments, metrics, suggestions, pattern
            )
            all_report_parts.append(team_report)

            env_report = reporter.generate_env_correction_report(metrics)
            all_report_parts.append(env_report)

            causes_report = reporter.generate_performance_causes_report(metrics, cause_analysis)
            all_report_parts.append(causes_report)

            priority_report = reporter.generate_training_priority_report(training_priorities)
            all_report_parts.append(priority_report)

            replay_report = reporter.generate_training_replay_report(training_replay)
            all_report_parts.append(replay_report)

            if args.verbose:
                print(team_report)
                print(env_report)
                print(causes_report)
                print(priority_report)
                print(replay_report)

        all_team_results[team_name] = team_results_for_rounds

    # ====== 第二部分：同轮次不同队伍横向对比 ======
    for race_type, race_name in round_name_map.items():
        race_teams = [t for t in teams if t.race_type == race_type]
        if len(race_teams) < 2:
            continue

        compare_header = f"\n{'=' * 70}\n"
        compare_header += f"{' ' * 20}📊 {race_name}队伍横向对比 📊\n"
        compare_header += "=" * 70
        all_report_parts.append(compare_header)
        if args.verbose:
            print(compare_header)

        all_metrics = []
        team_results_for_compare = {}
        for team_data in race_teams:
            cleaned, segments, metrics, _, _, _, _ = analyze_single_team(team_data)
            team_results_for_compare[team_data.team_name] = (cleaned, segments, metrics)
            all_metrics.append(metrics)

        comparisons = comparator.compare_teams(all_metrics)
        all_patterns = {}
        for team_name, (cleaned, segments, metrics) in team_results_for_compare.items():
            all_patterns[team_name] = comparator._analyze_rhythm_pattern(segments, metrics)

        comparison_report = reporter.generate_comparison_report(
            comparisons, all_patterns, race_teams[0].race_type
        )
        all_report_parts.append(comparison_report)
        if args.verbose:
            print(comparison_report)

    # ====== 第三部分：同队伍多轮比赛纵向对比 ======
    multi_round_header = f"\n{'=' * 70}\n"
    multi_round_header += f"{' ' * 15}🔄 多轮比赛纵向对比分析 🔄\n"
    multi_round_header += "=" * 70
    all_report_parts.append(multi_round_header)
    if args.verbose:
        print(multi_round_header)

    for team_name in team_names:
        team_rounds = all_team_results.get(team_name, {})
        if len(team_rounds) < 2:
            continue

        multi_comp = multi_round_comparator.compare_team_rounds(team_name, team_rounds)
        multi_report = reporter.generate_multi_round_comparison_report(multi_comp)
        all_report_parts.append(multi_report)
        if args.verbose:
            print(multi_report)

    # ====== 第四部分：训练建议汇总 ======
    summary_header = f"\n{'=' * 70}\n"
    summary_header += f"{' ' * 18}✅ 综合分析与训练建议汇总 ✅\n"
    summary_header += "=" * 70
    all_report_parts.append(summary_header)

    for team_name in team_names:
        team_summary = f"\n🏅 {team_name}:"
        all_report_parts.append(team_summary)

        team_rounds = all_team_results.get(team_name, {})
        if len(team_rounds) >= 2:
            multi_comp = multi_round_comparator.compare_team_rounds(team_name, team_rounds)
            priority_line = f"\n  🎯 下一次训练重点: 【{multi_comp.priority_training_segment}】"
            all_report_parts.append(priority_line)
            reason_line = f"     {multi_comp.priority_training_reason}"
            all_report_parts.append(reason_line)

        for rt, (cleaned, segments, metrics) in team_rounds.items():
            _, _, _, suggestions, _, training_priorities, _ = analyze_single_team(
                next(t for t in teams if t.team_name == team_name and t.race_type == rt)
            )
            high_priority = [s for s in suggestions if s.priority in ["紧急", "高"]]
            if high_priority:
                round_summary = f"\n  � [{round_name_map.get(rt, rt.value)}] 重点改进:"
                all_report_parts.append(round_summary)
                for s in high_priority[:3]:
                    advice = f"     • [{s.priority}] {s.aspect}: {s.description[:50]}..."
                    all_report_parts.append(advice)

    full_report = "\n".join(all_report_parts)

    if not args.verbose:
        print(full_report)

    if not args.no_file:
        output_path = args.output or "./analysis_report.txt"
        try:
            saved_path = reporter.write_report_to_file(full_report, output_path)
            print(f"\n{'=' * 70}")
            print(f"📄 报告已成功保存至:")
            print(f"   {saved_path}")
            print(f"{'=' * 70}")
        except IOError as e:
            print(f"\n❌ 报告文件生成失败:")
            print(f"   {e}")
            print(f"\n💡 报告仍已在上方终端输出，您可手动复制保存。")
            sys.exit(1)

    return full_report


def print_usage_guide():
    """打印工具使用说明"""
    print("""
  本工具可分析龙舟比赛的以下关键指标:

  📈 数据清洗
     • 自动修正时间戳乱序
     • 插值补全缺测数据
     • 归一化不同记录员口径
     • 检测并标记异常值
     • 每条记录标记可信度

  🎯 节奏分析
     • 分段识别节奏稳定/不稳定段
     • 检测疲劳点和乱桨位置
     • 计算鼓桨同步度
     • 评估各段节奏稳定性

  📊 性能指标
     • 平均桨频、桨频波动度
     • 鼓点频率、鼓桨响应延迟
     • 冲刺段效率评分
     • 全程节奏一致性
     • 全队同步度得分
     • 疲劳趋势分析

  🆚 队伍对比
     • 10项核心指标横向排名
     • 节奏类型自动分类
     • 各队优势劣势分析

  💪 训练建议
     • 针对薄弱环节的个性化训练方案
     • 按优先级排序（紧急/高/中/低）
     • 具体训练方法和预期提升效果

  📁 数据格式说明
     • 支持分段时间、鼓点记录、划桨记录
     • 支持船速记录、气象水文记录
     • 每条记录包含时间戳和记录员信息

  命令行参数:
     --input, -i   指定比赛数据文件路径 (JSON格式)
     --output, -o  指定报告输出文件路径
     --no-file     只在终端输出，不生成文件
     --verbose, -v 显示详细处理过程
    """)
    print("=" * 70)


def main():
    """主程序"""
    print("=" * 70)
    print(" " * 15 + "🚣 龙舟比赛节奏分析系统 🥁")
    print("=" * 70)
    print()

    args = parse_args()

    try:
        run_analysis(args)
    except KeyboardInterrupt:
        print("\n\n⏹️  分析已被用户中断。")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ 分析过程中发生意外错误:")
        print(f"   {type(e).__name__}: {e}")
        print(f"\n💡 如问题持续，请检查数据格式或联系技术支持。")
        sys.exit(1)

    if not args.input:
        print_usage_guide()


if __name__ == "__main__":
    main()
