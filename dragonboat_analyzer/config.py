"""分析配置参数"""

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
