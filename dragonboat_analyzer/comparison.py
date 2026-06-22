"""村队比较分析和训练建议生成模块，含多轮比赛对比"""

import statistics
from typing import List, Dict, Tuple
from .models import (
    PerformanceMetrics, TrainingSuggestion, TeamComparison,
    RhythmSegment, CleanedTeamData, RaceType, MultiRoundComparison,
    TrainingPriority, PerformanceDropCause
)
from .config import (
    RESPONSE_LATENCY_NORMAL,
    RESPONSE_LATENCY_WARNING,
    RACE_SEGMENTS,
    MULTI_ROUND_ORDER,
)


class TeamComparator:
    """队伍比较分析器"""

    def compare_teams(self, all_metrics: List[PerformanceMetrics]) -> List[TeamComparison]:
        """比较多支队伍的各项指标"""
        comparisons = []

        metric_definitions = [
            ("total_time", "总用时", True),
            ("avg_speed", "平均船速", False),
            ("avg_stroke_rate", "平均桨频", False),
            ("stroke_rate_volatility", "桨频波动度", True),
            ("avg_drum_rate", "平均鼓频", False),
            ("drum_paddle_response_latency", "鼓桨响应延迟", True),
            ("sprint_efficiency", "冲刺效率", False),
            ("rhythm_consistency_score", "节奏一致性", False),
            ("team_sync_score", "全队同步度", False),
            ("fatigue_trend", "疲劳趋势", True),
        ]

        for metric_name, display_name, lower_is_better in metric_definitions:
            comparison = self._create_comparison(
                all_metrics, metric_name, display_name, lower_is_better
            )
            if comparison:
                comparisons.append(comparison)

        return comparisons

    def _create_comparison(
        self,
        all_metrics: List[PerformanceMetrics],
        metric_name: str,
        display_name: str,
        lower_is_better: bool
    ) -> TeamComparison:
        """创建单项指标比较"""
        rankings = []

        for metrics in all_metrics:
            value = getattr(metrics, metric_name)
            rankings.append((metrics.team_name, value))

        if lower_is_better:
            rankings.sort(key=lambda x: x[1])
        else:
            rankings.sort(key=lambda x: x[1], reverse=True)

        if len(rankings) < 2:
            return None

        best_team, best_value = rankings[0]
        worst_team, worst_value = rankings[-1]

        gap_percent = 0
        if lower_is_better:
            if best_value != 0:
                gap_percent = abs(worst_value - best_value) / best_value * 100
        else:
            if worst_value != 0:
                gap_percent = abs(best_value - worst_value) / worst_value * 100
            elif best_value != 0:
                gap_percent = 100.0

        return TeamComparison(
            metric_name=display_name,
            rankings=rankings,
            best_team=best_team,
            worst_team=worst_team,
            gap_percent=gap_percent
        )

    def compare_rhythm_patterns(
        self,
        teams_data: Dict[str, Tuple[CleanedTeamData, List[RhythmSegment], PerformanceMetrics]]
    ) -> Dict[str, Dict]:
        """比较不同队伍的节奏特点"""
        patterns = {}

        for team_name, (cleaned, segments, metrics) in teams_data.items():
            pattern = self._analyze_rhythm_pattern(segments, metrics)
            patterns[team_name] = pattern

        return patterns

    def _analyze_rhythm_pattern(
        self,
        segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> Dict:
        """分析单支队伍的节奏特点"""
        stable_segments = [s for s in segments if s.is_stable]
        unstable_segments = [s for s in segments if not s.is_stable]
        chaos_segments = [s for s in segments if s.has_chaos]
        high_fatigue_segments = [s for s in segments if s.fatigue_level > 0.6]

        segment_rates = [(s.end_distance, s.avg_stroke_rate) for s in segments if s.avg_stroke_rate > 0]

        if len(segment_rates) >= 2:
            rate_change = segment_rates[-1][1] - segment_rates[0][1]
        else:
            rate_change = 0

        segment_speeds = [(s.end_distance, s.avg_boat_speed) for s in segments if s.avg_boat_speed > 0]

        if len(segment_speeds) >= 2:
            speed_change = segment_speeds[-1][1] - segment_speeds[0][1]
        else:
            speed_change = 0

        rhythm_type = self._classify_rhythm_type(segments, metrics)

        return {
            "节奏类型": rhythm_type,
            "稳定段数": f"{len(stable_segments)}/{len(segments)}",
            "不稳定段": [f"{RACE_SEGMENTS[s.segment_id][2]}" for s in unstable_segments],
            "乱桨段数": len(chaos_segments),
            "高疲劳段": [f"{RACE_SEGMENTS[s.segment_id][2]}" for s in high_fatigue_segments],
            "桨频变化趋势": "上升" if rate_change > 3 else "下降" if rate_change < -3 else "平稳",
            "速度变化趋势": "加速" if speed_change > 0.5 else "减速" if speed_change < -0.5 else "平稳",
            "节奏特点": self._describe_pattern(segments, metrics)
        }

    def _classify_rhythm_type(
        self,
        segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> str:
        """分类节奏类型"""
        if metrics.rhythm_consistency_score >= 0.8 and metrics.team_sync_score >= 0.8:
            return "稳健控制型"
        elif metrics.sprint_efficiency >= 0.8 and metrics.fatigue_trend < 0.2:
            return "后程发力型"
        elif segments[0].avg_stroke_rate >= 85 and metrics.fatigue_trend > 0.3:
            return "起步冲刺激进型"
        elif metrics.avg_stroke_rate >= 80 and metrics.stroke_rate_volatility < 0.08:
            return "高频匀速型"
        elif metrics.avg_stroke_rate <= 70 and metrics.avg_speed >= 4.5:
            return "低频高效型"
        else:
            return "综合型"

    def _describe_pattern(
        self,
        segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[str]:
        """描述节奏特点"""
        descriptions = []

        if metrics.rhythm_consistency_score >= 0.8:
            descriptions.append("全程节奏控制优秀")
        elif metrics.rhythm_consistency_score >= 0.6:
            descriptions.append("节奏控制尚可，局部有波动")
        else:
            descriptions.append("节奏波动较大，需加强稳定性训练")

        if metrics.team_sync_score >= 0.8:
            descriptions.append("鼓桨同步度高，配合默契")
        elif metrics.team_sync_score >= 0.6:
            descriptions.append("同步度中等，有提升空间")
        else:
            descriptions.append("同步度较低，需加强配合训练")

        if metrics.drum_paddle_response_latency <= RESPONSE_LATENCY_NORMAL:
            descriptions.append("鼓点响应迅速")
        elif metrics.drum_paddle_response_latency <= RESPONSE_LATENCY_WARNING:
            descriptions.append("鼓点响应尚可")
        else:
            descriptions.append("鼓点响应偏慢")

        if metrics.sprint_efficiency >= 0.8:
            descriptions.append("冲刺能力强劲")
        elif metrics.sprint_efficiency >= 0.6:
            descriptions.append("冲刺能力中等")
        else:
            descriptions.append("冲刺能力需加强")

        if metrics.fatigue_trend <= 0.1:
            descriptions.append("抗疲劳能力强")
        elif metrics.fatigue_trend <= 0.3:
            descriptions.append("耐力尚可")
        else:
            descriptions.append("后半程疲劳明显")

        return descriptions


class MultiRoundComparator:
    """多轮比赛对比分析器 - 同队上午/下午/决赛三段数据对比"""

    def compare_team_rounds(
        self,
        team_name: str,
        rounds_data: Dict[RaceType, Tuple[CleanedTeamData, List[RhythmSegment], PerformanceMetrics]]
    ) -> MultiRoundComparison:
        """对比同一支队伍在多轮比赛中的表现"""
        rounds_metrics = {rt: m for rt, (_, _, m) in rounds_data.items()}
        rounds_segments = {rt: segs for rt, (_, segs, _) in rounds_data.items()}

        sorted_rounds = self._sort_rounds(rounds_metrics)
        best_round = sorted_rounds[0]
        worst_round = sorted_rounds[-1]

        speed_trend = self._analyze_speed_trend(rounds_metrics)
        rhythm_trend = self._analyze_rhythm_trend(rounds_metrics)
        fatigue_trend = self._analyze_fatigue_trend(rounds_metrics)

        improvement_areas = self._identify_improvement_areas(rounds_metrics, rounds_segments)

        priority_training = self._determine_priority_training(rounds_metrics, rounds_segments)

        return MultiRoundComparison(
            team_name=team_name,
            rounds=rounds_metrics,
            rounds_segments=rounds_segments,
            best_round=best_round,
            worst_round=worst_round,
            speed_trend=speed_trend,
            rhythm_trend=rhythm_trend,
            fatigue_trend=fatigue_trend,
            improvement_areas=improvement_areas,
            priority_training_segment=priority_training[0],
            priority_training_reason=priority_training[1]
        )

    def _sort_rounds(self, rounds_metrics: Dict[RaceType, PerformanceMetrics]) -> List[RaceType]:
        """按综合表现排序轮次（修正后船速、节奏一致性、冲刺效率加权）"""
        def score(m: PerformanceMetrics) -> float:
            speed_score = m.corrected_avg_speed if m.corrected_avg_speed > 0 else m.avg_speed
            rhythm_score = m.rhythm_consistency_score
            sprint_score = m.sprint_efficiency
            sync_score = m.team_sync_score
            return (
                speed_score * 0.35 +
                rhythm_score * 0.25 +
                sprint_score * 0.25 +
                sync_score * 0.15
            )

        sorted_items = sorted(rounds_metrics.items(), key=lambda x: score(x[1]), reverse=True)
        return [rt for rt, _ in sorted_items]

    def _analyze_speed_trend(self, rounds_metrics: Dict[RaceType, PerformanceMetrics]) -> str:
        """分析船速变化趋势"""
        ordered = self._get_ordered_rounds(rounds_metrics)
        if len(ordered) < 2:
            return "数据不足"

        speeds = [rounds_metrics[rt].corrected_avg_speed or rounds_metrics[rt].avg_speed for rt in ordered]
        if len(speeds) < 2:
            return "数据不足"

        first = speeds[0]
        last = speeds[-1]
        if first <= 0:
            return "数据不足"

        change_pct = (last - first) / first * 100

        if change_pct > 5:
            return f"逐轮提升 (+{change_pct:.1f}%)，状态渐入佳境"
        elif change_pct > -3:
            return f"基本稳定 ({change_pct:+.1f}%)，发挥平稳"
        elif change_pct > -8:
            return f"略有下降 ({change_pct:.1f}%)，需关注体能分配"
        else:
            return f"明显下滑 ({change_pct:.1f}%)，后程体能储备不足"

    def _analyze_rhythm_trend(self, rounds_metrics: Dict[RaceType, PerformanceMetrics]) -> str:
        """分析节奏一致性变化趋势"""
        ordered = self._get_ordered_rounds(rounds_metrics)
        if len(ordered) < 2:
            return "数据不足"

        rhythms = [rounds_metrics[rt].rhythm_consistency_score for rt in ordered]
        first = rhythms[0]
        last = rhythms[-1]
        change = last - first

        if change > 0.1:
            return f"节奏控制提升明显 (+{change:.2f})，配合越来越默契"
        elif change > -0.05:
            return f"节奏控制基本稳定 ({change:+.2f})"
        elif change > -0.15:
            return f"节奏有所波动 ({change:.2f})，注意力或体能下降"
        else:
            return f"节奏稳定性下降明显 ({change:.2f})，需加强稳定性训练"

    def _analyze_fatigue_trend(self, rounds_metrics: Dict[RaceType, PerformanceMetrics]) -> str:
        """分析疲劳趋势变化"""
        ordered = self._get_ordered_rounds(rounds_metrics)
        if len(ordered) < 2:
            return "数据不足"

        fatigues = [rounds_metrics[rt].fatigue_trend for rt in ordered]
        first = fatigues[0]
        last = fatigues[-1]
        change = last - first

        if change < -0.1:
            return f"抗疲劳能力提升 ({change:+.2f})，耐力进步明显"
        elif change < 0.05:
            return f"抗疲劳能力稳定 ({change:+.2f})"
        elif change < 0.15:
            return f"疲劳加剧 ({change:+.2f})，连续比赛体能消耗大"
        else:
            return f"疲劳严重恶化 ({change:+.2f})，急需加强耐力训练"

    def _identify_improvement_areas(
        self,
        rounds_metrics: Dict[RaceType, PerformanceMetrics],
        rounds_segments: Dict[RaceType, List[RhythmSegment]]
    ) -> List[str]:
        """识别需要改进的方面"""
        areas = []

        avg_drum_latency = statistics.mean([m.drum_latency_impact for m in rounds_metrics.values()])
        avg_fatigue = statistics.mean([m.fatigue_impact for m in rounds_metrics.values()])
        avg_speed_drop = statistics.mean([m.speed_drop_impact for m in rounds_metrics.values()])

        if avg_drum_latency > 0.4:
            areas.append(f"鼓点节奏控制问题突出（影响度{avg_drum_latency:.0%}），鼓手与划手配合需加强")
        if avg_fatigue > 0.4:
            areas.append(f"划桨疲劳问题明显（影响度{avg_fatigue:.0%}），全队体能储备不足")
        if avg_speed_drop > 0.4:
            areas.append(f"船速掉档频繁（影响度{avg_speed_drop:.0%}），配速策略需优化")

        worst_rt = self._sort_rounds(rounds_metrics)[-1]
        worst_m = rounds_metrics[worst_rt]
        if worst_m.rhythm_consistency_score < 0.6:
            areas.append(f"{worst_rt.value}节奏稳定性最差，需重点复盘该轮技术动作")
        if worst_m.team_sync_score < 0.6:
            areas.append(f"{worst_rt.value}全队同步度最低，划手间配合存在问题")

        if not areas:
            areas.append("整体表现均衡，继续保持系统训练")

        return areas

    def _determine_priority_training(
        self,
        rounds_metrics: Dict[RaceType, PerformanceMetrics],
        rounds_segments: Dict[RaceType, List[RhythmSegment]]
    ) -> Tuple[str, str]:
        """确定下一次训练优先练习的分段"""
        segment_scores = {}

        for rt, segments in rounds_segments.items():
            for seg in segments:
                seg_id = seg.segment_id
                seg_name = RACE_SEGMENTS[seg_id][2]

                if seg_id not in segment_scores:
                    segment_scores[seg_id] = {
                        "name": seg_name,
                        "total_score": 0.0,
                        "count": 0,
                        "causes": {}
                    }

                issue_score = (
                    seg.drum_latency_score * 0.3 +
                    seg.fatigue_score * 0.35 +
                    seg.speed_drop_score * 0.35
                )
                if not seg.is_stable:
                    issue_score += 0.2
                if seg.has_chaos:
                    issue_score += 0.2

                segment_scores[seg_id]["total_score"] += issue_score
                segment_scores[seg_id]["count"] += 1

                for cause in seg.performance_drop_causes:
                    cause_name = cause.value
                    segment_scores[seg_id]["causes"][cause_name] = \
                        segment_scores[seg_id]["causes"].get(cause_name, 0) + 1

        avg_scores = []
        for seg_id, data in segment_scores.items():
            if data["count"] > 0:
                avg = data["total_score"] / data["count"]
                avg_scores.append((seg_id, data["name"], avg, data["causes"]))

        avg_scores.sort(key=lambda x: x[2], reverse=True)

        if not avg_scores:
            return ("途中划段", "保持系统训练，巩固现有水平")

        top_seg_id, top_seg_name, top_score, top_causes = avg_scores[0]

        cause_descriptions = []
        if top_causes:
            sorted_causes = sorted(top_causes.items(), key=lambda x: x[1], reverse=True)
            for cause, cnt in sorted_causes[:2]:
                cause_descriptions.append(f"{cause}出现{cnt}次")

        reason_parts = [f"该分段综合问题得分{top_score:.2f}，是所有分段中最高"]
        if cause_descriptions:
            reason_parts.append("，主要问题：" + "、".join(cause_descriptions))
        reason_parts.append("，优先训练可快速提升整体成绩")

        return (top_seg_name, "".join(reason_parts))

    def _get_ordered_rounds(self, rounds_metrics: Dict[RaceType, PerformanceMetrics]) -> List[RaceType]:
        """按比赛时间顺序排列轮次"""
        ordered = []
        for rt in MULTI_ROUND_ORDER:
            if rt in rounds_metrics:
                ordered.append(rt)
        for rt in rounds_metrics.keys():
            if rt not in ordered:
                ordered.append(rt)
        return ordered


class TrainingAdvisor:
    """训练建议生成器"""

    def generate_suggestions(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSuggestion]:
        """生成个性化训练建议"""
        suggestions = []

        suggestions.extend(self._analyze_rhythm_stability(rhythm_segments, metrics))
        suggestions.extend(self._analyze_synchronization(rhythm_segments, metrics))
        suggestions.extend(self._analyze_sprint_performance(rhythm_segments, metrics))
        suggestions.extend(self._analyze_fatigue_resistance(rhythm_segments, metrics))
        suggestions.extend(self._analyze_response_time(metrics))
        suggestions.extend(self._analyze_data_quality(cleaned_data))

        suggestions.sort(key=lambda x: self._priority_weight(x.priority), reverse=True)

        return suggestions

    def _priority_weight(self, priority: str) -> int:
        """优先级权重"""
        weights = {"紧急": 3, "高": 2, "中": 1, "低": 0}
        return weights.get(priority, 0)

    def _analyze_rhythm_stability(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSuggestion]:
        """分析节奏稳定性并给出建议"""
        suggestions = []

        if metrics.rhythm_consistency_score < 0.6:
            unstable_segs = [s for s in rhythm_segments if not s.is_stable]
            seg_names = [RACE_SEGMENTS[s.segment_id][2] for s in unstable_segs]

            suggestions.append(TrainingSuggestion(
                aspect="节奏稳定性",
                priority="高" if metrics.rhythm_consistency_score < 0.4 else "中",
                description=f"全程节奏一致性得分仅{metrics.rhythm_consistency_score:.2f}，{'、'.join(seg_names)}表现不稳定",
                specific_advice="1. 每天进行30分钟定频划行训练，保持桨频在目标值±2以内\n2. 使用节拍器辅助训练，强化肌肉记忆\n3. 增加200米定速划训练，每组休息3分钟，共6组\n4. 分段训练不稳定航段，重复练习直到节奏稳定",
                expected_improvement="节奏一致性提升20%-30%，桨频标准差控制在2.0以内"
            ))

        if metrics.stroke_rate_volatility > 0.1:
            suggestions.append(TrainingSuggestion(
                aspect="桨频控制",
                priority="中",
                description=f"桨频波动度达{metrics.stroke_rate_volatility:.1%}，超过正常范围",
                specific_advice="1. 进行阶梯式桨频训练：50桨/分→60→70→80→70→60→50，每级保持1分钟\n2. 佩戴心率带，在有氧心率区间内训练桨频稳定性\n3. 每桨划水深度保持一致，注意入水和出水时机",
                expected_improvement="桨频波动度降低至8%以内"
            ))

        return suggestions

    def _analyze_synchronization(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSuggestion]:
        """分析同步度并给出建议"""
        suggestions = []

        if metrics.team_sync_score < 0.6:
            chaos_count = sum(1 for s in rhythm_segments if s.has_chaos)

            suggestions.append(TrainingSuggestion(
                aspect="全队同步度",
                priority="高" if metrics.team_sync_score < 0.4 else "中",
                description=f"全队同步度得分{metrics.team_sync_score:.2f}，检测到{chaos_count}处乱桨点",
                specific_advice="1. 进行无鼓点配合训练，培养划手间默契\n2. 视频回放分析，找出不同步的划手进行针对性纠正\n3. 增加划手配对训练：2人一组同步划行，逐步增加到全队\n4. 鼓手与划手进行眼神交流训练，强化信号传递",
                expected_improvement="同步度得分提升至0.7以上，乱桨点减少80%"
            ))

        low_sync_segs = [s for s in rhythm_segments if s.synchronization < 0.6]
        if low_sync_segs:
            seg_names = [RACE_SEGMENTS[s.segment_id][2] for s in low_sync_segs]
            suggestions.append(TrainingSuggestion(
                aspect="分段同步训练",
                priority="中",
                description=f"{'、'.join(seg_names)}同步度较低",
                specific_advice="针对低同步航段进行专项训练：\n1. 分解练习：每段单独训练10次\n2. 慢动作演练：以50%速度划行，感受每个动作细节\n3. 加入变节奏训练：从低桨频逐步提升到比赛桨频",
                expected_improvement="问题航段同步度提升0.2以上"
            ))

        return suggestions

    def _analyze_sprint_performance(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSuggestion]:
        """分析冲刺性能并给出建议"""
        suggestions = []

        if metrics.sprint_efficiency < 0.6:
            suggestions.append(TrainingSuggestion(
                aspect="冲刺能力",
                priority="高" if metrics.sprint_efficiency < 0.4 else "中",
                description=f"冲刺段效率仅{metrics.sprint_efficiency:.2f}，后程加速能力不足",
                specific_advice="1. 进行300米全力冲刺训练，每组休息5分钟，共4组\n2. 模拟比赛最后100米冲刺：从80%强度提升到100%\n3. 增加桨频提升训练：途中划保持70桨/分，冲刺时提升到95+\n4. 加强爆发力训练：深蹲、卧推、引体向上等力量训练",
                expected_improvement="冲刺效率提升至0.7以上，冲刺段速度提升5%-10%"
            ))

        return suggestions

    def _analyze_fatigue_resistance(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSuggestion]:
        """分析抗疲劳能力并给出建议"""
        suggestions = []

        if metrics.fatigue_trend > 0.2:
            high_fatigue_segs = [s for s in rhythm_segments if s.fatigue_level > 0.6]
            seg_names = [RACE_SEGMENTS[s.segment_id][2] for s in high_fatigue_segs]

            suggestions.append(TrainingSuggestion(
                aspect="抗疲劳能力",
                priority="高" if metrics.fatigue_trend > 0.4 else "中",
                description=f"疲劳趋势达{metrics.fatigue_trend:.2f}，{'、'.join(seg_names)}疲劳明显",
                specific_advice="1. 增加长距离有氧训练：2000米定速划，每周3次\n2. 进行间歇训练：500米划行+1分钟休息×8组\n3. 加强核心力量训练：平板支撑、俄罗斯转体等\n4. 优化体力分配策略：启航不要过猛，保持60%-70%体力到后程\n5. 注意赛后恢复：拉伸、按摩、营养补充",
                expected_improvement="疲劳趋势降低至0.15以内，后半程速度衰减减少50%"
            ))

        return suggestions

    def _analyze_response_time(self, metrics: PerformanceMetrics) -> List[TrainingSuggestion]:
        """分析响应时间并给出建议"""
        suggestions = []

        if metrics.drum_paddle_response_latency > RESPONSE_LATENCY_WARNING:
            suggestions.append(TrainingSuggestion(
                aspect="鼓点响应",
                priority="中",
                description=f"鼓点-划桨响应延迟{metrics.drum_paddle_response_latency:.3f}秒，超过理想范围",
                specific_advice="1. 进行快速反应训练：鼓手随机变换鼓点，划手立即跟随\n2. 缩短反应链训练：从听到鼓点到入水控制在0.1秒内\n3. 加强划手注意力训练，专注于鼓点和入水时机\n4. 鼓手与划手进行1对1配合训练",
                expected_improvement="响应延迟降低至0.08秒以内"
            ))

        return suggestions

    def _analyze_data_quality(self, cleaned_data: CleanedTeamData) -> List[TrainingSuggestion]:
        """根据数据质量给出训练管理建议"""
        suggestions = []

        if cleaned_data.overall_quality.value in ["较差", "无效"]:
            suggestions.append(TrainingSuggestion(
                aspect="数据采集质量",
                priority="紧急",
                description=f"数据质量为{cleaned_data.overall_quality.value}（可信度{cleaned_data.overall_confidence:.2f}），存在{len(cleaned_data.data_issues)}个数据问题",
                specific_advice="1. 对记录员进行规范培训，统一记录标准\n2. 检查记录设备，确保时间同步准确\n3. 建立数据审核机制，比赛后立即核对数据\n4. 重要场次安排多名记录员交叉验证\n5. 使用记录员校准参数进行数据修正",
                expected_improvement="数据可信度提升至0.7以上，问题减少80%"
            ))
        elif cleaned_data.overall_quality.value == "一般":
            suggestions.append(TrainingSuggestion(
                aspect="数据采集质量",
                priority="中",
                description=f"数据质量一般（可信度{cleaned_data.overall_confidence:.2f}），存在{len(cleaned_data.data_issues)}个数据问题",
                specific_advice="1. 针对发现的问题记录进行案例分析\n2. 提醒记录员注意关键时间点的准确性\n3. 下次比赛前进行数据采集演练",
                expected_improvement="数据可信度提升至0.8以上"
            ))

        return suggestions

    def generate_training_priorities(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingPriority]:
        """生成分段训练优先级列表，确定下次训练先练哪一段"""
        priorities = []

        for seg in rhythm_segments:
            seg_name = RACE_SEGMENTS[seg.segment_id][2]

            priority_score = (
                seg.drum_latency_score * 0.25 +
                seg.fatigue_score * 0.30 +
                seg.speed_drop_score * 0.30 +
                (0 if seg.is_stable else 0.10) +
                (0.05 if seg.has_chaos else 0.0) +
                (0 if seg.synchronization >= 0.7 else (0.7 - seg.synchronization) * 0.3)
            )

            scores = {
                PerformanceDropCause.DRUM_LATENCY: seg.drum_latency_score,
                PerformanceDropCause.PADDLE_FATIGUE: seg.fatigue_score,
                PerformanceDropCause.SPEED_DROP: seg.speed_drop_score,
            }
            sorted_causes = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            primary_issue = sorted_causes[0][0]
            primary_score = sorted_causes[0][1]

            if primary_score < 0.15 and seg.is_stable and seg.synchronization >= 0.7:
                continue

            issue_desc, training_method = self._get_priority_training_advice(
                seg, primary_issue, seg_name
            )

            priorities.append(TrainingPriority(
                segment_name=seg_name,
                segment_id=seg.segment_id,
                priority_score=priority_score,
                primary_issue=primary_issue,
                issue_description=issue_desc,
                training_method=training_method
            ))

        priorities.sort(key=lambda x: x.priority_score, reverse=True)
        return priorities

    def _get_priority_training_advice(
        self,
        seg: RhythmSegment,
        primary_issue: PerformanceDropCause,
        seg_name: str
    ) -> Tuple[str, str]:
        """获取优先训练的具体问题描述和训练方法"""
        if primary_issue == PerformanceDropCause.DRUM_LATENCY:
            desc = (f"{seg_name}鼓点间隔波动明显（变异系数{seg.drum_interval_std/seg.avg_drum_interval:.1%}），"
                    f"划手跟随困难，影响整体节奏")
            method = (f"1. 鼓手单独训练：保持稳定鼓点间隔，连续10分钟变异系数控制在5%以内\n"
                      f"2. 鼓桨配合训练：从60桨/分开始，每5分钟提升5桨/分，划手专注跟随\n"
                      f"3. {seg_name}专项：该段距离反复练习，鼓手刻意保持均匀节奏")
        elif primary_issue == PerformanceDropCause.PADDLE_FATIGUE:
            desc = (f"{seg_name}划手疲劳度达{seg.fatigue_score:.0%}，"
                    f"桨频从前期{max(seg.avg_stroke_rate - 5, 60):.0f}桨/分下降至{seg.avg_stroke_rate:.0f}桨/分")
            method = (f"1. 增加该段距离的反复冲刺训练：{int(seg.end_distance - seg.start_distance)}米×8组，间歇2分钟\n"
                      f"2. 长距离耐力训练：2000米定速划，保持桨频稳定不下降\n"
                      f"3. 核心力量训练：平板支撑2分钟×3组、俄罗斯转体30次×3组\n"
                      f"4. 优化体力分配：前半段控制在70%强度，保留体力给{seg_name}")
        elif primary_issue == PerformanceDropCause.SPEED_DROP:
            desc = (f"{seg_name}船速较前段下降{seg.speed_drop_score:.0%}，"
                    f"实际船速{seg.avg_boat_speed:.1f}m/s，修正后{seg.corrected_speed:.1f}m/s")
            method = (f"1. 配速训练：分段设定目标船速，使用GPS实时反馈，确保{seg_name}不低于目标\n"
                      f"2. 划水深度训练：每桨加大入水深度，增加推水距离，保持船速不掉\n"
                      f"3. 衔接训练：上一段结束前50米开始调整，平滑过渡到{seg_name}\n"
                      f"4. 全队合力：强调{seg_name}每一桨都要全力，避免个别划手放松")
        else:
            desc = f"{seg_name}综合表现不佳，节奏稳定性{seg.rhythm_stability:.0%}，同步度{seg.synchronization:.0%}"
            method = (f"1. {seg_name}分段反复练习10次，每次记录节奏和同步数据\n"
                      f"2. 慢动作分解训练：以50%速度划行，强调动作一致性\n"
                      f"3. 视频回放分析：找出该段技术问题，针对性纠正")

        return desc, method

    def analyze_performance_causes(
        self, metrics: PerformanceMetrics
    ) -> List[Tuple[str, str, float]]:
        """分析全程性能下降的三类原因（鼓点延迟/划桨疲劳/船速掉档）"""
        causes = []

        causes.append((
            "鼓点延迟",
            "鼓手节奏不稳或划手响应慢，导致鼓桨配合脱节",
            metrics.drum_latency_impact
        ))
        causes.append((
            "划桨疲劳",
            "划手体能下降，桨频和划水力度衰减",
            metrics.fatigue_impact
        ))
        causes.append((
            "船速掉档",
            "配速策略不当或技术变形，船速明显低于预期",
            metrics.speed_drop_impact
        ))

        causes.sort(key=lambda x: x[2], reverse=True)
        return causes
