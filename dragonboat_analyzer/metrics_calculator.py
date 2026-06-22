"""统计计算模块 - 计算平均桨频、节奏波动、冲刺效率、鼓点响应延迟，含环境修正"""

import statistics
from typing import List, Tuple
from .models import (
    CleanedTeamData, PerformanceMetrics, RhythmSegment,
    EnvCorrectionFactors, SegmentPerformanceIssue, PerformanceDropCause
)
from .config import (
    RACE_SEGMENTS,
    SPRINT_SEGMENT_INDEX,
    SPRINT_SPEED_BOOST_THRESHOLD,
    RESPONSE_LATENCY_NORMAL,
    RESPONSE_LATENCY_WARNING,
    TOTAL_DISTANCE,
)


class MetricsCalculator:
    """性能指标计算器"""

    def calculate(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment]
    ) -> PerformanceMetrics:
        """计算所有性能指标"""
        from .rhythm_analyzer import RhythmAnalyzer

        total_time = self._calculate_total_time(cleaned_data)
        avg_speed = self._calculate_avg_speed(cleaned_data, total_time)
        avg_stroke_rate = self._calculate_avg_stroke_rate(rhythm_segments)
        stroke_rate_volatility = self._calculate_stroke_rate_volatility(rhythm_segments)
        avg_drum_rate = self._calculate_avg_drum_rate(rhythm_segments)
        response_latency = self._calculate_drum_paddle_latency(cleaned_data)
        sprint_efficiency = self._calculate_sprint_efficiency(rhythm_segments)
        rhythm_consistency = self._calculate_rhythm_consistency(rhythm_segments)
        team_sync_score = self._calculate_team_sync_score(rhythm_segments)
        fatigue_trend = self._calculate_fatigue_trend(rhythm_segments)

        analyzer = RhythmAnalyzer()
        env_factors = analyzer.get_env_factors(cleaned_data)

        corrected_avg_speed = self._calculate_corrected_avg_speed(rhythm_segments, env_factors)
        performance_issues = self._identify_performance_issues(rhythm_segments)
        drum_latency_impact = self._calculate_impact_score(rhythm_segments, "drum")
        fatigue_impact = self._calculate_impact_score(rhythm_segments, "fatigue")
        speed_drop_impact = self._calculate_impact_score(rhythm_segments, "speed")

        return PerformanceMetrics(
            team_name=cleaned_data.team_name,
            race_type=cleaned_data.race_type,
            total_distance=TOTAL_DISTANCE,
            total_time=total_time,
            avg_speed=avg_speed,
            avg_stroke_rate=avg_stroke_rate,
            stroke_rate_volatility=stroke_rate_volatility,
            avg_drum_rate=avg_drum_rate,
            drum_paddle_response_latency=response_latency,
            sprint_efficiency=sprint_efficiency,
            rhythm_consistency_score=rhythm_consistency,
            team_sync_score=team_sync_score,
            fatigue_trend=fatigue_trend,
            corrected_avg_speed=corrected_avg_speed,
            env_factors=env_factors,
            performance_issues=performance_issues,
            drum_latency_impact=drum_latency_impact,
            fatigue_impact=fatigue_impact,
            speed_drop_impact=speed_drop_impact
        )

    def _calculate_total_time(self, cleaned_data: CleanedTeamData) -> float:
        """计算总用时"""
        valid_times = [s.elapsed_time for s in cleaned_data.segment_times if s.elapsed_time is not None]
        if valid_times:
            return sum(valid_times)

        if cleaned_data.segment_times and len(cleaned_data.segment_times) >= 2:
            start = cleaned_data.segment_times[0].timestamp
            end = cleaned_data.segment_times[-1].timestamp
            return (end - start).total_seconds()

        return 0.0

    def _calculate_avg_speed(self, cleaned_data: CleanedTeamData, total_time: float) -> float:
        """计算平均船速"""
        if total_time <= 0:
            return 0.0
        return TOTAL_DISTANCE / total_time

    def _calculate_avg_stroke_rate(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算平均桨频"""
        valid_rates = [s.avg_stroke_rate for s in rhythm_segments if s.avg_stroke_rate > 0]
        if not valid_rates:
            return 0.0
        return statistics.mean(valid_rates)

    def _calculate_stroke_rate_volatility(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算桨频波动度 (变异系数)"""
        valid_rates = [s.avg_stroke_rate for s in rhythm_segments if s.avg_stroke_rate > 0]
        if len(valid_rates) < 2:
            return 0.0

        mean_rate = statistics.mean(valid_rates)
        if mean_rate <= 0:
            return 0.0

        std_dev = statistics.stdev(valid_rates)
        return std_dev / mean_rate

    def _calculate_avg_drum_rate(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算平均鼓点频率"""
        valid_intervals = [s.avg_drum_interval for s in rhythm_segments if s.avg_drum_interval > 0]
        if not valid_intervals:
            return 0.0

        avg_interval = statistics.mean(valid_intervals)
        if avg_interval <= 0:
            return 0.0

        return 60.0 / avg_interval

    def _calculate_drum_paddle_latency(self, cleaned_data: CleanedTeamData) -> float:
        """计算鼓点-划桨响应延迟 (秒)"""
        drums = cleaned_data.drum_records
        paddles = cleaned_data.paddle_records

        if not drums or not paddles:
            return 0.0

        latencies = []

        drum_times = [(d.timestamp, d.beat_count) for d in drums if d.interval is not None]
        paddle_times = [(p.timestamp, p.stroke_count) for p in paddles if p.stroke_rate is not None]

        if len(drum_times) < 2 or len(paddle_times) < 2:
            return 0.0

        drum_rates = []
        for i in range(1, len(drum_times)):
            time_diff = (drum_times[i][0] - drum_times[i-1][0]).total_seconds()
            beat_diff = drum_times[i][1] - drum_times[i-1][1]
            if beat_diff > 0 and time_diff > 0:
                drum_rates.append((drum_times[i][0], beat_diff / time_diff))

        paddle_rates = []
        for i in range(1, len(paddle_times)):
            time_diff = (paddle_times[i][0] - paddle_times[i-1][0]).total_seconds()
            stroke_diff = paddle_times[i][1] - paddle_times[i-1][1]
            if stroke_diff > 0 and time_diff > 0:
                paddle_rates.append((paddle_times[i][0], stroke_diff / time_diff))

        for paddle_time, paddle_rate in paddle_rates:
            for drum_time, drum_rate in drum_rates:
                time_diff = (paddle_time - drum_time).total_seconds()
                if -5 <= time_diff <= 5:
                    rate_diff = abs(paddle_rate - drum_rate) / max(drum_rate, paddle_rate)
                    if rate_diff < 0.2:
                        latencies.append(abs(time_diff))
                        break

        if latencies:
            avg_latency = statistics.mean(latencies)
            return min(avg_latency, 1.0)

        return 0.0

    def _calculate_sprint_efficiency(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算冲刺段效率 (0-1)"""
        if len(rhythm_segments) <= SPRINT_SEGMENT_INDEX:
            return 0.0

        sprint = rhythm_segments[SPRINT_SEGMENT_INDEX]
        mid_segments = [s for s in rhythm_segments if 1 <= s.segment_id <= 3]

        valid_speeds = [s.avg_boat_speed for s in mid_segments if s.avg_boat_speed > 0]
        if not valid_speeds or sprint.avg_boat_speed <= 0:
            return 0.0

        mid_avg_speed = statistics.mean(valid_speeds)
        if mid_avg_speed <= 0:
            return 0.0

        speed_ratio = sprint.avg_boat_speed / mid_avg_speed

        efficiency = 0.0
        if speed_ratio >= SPRINT_SPEED_BOOST_THRESHOLD:
            efficiency = min(1.0, speed_ratio / 1.3)
        elif speed_ratio >= 1.0:
            efficiency = 0.5 + 0.5 * (speed_ratio - 1.0) / (SPRINT_SPEED_BOOST_THRESHOLD - 1.0)
        else:
            efficiency = max(0.0, speed_ratio / 1.0)

        if sprint.rhythm_stability > 0:
            efficiency *= 0.7 + 0.3 * sprint.rhythm_stability

        if sprint.fatigue_level > 0:
            efficiency *= (1 - 0.3 * sprint.fatigue_level)

        return max(0, min(1, efficiency))

    def _calculate_rhythm_consistency(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算全程节奏一致性得分 (0-1)"""
        if not rhythm_segments:
            return 0.0

        stabilities = [s.rhythm_stability for s in rhythm_segments]
        avg_stability = statistics.mean(stabilities)

        stable_count = sum(1 for s in rhythm_segments if s.is_stable)
        stable_ratio = stable_count / len(rhythm_segments)

        mid_segments = [s for s in rhythm_segments if 1 <= s.segment_id <= 3]
        if mid_segments:
            mid_rates = [s.avg_stroke_rate for s in mid_segments if s.avg_stroke_rate > 0]
            if len(mid_rates) >= 2:
                rate_std = statistics.stdev(mid_rates)
                rate_mean = statistics.mean(mid_rates)
                rate_consistency = max(0, 1 - rate_std / rate_mean) if rate_mean > 0 else 0
            else:
                rate_consistency = 1.0
        else:
            rate_consistency = 0.5

        consistency = (
            0.4 * avg_stability
            + 0.3 * stable_ratio
            + 0.3 * rate_consistency
        )

        return max(0, min(1, consistency))

    def _calculate_team_sync_score(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算全队同步度得分 (0-1)"""
        if not rhythm_segments:
            return 0.0

        syncs = [s.synchronization for s in rhythm_segments]
        avg_sync = statistics.mean(syncs)

        low_sync_segments = sum(1 for s in rhythm_segments if s.synchronization < 0.6)
        penalty = low_sync_segments * 0.1

        chaos_segments = sum(1 for s in rhythm_segments if s.has_chaos)
        chaos_penalty = chaos_segments * 0.15

        score = avg_sync - penalty - chaos_penalty
        return max(0, min(1, score))

    def _calculate_fatigue_trend(self, rhythm_segments: List[RhythmSegment]) -> float:
        """计算疲劳趋势 (负值表示疲劳加剧)"""
        if len(rhythm_segments) < 3:
            return 0.0

        early_segments = rhythm_segments[:2]
        late_segments = rhythm_segments[-2:]

        early_fatigue = statistics.mean([s.fatigue_level for s in early_segments])
        late_fatigue = statistics.mean([s.fatigue_level for s in late_segments])

        trend = late_fatigue - early_fatigue
        return max(-1, min(1, trend))

    def _calculate_corrected_avg_speed(
        self,
        rhythm_segments: List[RhythmSegment],
        env_factors: EnvCorrectionFactors
    ) -> float:
        """计算环境修正后的平均船速"""
        corrected_speeds = [s.corrected_speed for s in rhythm_segments if s.corrected_speed > 0]
        if corrected_speeds:
            return statistics.mean(corrected_speeds)
        return 0.0

    def _identify_performance_issues(
        self, rhythm_segments: List[RhythmSegment]
    ) -> List[SegmentPerformanceIssue]:
        """识别各分段的性能问题及主要原因"""
        issues = []

        for seg in rhythm_segments:
            if not seg.performance_drop_causes:
                continue

            seg_name = RACE_SEGMENTS[seg.segment_id][2]

            scores = {
                PerformanceDropCause.DRUM_LATENCY: seg.drum_latency_score,
                PerformanceDropCause.PADDLE_FATIGUE: seg.fatigue_score,
                PerformanceDropCause.SPEED_DROP: seg.speed_drop_score,
            }

            sorted_causes = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            primary_cause, severity = sorted_causes[0]

            if severity < 0.3:
                continue

            contributing = []
            if seg.drum_latency_score > 0.3:
                contributing.append(f"鼓点间隔波动显著")
            if seg.fatigue_score > 0.3:
                contributing.append(f"疲劳度达{seg.fatigue_score:.0%}")
            if seg.speed_drop_score > 0.3:
                contributing.append(f"船速下降{seg.speed_drop_score:.0%}")
            if not seg.is_stable:
                contributing.append("节奏不稳定")
            if seg.has_chaos:
                contributing.append("存在乱桨现象")

            desc_map = {
                PerformanceDropCause.DRUM_LATENCY: f"鼓点节奏不稳，间隔变异系数偏高，划手难以跟随",
                PerformanceDropCause.PADDLE_FATIGUE: f"划手体能下降明显，桨频和力度都出现衰减",
                PerformanceDropCause.SPEED_DROP: f"船速较前段明显下降，偏离目标配速",
                PerformanceDropCause.WEATHER_FACTOR: f"受水流或风向影响，客观条件不利",
                PerformanceDropCause.UNKNOWN: f"综合因素导致性能波动",
            }

            issues.append(SegmentPerformanceIssue(
                segment_id=seg.segment_id,
                segment_name=seg_name,
                primary_cause=primary_cause,
                severity=severity,
                description=desc_map.get(primary_cause, "性能下降"),
                contributing_factors=contributing
            ))

        return issues

    def _calculate_impact_score(
        self, rhythm_segments: List[RhythmSegment], cause_type: str
    ) -> float:
        """计算某类原因对全程的影响得分 (0-1)"""
        if not rhythm_segments:
            return 0.0

        scores = []
        for seg in rhythm_segments:
            if cause_type == "drum":
                scores.append(seg.drum_latency_score)
            elif cause_type == "fatigue":
                scores.append(seg.fatigue_score)
            elif cause_type == "speed":
                scores.append(seg.speed_drop_score)
            else:
                scores.append(0.0)

        if scores:
            return statistics.mean(scores)
        return 0.0
