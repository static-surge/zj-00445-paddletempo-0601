#!/usr/bin/env python3
"""龙舟比赛节奏分析工具 - 主程序入口"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dragonboat_analyzer.data_cleaner import DataCleaner
from dragonboat_analyzer.rhythm_analyzer import RhythmAnalyzer
from dragonboat_analyzer.metrics_calculator import MetricsCalculator
from dragonboat_analyzer.comparison import TeamComparator, TrainingAdvisor
from dragonboat_analyzer.report_generator import ReportGenerator
from dragonboat_analyzer.sample_data import SampleDataGenerator
from dragonboat_analyzer.models import RaceType


def analyze_single_team(team_data):
    """分析单支队伍数据"""
    cleaner = DataCleaner()
    rhythm_analyzer = RhythmAnalyzer()
    metrics_calc = MetricsCalculator()
    advisor = TrainingAdvisor()

    cleaned = cleaner.clean(team_data)
    segments = rhythm_analyzer.analyze(cleaned)
    metrics = metrics_calc.calculate(cleaned, segments)
    suggestions = advisor.generate_suggestions(cleaned, segments, metrics)

    return cleaned, segments, metrics, suggestions


def main():
    """主程序"""
    print("="*70)
    print(" "*15 + "🚣 龙舟比赛节奏分析系统 🥁")
    print("="*70)
    print()

    generator = SampleDataGenerator(seed=42)
    all_teams = generator.generate_all_samples()

    print(f"📊 加载数据: 共{len(all_teams)}组比赛记录")
    print(f"   队伍: 东村队、南村队、西村队")
    print(f"   赛事: 预赛、正赛")
    print()

    preliminary_teams = [t for t in all_teams if t.race_type == RaceType.PRELIMINARY]
    final_teams = [t for t in all_teams if t.race_type == RaceType.FINAL]

    comparator = TeamComparator()
    reporter = ReportGenerator()

    for race_name, teams in [("预赛", preliminary_teams), ("正赛", final_teams)]:
        print(f"\n{'='*70}")
        print(f"{' '*25}🏆 {race_name}分析结果 🏆")
        print("="*70)

        team_results = {}
        all_metrics = []

        for team_data in teams:
            print(f"\n{'─'*50}")
            print(f"📋 正在分析: {team_data.team_name} ({race_name})")
            print(f"{'─'*50}")

            cleaned, segments, metrics, suggestions = analyze_single_team(team_data)
            pattern = comparator._analyze_rhythm_pattern(segments, metrics)

            team_results[team_data.team_name] = (cleaned, segments, metrics)
            all_metrics.append(metrics)

            team_report = reporter.generate_full_report(
                cleaned, segments, metrics, suggestions, pattern
            )
            print(team_report)

        print(f"\n{'='*70}")
        print(f"{' '*25}📊 {race_name}村队对比 📊")
        print("="*70)

        comparisons = comparator.compare_teams(all_metrics)
        all_patterns = {}
        for team_name, (cleaned, segments, metrics) in team_results.items():
            all_patterns[team_name] = comparator._analyze_rhythm_pattern(segments, metrics)

        comparison_report = reporter.generate_comparison_report(
            comparisons, all_patterns, teams[0].race_type
        )
        print(comparison_report)

    print("\n" + "="*70)
    print(" "*20 + "✅ 分析完成！训练建议汇总 ✅")
    print("="*70)

    for race_name, teams in [("预赛", preliminary_teams), ("正赛", final_teams)]:
        print(f"\n📍 {race_name}:")
        for team_data in teams:
            cleaned, segments, metrics, suggestions = analyze_single_team(team_data)
            high_priority = [s for s in suggestions if s.priority in ["紧急", "高"]]
            if high_priority:
                print(f"\n  🔔 {team_data.team_name} 重点改进项:")
                for s in high_priority[:3]:
                    print(f"     • [{s.priority}] {s.aspect}: {s.description[:50]}...")

    print("\n" + "="*70)
    print(" "*18 + "💡 工具使用说明 💡")
    print("="*70)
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
    """)
    print("="*70)


if __name__ == "__main__":
    main()
