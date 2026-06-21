"""节奏分析模块 - 识别稳定段、疲劳点、乱桨检测"""

import statistics
from typing import List, Tuple, Optional
from datetime import timedelta
from .models import (
    CleanedTeamData, RhythmSegment,
    DrumRecord, PaddleRecord, SpeedRecord
)
from .config import (
    RACE_SEGMENTS,
    RHYTHM_STABILITY_THRESHOLD,
    STROKE_RATE_STD_MAX,
    DRUM_INTERVAL_STD_MAX,
    FATIGUE_THRESHOLD,
    SPEED_DECAY_THRESHOLD,
    STROKE_RATE_DROP_THRESHOLD,
    CHAOS_STROKE_RATE_SPIKE,
    CHAOS_SYNC_THRESHOLD,
    CHAOS_SPEED_DROP,
    TOTAL_DISTANCE,
)


class RhythmAnalyzer:
    """节奏分析器"""

    def analyze(self, cleaned_data: CleanedTeamData) -> List[RhythmSegment]:
        """分析所有分段的节奏特征"""
        rhythm_segments = []

        for seg_id, (start, end, name) in enumerate(RACE_SEGMENTS):
            segment = self._analyze_segment(
                cleaned_data, seg_id, start, end, name, rhythm_segments
            )
            rhythm_segments.append(segment)

        return rhythm_segments

    def _analyze_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg_id: int,
        start: float,
        end: float,
        name: str,
        previous_segments: List[RhythmSegment]
    ) -> RhythmSegment:
        """分析单个分段的节奏特征"""
        seg_drums = self._filter_by_distance(cleaned_data.drum_records, start, end, cleaned_data)
        seg_paddles = self._filter_by_distance(cleaned_data.paddle_records, start, end, cleaned_data)
        seg_speeds = self._filter_speed_by_distance(cleaned_data.speed_records, start, end)

        avg_stroke_rate, stroke_rate_std = self._calculate_stroke_rate_stats(seg_paddles)
        avg_drum_interval, drum_interval_std = self._calculate_drum_stats(seg_drums)
        avg_boat_speed, speed_std = self._calculate_speed_stats(seg_speeds)

        rhythm_stability = self._calculate_rhythm_stability(
            stroke_rate_std, drum_interval_std, speed_std
        )

        synchronization = self._calculate_synchronization(
            seg_drums, seg_paddles, avg_drum_interval, avg_stroke_rate
        )

        is_stable = rhythm_stability >= RHYTHM_STABILITY_THRESHOLD

        fatigue_level = self._calculate_fatigue_level(
            seg_paddles, seg_speeds, avg_stroke_rate, avg_boat_speed,
            previous_segments, start
        )

        chaos_points = self._detect_chaos_points(
            seg_paddles, seg_speeds, start, end,
            avg_stroke_rate, avg_boat_speed, synchronization
        )
        has_chaos = len(chaos_points) > 0

        return RhythmSegment(
            segment_id=seg_id,
            start_distance=start,
            end_distance=end,
            avg_stroke_rate=avg_stroke_rate,
            stroke_rate_std=stroke_rate_std,
            avg_drum_interval=avg_drum_interval,
            drum_interval_std=drum_interval_std,
            avg_boat_speed=avg_boat_speed,
            speed_std=speed_std,
            rhythm_stability=rhythm_stability,
            synchronization=synchronization,
            is_stable=is_stable,
            fatigue_level=fatigue_level,
            has_chaos=has_chaos,
            chaos_points=chaos_points
        )

    def _filter_by_distance(
        self,
        records: List,
        start: float,
        end: float,
        cleaned_data: CleanedTeamData
    ) -> List:
        """根据距离范围过滤记录"""
        if not records:
            return []

        total_time = 0
        valid_segments = [s for s in cleaned_data.segment_times if s.elapsed_time is not None]
        if valid_segments:
            total_time = sum(s.elapsed_time for s in valid_segments)

        if total_time <= 0:
            return records

        result = []
        for r in records:
            if hasattr(r, 'timestamp') and cleaned_data.segment_times:
                start_time = cleaned_data.segment_times[0].timestamp
                elapsed = (r.timestamp - start_time).total_seconds()
                if total_time > 0:
                    distance = (elapsed / total_time) * TOTAL_DISTANCE
                    if start <= distance <= end:
                        result.append(r)
                else:
                    result.append(r)

        return result if result else records

    def _filter_speed_by_distance(
        self,
        records: List[SpeedRecord],
        start: float,
        end: float
    ) -> List[SpeedRecord]:
        """根据距离过滤速度记录"""
        return [r for r in records if start <= r.distance <= end]

    def _calculate_stroke_rate_stats(
        self, records: List[PaddleRecord]
    ) -> Tuple[float, float]:
        """计算划桨频率统计"""
        valid_rates = [r.stroke_rate for r in records if r.stroke_rate is not None]
        if not valid_rates:
            return 0.0, 0.0

        avg = statistics.mean(valid_rates)
        std = statistics.stdev(valid_rates) if len(valid_rates) > 1 else 0.0
        return avg, std

    def _calculate_drum_stats(
        self, records: List[DrumRecord]
    ) -> Tuple[float, float]:
        """计算鼓点间隔统计"""
        valid_intervals = [r.interval for r in records if r.interval is not None]
        if not valid_intervals:
            return 0.0, 0.0

        avg = statistics.mean(valid_intervals)
        std = statistics.stdev(valid_intervals) if len(valid_intervals) > 1 else 0.0
        return avg, std

    def _calculate_speed_stats(
        self, records: List[SpeedRecord]
    ) -> Tuple[float, float]:
        """计算船速统计"""
        valid_speeds = [r.boat_speed for r in records]
        if not valid_speeds:
            return 0.0, 0.0

        avg = statistics.mean(valid_speeds)
        std = statistics.stdev(valid_speeds) if len(valid_speeds) > 1 else 0.0
        return avg, std

    def _calculate_rhythm_stability(
        self,
        stroke_rate_std: float,
        drum_interval_std: float,
        speed_std: float
    ) -> float:
        """计算节奏稳定性得分 (0-1)"""
        score = 1.0

        if stroke_rate_std > 0:
            score *= max(0, 1 - (stroke_rate_std / STROKE_RATE_STD_MAX))
        if drum_interval_std > 0:
            score *= max(0, 1 - (drum_interval_std / DRUM_INTERVAL_STD_MAX))
        if speed_std > 0 and speed_std > 0.3:
            score *= max(0, 1 - (speed_std / 1.0))

        return max(0, min(1, score))

    def _calculate_synchronization(
        self,
        drums: List[DrumRecord],
        paddles: List[PaddleRecord],
        avg_drum_interval: float,
        avg_stroke_rate: float
    ) -> float:
        """计算鼓桨同步度 (0-1)"""
        if avg_drum_interval <= 0 or avg_stroke_rate <= 0:
            return 0.5

        drum_rate = 60.0 / avg_drum_interval if avg_drum_interval > 0 else 0

        rate_ratio = min(drum_rate, avg_stroke_rate) / max(drum_rate, avg_stroke_rate) if max(drum_rate, avg_stroke_rate) > 0 else 0

        sync_score = rate_ratio

        if len(drums) > 1 and len(paddles) > 1:
            drum_intervals = [d.interval for d in drums if d.interval is not None]
            paddle_rates = [p.stroke_rate for p in paddles if p.stroke_rate is not None]

            if len(drum_intervals) > 1 and len(paddle_rates) > 1:
                drum_cv = statistics.stdev(drum_intervals) / statistics.mean(drum_intervals) if statistics.mean(drum_intervals) > 0 else 1
                paddle_cv = statistics.stdev(paddle_rates) / statistics.mean(paddle_rates) if statistics.mean(paddle_rates) > 0 else 1

                stability_factor = 1 - 0.5 * (drum_cv + paddle_cv)
                sync_score = 0.6 * rate_ratio + 0.4 * max(0, stability_factor)

        return max(0, min(1, sync_score))

    def _calculate_fatigue_level(
        self,
        paddles: List[PaddleRecord],
        speeds: List[SpeedRecord],
        avg_stroke_rate: float,
        avg_boat_speed: float,
        previous_segments: List[RhythmSegment],
        current_start: float
    ) -> float:
        """计算疲劳程度 (0-1)"""
        if not previous_segments:
            return 0.0

        fatigue = 0.0
        factor_count = 0

        mid_segments = [s for s in previous_segments if s.segment_id >= 1 and s.segment_id <= 3]
        if mid_segments and avg_stroke_rate > 0:
            mid_avg_rate = statistics.mean([s.avg_stroke_rate for s in mid_segments if s.avg_stroke_rate > 0])
            if mid_avg_rate > 0:
                rate_drop = (mid_avg_rate - avg_stroke_rate) / mid_avg_rate
                if rate_drop > 0:
                    fatigue += min(1, rate_drop / (STROKE_RATE_DROP_THRESHOLD / mid_avg_rate))
                    factor_count += 1

        if mid_segments and avg_boat_speed > 0:
            mid_avg_speed = statistics.mean([s.avg_boat_speed for s in mid_segments if s.avg_boat_speed > 0])
            if mid_avg_speed > 0:
                speed_drop = (mid_avg_speed - avg_boat_speed) / mid_avg_speed
                if speed_drop > 0:
                    fatigue += min(1, speed_drop / SPEED_DECAY_THRESHOLD)
                    factor_count += 1

        if paddles and len(paddles) >= 3:
            valid_rates = [p.stroke_rate for p in paddles if p.stroke_rate is not None]
            if len(valid_rates) >= 3:
                first_third = statistics.mean(valid_rates[:len(valid_rates)//3])
                last_third = statistics.mean(valid_rates[-len(valid_rates)//3:])
                if first_third > 0:
                    internal_drop = (first_third - last_third) / first_third
                    if internal_drop > 0:
                        fatigue += min(1, internal_drop / 0.1)
                        factor_count += 1

        if current_start > 500:
            fatigue += min(1, (current_start - 500) / 500)
            factor_count += 1

        if factor_count > 0:
            fatigue = fatigue / factor_count

        return max(0, min(1, fatigue))

    def _detect_chaos_points(
        self,
        paddles: List[PaddleRecord],
        speeds: List[SpeedRecord],
        start: float,
        end: float,
        avg_stroke_rate: float,
        avg_boat_speed: float,
        synchronization: float
    ) -> List[Tuple[float, str]]:
        """检测乱桨点"""
        chaos_points = []

        if synchronization < CHAOS_SYNC_THRESHOLD:
            chaos_points.append(((start + end) / 2, "整段同步度低，疑似乱桨"))

        valid_rates = [(p, p.stroke_rate) for p in paddles if p.stroke_rate is not None]
        for i, (p, rate) in enumerate(valid_rates):
            if avg_stroke_rate > 0:
                deviation = abs(rate - avg_stroke_rate) / avg_stroke_rate
                if deviation > CHAOS_STROKE_RATE_SPIKE / avg_stroke_rate:
                    pos = start + (i / max(1, len(valid_rates) - 1)) * (end - start)
                    chaos_points.append((pos, f"桨频突变: {avg_stroke_rate:.0f} -> {rate:.0f} 桨/分"))

        valid_speeds = [(s, s.boat_speed) for s in speeds]
        for i, (s, speed) in enumerate(valid_speeds):
            if avg_boat_speed > 0:
                drop = (avg_boat_speed - speed) / avg_boat_speed
                if drop > CHAOS_SPEED_DROP:
                    chaos_points.append((s.distance, f"速度骤降: {avg_boat_speed:.1f} -> {speed:.1f} m/s"))

        if len(valid_rates) >= 3:
            for i in range(1, len(valid_rates) - 1):
                prev_rate = valid_rates[i-1][1]
                curr_rate = valid_rates[i][1]
                next_rate = valid_rates[i+1][1]

                if prev_rate > 0 and next_rate > 0:
                    spike_up = curr_rate > prev_rate * 1.2 and curr_rate > next_rate * 1.2
                    spike_down = curr_rate < prev_rate * 0.8 and curr_rate < next_rate * 0.8

                    if spike_up or spike_down:
                        pos = start + (i / max(1, len(valid_rates) - 1)) * (end - start)
                        chaos_points.append((pos, f"桨频异常波动: {prev_rate:.0f} -> {curr_rate:.0f} -> {next_rate:.0f}"))

        return chaos_points
