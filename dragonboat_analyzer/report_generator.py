"""报告生成器 - 格式化输出分析结果，含环境修正、多轮对比、优先训练建议"""

import os
from typing import List, Dict, Tuple
from datetime import datetime
from .models import (
    CleanedTeamData, RhythmSegment, PerformanceMetrics,
    TrainingSuggestion, TeamComparison, RaceType,
    MultiRoundComparison, TrainingPriority, PerformanceDropCause,
    TrainingReplayReport, TrainingSegment
)
from .config import RACE_SEGMENTS, MULTI_ROUND_ORDER


class ReportGenerator:
    """分析报告生成器"""

    def write_report_to_file(self, report_content: str, output_path: str) -> str:
        """
        将报告写入指定文件

        Args:
            report_content: 报告内容字符串
            output_path: 输出文件路径

        Returns:
            实际写入的文件绝对路径

        Raises:
            IOError: 写入失败时抛出异常
        """
        try:
            output_dir = os.path.dirname(os.path.abspath(output_path))
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(report_content)

            return os.path.abspath(output_path)
        except PermissionError:
            raise IOError(
                f"【权限错误】无法写入文件 '{output_path}'。"
                f"请检查该路径是否有写入权限。"
            )
        except IsADirectoryError:
            raise IOError(
                f"【路径错误】'{output_path}' 是一个目录。"
                f"请指定完整的文件路径（包含文件名）。"
            )
        except OSError as e:
            raise IOError(
                f"【写入失败】无法生成报告文件 '{output_path}': {e}"
            )

    def generate_report_header(
        self,
        title: str = "龙舟比赛节奏分析综合报告",
        input_file: str = None,
        data_source: str = None,
    ) -> str:
        """生成报告头部信息"""
        header = "=" * 70 + "\n"
        header += " " * 15 + f"🚣 {title} 🥁\n"
        header += "=" * 70 + "\n"
        header += f"📅 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        if data_source:
            header += f"📊 数据来源: {data_source}\n"
        if input_file:
            header += f"📁 输入文件: {os.path.abspath(input_file)}\n"
        header += "=" * 70 + "\n"
        return header

    def generate_full_report(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics,
        suggestions: List[TrainingSuggestion],
        rhythm_pattern: Dict
    ) -> str:
        """生成完整的单队分析报告"""
        report_parts = []

        report_parts.append(self._generate_header(cleaned_data))
        report_parts.append(self._generate_data_quality_section(cleaned_data))
        report_parts.append(self._generate_segment_analysis(rhythm_segments))
        report_parts.append(self._generate_performance_metrics(metrics))
        report_parts.append(self._generate_rhythm_pattern(rhythm_pattern))
        report_parts.append(self._generate_training_suggestions(suggestions))

        return "\n\n".join(report_parts)

    def generate_comparison_report(
        self,
        comparisons: List[TeamComparison],
        all_patterns: Dict[str, Dict],
        race_type: RaceType
    ) -> str:
        """生成队伍比较报告"""
        report_parts = []

        title = f"{'='*70}\n"
        title += f"{' '*20}{race_type.value} - 村队横向对比分析\n"
        title += f"{'='*70}"
        report_parts.append(title)

        report_parts.append(self._generate_comparison_table(comparisons))
        report_parts.append(self._generate_pattern_comparison(all_patterns))

        return "\n\n".join(report_parts)

    def _generate_header(self, cleaned_data: CleanedTeamData) -> str:
        """生成报告头部"""
        header = f"{'='*70}\n"
        header += f"{' '*15}龙舟比赛节奏分析报告 - {cleaned_data.team_name} ({cleaned_data.race_type.value})\n"
        header += f"{'='*70}"
        return header

    def _generate_data_quality_section(self, cleaned_data: CleanedTeamData) -> str:
        """生成数据质量部分"""
        section = "【数据质量评估】\n"
        section += f"{'-'*50}\n"
        section += f"  数据质量等级: {cleaned_data.overall_quality.value}\n"
        section += f"  整体可信度: {cleaned_data.overall_confidence:.2%}\n\n"

        if cleaned_data.data_issues:
            section += f"  发现的数据问题 ({len(cleaned_data.data_issues)}项):\n"
            for issue in cleaned_data.data_issues[:10]:
                section += f"    ⚠️  {issue}\n"
            if len(cleaned_data.data_issues) > 10:
                section += f"    ... 还有{len(cleaned_data.data_issues) - 10}项问题\n"
            section += "\n"

        if cleaned_data.cleaning_notes:
            section += f"  数据清洗说明 ({len(cleaned_data.cleaning_notes)}项):\n"
            for note in cleaned_data.cleaning_notes:
                section += f"    ✅ {note}\n"

        return section

    def _generate_segment_analysis(self, rhythm_segments: List[RhythmSegment]) -> str:
        """生成分段分析部分"""
        section = "【分段节奏分析】\n"
        section += f"{'-'*50}\n"
        section += f"{'分段':<12} {'桨频':<10} {'稳定度':<10} {'同步度':<10} {'疲劳度':<10} {'状态':<10}\n"
        section += f"{'-'*70}\n"

        for seg in rhythm_segments:
            seg_name = RACE_SEGMENTS[seg.segment_id][2]
            seg_range = f"{int(seg.start_distance)}-{int(seg.end_distance)}m"

            status_marks = []
            if seg.is_stable:
                status_marks.append("✅稳定")
            else:
                status_marks.append("❌波动")
            if seg.has_chaos:
                status_marks.append("⚠️乱桨")
            if seg.fatigue_level > 0.6:
                status_marks.append("😓疲劳")

            status_str = " ".join(status_marks)

            section += f"{seg_name:<12} {seg.avg_stroke_rate:>6.1f}±{seg.stroke_rate_std:<4.1f} {seg.rhythm_stability:>8.2%} {seg.synchronization:>8.2%} {seg.fatigue_level:>8.2%} {status_str}\n"

        section += "\n  乱桨点详情:\n"
        has_chaos = False
        for seg in rhythm_segments:
            if seg.chaos_points:
                has_chaos = True
                seg_name = RACE_SEGMENTS[seg.segment_id][2]
                for pos, desc in seg.chaos_points:
                    section += f"    📍 {int(pos)}m ({seg_name}): {desc}\n"

        if not has_chaos:
            section += "    无明显乱桨点\n"

        return section

    def _generate_performance_metrics(self, metrics: PerformanceMetrics) -> str:
        """生成性能指标部分"""
        section = "【核心性能指标】\n"
        section += f"{'-'*50}\n"

        minutes = int(metrics.total_time // 60)
        seconds = metrics.total_time % 60

        metrics_data = [
            ("总用时", f"{minutes}分{seconds:.1f}秒", ""),
            ("平均船速", f"{metrics.avg_speed:.2f} m/s", self._speed_rating(metrics.avg_speed)),
            ("平均桨频", f"{metrics.avg_stroke_rate:.1f} 桨/分", self._rate_rating(metrics.avg_stroke_rate)),
            ("桨频波动度", f"{metrics.stroke_rate_volatility:.1%}", self._volatility_rating(metrics.stroke_rate_volatility)),
            ("平均鼓频", f"{metrics.avg_drum_rate:.1f} 次/分", ""),
            ("鼓桨响应延迟", f"{metrics.drum_paddle_response_latency*1000:.1f} ms", self._latency_rating(metrics.drum_paddle_response_latency)),
            ("冲刺段效率", f"{metrics.sprint_efficiency:.2%}", self._efficiency_rating(metrics.sprint_efficiency)),
            ("节奏一致性", f"{metrics.rhythm_consistency_score:.2%}", self._consistency_rating(metrics.rhythm_consistency_score)),
            ("全队同步度", f"{metrics.team_sync_score:.2%}", self._sync_rating(metrics.team_sync_score)),
            ("疲劳趋势", f"{metrics.fatigue_trend:+.2f}", self._fatigue_rating(metrics.fatigue_trend)),
        ]

        for name, value, rating in metrics_data:
            section += f"  {name:<15}: {value:<20} {rating}\n"

        return section

    def _generate_rhythm_pattern(self, pattern: Dict) -> str:
        """生成节奏模式分析"""
        section = "【节奏特点分析】\n"
        section += f"{'-'*50}\n"

        section += f"  节奏类型: {pattern['节奏类型']}\n"
        section += f"  稳定段数: {pattern['稳定段数']}\n"

        if pattern['不稳定段']:
            section += f"  不稳定段: {'、'.join(pattern['不稳定段'])}\n"

        section += f"  乱桨段数: {pattern['乱桨段数']}\n"

        if pattern['高疲劳段']:
            section += f"  高疲劳段: {'、'.join(pattern['高疲劳段'])}\n"

        section += f"  桨频变化趋势: {pattern['桨频变化趋势']}\n"
        section += f"  速度变化趋势: {pattern['速度变化趋势']}\n\n"

        section += "  节奏特点:\n"
        for desc in pattern['节奏特点']:
            section += f"    • {desc}\n"

        return section

    def _generate_training_suggestions(self, suggestions: List[TrainingSuggestion]) -> str:
        """生成训练建议部分"""
        section = "【个性化训练建议】\n"
        section += f"{'-'*50}\n"

        if not suggestions:
            section += "  暂无训练建议，继续保持！\n"
            return section

        priority_colors = {
            "紧急": "🔴",
            "高": "🟠",
            "中": "🟡",
            "低": "🟢"
        }

        for i, suggestion in enumerate(suggestions, 1):
            color = priority_colors.get(suggestion.priority, "⚪")
            section += f"\n  {color} 建议 {i} [{suggestion.priority}] - {suggestion.aspect}\n"
            section += f"     问题: {suggestion.description}\n"
            section += f"     训练方案:\n"
            for line in suggestion.specific_advice.split('\n'):
                section += f"       {line}\n"
            section += f"     预期提升: {suggestion.expected_improvement}\n"

        return section

    def _generate_comparison_table(self, comparisons: List[TeamComparison]) -> str:
        """生成对比表格"""
        section = "【各项指标排名】\n"
        section += f"{'-'*70}\n"

        for comp in comparisons:
            section += f"\n  📊 {comp.metric_name}:\n"
            section += f"     {'排名':<6} {'队伍':<12} {'数值':<18} {'差距'}\n"
            section += f"     {'-'*50}\n"

            best_value = comp.rankings[0][1]
            for rank, (team, value) in enumerate(comp.rankings, 1):
                if comp.metric_name == "总用时":
                    minutes = int(value // 60)
                    seconds = value % 60
                    value_str = f"{minutes}分{seconds:.1f}秒"
                elif comp.metric_name in ["平均船速"]:
                    value_str = f"{value:.2f} m/s"
                elif comp.metric_name in ["平均桨频", "平均鼓频"]:
                    value_str = f"{value:.1f} 桨/分"
                elif comp.metric_name == "鼓桨响应延迟":
                    value_str = f"{value*1000:.1f} ms"
                elif comp.metric_name in ["桨频波动度", "冲刺效率", "节奏一致性", "全队同步度"]:
                    value_str = f"{value:.2%}"
                else:
                    value_str = f"{value:.3f}"

                if rank == 1:
                    gap_str = "🏆 最佳"
                elif best_value != 0:
                    gap = abs(value - best_value) / abs(best_value) * 100 if comp.metric_name != "总用时" else (value - best_value) / best_value * 100
                    gap_str = f"+{gap:.1f}%"
                else:
                    gap_str = "-"

                mark = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else "  "
                section += f"     {mark} {rank:<4} {team:<12} {value_str:<18} {gap_str}\n"

            section += f"     最佳队伍: {comp.best_team}, 最差队伍: {comp.worst_team}, 差距: {comp.gap_percent:.1f}%\n"

        return section

    def _generate_pattern_comparison(self, all_patterns: Dict[str, Dict]) -> str:
        """生成节奏模式对比"""
        section = "\n【节奏特点对比】\n"
        section += f"{'-'*70}\n"

        section += f"{'队伍':<12} {'节奏类型':<14} {'稳定段数':<10} {'桨频趋势':<10} {'速度趋势':<10} {'特点'}\n"
        section += f"{'-'*70}\n"

        for team, pattern in all_patterns.items():
            main_feature = pattern['节奏特点'][0] if pattern['节奏特点'] else "-"
            section += f"{team:<12} {pattern['节奏类型']:<14} {pattern['稳定段数']:<10} {pattern['桨频变化趋势']:<10} {pattern['速度变化趋势']:<10} {main_feature}\n"

        section += "\n  各队详细特点:\n"
        for team, pattern in all_patterns.items():
            section += f"\n  🏅 {team}:\n"
            for desc in pattern['节奏特点']:
                section += f"    • {desc}\n"
            if pattern['不稳定段']:
                section += f"    ⚠️  需改进: {'、'.join(pattern['不稳定段'])}\n"

        return section

    def _speed_rating(self, speed: float) -> str:
        if speed >= 5.5:
            return "⭐⭐⭐ 优秀"
        elif speed >= 4.5:
            return "⭐⭐ 良好"
        elif speed >= 3.5:
            return "⭐ 一般"
        else:
            return "待提升"

    def _rate_rating(self, rate: float) -> str:
        if 75 <= rate <= 85:
            return "⭐⭐⭐ 理想区间"
        elif 65 <= rate <= 95:
            return "⭐⭐ 正常"
        else:
            return "需调整"

    def _volatility_rating(self, volatility: float) -> str:
        if volatility <= 0.05:
            return "⭐⭐⭐ 非常稳定"
        elif volatility <= 0.1:
            return "⭐⭐ 基本稳定"
        elif volatility <= 0.15:
            return "⭐ 波动较大"
        else:
            return "需改善"

    def _latency_rating(self, latency: float) -> str:
        if latency <= 0.05:
            return "⭐⭐⭐ 响应迅速"
        elif latency <= 0.1:
            return "⭐⭐ 正常"
        else:
            return "需加强"

    def _efficiency_rating(self, efficiency: float) -> str:
        if efficiency >= 0.8:
            return "⭐⭐⭐ 强劲"
        elif efficiency >= 0.6:
            return "⭐⭐ 良好"
        elif efficiency >= 0.4:
            return "⭐ 一般"
        else:
            return "需提升"

    def _consistency_rating(self, score: float) -> str:
        if score >= 0.8:
            return "⭐⭐⭐ 优秀"
        elif score >= 0.6:
            return "⭐⭐ 良好"
        elif score >= 0.4:
            return "⭐ 一般"
        else:
            return "需改善"

    def _sync_rating(self, score: float) -> str:
        if score >= 0.8:
            return "⭐⭐⭐ 默契十足"
        elif score >= 0.6:
            return "⭐⭐ 配合良好"
        elif score >= 0.4:
            return "⭐ 一般"
        else:
            return "需加强配合"

    def _fatigue_rating(self, trend: float) -> str:
        if trend <= 0.1:
            return "⭐⭐⭐ 抗疲劳强"
        elif trend <= 0.25:
            return "⭐⭐ 耐力尚可"
        elif trend <= 0.4:
            return "⭐ 疲劳明显"
        else:
            return "急需改善"

    def generate_env_correction_report(self, metrics: PerformanceMetrics) -> str:
        """生成环境修正因子报告"""
        section = "【环境修正分析】\n"
        section += f"{'-'*50}\n"

        if not metrics.env_factors:
            section += "  无环境数据，未进行修正\n"
            return section

        env = metrics.env_factors

        section += f"  💧 水流状况: {env.water_flow_description}\n"
        section += f"     水流修正系数: {env.water_flow_factor:.3f}\n"
        section += f"  🌬️  风况: {env.wind_description}\n"
        section += f"     风向风速修正系数: {env.wind_factor:.3f}\n"
        section += f"  📊 综合修正系数: {env.combined_factor:.3f}\n"

        if metrics.avg_speed > 0 and metrics.corrected_avg_speed > 0:
            diff = metrics.corrected_avg_speed - metrics.avg_speed
            section += f"\n  🚣 原始平均船速: {metrics.avg_speed:.2f} m/s\n"
            section += f"  ✅ 修正后平均船速: {metrics.corrected_avg_speed:.2f} m/s"
            if abs(diff) > 0.01:
                section += f" ({'+' if diff > 0 else ''}{diff:.2f} m/s，{'环境有利' if diff < 0 else '环境不利'})"
            else:
                section += " (环境影响中性)"
            section += "\n"

        if env.combined_factor > 1.05:
            section += "\n  ⚠️  注：环境条件偏不利，修正后成绩更能反映真实水平\n"
        elif env.combined_factor < 0.95:
            section += "\n  ⚠️  注：环境条件偏有利，修正后成绩更具参考价值\n"

        return section

    def generate_performance_causes_report(
        self,
        metrics: PerformanceMetrics,
        cause_analysis: List[Tuple[str, str, float]]
    ) -> str:
        """生成性能下降原因分类报告"""
        section = "【性能下降原因分析】\n"
        section += f"{'-'*50}\n"

        if not cause_analysis:
            section += "  未检测到明显性能下降\n"
            return section

        section += f"  {'原因类型':<12} {'影响度':<10} {'说明'}\n"
        section += f"  {'-'*60}\n"

        cause_icons = {
            "鼓点延迟": "🥁",
            "划桨疲劳": "💪",
            "船速掉档": "🚤",
        }

        for name, desc, impact in cause_analysis:
            icon = cause_icons.get(name, "📌")
            impact_rating = "严重" if impact > 0.5 else "中等" if impact > 0.3 else "轻微"
            section += f"  {icon} {name:<10} {impact:>6.1%} ({impact_rating})  {desc}\n"

        if metrics.performance_issues:
            section += f"\n  各分段具体问题:\n"
            for issue in metrics.performance_issues:
                severity_str = "🔴 严重" if issue.severity > 0.6 else "🟠 中等" if issue.severity > 0.3 else "🟡 轻微"
                section += f"    {severity_str} [{issue.segment_name}] 主要原因: {issue.primary_cause.value}\n"
                section += f"       {issue.description}\n"
                if issue.contributing_factors:
                    section += f"       影响因素: {'、'.join(issue.contributing_factors)}\n"

        return section

    def generate_training_priority_report(
        self, priorities: List[TrainingPriority]
    ) -> str:
        """生成优先训练段建议报告"""
        section = "【下次训练优先建议】\n"
        section += f"{'-'*50}\n"

        if not priorities:
            section += "  ✨ 整体表现优秀，各分段均达到良好水平\n"
            section += "  建议：保持系统训练，巩固现有竞技状态\n"
            return section

        top = priorities[0]

        section += f"  🎯 最优先训练分段: 【{top.segment_name}】\n"
        section += f"     综合问题得分: {top.priority_score:.2f} (越高问题越突出)\n"
        section += f"     主要问题类型: {top.primary_issue.value}\n"
        section += f"     问题详情: {top.issue_description}\n"
        section += f"\n  📋 训练方案:\n"
        for line in top.training_method.split('\n'):
            section += f"     {line}\n"

        if len(priorities) > 1:
            section += f"\n  📝 其他需关注分段（按优先级）:\n"
            for i, p in enumerate(priorities[1:], 2):
                section += f"     {i}. {p.segment_name}: {p.primary_issue.value}（得分{p.priority_score:.2f}）\n"

        section += f"\n  💡 训练建议:\n"
        section += f"     • 本次训练先集中精力解决【{top.segment_name}】问题\n"
        section += f"     • 训练时间分配: 60%给最优先分段，40%给其他问题分段\n"
        section += f"     • 下次比赛前重点检查{top.segment_name}改进效果\n"

        return section

    def generate_multi_round_comparison_report(
        self, comparison: MultiRoundComparison
    ) -> str:
        """生成多轮比赛对比报告"""
        section = f"{'='*70}\n"
        section += f"{' '*18}🔄 {comparison.team_name} - 多轮比赛对比分析 🔄\n"
        section += f"{'='*70}\n"

        ordered_rounds = self._get_ordered_rounds(list(comparison.rounds.keys()))

        section += "\n【各轮综合表现排名】\n"
        section += f"{'-'*50}\n"
        sorted_rounds = self._sort_rounds_by_performance(comparison.rounds)
        for rank, rt in enumerate(sorted_rounds, 1):
            m = comparison.rounds[rt]
            medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else "  "
            score = self._calc_round_score(m)
            minutes = int(m.total_time // 60)
            seconds = m.total_time % 60
            section += f"  {medal} 第{rank}名: {rt.value:<8} 综合得分{score:.2f}  用时{minutes}分{seconds:.1f}秒  修正船速{m.corrected_avg_speed:.2f}m/s\n"

        section += f"\n  🏆 表现最佳轮次: {comparison.best_round.value}\n"
        section += f"  ⚠️  需提升轮次: {comparison.worst_round.value}\n"

        section += "\n【趋势分析】\n"
        section += f"{'-'*50}\n"
        section += f"  🚤 船速趋势: {comparison.speed_trend}\n"
        section += f"  🎵 节奏趋势: {comparison.rhythm_trend}\n"
        section += f"  💪 疲劳趋势: {comparison.fatigue_trend}\n"

        section += "\n【关键指标横向对比】\n"
        section += f"{'-'*70}\n"
        header = f"  {'指标':<15}"
        for rt in ordered_rounds:
            header += f" {rt.value:<12}"
        section += header + "\n"
        section += f"  {'-'*70}\n"

        metric_rows = [
            ("总用时", lambda m: f"{int(m.total_time//60)}分{m.total_time%60:.1f}秒"),
            ("修正船速", lambda m: f"{m.corrected_avg_speed:.2f} m/s"),
            ("平均桨频", lambda m: f"{m.avg_stroke_rate:.1f} 桨/分"),
            ("节奏一致性", lambda m: f"{m.rhythm_consistency_score:.0%}"),
            ("全队同步度", lambda m: f"{m.team_sync_score:.0%}"),
            ("冲刺效率", lambda m: f"{m.sprint_efficiency:.0%}"),
            ("疲劳趋势", lambda m: f"{m.fatigue_trend:+.2f}"),
            ("鼓点延迟影响", lambda m: f"{m.drum_latency_impact:.0%}"),
            ("划桨疲劳影响", lambda m: f"{m.fatigue_impact:.0%}"),
            ("船速掉档影响", lambda m: f"{m.speed_drop_impact:.0%}"),
        ]

        for metric_name, formatter in metric_rows:
            row = f"  {metric_name:<15}"
            for rt in ordered_rounds:
                if rt in comparison.rounds:
                    row += f" {formatter(comparison.rounds[rt]):<12}"
                else:
                    row += f" {'-':<12}"
            section += row + "\n"

        section += "\n【分段船速对比 (修正后 m/s)】\n"
        section += f"{'-'*70}\n"
        seg_header = f"  {'分段':<12}"
        for rt in ordered_rounds:
            seg_header += f" {rt.value:<12}"
        section += seg_header + "\n"
        section += f"  {'-'*70}\n"

        for seg_id, (_, _, seg_name) in enumerate(RACE_SEGMENTS):
            row = f"  {seg_name:<12}"
            for rt in ordered_rounds:
                if rt in comparison.rounds_segments:
                    segments = comparison.rounds_segments[rt]
                    seg_data = next((s for s in segments if s.segment_id == seg_id), None)
                    if seg_data and seg_data.corrected_speed > 0:
                        row += f" {seg_data.corrected_speed:>9.2f}   "
                    else:
                        row += f" {'-':<12}"
                else:
                    row += f" {'-':<12}"
            section += row + "\n"

        section += "\n【改进方向】\n"
        section += f"{'-'*50}\n"
        for i, area in enumerate(comparison.improvement_areas, 1):
            section += f"  {i}. {area}\n"

        section += f"\n【下一次训练重点】\n"
        section += f"{'-'*50}\n"
        section += f"  🎯 优先训练分段: 【{comparison.priority_training_segment}】\n"
        section += f"  💡 原因: {comparison.priority_training_reason}\n"

        return section

    def _get_ordered_rounds(self, rounds: List[RaceType]) -> List[RaceType]:
        """按时间顺序排列轮次"""
        ordered = []
        for rt in MULTI_ROUND_ORDER:
            if rt in rounds:
                ordered.append(rt)
        for rt in rounds:
            if rt not in ordered:
                ordered.append(rt)
        return ordered

    def _calc_round_score(self, m: PerformanceMetrics) -> float:
        """计算单轮综合得分"""
        speed_score = m.corrected_avg_speed if m.corrected_avg_speed > 0 else m.avg_speed
        return (
            speed_score * 0.35 +
            m.rhythm_consistency_score * 0.25 +
            m.sprint_efficiency * 0.25 +
            m.team_sync_score * 0.15
        )

    def _sort_rounds_by_performance(
        self, rounds: Dict[RaceType, PerformanceMetrics]
    ) -> List[RaceType]:
        """按表现排序轮次"""
        return sorted(rounds.keys(), key=lambda rt: self._calc_round_score(rounds[rt]), reverse=True)

    def generate_training_replay_report(
        self, replay_report: TrainingReplayReport
    ) -> str:
        """生成完整的训练复盘报告"""
        sections = []

        header = f"{'='*70}\n"
        header += f"{' '*18}🎯 {replay_report.team_name} - {replay_report.race_type.value} 训练复盘 🎯\n"
        header += f"{'='*70}\n"
        header += f"📅 生成时间: {replay_report.generation_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        header += f"📊 来源分段: {', '.join([f'分段{id}' for id in replay_report.source_rhythm_segments]) if replay_report.source_rhythm_segments else '全赛段'}"
        sections.append(header)

        summary_section = self._generate_training_replay_summary(replay_report)
        sections.append(summary_section)

        details_section = self._generate_training_replay_details(replay_report)
        sections.append(details_section)

        return "\n\n".join(sections)

    def _generate_training_replay_summary(
        self, replay_report: TrainingReplayReport
    ) -> str:
        """生成教练用摘要部分"""
        summary = replay_report.summary
        section = "【📋 教练摘要】\n"
        section += f"{'-'*70}\n"

        section += f"  📈 训练小节总数: {summary.total_segments} 段\n"
        section += f"  ⚠️  关键问题数: {summary.critical_issues_count} 个\n"
        section += f"  📊 平均性能差距: {summary.avg_performance_gap:.1%}\n"
        section += f"  ⏱️  建议训练时长: {summary.estimated_training_time_min} 分钟\n\n"

        if summary.segment_type_breakdown:
            section += "  📂 训练类型分布:\n"
            for seg_type, count in summary.segment_type_breakdown.items():
                section += f"     • {seg_type}: {count}段\n"
            section += "\n"

        if summary.key_training_focus:
            section += "  🎯 核心训练重点:\n"
            for i, focus in enumerate(summary.key_training_focus, 1):
                section += f"     {i}. {focus}\n"
            section += "\n"

        section += f"  ✨ 预期提升效果: {summary.expected_improvement}\n"

        return section

    def _generate_training_replay_details(
        self, replay_report: TrainingReplayReport
    ) -> str:
        """生成可追溯到原始时间点的明细部分"""
        section = "【📝 训练小节明细（含原始数据追溯）】\n"
        section += f"{'-'*70}\n"

        if not replay_report.training_segments:
            section += "  ✨ 整体表现优秀，暂无需要专项训练小节\n"
            return section

        sorted_segments = sorted(
            replay_report.training_segments,
            key=lambda s: s.performance_gap,
            reverse=True
        )

        for i, seg in enumerate(sorted_segments, 1):
            gap_rating = "🔴 严重" if seg.performance_gap > 0.4 else "🟠 中等" if seg.performance_gap > 0.2 else "🟡 轻微"
            section += f"\n  {gap_rating} 训练小节 {i}: {seg.segment_name} [{seg.segment_type.value}]\n"
            section += f"     性能差距: {seg.performance_gap:.1%}\n"
            section += f"     距离范围: {int(seg.start_distance):.0f}-{int(seg.end_distance):.0f}m\n"

            if seg.start_timestamp and seg.end_timestamp:
                section += f"     时间范围: {seg.start_timestamp.strftime('%H:%M:%S')} - {seg.end_timestamp.strftime('%H:%M:%S')}\n"

            section += f"\n     🎯 目标指标 vs 实际表现:\n"
            section += f"        桨频: 目标{seg.target_stroke_rate_min:.0f}-{seg.target_stroke_rate_max:.0f} 桨/分  vs  实际{seg.actual_avg_stroke_rate:.1f} 桨/分\n"
            section += f"        鼓点响应: 目标≤{seg.target_drum_response_max*1000:.0f}ms  vs  实际{seg.actual_drum_response_time*1000:.0f}ms\n"
            section += f"        恢复间隔: 目标{seg.target_recovery_interval_min:.2f}-{seg.target_recovery_interval_max:.2f}s  vs  实际{seg.actual_recovery_interval:.2f}s\n"

            section += f"\n     📊 辅助指标:\n"
            section += f"        平均船速: {seg.avg_boat_speed:.2f} m/s\n"
            section += f"        节奏稳定性: {seg.rhythm_stability:.1%}\n"
            section += f"        同步度: {seg.synchronization:.1%}\n"

            if seg.primary_issue:
                section += f"\n     ❗ 主要问题: {seg.primary_issue}\n"

            section += f"     💪 训练重点: {seg.training_focus}\n"

            if seg.source_chaos_points:
                section += f"\n     🔗 关联乱桨点:\n"
                for pos, desc in seg.source_chaos_points[:3]:
                    section += f"        📍 {int(pos)}m: {desc}\n"

            if seg.raw_data_refs:
                section += f"\n     📌 原始数据追溯（距离, 时间点):\n"
                for dist, timestamp in seg.raw_data_refs[:5]:
                    section += f"        • {dist:.0f}m @ {timestamp.strftime('%H:%M:%S.%f')[:-3]}\n"

            section += f"     {'-'*60}\n"

        return section
