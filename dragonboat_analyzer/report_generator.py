"""报告生成器 - 格式化输出分析结果"""

import os
from typing import List, Dict
from datetime import datetime
from .models import (
    CleanedTeamData, RhythmSegment, PerformanceMetrics,
    TrainingSuggestion, TeamComparison, RaceType
)
from .config import RACE_SEGMENTS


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
