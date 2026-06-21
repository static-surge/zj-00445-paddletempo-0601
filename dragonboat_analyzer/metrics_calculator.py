"""统计计算模块 - 计算平均桨频、节奏波动、冲刺效率、鼓点响应延迟"""

import statistics
from typing import List, Tuple
from .models import CleanedTeamData, PerformanceMetrics, RhythmSegment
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
            fatigue_trend=fatigue_trend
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

        if not mid_segments or sprint.avg_boat_speed <= 0:
            return 0.0

        mid_avg_speed = statistics.mean([s.avg_boat_speed for s in mid_segments if s.avg_boat_speed > 0])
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
