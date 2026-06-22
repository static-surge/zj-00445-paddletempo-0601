"""数据清洗模块 - 处理缺测、时间戳乱序、记录员口径归一化"""

import statistics
from typing import List, Tuple
from datetime import timedelta
from .models import (
    TeamData, CleanedTeamData, DataQuality,
    SegmentTimeRecord, DrumRecord, PaddleRecord, SpeedRecord, WeatherRecord
)
from .config import (
    CONFIDENCE_DECAY_MISSING,
    CONFIDENCE_DECAY_OUTLIER,
    CONFIDENCE_DECAY_RECORDER_MISMATCH,
    MIN_VALID_CONFIDENCE,
    NORMAL_STROKE_RATE_MIN,
    NORMAL_STROKE_RATE_MAX,
    NORMAL_DRUM_RATE_MIN,
    NORMAL_DRUM_RATE_MAX,
    NORMAL_SPEED_MIN,
    NORMAL_SPEED_MAX,
    RECORDER_CALIBRATION,
    RACE_SEGMENTS,
)


class DataCleaner:
    """数据清洗器"""

    def __init__(self):
        self.data_issues: List[str] = []
        self.cleaning_notes: List[str] = []

    def clean(self, raw_data: TeamData) -> CleanedTeamData:
        """清洗所有数据"""
        self.data_issues = []
        self.cleaning_notes = []

        segment_times = self._clean_segment_times(raw_data.segment_times)
        drum_records = self._clean_drum_records(raw_data.drum_records)
        paddle_records = self._clean_paddle_records(raw_data.paddle_records)
        speed_records = self._clean_speed_records(raw_data.speed_records)
        weather_records = self._clean_weather_records(raw_data.weather_records)

        overall_confidence = self._calculate_overall_confidence(
            segment_times, drum_records, paddle_records, speed_records, weather_records
        )

        overall_quality = self._determine_quality(overall_confidence)

        return CleanedTeamData(
            team_name=raw_data.team_name,
            race_type=raw_data.race_type,
            overall_quality=overall_quality,
            overall_confidence=overall_confidence,
            segment_times=segment_times,
            drum_records=drum_records,
            paddle_records=paddle_records,
            speed_records=speed_records,
            weather_records=weather_records,
            data_issues=self.data_issues.copy(),
            cleaning_notes=self.cleaning_notes.copy(),
        )

    def _clean_segment_times(self, records: List[SegmentTimeRecord]) -> List[SegmentTimeRecord]:
        """清洗分段时间数据"""
        if not records:
            self.data_issues.append(
                "【数据缺失】分段时间数据完全缺失。"
                "这将导致无法计算总用时和平均速度，建议检查原始采集记录。"
            )
            return []

        cleaned = []
        missing_count = 0
        
        for seg_id, (start, end, name) in enumerate(RACE_SEGMENTS):
            seg_records = [r for r in records if r.segment_id == seg_id]
            
            if not seg_records:
                missing_count += 1
                self.data_issues.append(
                    f"【数据缺失】分段{seg_id}({name}，{start}-{end}米): 无任何记录。"
                    f"系统已用默认值补全，但可信度降低。建议检查该分段的计时记录。"
                )
                cleaned.append(SegmentTimeRecord(
                    segment_id=seg_id,
                    start_distance=start,
                    end_distance=end,
                    timestamp=records[0].timestamp if records else seg_id,
                    elapsed_time=None,
                    recorder="系统补全",
                    confidence=1.0 - CONFIDENCE_DECAY_MISSING
                ))
                continue
            
            seg_records_sorted = sorted(seg_records, key=lambda x: x.timestamp)
            if seg_records != seg_records_sorted:
                self.cleaning_notes.append(
                    f"【时间戳乱序】分段{seg_id}({name}): 原始记录时间戳未按时间顺序排列。"
                    f"系统已自动按时间重新排序。"
                )
            
            for r in seg_records_sorted:
                r = self._apply_recorder_calibration(r)
                r = self._validate_segment_time(r, seg_id)
            
            cleaned.append(self._merge_segment_records(seg_records_sorted, seg_id, start, end))

        return cleaned

    def _clean_drum_records(self, records: List[DrumRecord]) -> List[DrumRecord]:
        """清洗鼓点记录"""
        if not records:
            self.data_issues.append(
                "【数据缺失】鼓点记录完全缺失。"
                "这将影响鼓桨同步度分析，建议检查鼓手记录设备或安排记录员。"
            )
            return []

        sorted_records = sorted(records, key=lambda x: x.timestamp)
        if sorted_records != records:
            out_of_order = sum(1 for a, b in zip(records, sorted_records) if a != b)
            self.cleaning_notes.append(
                f"【时间戳乱序】鼓点记录: 检测到{out_of_order}条记录时间戳乱序。"
                f"系统已自动按时间重新排序，但建议检查原始记录顺序。"
            )

        cleaned = []
        prev_timestamp = None
        prev_beat = None

        for i, r in enumerate(sorted_records):
            r = self._apply_recorder_calibration(r)
            r = self._validate_drum_record(r)

            if prev_timestamp is not None and prev_beat is not None:
                if r.beat_count > prev_beat:
                    time_diff = (r.timestamp - prev_timestamp).total_seconds()
                    beat_diff = r.beat_count - prev_beat
                    r.interval = time_diff / beat_diff
                else:
                    self.data_issues.append(f"鼓点记录{i}: 节拍计数异常({prev_beat} -> {r.beat_count})")
                    r.confidence -= CONFIDENCE_DECAY_OUTLIER

            if r.confidence >= MIN_VALID_CONFIDENCE:
                cleaned.append(r)
            else:
                self.data_issues.append(f"鼓点记录{i}: 可信度过低已剔除({r.confidence:.2f})")

            prev_timestamp = r.timestamp
            prev_beat = r.beat_count

        self._interpolate_missing_intervals(cleaned)
        return cleaned

    def _clean_paddle_records(self, records: List[PaddleRecord]) -> List[PaddleRecord]:
        """清洗划桨记录"""
        if not records:
            self.data_issues.append(
                "【数据缺失】划桨记录完全缺失。"
                "这将影响桨频、节奏稳定性等核心指标计算，建议检查划桨计数设备。"
            )
            return []

        sorted_records = sorted(records, key=lambda x: x.timestamp)
        if sorted_records != records:
            out_of_order = sum(1 for a, b in zip(records, sorted_records) if a != b)
            self.cleaning_notes.append(
                f"【时间戳乱序】划桨记录: 检测到{out_of_order}条记录时间戳乱序。"
                f"系统已自动按时间重新排序，但建议检查原始记录顺序。"
            )

        cleaned = []
        prev_timestamp = None
        prev_stroke = None

        for i, r in enumerate(sorted_records):
            r = self._apply_recorder_calibration(r)
            r = self._validate_paddle_record(r)

            if prev_timestamp is not None and prev_stroke is not None:
                if r.stroke_count > prev_stroke:
                    time_diff = (r.timestamp - prev_timestamp).total_seconds()
                    stroke_diff = r.stroke_count - prev_stroke
                    r.stroke_rate = 60.0 * stroke_diff / time_diff if time_diff > 0 else None
                else:
                    self.data_issues.append(f"划桨记录{i}: 划数计数异常({prev_stroke} -> {r.stroke_count})")
                    r.confidence -= CONFIDENCE_DECAY_OUTLIER

            if r.confidence >= MIN_VALID_CONFIDENCE:
                cleaned.append(r)
            else:
                self.data_issues.append(f"划桨记录{i}: 可信度太低已剔除({r.confidence:.2f})")

            prev_timestamp = r.timestamp
            prev_stroke = r.stroke_count

        self._interpolate_missing_stroke_rates(cleaned)
        return cleaned

    def _clean_speed_records(self, records: List[SpeedRecord]) -> List[SpeedRecord]:
        """清洗船速记录"""
        if not records:
            self.data_issues.append(
                "【数据缺失】船速记录完全缺失。"
                "这将影响速度分析和冲刺效率评估，建议检查GPS或测速设备。"
            )
            return []

        sorted_records = sorted(records, key=lambda x: x.timestamp)
        if sorted_records != records:
            out_of_order = sum(1 for a, b in zip(records, sorted_records) if a != b)
            self.cleaning_notes.append(
                f"【时间戳乱序】船速记录: 检测到{out_of_order}条记录时间戳乱序。"
                f"系统已自动按时间重新排序，但建议检查原始记录顺序。"
            )

        cleaned = []
        for i, r in enumerate(sorted_records):
            r = self._apply_recorder_calibration(r)
            r = self._validate_speed_record(r)

            if r.confidence >= MIN_VALID_CONFIDENCE:
                cleaned.append(r)
            else:
                self.data_issues.append(f"船速记录{i}: 可信度太低已剔除({r.confidence:.2f})")

        return cleaned

    def _clean_weather_records(self, records: List[WeatherRecord]) -> List[WeatherRecord]:
        """清洗气象水文记录"""
        if not records:
            self.data_issues.append(
                "【数据缺失】气象水文记录缺失，已使用系统默认值。"
                "这可能影响环境因素分析的准确性，建议下次比赛安排专人记录气象数据。"
            )
            return [self._create_default_weather()]

        sorted_records = sorted(records, key=lambda x: x.timestamp)
        if sorted_records != records:
            out_of_order = sum(1 for a, b in zip(records, sorted_records) if a != b)
            self.cleaning_notes.append(
                f"【时间戳乱序】气象记录: 检测到{out_of_order}条记录时间戳乱序。"
                f"系统已自动按时间重新排序。"
            )
        return sorted_records

    def _apply_recorder_calibration(self, record):
        """应用记录员口径校准"""
        if not record.recorder or record.recorder not in RECORDER_CALIBRATION:
            if record.recorder:
                self.data_issues.append(f"记录员{record.recorder}: 无校准参数，可信度降低")
                record.confidence -= CONFIDENCE_DECAY_RECORDER_MISMATCH
            return record

        calib = RECORDER_CALIBRATION[record.recorder]

        if isinstance(record, DrumRecord) and record.interval is not None:
            record.interval += calib["drum_offset"]
        elif isinstance(record, PaddleRecord):
            if record.stroke_rate is not None:
                record.stroke_rate += calib["paddle_offset"] * 60
        elif isinstance(record, SpeedRecord):
            record.boat_speed *= calib["speed_factor"]

        return record

    def _validate_segment_time(self, record: SegmentTimeRecord, seg_id: int) -> SegmentTimeRecord:
        """验证分段时间"""
        if record.elapsed_time is not None:
            if record.elapsed_time <= 0 or record.elapsed_time > 300:
                self.data_issues.append(f"分段{seg_id}: 耗时异常({record.elapsed_time}s)")
                record.confidence -= CONFIDENCE_DECAY_OUTLIER
                record.elapsed_time = None
        return record

    def _validate_drum_record(self, record: DrumRecord) -> DrumRecord:
        """验证鼓点记录"""
        if record.interval is not None:
            drum_rate = 60.0 / record.interval
            if drum_rate < NORMAL_DRUM_RATE_MIN or drum_rate > NORMAL_DRUM_RATE_MAX:
                self.data_issues.append(f"鼓点频率异常: {drum_rate:.1f} 次/分")
                record.confidence -= CONFIDENCE_DECAY_OUTLIER
                record.interval = None
        return record

    def _validate_paddle_record(self, record: PaddleRecord) -> PaddleRecord:
        """验证划桨记录"""
        if record.stroke_rate is not None:
            if record.stroke_rate < NORMAL_STROKE_RATE_MIN or record.stroke_rate > NORMAL_STROKE_RATE_MAX:
                self.data_issues.append(f"划桨频率异常: {record.stroke_rate:.1f} 桨/分")
                record.confidence -= CONFIDENCE_DECAY_OUTLIER
                record.stroke_rate = None

        if record.boat_speed is not None:
            if record.boat_speed < NORMAL_SPEED_MIN or record.boat_speed > NORMAL_SPEED_MAX:
                self.data_issues.append(f"船速异常: {record.boat_speed:.2f} m/s")
                record.confidence -= CONFIDENCE_DECAY_OUTLIER
                record.boat_speed = None

        return record

    def _validate_speed_record(self, record: SpeedRecord) -> SpeedRecord:
        """验证船速记录"""
        if record.boat_speed < NORMAL_SPEED_MIN or record.boat_speed > NORMAL_SPEED_MAX:
            self.data_issues.append(f"船速记录异常: {record.boat_speed:.2f} m/s")
            record.confidence -= CONFIDENCE_DECAY_OUTLIER
        return record

    def _merge_segment_records(
        self, records: List[SegmentTimeRecord], seg_id: int, start: float, end: float
    ) -> SegmentTimeRecord:
        """合并同一分段的多条记录"""
        if len(records) == 1:
            return records[0]

        valid_times = [r.elapsed_time for r in records if r.elapsed_time is not None]
        if valid_times:
            merged_time = statistics.median(valid_times)
            confidence = min(r.confidence for r in records)
        else:
            merged_time = None
            confidence = min(r.confidence for r in records) - CONFIDENCE_DECAY_MISSING

        self.cleaning_notes.append(f"分段{seg_id}: 合并{len(records)}条记录")

        return SegmentTimeRecord(
            segment_id=seg_id,
            start_distance=start,
            end_distance=end,
            timestamp=records[0].timestamp,
            elapsed_time=merged_time,
            recorder="、".join([r.recorder for r in records if r.recorder]),
            confidence=max(confidence, MIN_VALID_CONFIDENCE)
        )

    def _interpolate_missing_intervals(self, records: List[DrumRecord]):
        """插值补全缺失的鼓点间隔"""
        missing_count = 0
        for i in range(1, len(records)):
            if records[i].interval is None and i > 0:
                time_diff = (records[i].timestamp - records[i-1].timestamp).total_seconds()
                beat_diff = records[i].beat_count - records[i-1].beat_count
                if beat_diff > 0 and time_diff > 0:
                    records[i].interval = time_diff / beat_diff
                    records[i].confidence -= CONFIDENCE_DECAY_MISSING * 0.5
                    missing_count += 1

        if missing_count > 0:
            self.cleaning_notes.append(f"鼓点间隔: 插值补全{missing_count}个缺失值")

    def _interpolate_missing_stroke_rates(self, records: List[PaddleRecord]):
        """插值补全缺失的划桨频率"""
        missing_count = 0
        for i in range(1, len(records)):
            if records[i].stroke_rate is None and i > 0:
                time_diff = (records[i].timestamp - records[i-1].timestamp).total_seconds()
                stroke_diff = records[i].stroke_count - records[i-1].stroke_count
                if stroke_diff > 0 and time_diff > 0:
                    records[i].stroke_rate = 60.0 * stroke_diff / time_diff
                    records[i].confidence -= CONFIDENCE_DECAY_MISSING * 0.5
                    missing_count += 1

        if missing_count > 0:
            self.cleaning_notes.append(f"划桨频率: 插值补全{missing_count}个缺失值")

    def _calculate_overall_confidence(
        self,
        segment_times: List[SegmentTimeRecord],
        drum_records: List[DrumRecord],
        paddle_records: List[PaddleRecord],
        speed_records: List[SpeedRecord],
        weather_records: List[WeatherRecord]
    ) -> float:
        """计算整体可信度"""
        confidences = []

        if segment_times:
            confidences.append(sum(r.confidence for r in segment_times) / len(segment_times))
        if drum_records:
            confidences.append(sum(r.confidence for r in drum_records) / len(drum_records))
        if paddle_records:
            confidences.append(sum(r.confidence for r in paddle_records) / len(paddle_records))
        if speed_records:
            confidences.append(sum(r.confidence for r in speed_records) / len(speed_records))
        if weather_records:
            confidences.append(sum(r.confidence for r in weather_records) / len(weather_records))

        return sum(confidences) / len(confidences) if confidences else 0.0

    def _determine_quality(self, confidence: float) -> DataQuality:
        """根据可信度确定数据质量等级"""
        if confidence >= 0.9:
            return DataQuality.EXCELLENT
        elif confidence >= 0.75:
            return DataQuality.GOOD
        elif confidence >= 0.5:
            return DataQuality.FAIR
        elif confidence >= 0.3:
            return DataQuality.POOR
        else:
            return DataQuality.INVALID

    def _create_default_weather(self) -> WeatherRecord:
        """创建默认气象记录"""
        from datetime import datetime
        return WeatherRecord(
            timestamp=datetime.now(),
            water_level=0.5,
            water_flow=0.3,
            wind_speed=1.0,
            wind_direction="无风",
            air_temp=25.0,
            water_temp=22.0,
            recorder="系统默认",
            confidence=0.5
        )
