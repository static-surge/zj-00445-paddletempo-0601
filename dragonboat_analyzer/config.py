"""分析配置参数"""
from .models import RaceType

# 分段配置 (米)
RACE_SEGMENTS = [
    (0, 100, "启航段"),
    (100, 300, "加速段"),
    (300, 600, "途中划段"),
    (600, 800, "途中划段"),
    (800, 900, "过渡段"),
    (900, 1000, "冲刺段"),
]

TOTAL_DISTANCE = 1000

# 节奏稳定性阈值
RHYTHM_STABILITY_THRESHOLD = 0.85
STROKE_RATE_STD_MAX = 3.0
DRUM_INTERVAL_STD_MAX = 0.05

# 疲劳检测阈值
FATIGUE_THRESHOLD = 0.6
SPEED_DECAY_THRESHOLD = 0.15
STROKE_RATE_DROP_THRESHOLD = 5

# 乱桨检测阈值
CHAOS_STROKE_RATE_SPIKE = 8
CHAOS_SYNC_THRESHOLD = 0.5
CHAOS_SPEED_DROP = 0.2

# 鼓点响应延迟阈值 (秒)
RESPONSE_LATENCY_NORMAL = 0.05
RESPONSE_LATENCY_WARNING = 0.1
RESPONSE_LATENCY_CRITICAL = 0.15

# 冲刺段效率
SPRINT_SEGMENT_INDEX = 5
SPRINT_SPEED_BOOST_THRESHOLD = 1.1

# 数据清洗配置
CONFIDENCE_DECAY_MISSING = 0.2
CONFIDENCE_DECAY_OUTLIER = 0.15
CONFIDENCE_DECAY_RECORDER_MISMATCH = 0.25
MIN_VALID_CONFIDENCE = 0.3

# 划桨频率合理范围 (桨/分钟)
NORMAL_STROKE_RATE_MIN = 40
NORMAL_STROKE_RATE_MAX = 120

# 鼓点频率合理范围 (次/分钟)
NORMAL_DRUM_RATE_MIN = 40
NORMAL_DRUM_RATE_MAX = 120

# 船速合理范围 (米/秒)
NORMAL_SPEED_MIN = 2.0
NORMAL_SPEED_MAX = 8.0

# 记录员口径归一化映射
RECORDER_CALIBRATION = {
    "王记录": {"drum_offset": 0.0, "paddle_offset": 0.0, "speed_factor": 1.0},
    "李记录": {"drum_offset": 0.02, "paddle_offset": -0.01, "speed_factor": 0.98},
    "张记录": {"drum_offset": -0.015, "paddle_offset": 0.02, "speed_factor": 1.01},
    "陈记录": {"drum_offset": 0.01, "paddle_offset": 0.01, "speed_factor": 1.0},
    "刘记录": {"drum_offset": -0.02, "paddle_offset": 0.03, "speed_factor": 0.99},
    "赵记录": {"drum_offset": 0.0, "paddle_offset": -0.02, "speed_factor": 1.02},
    "周记录": {"drum_offset": 0.005, "paddle_offset": 0.0, "speed_factor": 1.0},
}

# ========== 环境修正因子配置 ==========
# 水流速度修正因子 (m/s)
WATER_FLOW_NEUTRAL_MIN = 0.1
WATER_FLOW_NEUTRAL_MAX = 0.3
WATER_FLOW_FAVORABLE = 0.4
WATER_FLOW_ADVERSE = 0.05

# 水流修正权重
WATER_FLOW_WEIGHT = 0.35

# 风向角度与航向关系修正
# 风向描述映射到相对于航向的角度影响
WIND_DIRECTION_FACTORS = {
    "顺风": 0.92,
    "东南风": 0.95,
    "南风": 0.98,
    "西南风": 1.02,
    "无风": 1.0,
    "东北风": 0.97,
    "北风": 1.0,
    "西北风": 1.05,
    "逆风": 1.10,
    "东风": 1.0,
    "西风": 1.03,
}

# 风速阈值 (m/s)
WIND_SPEED_CALM = 0.5
WIND_SPEED_LIGHT = 2.0
WIND_SPEED_MODERATE = 4.0
WIND_SPEED_STRONG = 6.0

# 风速修正权重
WIND_WEIGHT = 0.25

# ========== 性能下降原因检测阈值 ==========
# 鼓点延迟原因判定阈值
DRUM_LATENCY_CAUSE_THRESHOLD = 0.08
DRUM_INTERVAL_VOLATILITY_THRESHOLD = 0.08

# 划桨疲劳原因判定阈值
FATIGUE_CAUSE_THRESHOLD = 0.5
STROKE_RATE_DROP_CAUSE = 8

# 船速掉档原因判定阈值
SPEED_DROP_CAUSE_THRESHOLD = 0.12
SPEED_DROP_SEVERE = 0.20

# 多轮比赛顺序
MULTI_ROUND_ORDER = [RaceType.MORNING, RaceType.AFTERNOON, RaceType.PRELIMINARY, RaceType.FINAL]

# ========== 训练复盘配置 ==========
# 训练小节目标桨频范围 (桨/分钟)
TRAINING_TARGET_STROKE_RATE = {
    "起步十桨": (85, 95),
    "转弯前": (70, 78),
    "转弯后": (78, 85),
    "冲刺段": (90, 100),
    "节奏恢复": (65, 72),
    "高强度区间": (85, 92),
}

# 训练小节鼓点响应时间目标 (毫秒)
TRAINING_TARGET_DRUM_RESPONSE = {
    "起步十桨": 50,
    "转弯前": 80,
    "转弯后": 60,
    "冲刺段": 40,
    "节奏恢复": 100,
    "高强度区间": 50,
}

# 训练小节恢复间隔目标 (秒)
TRAINING_TARGET_RECOVERY_INTERVAL = {
    "起步十桨": (0.8, 1.0),
    "转弯前": (1.0, 1.2),
    "转弯后": (0.9, 1.1),
    "冲刺段": (0.7, 0.9),
    "节奏恢复": (1.2, 1.5),
    "高强度区间": (0.8, 1.0),
}

# 训练小节距离范围 (米)
TRAINING_SEGMENT_DISTANCE = {
    "起步十桨": 50,
    "转弯前": 80,
    "转弯后": 80,
    "冲刺段": 100,
    "节奏恢复": 60,
    "高强度区间": 100,
}

# 异常片段判定阈值
ANOMALY_DETECTION_THRESHOLDS = {
    "min_stroke_rate_deviation": 0.15,
    "min_drum_response_deviation": 0.3,
    "min_rhythm_stability": 0.7,
    "min_segment_gap_score": 0.2,
}

# 训练建议时长估计（每个训练小节的预计训练时间，分钟）
TRAINING_SESSION_DURATION_PER_SEGMENT = 8
