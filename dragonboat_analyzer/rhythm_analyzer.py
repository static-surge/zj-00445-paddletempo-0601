"""节奏分析模块 - 识别稳定段、疲劳点、乱桨检测，含环境修正和性能下降原因分析"""

import statistics
from typing import List, Tuple, Optional
from datetime import timedelta
from .models import (
    CleanedTeamData, RhythmSegment,
    DrumRecord, PaddleRecord, SpeedRecord, WeatherRecord,
    EnvCorrectionFactors, PerformanceDropCause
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
    WATER_FLOW_NEUTRAL_MIN,
    WATER_FLOW_NEUTRAL_MAX,
    WATER_FLOW_FAVORABLE,
    WATER_FLOW_ADVERSE,
    WATER_FLOW_WEIGHT,
    WIND_DIRECTION_FACTORS,
    WIND_SPEED_CALM,
    WIND_SPEED_LIGHT,
    WIND_SPEED_MODERATE,
    WIND_SPEED_STRONG,
    WIND_WEIGHT,
    DRUM_LATENCY_CAUSE_THRESHOLD,
    DRUM_INTERVAL_VOLATILITY_THRESHOLD,
    FATIGUE_CAUSE_THRESHOLD,
    STROKE_RATE_DROP_CAUSE,
    SPEED_DROP_CAUSE_THRESHOLD,
    RESPONSE_LATENCY_WARNING,
)


class RhythmAnalyzer:
    """节奏分析器"""

    def analyze(self, cleaned_data: CleanedTeamData) -> List[RhythmSegment]:
        """分析所有分段的节奏特征"""
        rhythm_segments = []
        env_factors = self._calculate_env_correction_factors(cleaned_data.weather_records)

        for seg_id, (start, end, name) in enumerate(RACE_SEGMENTS):
            segment = self._analyze_segment(
                cleaned_data, seg_id, start, end, name, rhythm_segments, env_factors
            )
            rhythm_segments.append(segment)

        return rhythm_segments

    def get_env_factors(self, cleaned_data: CleanedTeamData) -> EnvCorrectionFactors:
        """获取环境修正因子"""
        return self._calculate_env_correction_factors(cleaned_data.weather_records)

    def _calculate_env_correction_factors(
        self, weather_records: List[WeatherRecord]
    ) -> EnvCorrectionFactors:
        """计算水流和风向的环境修正因子"""
        if not weather_records:
            return EnvCorrectionFactors(
                water_flow_factor=1.0,
                wind_factor=1.0,
                combined_factor=1.0,
                water_flow_description="无水文数据",
                wind_description="无气象数据"
            )

        avg_water_flow = statistics.mean([w.water_flow for w in weather_records])
        avg_wind_speed = statistics.mean([w.wind_speed for w in weather_records])
        avg_wind_direction = weather_records[0].wind_direction

        water_flow_factor = self._calc_water_flow_factor(avg_water_flow)
        wind_factor = self._calc_wind_factor(avg_wind_speed, avg_wind_direction)

        combined_factor = (
            water_flow_factor * WATER_FLOW_WEIGHT + wind_factor * WIND_WEIGHT
        ) / (WATER_FLOW_WEIGHT + WIND_WEIGHT)

        water_flow_desc = self._describe_water_flow(avg_water_flow)
        wind_desc = self._describe_wind(avg_wind_speed, avg_wind_direction)

        return EnvCorrectionFactors(
            water_flow_factor=water_flow_factor,
            wind_factor=wind_factor,
            combined_factor=combined_factor,
            water_flow_description=water_flow_desc,
            wind_description=wind_desc
        )

    def _calc_water_flow_factor(self, water_flow: float) -> float:
        """计算水流修正因子，>1表示需修正（水流帮助），<1表示不利"""
        if water_flow <= WATER_FLOW_ADVERSE:
            return 1.08
        elif water_flow < WATER_FLOW_NEUTRAL_MIN:
            return 1.04
        elif water_flow <= WATER_FLOW_NEUTRAL_MAX:
            return 1.0
        elif water_flow <= WATER_FLOW_FAVORABLE:
            return 0.96
        else:
            return 0.92

    def _calc_wind_factor(self, wind_speed: float, wind_direction: str) -> float:
        """计算风向风速修正因子"""
        direction_factor = WIND_DIRECTION_FACTORS.get(wind_direction, 1.0)

        if wind_speed <= WIND_SPEED_CALM:
            speed_factor = 1.0
        elif wind_speed <= WIND_SPEED_LIGHT:
            speed_factor = 1.0 + 0.5 * (wind_speed - WIND_SPEED_CALM) / (WIND_SPEED_LIGHT - WIND_SPEED_CALM)
        elif wind_speed <= WIND_SPEED_MODERATE:
            speed_factor = 1.5 + 0.5 * (wind_speed - WIND_SPEED_LIGHT) / (WIND_SPEED_MODERATE - WIND_SPEED_LIGHT)
        else:
            speed_factor = 2.0

        base_diff = abs(direction_factor - 1.0)
        adjusted_diff = base_diff * speed_factor
        if direction_factor >= 1.0:
            return 1.0 + adjusted_diff
        else:
            return 1.0 - adjusted_diff

    def _describe_water_flow(self, water_flow: float) -> str:
        """描述水流状况"""
        if water_flow <= WATER_FLOW_ADVERSE:
            return f"逆流较强 ({water_flow:.2f}m/s)，对船速有明显不利影响"
        elif water_flow < WATER_FLOW_NEUTRAL_MIN:
            return f"弱逆流 ({water_flow:.2f}m/s)，对船速略有不利"
        elif water_flow <= WATER_FLOW_NEUTRAL_MAX:
            return f"水流平稳 ({water_flow:.2f}m/s)，对比赛影响中性"
        elif water_flow <= WATER_FLOW_FAVORABLE:
            return f"弱顺流 ({water_flow:.2f}m/s)，对船速略有帮助"
        else:
            return f"顺流较强 ({water_flow:.2f}m/s)，对船速有明显帮助"

    def _describe_wind(self, wind_speed: float, wind_direction: str) -> str:
        """描述风况"""
        if wind_speed <= WIND_SPEED_CALM:
            return f"无风或微风 ({wind_speed:.1f}m/s)，风向{wind_direction}"
        elif wind_speed <= WIND_SPEED_LIGHT:
            return f"轻风 ({wind_speed:.1f}m/s)，{wind_direction}，对比赛影响较小"
        elif wind_speed <= WIND_SPEED_MODERATE:
            return f"和风 ({wind_speed:.1f}m/s)，{wind_direction}，对船速有一定影响"
        else:
            return f"强风 ({wind_speed:.1f}m/s)，{wind_direction}，对比赛影响较大"

    def _analyze_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg_id: int,
        start: float,
        end: float,
        name: str,
        previous_segments: List[RhythmSegment],
        env_factors: EnvCorrectionFactors
    ) -> RhythmSegment:
        """分析单个分段的节奏特征"""
        seg_drums = self._filter_by_distance(cleaned_data.drum_records, start, end, cleaned_data)
        seg_paddles = self._filter_by_distance(cleaned_data.paddle_records, start, end, cleaned_data)
        seg_speeds = self._filter_speed_by_distance(cleaned_data.speed_records, start, end)

        avg_stroke_rate, stroke_rate_std = self._calculate_stroke_rate_stats(seg_paddles)
        avg_drum_interval, drum_interval_std = self._calculate_drum_stats(seg_drums)
        avg_boat_speed, speed_std = self._calculate_speed_stats(seg_speeds)

        corrected_speed = avg_boat_speed * env_factors.combined_factor if avg_boat_speed > 0 else 0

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

        drum_latency_score = self._calc_drum_latency_score(
            seg_drums, avg_drum_interval, drum_interval_std
        )
        fatigue_score = fatigue_level
        speed_drop_score = self._calc_speed_drop_score(
            corrected_speed, previous_segments, start
        )

        performance_drop_causes = self._identify_performance_drop_causes(
            drum_latency_score, fatigue_score, speed_drop_score,
            rhythm_stability, synchronization, env_factors
        )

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
            chaos_points=chaos_points,
            env_correction_factor=env_factors.combined_factor,
            corrected_speed=corrected_speed,
            performance_drop_causes=performance_drop_causes,
            drum_latency_score=drum_latency_score,
            fatigue_score=fatigue_score,
            speed_drop_score=speed_drop_score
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
        valid_rates = [s.avg_stroke_rate for s in mid_segments if s.avg_stroke_rate > 0]
        if valid_rates and avg_stroke_rate > 0:
            mid_avg_rate = statistics.mean(valid_rates)
            if mid_avg_rate > 0:
                rate_drop = (mid_avg_rate - avg_stroke_rate) / mid_avg_rate
                if rate_drop > 0:
                    fatigue += min(1, rate_drop / (STROKE_RATE_DROP_THRESHOLD / mid_avg_rate))
                    factor_count += 1

        valid_speeds = [s.avg_boat_speed for s in mid_segments if s.avg_boat_speed > 0]
        if valid_speeds and avg_boat_speed > 0:
            mid_avg_speed = statistics.mean(valid_speeds)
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

    def _calc_drum_latency_score(
        self,
        seg_drums: List[DrumRecord],
        avg_drum_interval: float,
        drum_interval_std: float
    ) -> float:
        """计算鼓点延迟问题得分 (0-1，越高问题越严重)"""
        score = 0.0

        if avg_drum_interval <= 0:
            return 0.0

        interval_cv = drum_interval_std / avg_drum_interval if avg_drum_interval > 0 else 0
        if interval_cv > DRUM_INTERVAL_VOLATILITY_THRESHOLD:
            score += min(1.0, (interval_cv - DRUM_INTERVAL_VOLATILITY_THRESHOLD) / 0.1)

        if len(seg_drums) >= 3:
            intervals = [d.interval for d in seg_drums if d.interval is not None]
            if len(intervals) >= 3:
                first_avg = statistics.mean(intervals[:len(intervals)//3])
                last_avg = statistics.mean(intervals[-len(intervals)//3:])
                if first_avg > 0 and last_avg > first_avg:
                    slowdown = (last_avg - first_avg) / first_avg
                    score += min(1.0, slowdown / 0.15) * 0.5

        return max(0, min(1, score))

    def _calc_speed_drop_score(
        self,
        corrected_speed: float,
        previous_segments: List[RhythmSegment],
        current_start: float
    ) -> float:
        """计算船速掉档得分 (0-1，越高问题越严重)"""
        if not previous_segments or corrected_speed <= 0:
            return 0.0

        score = 0.0

        valid_prev = [s for s in previous_segments if s.corrected_speed > 0]
        if valid_prev:
            avg_prev_speed = statistics.mean([s.corrected_speed for s in valid_prev])
            if avg_prev_speed > 0:
                speed_drop = (avg_prev_speed - corrected_speed) / avg_prev_speed
                if speed_drop > 0:
                    score = min(1.0, speed_drop / SPEED_DROP_CAUSE_THRESHOLD)

        if current_start > 600 and previous_segments:
            mid_segments = [s for s in previous_segments if 300 <= s.start_distance <= 600 and s.corrected_speed > 0]
            if mid_segments:
                mid_avg = statistics.mean([s.corrected_speed for s in mid_segments])
                if mid_avg > 0:
                    drop_from_mid = (mid_avg - corrected_speed) / mid_avg
                    if drop_from_mid > SPEED_DROP_CAUSE_THRESHOLD:
                        score = max(score, min(1.0, drop_from_mid / SPEED_DROP_SEVERE))

        return max(0, min(1, score))

    def _identify_performance_drop_causes(
        self,
        drum_latency_score: float,
        fatigue_score: float,
        speed_drop_score: float,
        rhythm_stability: float,
        synchronization: float,
        env_factors: EnvCorrectionFactors
    ) -> List[PerformanceDropCause]:
        """识别性能下降的主要原因"""
        causes = []

        if drum_latency_score >= 0.5:
            causes.append(PerformanceDropCause.DRUM_LATENCY)

        if fatigue_score >= FATIGUE_CAUSE_THRESHOLD:
            causes.append(PerformanceDropCause.PADDLE_FATIGUE)

        if speed_drop_score >= 0.5:
            causes.append(PerformanceDropCause.SPEED_DROP)

        env_impact = abs(env_factors.combined_factor - 1.0)
        if env_impact >= 0.05 and not causes:
            causes.append(PerformanceDropCause.WEATHER_FACTOR)

        if not causes and (rhythm_stability < 0.6 or synchronization < 0.6):
            causes.append(PerformanceDropCause.UNKNOWN)

        return causes
