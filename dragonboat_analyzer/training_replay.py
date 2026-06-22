"""训练复盘模块 - 将异常片段拆解为可训练的小节"""

import statistics
from typing import List, Tuple, Dict, Optional
from datetime import datetime

from .models import (
    CleanedTeamData, RhythmSegment, PerformanceMetrics,
    TrainingSegment, TrainingSegmentType, TrainingReplayReport, TrainingReplaySummary,
    PaddleRecord, DrumRecord
)
from .config import (
    TRAINING_TARGET_STROKE_RATE,
    TRAINING_TARGET_DRUM_RESPONSE,
    TRAINING_TARGET_RECOVERY_INTERVAL,
    TRAINING_SEGMENT_DISTANCE,
    ANOMALY_DETECTION_THRESHOLDS,
    TRAINING_SESSION_DURATION_PER_SEGMENT,
    RACE_SEGMENTS,
    TOTAL_DISTANCE,
)


class TrainingReplayAnalyzer:
    """训练复盘分析器"""

    def generate_replay(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> TrainingReplayReport:
        """生成完整的训练复盘报告"""

        anomalous_segments = self._identify_anomalous_segments(rhythm_segments, metrics)

        training_segments = self._extract_training_segments(
            cleaned_data, rhythm_segments, anomalous_segments, metrics
        )

        summary = self._generate_summary(training_segments, anomalous_segments)

        source_segment_ids = [s.segment_id for s in anomalous_segments]

        return TrainingReplayReport(
            team_name=cleaned_data.team_name,
            race_type=cleaned_data.race_type,
            summary=summary,
            training_segments=training_segments,
            source_rhythm_segments=source_segment_ids
        )

    def _identify_anomalous_segments(
        self,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[RhythmSegment]:
        """识别需要复盘的异常分段"""
        anomalous = []
        thresholds = ANOMALY_DETECTION_THRESHOLDS

        for seg in rhythm_segments:
            score = 0.0

            if not seg.is_stable:
                score += 0.3

            if seg.has_chaos:
                score += 0.4

            if seg.rhythm_stability < thresholds["min_rhythm_stability"]:
                score += (thresholds["min_rhythm_stability"] - seg.rhythm_stability)

            if seg.fatigue_level > 0.5:
                score += seg.fatigue_level * 0.3

            if seg.drum_latency_score > 0.3:
                score += seg.drum_latency_score * 0.3

            if seg.speed_drop_score > 0.3:
                score += seg.speed_drop_score * 0.3

            if seg.avg_stroke_rate > 0:
                target_min, target_max = self._get_target_rate_range(seg)
                if target_min > 0 and (seg.avg_stroke_rate < target_min or seg.avg_stroke_rate > target_max):
                    deviation = abs(seg.avg_stroke_rate - (target_min + target_max) / 2) / ((target_min + target_max) / 2)
                    if deviation > thresholds["min_stroke_rate_deviation"]:
                        score += deviation * 0.3

            if score >= thresholds["min_segment_gap_score"]:
                anomalous.append(seg)

        return anomalous

    def _get_target_rate_range(self, seg: RhythmSegment) -> Tuple[float, float]:
        """根据分段位置获取目标桨频范围"""
        seg_name = RACE_SEGMENTS[seg.segment_id][2] if seg.segment_id < len(RACE_SEGMENTS) else ""

        if seg.segment_id == 0:
            return TRAINING_TARGET_STROKE_RATE["起步十桨"]
        elif "冲刺" in seg_name:
            return TRAINING_TARGET_STROKE_RATE["冲刺段"]
        elif "过渡" in seg_name:
            return TRAINING_TARGET_STROKE_RATE["节奏恢复"]
        elif seg.segment_id in [1, 2, 3]:
            return TRAINING_TARGET_STROKE_RATE["高强度区间"]
        else:
            return (0, 0)

    def _extract_training_segments(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment],
        anomalous_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSegment]:
        """从异常分段中提取可训练的小节"""
        training_segs = []
        segment_id = 0

        for anom_seg in anomalous_segments:
            seg_training_segs = self._segment_into_training_units(
                cleaned_data, anom_seg, rhythm_segments, metrics, segment_id
            )
            training_segs.extend(seg_training_segs)
            segment_id += len(seg_training_segs)

        if not training_segs:
            training_segs = self._generate_generic_training_segments(
                cleaned_data, rhythm_segments, metrics
            )

        return training_segs

    def _segment_into_training_units(
        self,
        cleaned_data: CleanedTeamData,
        anom_seg: RhythmSegment,
        all_segments: List[RhythmSegment],
        metrics: PerformanceMetrics,
        start_id: int
    ) -> List[TrainingSegment]:
        """将单个异常分段拆解为多个训练单元"""
        units = []
        seg_name = RACE_SEGMENTS[anom_seg.segment_id][2] if anom_seg.segment_id < len(RACE_SEGMENTS) else ""

        seg_type_map = self._determine_segment_type(anom_seg, seg_name)

        chaos_points = anom_seg.chaos_points

        if anom_seg.segment_id == 0:
            unit = self._create_start_ten_strokes_segment(
                cleaned_data, anom_seg, metrics, start_id
            )
            if unit:
                units.append(unit)

        if "冲刺" in seg_name:
            unit = self._create_sprint_segment(
                cleaned_data, anom_seg, metrics, start_id + len(units)
            )
            if unit:
                units.append(unit)

        if anom_seg.segment_id in [2, 3]:
            turn_units = self._create_turn_segments(
                cleaned_data, anom_seg, metrics, start_id + len(units)
            )
            units.extend(turn_units)

        if anom_seg.fatigue_level > 0.5 and "冲刺" not in seg_name and anom_seg.segment_id != 0:
            unit = self._create_recovery_segment(
                cleaned_data, anom_seg, metrics, start_id + len(units)
            )
            if unit:
                units.append(unit)

        if anom_seg.has_chaos and chaos_points:
            for i, (chaos_pos, chaos_desc) in enumerate(chaos_points[:2]):
                unit = self._create_chaos_based_segment(
                    cleaned_data, anom_seg, chaos_pos, chaos_desc,
                    metrics, start_id + len(units) + i
                )
                if unit:
                    units.append(unit)

        if not units:
            unit = self._create_generic_high_intensity_segment(
                cleaned_data, anom_seg, metrics, start_id
            )
            if unit:
                units.append(unit)

        return units

    def _determine_segment_type(self, seg: RhythmSegment, seg_name: str) -> List[TrainingSegmentType]:
        """确定分段可能包含的训练类型"""
        types = []

        if seg.segment_id == 0:
            types.append(TrainingSegmentType.START_TEN_STROKES)

        if "冲刺" in seg_name:
            types.append(TrainingSegmentType.SPRINT_SECTION)

        if seg.segment_id in [2, 3]:
            types.append(TrainingSegmentType.BEFORE_TURN)
            types.append(TrainingSegmentType.AFTER_TURN)

        if seg.fatigue_level > 0.5:
            types.append(TrainingSegmentType.RHYTHM_RECOVERY)

        if not types:
            types.append(TrainingSegmentType.HIGH_INTENSITY)

        return types

    def _create_start_ten_strokes_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        seg_id: int
    ) -> Optional[TrainingSegment]:
        """创建起步十桨训练小节"""
        seg_type = TrainingSegmentType.START_TEN_STROKES
        seg_type_name = seg_type.value

        start_dist = 0
        end_dist = min(TRAINING_SEGMENT_DISTANCE[seg_type_name], seg.end_distance)

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)
        chaos_points = [(pos, desc) for pos, desc in seg.chaos_points if start_dist <= pos <= end_dist]

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"{seg_type_name}-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=self._identify_primary_issue(actual_rate, target_rate, drum_response, target_drum, recovery_interval, target_recovery),
            training_focus="起步爆发力+桨频快速拉升+鼓点快速响应",
            source_chaos_points=chaos_points,
            raw_data_refs=raw_refs
        )

    def _create_sprint_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        seg_id: int
    ) -> Optional[TrainingSegment]:
        """创建冲刺段训练小节"""
        seg_type = TrainingSegmentType.SPRINT_SECTION
        seg_type_name = seg_type.value

        start_dist = max(seg.start_distance, seg.end_distance - TRAINING_SEGMENT_DISTANCE[seg_type_name])
        end_dist = seg.end_distance

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)
        chaos_points = [(pos, desc) for pos, desc in seg.chaos_points if start_dist <= pos <= end_dist]

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"{seg_type_name}-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=self._identify_primary_issue(actual_rate, target_rate, drum_response, target_drum, recovery_interval, target_recovery),
            training_focus="极限桨频维持+节奏稳定性+抗疲劳能力",
            source_chaos_points=chaos_points,
            raw_data_refs=raw_refs
        )

    def _create_turn_segments(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        start_id: int
    ) -> List[TrainingSegment]:
        """创建转弯前后训练小节"""
        segments = []
        mid_point = (seg.start_distance + seg.end_distance) / 2

        before_type = TrainingSegmentType.BEFORE_TURN
        after_type = TrainingSegmentType.AFTER_TURN

        before_unit = self._create_single_turn_segment(
            cleaned_data, seg, metrics, start_id,
            before_type, seg.start_distance, mid_point, "转弯前准备"
        )
        if before_unit:
            segments.append(before_unit)

        after_unit = self._create_single_turn_segment(
            cleaned_data, seg, metrics, start_id + len(segments),
            after_type, mid_point, seg.end_distance, "转弯后加速"
        )
        if after_unit:
            segments.append(after_unit)

        return segments

    def _create_single_turn_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        seg_id: int,
        seg_type: TrainingSegmentType,
        start_dist: float,
        end_dist: float,
        focus: str
    ) -> Optional[TrainingSegment]:
        """创建单个转弯相关训练小节"""
        seg_type_name = seg_type.value

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)
        chaos_points = [(pos, desc) for pos, desc in seg.chaos_points if start_dist <= pos <= end_dist]

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"{seg_type_name}-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=self._identify_primary_issue(actual_rate, target_rate, drum_response, target_drum, recovery_interval, target_recovery),
            training_focus=focus,
            source_chaos_points=chaos_points,
            raw_data_refs=raw_refs
        )

    def _create_recovery_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        seg_id: int
    ) -> Optional[TrainingSegment]:
        """创建节奏恢复训练小节"""
        seg_type = TrainingSegmentType.RHYTHM_RECOVERY
        seg_type_name = seg_type.value

        seg_length = TRAINING_SEGMENT_DISTANCE[seg_type_name]
        start_dist = max(seg.start_distance, (seg.start_distance + seg.end_distance) / 2 - seg_length / 2)
        end_dist = min(seg.end_distance, start_dist + seg_length)

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)
        chaos_points = [(pos, desc) for pos, desc in seg.chaos_points if start_dist <= pos <= end_dist]

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"{seg_type_name}-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=self._identify_primary_issue(actual_rate, target_rate, drum_response, target_drum, recovery_interval, target_recovery),
            training_focus="疲劳状态下节奏控制+呼吸调整+动作规范",
            source_chaos_points=chaos_points,
            raw_data_refs=raw_refs
        )

    def _create_chaos_based_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        chaos_pos: float,
        chaos_desc: str,
        metrics: PerformanceMetrics,
        seg_id: int
    ) -> Optional[TrainingSegment]:
        """基于乱桨点创建训练小节"""
        seg_type = TrainingSegmentType.HIGH_INTENSITY
        seg_type_name = seg_type.value

        half_length = TRAINING_SEGMENT_DISTANCE[seg_type_name] / 2
        start_dist = max(seg.start_distance, chaos_pos - half_length)
        end_dist = min(seg.end_distance, chaos_pos + half_length)

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)
        chaos_points = [(pos, desc) for pos, desc in seg.chaos_points if start_dist <= pos <= end_dist]

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"异常纠正-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=f"乱桨点纠正: {chaos_desc}",
            training_focus="异常动作纠正+节奏稳定性强化",
            source_chaos_points=chaos_points,
            raw_data_refs=raw_refs
        )

    def _create_generic_high_intensity_segment(
        self,
        cleaned_data: CleanedTeamData,
        seg: RhythmSegment,
        metrics: PerformanceMetrics,
        seg_id: int
    ) -> Optional[TrainingSegment]:
        """创建通用高强度训练小节"""
        seg_type = TrainingSegmentType.HIGH_INTENSITY
        seg_type_name = seg_type.value

        start_dist = seg.start_distance
        end_dist = min(seg.end_distance, start_dist + TRAINING_SEGMENT_DISTANCE[seg_type_name])

        paddles = self._filter_paddles_by_distance(cleaned_data.paddle_records, start_dist, end_dist)
        drums = self._filter_drums_by_distance(cleaned_data.drum_records, start_dist, end_dist)

        if not paddles:
            return None

        actual_rate = statistics.mean([p.stroke_rate for p in paddles if p.stroke_rate]) if any(p.stroke_rate for p in paddles) else seg.avg_stroke_rate
        drum_response = self._calc_drum_response_time(drums, paddles)
        recovery_interval = self._calc_recovery_interval(paddles)

        target_rate = TRAINING_TARGET_STROKE_RATE[seg_type_name]
        target_drum = TRAINING_TARGET_DRUM_RESPONSE[seg_type_name] / 1000.0
        target_recovery = TRAINING_TARGET_RECOVERY_INTERVAL[seg_type_name]

        perf_gap = self._calculate_performance_gap(
            actual_rate, target_rate,
            drum_response, target_drum,
            recovery_interval, target_recovery,
            seg.rhythm_stability
        )

        raw_refs = self._collect_raw_data_refs(paddles, start_dist, end_dist, cleaned_data)

        return TrainingSegment(
            segment_id=seg_id,
            segment_type=seg_type,
            segment_name=f"{seg_type_name}-{int(start_dist)}m至{int(end_dist)}m",
            start_distance=start_dist,
            end_distance=end_dist,
            start_timestamp=paddles[0].timestamp if paddles else None,
            end_timestamp=paddles[-1].timestamp if paddles else None,
            actual_avg_stroke_rate=actual_rate,
            target_stroke_rate_min=target_rate[0],
            target_stroke_rate_max=target_rate[1],
            actual_drum_response_time=drum_response,
            target_drum_response_max=target_drum,
            actual_recovery_interval=recovery_interval,
            target_recovery_interval_min=target_recovery[0],
            target_recovery_interval_max=target_recovery[1],
            avg_boat_speed=seg.avg_boat_speed,
            rhythm_stability=seg.rhythm_stability,
            synchronization=seg.synchronization,
            performance_gap=perf_gap,
            primary_issue=self._identify_primary_issue(actual_rate, target_rate, drum_response, target_drum, recovery_interval, target_recovery),
            training_focus="高强度节奏维持+动作一致性",
            source_chaos_points=seg.chaos_points,
            raw_data_refs=raw_refs
        )

    def _generate_generic_training_segments(
        self,
        cleaned_data: CleanedTeamData,
        rhythm_segments: List[RhythmSegment],
        metrics: PerformanceMetrics
    ) -> List[TrainingSegment]:
        """当没有检测到明显异常时，生成通用训练建议"""
        segments = []
        seg_id = 0

        if rhythm_segments and rhythm_segments[0].rhythm_stability < 0.9:
            unit = self._create_start_ten_strokes_segment(
                cleaned_data, rhythm_segments[0], metrics, seg_id
            )
            if unit:
                segments.append(unit)
                seg_id += 1

        if len(rhythm_segments) >= 2:
            sprint_seg = rhythm_segments[-1]
            if sprint_seg.rhythm_stability < 0.9 or sprint_seg.fatigue_level > 0.3:
                unit = self._create_sprint_segment(
                    cleaned_data, sprint_seg, metrics, seg_id
                )
                if unit:
                    segments.append(unit)
                    seg_id += 1

        if not segments:
            for seg in rhythm_segments[1:-1]:
                if seg.rhythm_stability < 0.9:
                    unit = self._create_generic_high_intensity_segment(
                        cleaned_data, seg, metrics, seg_id
                    )
                    if unit:
                        segments.append(unit)
                        seg_id += 1
                    if len(segments) >= 2:
                        break

        return segments

    def _filter_paddles_by_distance(
        self,
        paddles: List[PaddleRecord],
        start_dist: float,
        end_dist: float
    ) -> List[PaddleRecord]:
        """按距离范围过滤划桨记录"""
        result = []
        if not paddles:
            return result

        total_time = 0
        first_timestamp = paddles[0].timestamp
        last_timestamp = paddles[-1].timestamp
        total_time = (last_timestamp - first_timestamp).total_seconds()

        if total_time <= 0:
            return paddles

        for p in paddles:
            elapsed = (p.timestamp - first_timestamp).total_seconds()
            distance = (elapsed / total_time) * TOTAL_DISTANCE if total_time > 0 else 0
            if start_dist <= distance <= end_dist:
                result.append(p)

        return result if result else paddles[:max(1, len(paddles) // 4)]

    def _filter_drums_by_distance(
        self,
        drums: List[DrumRecord],
        start_dist: float,
        end_dist: float
    ) -> List[DrumRecord]:
        """按距离范围过滤鼓点记录"""
        result = []
        if not drums:
            return result

        total_time = 0
        first_timestamp = drums[0].timestamp
        last_timestamp = drums[-1].timestamp
        total_time = (last_timestamp - first_timestamp).total_seconds()

        if total_time <= 0:
            return drums

        for d in drums:
            elapsed = (d.timestamp - first_timestamp).total_seconds()
            distance = (elapsed / total_time) * TOTAL_DISTANCE if total_time > 0 else 0
            if start_dist <= distance <= end_dist:
                result.append(d)

        return result if result else drums[:max(1, len(drums) // 4)]

    def _calc_drum_response_time(
        self,
        drums: List[DrumRecord],
        paddles: List[PaddleRecord]
    ) -> float:
        """计算鼓点响应时间（秒）"""
        if not drums or not paddles:
            return 0.0

        drum_times = [d.timestamp for d in drums]
        paddle_times = [p.timestamp for p in paddles]

        latencies = []
        for pt in paddle_times:
            for dt in drum_times:
                diff = abs((pt - dt).total_seconds())
                if diff < 1.0:
                    latencies.append(diff)
                    break

        if latencies:
            return statistics.mean(latencies)
        return 0.0

    def _calc_recovery_interval(self, paddles: List[PaddleRecord]) -> float:
        """计算恢复间隔（秒）"""
        if len(paddles) < 2:
            return 0.0

        intervals = []
        for i in range(1, len(paddles)):
            diff = (paddles[i].timestamp - paddles[i-1].timestamp).total_seconds()
            if 0.5 <= diff <= 2.0:
                intervals.append(diff)

        if intervals:
            return statistics.mean(intervals)
        return 0.0

    def _calculate_performance_gap(
        self,
        actual_rate: float,
        target_rate: Tuple[float, float],
        actual_response: float,
        target_response: float,
        actual_recovery: float,
        target_recovery: Tuple[float, float],
        stability: float
    ) -> float:
        """计算综合性能差距 (0-1)"""
        gap = 0.0
        factors = 0

        target_mid = (target_rate[0] + target_rate[1]) / 2
        if target_mid > 0 and actual_rate > 0:
            rate_deviation = abs(actual_rate - target_mid) / target_mid
            gap += min(1.0, rate_deviation / 0.3)
            factors += 1

        if target_response > 0 and actual_response > 0:
            if actual_response > target_response:
                response_gap = (actual_response - target_response) / target_response
                gap += min(1.0, response_gap)
            factors += 1

        rec_min, rec_max = target_recovery
        if actual_recovery > 0 and rec_max > 0:
            if actual_recovery < rec_min:
                rec_gap = (rec_min - actual_recovery) / rec_min
                gap += min(1.0, rec_gap)
            elif actual_recovery > rec_max:
                rec_gap = (actual_recovery - rec_max) / rec_max
                gap += min(1.0, rec_gap)
            factors += 1

        if stability < 0.85:
            gap += (0.85 - stability) / 0.85
            factors += 1

        if factors > 0:
            gap = gap / factors

        return max(0, min(1, gap))

    def _identify_primary_issue(
        self,
        actual_rate: float,
        target_rate: Tuple[float, float],
        actual_response: float,
        target_response: float,
        actual_recovery: float,
        target_recovery: Tuple[float, float]
    ) -> str:
        """识别主要问题"""
        issues = []

        target_min, target_max = target_rate
        if actual_rate < target_min:
            issues.append(f"桨频偏低（实际{actual_rate:.0f}，目标{target_min:.0f}-{target_max:.0f}）")
        elif actual_rate > target_max:
            issues.append(f"桨频偏高（实际{actual_rate:.0f}，目标{target_min:.0f}-{target_max:.0f}）")

        if actual_response > target_response:
            issues.append(f"鼓点响应慢（实际{actual_response*1000:.0f}ms，目标≤{target_response*1000:.0f}ms）")

        rec_min, rec_max = target_recovery
        if actual_recovery < rec_min and actual_recovery > 0:
            issues.append(f"恢复过短（实际{actual_recovery:.2f}s，目标{rec_min:.2f}-{rec_max:.2f}s）")
        elif actual_recovery > rec_max:
            issues.append(f"恢复过长（实际{actual_recovery:.2f}s，目标{rec_min:.2f}-{rec_max:.2f}s）")

        if issues:
            return "；".join(issues)
        return "整体达标，需维持稳定性"

    def _collect_raw_data_refs(
        self,
        paddles: List[PaddleRecord],
        start_dist: float,
        end_dist: float,
        cleaned_data: CleanedTeamData
    ) -> List[Tuple[float, datetime]]:
        """收集原始数据引用，用于追溯"""
        refs = []
        if not paddles or not cleaned_data.segment_times:
            return refs

        first_timestamp = cleaned_data.segment_times[0].timestamp
        last_timestamp = paddles[-1].timestamp if paddles else first_timestamp
        total_time = (last_timestamp - first_timestamp).total_seconds()

        for p in paddles[::max(1, len(paddles) // 5)]:
            elapsed = (p.timestamp - first_timestamp).total_seconds()
            distance = (elapsed / total_time) * TOTAL_DISTANCE if total_time > 0 else 0
            if start_dist <= distance <= end_dist:
                refs.append((round(distance, 1), p.timestamp))

        return refs

    def _generate_summary(
        self,
        training_segments: List[TrainingSegment],
        anomalous_segments: List[RhythmSegment]
    ) -> TrainingReplaySummary:
        """生成教练摘要"""
        if not training_segments:
            return TrainingReplaySummary(
                total_segments=0,
                segment_type_breakdown={},
                avg_performance_gap=0.0,
                critical_issues_count=0,
                key_training_focus=["整体表现良好，建议维持现有训练强度"],
                estimated_training_time_min=30,
                expected_improvement="继续保持竞技状态"
            )

        type_counts: Dict[str, int] = {}
        for seg in training_segments:
            type_name = seg.segment_type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1

        avg_gap = statistics.mean([s.performance_gap for s in training_segments])

        critical_count = sum(1 for s in training_segments if s.performance_gap > 0.4)

        focus_set = set()
        for seg in training_segments:
            if seg.performance_gap > 0.2:
                focus_set.add(seg.training_focus)
        key_focus = list(focus_set)[:5]

        estimated_time = len(training_segments) * TRAINING_SESSION_DURATION_PER_SEGMENT
        estimated_time = max(30, estimated_time)

        if avg_gap > 0.4:
            improvement = "预计可提升节奏稳定性5-10%，船速提升3-5%"
        elif avg_gap > 0.2:
            improvement = "预计可提升节奏稳定性3-5%，船速提升1-3%"
        else:
            improvement = "预计可巩固现有优势，减少波动"

        return TrainingReplaySummary(
            total_segments=len(training_segments),
            segment_type_breakdown=type_counts,
            avg_performance_gap=avg_gap,
            critical_issues_count=critical_count,
            key_training_focus=key_focus,
            estimated_training_time_min=estimated_time,
            expected_improvement=improvement
        )
