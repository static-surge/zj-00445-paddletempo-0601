"""数据模型定义"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from datetime import datetime
from enum import Enum


class RaceType(str, Enum):
    PRELIMINARY = "预赛"
    FINAL = "正赛"


class RecorderType(str, Enum):
    DRUM_RECORDER = "鼓点记录员"
    PADDLE_RECORDER = "划桨记录员"
    SPEED_RECORDER = "船速记录员"
    TIME_RECORDER = "分段计时员"
    WEATHER_RECORDER = "气象水文记录员"


class DataQuality(str, Enum):
    EXCELLENT = "优秀"
    GOOD = "良好"
    FAIR = "一般"
    POOR = "较差"
    INVALID = "无效"


@dataclass
class SegmentTimeRecord:
    segment_id: int
    start_distance: float
    end_distance: float
    timestamp: datetime
    elapsed_time: Optional[float] = None
    recorder: str = ""
    confidence: float = 1.0


@dataclass
class DrumRecord:
    timestamp: datetime
    beat_count: int
    interval: Optional[float] = None
    recorder: str = ""
    confidence: float = 1.0


@dataclass
class PaddleRecord:
    timestamp: datetime
    stroke_count: int
    stroke_rate: Optional[float] = None
    boat_speed: Optional[float] = None
    recorder: str = ""
    confidence: float = 1.0


@dataclass
class SpeedRecord:
    timestamp: datetime
    boat_speed: float
    distance: float
    recorder: str = ""
    confidence: float = 1.0


@dataclass
class WeatherRecord:
    timestamp: datetime
    water_level: float
    water_flow: float
    wind_speed: float
    wind_direction: str
    air_temp: float
    water_temp: float
    recorder: str = ""
    confidence: float = 1.0


@dataclass
class TeamData:
    team_name: str
    race_type: RaceType
    segment_times: List[SegmentTimeRecord] = field(default_factory=list)
    drum_records: List[DrumRecord] = field(default_factory=list)
    paddle_records: List[PaddleRecord] = field(default_factory=list)
    speed_records: List[SpeedRecord] = field(default_factory=list)
    weather_records: List[WeatherRecord] = field(default_factory=list)


@dataclass
class CleanedTeamData:
    team_name: str
    race_type: RaceType
    overall_quality: DataQuality
    overall_confidence: float
    segment_times: List[SegmentTimeRecord]
    drum_records: List[DrumRecord]
    paddle_records: List[PaddleRecord]
    speed_records: List[SpeedRecord]
    weather_records: List[WeatherRecord]
    data_issues: List[str] = field(default_factory=list)
    cleaning_notes: List[str] = field(default_factory=list)


@dataclass
class RhythmSegment:
    segment_id: int
    start_distance: float
    end_distance: float
    avg_stroke_rate: float
    stroke_rate_std: float
    avg_drum_interval: float
    drum_interval_std: float
    avg_boat_speed: float
    speed_std: float
    rhythm_stability: float
    synchronization: float
    is_stable: bool
    fatigue_level: float
    has_chaos: bool
    chaos_points: List[Tuple[float, str]] = field(default_factory=list)


@dataclass
class PerformanceMetrics:
    team_name: str
    race_type: RaceType
    total_distance: float
    total_time: float
    avg_speed: float
    avg_stroke_rate: float
    stroke_rate_volatility: float
    avg_drum_rate: float
    drum_paddle_response_latency: float
    sprint_efficiency: float
    rhythm_consistency_score: float
    team_sync_score: float
    fatigue_trend: float


@dataclass
class TrainingSuggestion:
    aspect: str
    priority: str
    description: str
    specific_advice: str
    expected_improvement: str


@dataclass
class TeamComparison:
    metric_name: str
    rankings: List[Tuple[str, float]]
    best_team: str
    worst_team: str
    gap_percent: float


@dataclass
class AnalysisReport:
    cleaned_data: CleanedTeamData
    rhythm_segments: List[RhythmSegment]
    metrics: PerformanceMetrics
    suggestions: List[TrainingSuggestion]
