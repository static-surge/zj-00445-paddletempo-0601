"""样例数据生成器 - 三条龙舟（东村、南村、西村）预赛+正赛数据，包含各种数据质量问题"""

import random
from datetime import datetime, timedelta
from .models import (
    TeamData, RaceType,
    SegmentTimeRecord, DrumRecord, PaddleRecord, SpeedRecord, WeatherRecord
)
from .config import RACE_SEGMENTS, TOTAL_DISTANCE


class SampleDataGenerator:
    """样例数据生成器"""

    def __init__(self, seed: int = 42):
        random.seed(seed)
        self.base_time = datetime(2024, 6, 10, 9, 0, 0)

    def generate_all_samples(self) -> list:
        """生成所有样例数据"""
        samples = []

        samples.append(self._generate_east_village(race_type=RaceType.PRELIMINARY))
        samples.append(self._generate_east_village(race_type=RaceType.FINAL))

        samples.append(self._generate_south_village(race_type=RaceType.PRELIMINARY))
        samples.append(self._generate_south_village(race_type=RaceType.FINAL))

        samples.append(self._generate_west_village(race_type=RaceType.PRELIMINARY))
        samples.append(self._generate_west_village(race_type=RaceType.FINAL))

        return samples

    def _generate_east_village(self, race_type: RaceType) -> TeamData:
        """生成东村队数据 - 节奏稳健控制型，数据质量较好但有小问题"""
        team_name = "东村队"
        base_time = self.base_time + timedelta(minutes=0 if race_type == RaceType.PRELIMINARY else 120)

        if race_type == RaceType.PRELIMINARY:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[22.5, 43.2, 65.8, 68.5, 35.2, 32.8],
                recorder="王记录"
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=268,
                base_interval=0.78, variability=0.02,
                recorder="李记录",
                shuffle_indices=[5, 12]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=268,
                base_rate=78, fatigue_drop=4, chaos_points=[],
                recorder="张记录"
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[4.0, 5.2, 5.5, 5.4, 5.6, 6.0],
                recorder="陈记录",
                missing_indices=[3]
            )
            weather_records = self._create_weather_records(
                base_time, recorder="赵记录"
            )
        else:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[21.8, 41.5, 63.2, 65.8, 34.0, 31.2],
                recorder="王记录"
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=257,
                base_interval=0.76, variability=0.015,
                recorder="李记录",
                shuffle_indices=[]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=257,
                base_rate=80, fatigue_drop=3, chaos_points=[],
                recorder="张记录"
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[4.2, 5.4, 5.7, 5.6, 5.8, 6.3],
                recorder="陈记录"
            )
            weather_records = self._create_weather_records(
                base_time, recorder="刘记录",
                water_level=0.6, wind_speed=1.5
            )

        return TeamData(
            team_name=team_name,
            race_type=race_type,
            segment_times=segment_times,
            drum_records=drum_records,
            paddle_records=paddle_records,
            speed_records=speed_records,
            weather_records=weather_records
        )

    def _generate_south_village(self, race_type: RaceType) -> TeamData:
        """生成南村队数据 - 起步冲刺激进型，前快后慢，数据缺测较多"""
        team_name = "南村队"
        base_time = self.base_time + timedelta(minutes=20 if race_type == RaceType.PRELIMINARY else 140)

        if race_type == RaceType.PRELIMINARY:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[19.5, 38.8, 68.5, 75.2, 40.5, 38.0],
                recorder="李记录",
                missing_segments=[4]
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=280,
                base_interval=0.68, variability=0.04,
                recorder="王记录",
                start_fast=True, slowdown_later=True,
                shuffle_indices=[8, 15, 22]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=280,
                base_rate=88, fatigue_drop=15,
                chaos_points=[(200, 10), (500, -12)],
                recorder="赵记录",
                missing_indices=[5, 18]
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[4.8, 5.8, 5.2, 4.8, 4.5, 4.7],
                recorder="周记录",
                missing_indices=[2, 5]
            )
            weather_records = self._create_weather_records(
                base_time, recorder="未知记录员"
            )
        else:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[18.8, 37.5, 65.2, 72.8, 39.2, 36.5],
                recorder="李记录",
                duplicate_segments=[2]
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=270,
                base_interval=0.69, variability=0.035,
                recorder="王记录",
                start_fast=True, slowdown_later=True,
                shuffle_indices=[]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=270,
                base_rate=90, fatigue_drop=12,
                chaos_points=[(250, 8), (550, -10)],
                recorder="赵记录"
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[5.0, 6.0, 5.4, 5.0, 4.7, 4.9],
                recorder="周记录"
            )
            weather_records = self._create_weather_records(
                base_time, recorder="刘记录",
                water_level=0.55, wind_speed=2.0
            )

        return TeamData(
            team_name=team_name,
            race_type=race_type,
            segment_times=segment_times,
            drum_records=drum_records,
            paddle_records=paddle_records,
            speed_records=speed_records,
            weather_records=weather_records
        )

    def _generate_west_village(self, race_type: RaceType) -> TeamData:
        """生成西村队数据 - 后程发力型，前慢后快，冲刺强劲，有异常值"""
        team_name = "西村队"
        base_time = self.base_time + timedelta(minutes=40 if race_type == RaceType.PRELIMINARY else 160)

        if race_type == RaceType.PRELIMINARY:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[24.0, 45.5, 66.2, 65.8, 32.5, 28.5],
                recorder="张记录",
                outlier_segment=3, outlier_value=180.0
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=262,
                base_interval=0.80, variability=0.025,
                recorder="陈记录",
                speedup_later=True,
                shuffle_indices=[10]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=262,
                base_rate=75, fatigue_drop=2,
                chaos_points=[],
                speedup_later=True, speedup_amount=15,
                recorder="刘记录",
                outlier_indices=[7]
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[3.8, 5.0, 5.3, 5.5, 6.0, 6.8],
                recorder="王记录",
                outlier_value=15.0
            )
            weather_records = self._create_weather_records(
                base_time, recorder="赵记录",
                wind_speed=0.5
            )
        else:
            segment_times = self._create_segment_times(
                base_time,
                base_times=[23.2, 44.0, 64.5, 63.8, 31.2, 27.0],
                recorder="张记录"
            )
            drum_records = self._create_drum_records(
                base_time, total_duration=254,
                base_interval=0.78, variability=0.02,
                recorder="陈记录",
                speedup_later=True,
                shuffle_indices=[]
            )
            paddle_records = self._create_paddle_records(
                base_time, total_duration=254,
                base_rate=77, fatigue_drop=0,
                chaos_points=[],
                speedup_later=True, speedup_amount=18,
                recorder="刘记录"
            )
            speed_records = self._create_speed_records(
                base_time,
                base_speeds=[4.0, 5.2, 5.5, 5.7, 6.2, 7.0],
                recorder="王记录"
            )
            weather_records = self._create_weather_records(
                base_time, recorder="赵记录",
                water_level=0.65, wind_speed=1.0
            )

        return TeamData(
            team_name=team_name,
            race_type=race_type,
            segment_times=segment_times,
            drum_records=drum_records,
            paddle_records=paddle_records,
            speed_records=speed_records,
            weather_records=weather_records
        )

    def _create_segment_times(
        self,
        start_time: datetime,
        base_times: list,
        recorder: str,
        missing_segments: list = None,
        duplicate_segments: list = None,
        outlier_segment: int = None,
        outlier_value: float = None
    ) -> list:
        """生成分段时间数据"""
        records = []
        missing_segments = missing_segments or []
        duplicate_segments = duplicate_segments or []

        current_time = start_time
        cumulative_time = 0

        for seg_id, (seg_start, seg_end, name) in enumerate(RACE_SEGMENTS):
            if seg_id in missing_segments:
                continue

            elapsed = base_times[seg_id]
            if outlier_segment is not None and seg_id == outlier_segment:
                elapsed = outlier_value

            cumulative_time += elapsed
            current_time = start_time + timedelta(seconds=cumulative_time)

            record = SegmentTimeRecord(
                segment_id=seg_id,
                start_distance=seg_start,
                end_distance=seg_end,
                timestamp=current_time,
                elapsed_time=elapsed,
                recorder=recorder,
                confidence=1.0
            )
            records.append(record)

            if seg_id in duplicate_segments:
                dup_elapsed = elapsed + random.uniform(-2, 2)
                dup_record = SegmentTimeRecord(
                    segment_id=seg_id,
                    start_distance=seg_start,
                    end_distance=seg_end,
                    timestamp=current_time + timedelta(milliseconds=random.randint(100, 500)),
                    elapsed_time=dup_elapsed,
                    recorder=recorder,
                    confidence=0.9
                )
                records.append(dup_record)

        random.shuffle(records)
        return records

    def _create_drum_records(
        self,
        start_time: datetime,
        total_duration: int,
        base_interval: float,
        variability: float,
        recorder: str,
        start_fast: bool = False,
        slowdown_later: bool = False,
        speedup_later: bool = False,
        shuffle_indices: list = None
    ) -> list:
        """生成鼓点记录"""
        records = []
        shuffle_indices = shuffle_indices or []

        current_time = start_time
        beat_count = 0

        while (current_time - start_time).total_seconds() < total_duration:
            elapsed = (current_time - start_time).total_seconds()
            progress = elapsed / total_duration

            interval = base_interval + random.uniform(-variability, variability)

            if start_fast and progress < 0.2:
                interval *= 0.85
            if slowdown_later and progress > 0.5:
                interval *= (1.0 + 0.15 * (progress - 0.5) * 2)
            if speedup_later and progress > 0.7:
                interval *= (1.0 - 0.2 * (progress - 0.7) * 3.33)

            current_time += timedelta(seconds=interval)
            beat_count += 1

            record = DrumRecord(
                timestamp=current_time,
                beat_count=beat_count,
                interval=interval,
                recorder=recorder,
                confidence=1.0
            )
            records.append(record)

        for idx in shuffle_indices:
            if idx < len(records) - 1:
                records[idx], records[idx+1] = records[idx+1], records[idx]

        return records

    def _create_paddle_records(
        self,
        start_time: datetime,
        total_duration: int,
        base_rate: float,
        fatigue_drop: float,
        chaos_points: list,
        recorder: str,
        missing_indices: list = None,
        outlier_indices: list = None,
        speedup_later: bool = False,
        speedup_amount: float = 0
    ) -> list:
        """生成划桨记录"""
        records = []
        missing_indices = missing_indices or []
        outlier_indices = outlier_indices or []

        sample_interval = 5
        current_time = start_time
        stroke_count = 0

        sample_count = 0
        while (current_time - start_time).total_seconds() < total_duration:
            elapsed = (current_time - start_time).total_seconds()
            progress = elapsed / total_duration

            rate = base_rate
            rate -= fatigue_drop * progress

            if speedup_later and progress > 0.7:
                rate += speedup_amount * (progress - 0.7) * 3.33

            for dist, delta in chaos_points:
                if abs(elapsed * 3.7 - dist) < 30:
                    rate += delta

            rate += random.uniform(-3, 3)

            if sample_count in outlier_indices:
                rate = 150.0

            strokes_in_interval = int(rate * sample_interval / 60)
            stroke_count += strokes_in_interval

            if sample_count not in missing_indices:
                record = PaddleRecord(
                    timestamp=current_time,
                    stroke_count=stroke_count,
                    stroke_rate=rate,
                    boat_speed=3.5 + rate / 25,
                    recorder=recorder,
                    confidence=1.0
                )
                records.append(record)

            current_time += timedelta(seconds=sample_interval)
            sample_count += 1

        return records

    def _create_speed_records(
        self,
        start_time: datetime,
        base_speeds: list,
        recorder: str,
        missing_indices: list = None,
        outlier_value: float = None
    ) -> list:
        """生成船速记录"""
        records = []
        missing_indices = missing_indices or []

        for seg_id, (seg_start, seg_end, name) in enumerate(RACE_SEGMENTS):
            if seg_id in missing_indices:
                continue

            seg_midpoint = (seg_start + seg_end) / 2
            speed = base_speeds[seg_id] + random.uniform(-0.2, 0.2)

            if outlier_value is not None and seg_id == 0:
                speed = outlier_value

            elapsed_time = 0
            for i in range(seg_id):
                if i not in missing_indices:
                    seg_length = RACE_SEGMENTS[i][1] - RACE_SEGMENTS[i][0]
                    elapsed_time += seg_length / base_speeds[i]

            timestamp = start_time + timedelta(seconds=elapsed_time + (seg_end - seg_start) / 2 / base_speeds[seg_id])

            record = SpeedRecord(
                timestamp=timestamp,
                boat_speed=speed,
                distance=seg_midpoint,
                recorder=recorder,
                confidence=1.0
            )
            records.append(record)

        random.shuffle(records)
        return records

    def _create_weather_records(
        self,
        start_time: datetime,
        recorder: str,
        water_level: float = 0.5,
        wind_speed: float = 1.0
    ) -> list:
        """生成气象水文记录"""
        return [
            WeatherRecord(
                timestamp=start_time - timedelta(minutes=5),
                water_level=water_level,
                water_flow=0.2 + random.uniform(-0.05, 0.05),
                wind_speed=wind_speed,
                wind_direction="东南风" if wind_speed > 0.5 else "无风",
                air_temp=26.0 + random.uniform(-1, 1),
                water_temp=23.0 + random.uniform(-0.5, 0.5),
                recorder=recorder,
                confidence=1.0
            ),
            WeatherRecord(
                timestamp=start_time + timedelta(minutes=5),
                water_level=water_level + 0.02,
                water_flow=0.22 + random.uniform(-0.05, 0.05),
                wind_speed=wind_speed + 0.3,
                wind_direction="东南风" if wind_speed > 0.5 else "无风",
                air_temp=26.5 + random.uniform(-1, 1),
                water_temp=23.2 + random.uniform(-0.5, 0.5),
                recorder=recorder,
                confidence=1.0
            )
        ]
