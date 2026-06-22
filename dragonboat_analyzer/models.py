"""数据模型定义"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple
from datetime import datetime
from enum import Enum


class RaceType(str, Enum):
    MORNING = "上午赛"
    AFTERNOON = "下午赛"
    PRELIMINARY = "预赛"
    FINAL = "决赛"


class PerformanceDropCause(str, Enum):
    DRUM_LATENCY = "鼓点延迟"
    PADDLE_FATIGUE = "划桨疲劳"
    SPEED_DROP = "船速掉档"
    WEATHER_FACTOR = "环境因素"
    UNKNOWN = "未知原因"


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
    env_correction_factor: float = 1.0
    corrected_speed: float = 0.0
    performance_drop_causes: List[PerformanceDropCause] = field(default_factory=list)
    drum_latency_score: float = 0.0
    fatigue_score: float = 0.0
    speed_drop_score: float = 0.0


@dataclass
class EnvCorrectionFactors:
    water_flow_factor: float = 1.0
    wind_factor: float = 1.0
    combined_factor: float = 1.0
    water_flow_description: str = ""
    wind_description: str = ""


@dataclass
class SegmentPerformanceIssue:
    segment_id: int
    segment_name: str
    primary_cause: PerformanceDropCause
    severity: float
    description: str
    contributing_factors: List[str] = field(default_factory=list)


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
    corrected_avg_speed: float = 0.0
    env_factors: Optional[EnvCorrectionFactors] = None
    performance_issues: List[SegmentPerformanceIssue] = field(default_factory=list)
    drum_latency_impact: float = 0.0
    fatigue_impact: float = 0.0
    speed_drop_impact: float = 0.0


@dataclass
class MultiRoundComparison:
    team_name: str
    rounds: Dict[RaceType, PerformanceMetrics]
    rounds_segments: Dict[RaceType, List[RhythmSegment]]
    best_round: RaceType
    worst_round: RaceType
    speed_trend: str
    rhythm_trend: str
    fatigue_trend: str
    improvement_areas: List[str]
    priority_training_segment: str
    priority_training_reason: str


@dataclass
class TrainingPriority:
    segment_name: str
    segment_id: int
    priority_score: float
    primary_issue: PerformanceDropCause
    issue_description: str
    training_method: str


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


class TrainingSegmentType(str, Enum):
    START_TEN_STROKES = "起步十桨"
    BEFORE_TURN = "转弯前"
    AFTER_TURN = "转弯后"
    SPRINT_SECTION = "冲刺段"
    RHYTHM_RECOVERY = "节奏恢复"
    HIGH_INTENSITY = "高强度区间"


@dataclass
class TrainingSegment:
    segment_id: int
    segment_type: TrainingSegmentType
    segment_name: str
    start_distance: float
    end_distance: float
    start_timestamp: Optional[datetime] = None
    end_timestamp: Optional[datetime] = None
    actual_avg_stroke_rate: float = 0.0
    target_stroke_rate_min: float = 0.0
    target_stroke_rate_max: float = 0.0
    actual_drum_response_time: float = 0.0
    target_drum_response_max: float = 0.0
    actual_recovery_interval: float = 0.0
    target_recovery_interval_min: float = 0.0
    target_recovery_interval_max: float = 0.0
    avg_boat_speed: float = 0.0
    rhythm_stability: float = 0.0
    synchronization: float = 0.0
    performance_gap: float = 0.0
    primary_issue: str = ""
    training_focus: str = ""
    source_chaos_points: List[Tuple[float, str]] = field(default_factory=list)
    raw_data_refs: List[Tuple[float, datetime]] = field(default_factory=list)


@dataclass
class TrainingReplaySummary:
    total_segments: int
    segment_type_breakdown: Dict[str, int]
    avg_performance_gap: float
    critical_issues_count: int
    key_training_focus: List[str]
    estimated_training_time_min: int
    expected_improvement: str


@dataclass
class TrainingReplayReport:
    team_name: str
    race_type: RaceType
    summary: TrainingReplaySummary
    training_segments: List[TrainingSegment]
    source_rhythm_segments: List[int]
    generation_time: datetime = field(default_factory=datetime.now)
