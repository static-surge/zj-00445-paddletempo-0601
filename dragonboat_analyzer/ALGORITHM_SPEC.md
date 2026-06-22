# 龙舟节奏分析算法说明文档

> 本文档基于项目现有实现整理，描述从原始记录到最终报告的完整计算步骤。
> 所有函数引用均指向本项目内实际代码。

---

## 一、整体数据流图

```
原始比赛记录 (TeamData)
        │
        ▼
┌──────────────────────────────┐
│     DataCleaner.clean()      │  ← 数据清洗模块
│  [data_cleaner.py]           │
│  • 时间戳乱序修正            │
│  • 记录员口径校准            │
│  • 异常值检测/剔除           │
│  • 缺失值插值补全            │
│  • 同分段多记录合并(中位数)  │
│  • 可信度评分 & 质量分级     │
└──────────────┬───────────────┘
               │  CleanedTeamData
               ▼
┌──────────────────────────────┐
│   RhythmAnalyzer.analyze()   │  ← 节奏分析模块
│  [rhythm_analyzer.py]        │
│  ┌─ 环境修正因子计算 ──┐     │
│  │ 水流+风向→combined  │     │
│  └─────────────────────┘     │
│  • 按距离过滤到6个分段        │
│  • 桨频/鼓点/船速统计         │
│  • 节奏稳定性得分(0-1)       │
│  • 鼓桨同步度(0-1)           │
│  • 疲劳程度(0-1)             │
│  • 乱桨点检测                │
│  • 性能下降原因识别          │
└──────────────┬───────────────┘
               │  List[RhythmSegment]
               ▼
┌──────────────────────────────┐
│  MetricsCalculator.calculate()│ ← 指标计算模块
│  [metrics_calculator.py]     │
│  • 总用时、平均船速          │
│  • 平均桨频、桨频波动度      │
│  • 平均鼓频、鼓桨响应延迟    │
│  • 冲刺段效率                │
│  • 节奏一致性得分            │
│  • 全队同步度得分            │
│  • 疲劳趋势                  │
│  • 环境修正后平均船速        │
│  • 三类影响度(鼓/疲/速)      │
└──────────────┬───────────────┘
               │  PerformanceMetrics
          ┌────┴────┐
          ▼         ▼
┌─────────────────┐  ┌─────────────────────────────┐
│ TeamComparator  │  │    TrainingAdvisor           │
│  [comparison.py]│  │     [comparison.py]          │
│ • 10项指标排名  │  │ • 节奏稳定性建议             │
│ • 节奏类型分类  │  │ • 同步度训练建议             │
│ • 队伍优劣势    │  │ • 冲刺能力建议               │
│                 │  │ • 抗疲劳训练建议             │
└────────┬────────┘  │ • 鼓点响应建议               │
         │           │ • 数据质量管理建议           │
         │           │ • 分段训练优先级排序         │
         │           │ • 性能下降原因分析           │
         │           └──────────────┬──────────────┘
         │                          │
         ▼                          ▼
┌──────────────────────────────────────────────────┐
│        MultiRoundComparator                      │
│        [comparison.py]                           │
│  • 同队多轮按综合得分排序                        │
│  • 船速/节奏/疲劳趋势分析                        │
│  • 识别需改进领域                                │
│  • 确定下次训练优先分段(加权问题得分)            │
└─────────────────────┬────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────────┐
│         TrainingReplayAnalyzer                   │
│         [training_replay.py]                     │
│  • 识别异常分段                                  │
│  • 拆解为可训练小节(起步/转弯/冲刺/恢复/异常)   │
│  • 对比目标值计算性能差距                        │
│  • 生成教练摘要 + 明细(含原始数据追溯)          │
└─────────────────────┬────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────────┐
│        ReportGenerator                           │
│        [report_generator.py]                     │
│  • 单队完整报告 (数据质量/分段/指标/模式/建议)  │
│  • 环境修正报告                                  │
│  • 性能下降原因报告                              │
│  • 训练优先级报告                                │
│  • 训练复盘报告                                  │
│  • 多队横向对比报告                              │
│  • 多轮纵向对比报告                              │
│  • 综合建议汇总                                  │
└──────────────────────────────────────────────────┘
                      │
                      ▼
            最终文本报告 (analysis_report.txt)
```

---

## 二、数据清洗 (DataCleaner)

**核心文件**：[data_cleaner.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py)

### 2.1 整体流程

入口方法：[DataCleaner.clean()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L33-L62)

清洗五类数据，分别调用各自的清洗方法：
- 分段时间：`_clean_segment_times()`
- 鼓点记录：`_clean_drum_records()`
- 划桨记录：`_clean_paddle_records()`
- 船速记录：`_clean_speed_records()`
- 气象记录：`_clean_weather_records()`

最后计算整体可信度并确定数据质量等级。

### 2.2 通用清洗步骤（每类数据都会执行）

1. **时间戳乱序修正**：按 `timestamp` 重新排序，记录乱序数量到 `cleaning_notes`
2. **记录员口径校准**：根据 `RECORDER_CALIBRATION` 配置表对不同记录员的数据做偏移修正
   - 鼓点间隔：加 `drum_offset`
   - 桨频：加 `paddle_offset * 60`
   - 船速：乘 `speed_factor`
   - 无校准参数的记录员会降低可信度 `CONFIDENCE_DECAY_RECORDER_MISMATCH` (0.25)
3. **异常值验证**：与配置中的正常范围对比，超出则扣可信度并置空异常字段
4. **可信度过滤**：可信度低于 `MIN_VALID_CONFIDENCE` (0.3) 的记录被剔除

### 2.3 分段时间清洗

方法：[_clean_segment_times()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L64-L109)

- 按 `RACE_SEGMENTS` 配置的6个分段遍历
- 缺失分段用默认值补全，可信度扣 `CONFIDENCE_DECAY_MISSING` (0.2)
- 同一分段有多条记录时，用**中位数**合并，可信度取最低值
- 异常耗时（≤0 或 >300秒）被置空并扣可信度

### 2.4 鼓点记录清洗

方法：[_clean_drum_records()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L111-L154)

- 计算相邻记录的鼓点间隔：`time_diff / beat_diff`
- 鼓点频率正常范围：40~120 次/分（`NORMAL_DRUM_RATE_MIN/MAX`）
- 异常的 `beat_count`（不递增）扣可信度
- 最后用 `_interpolate_missing_intervals()` 插值补全缺失的间隔值

### 2.5 划桨记录清洗

方法：[_clean_paddle_records()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L156-L199)

- 计算瞬时桨频：`stroke_rate = 60.0 * stroke_diff / time_diff`
- 桨频正常范围：40~120 桨/分（`NORMAL_STROKE_RATE_MIN/MAX`）
- 船速正常范围：2.0~8.0 m/s（`NORMAL_SPEED_MIN/MAX`）
- 最后用 `_interpolate_missing_stroke_rates()` 插值补全

### 2.6 可信度与质量等级

方法：[_calculate_overall_confidence()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L367-L389) + [_determine_quality()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/data_cleaner.py#L391-L402)

各类数据的平均可信度取平均，得到整体可信度。质量分级：
- ≥0.9 → 优秀 (EXCELLENT)
- ≥0.75 → 良好 (GOOD)
- ≥0.5 → 一般 (FAIR)
- ≥0.3 → 较差 (POOR)
- <0.3 → 无效 (INVALID)

---

## 三、分段与节奏分析 (RhythmAnalyzer)

**核心文件**：[rhythm_analyzer.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py)

### 3.1 整体流程

入口方法：[RhythmAnalyzer.analyze()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L46-L57)

1. 先计算环境修正因子（水流+风向）
2. 遍历 6 个比赛分段，对每个分段调用 `_analyze_segment()`
3. 每个分段输出一个 `RhythmSegment` 对象

### 3.2 分段划分

配置在 [config.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/config.py#L5-L12) 的 `RACE_SEGMENTS`：

| 分段ID | 距离范围 | 名称 |
|--------|----------|------|
| 0 | 0-100m | 启航段 |
| 1 | 100-300m | 加速段 |
| 2 | 300-600m | 途中划段 |
| 3 | 600-800m | 途中划段 |
| 4 | 800-900m | 过渡段 |
| 5 | 900-1000m | 冲刺段 |

**距离映射方法**：[_filter_by_distance()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L234-L265)

鼓点和划桨记录本身没有距离字段，通过 **时间比例法** 推算距离：
- 总用时 = 各分段有效耗时之和
- 某记录的距离 = (该记录相对起点的耗时 / 总用时) × 总距离 (1000m)

船速记录自带 `distance` 字段，直接过滤即可。

### 3.3 环境修正因子

方法：[_calculate_env_correction_factors()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L63-L96)

综合水流和风向两个因素：

**水流修正**（[_calc_water_flow_factor()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L98-L109)）：
- ≤0.05 m/s（逆流较强）→ 1.08（修正后更快，因为环境不利）
- <0.1 m/s（弱逆流）→ 1.04
- 0.1~0.3 m/s（中性）→ 1.0
- ≤0.4 m/s（弱顺流）→ 0.96
- >0.4 m/s（顺流较强）→ 0.92

**风向修正**（[_calc_wind_factor()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L111-L129)）：
- 风向因子从 `WIND_DIRECTION_FACTORS` 表查找（顺风0.92，逆风1.10等）
- 风速放大因子：微风1.0倍、轻风1.0~1.5倍、和风1.5~2.0倍、强风2.0倍
- 最终 = 1.0 ± |direction_factor - 1.0| × speed_factor

**综合修正系数**：`(water_flow_factor * 0.35 + wind_factor * 0.25) / (0.35 + 0.25)`

修正后船速：`corrected_speed = avg_boat_speed × combined_factor`

### 3.4 节奏稳定性得分

方法：[_calculate_rhythm_stability()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L312-L328)

三项连乘，初始得分 1.0：
1. 桨频稳定性：`max(0, 1 - stroke_rate_std / STROKE_RATE_STD_MAX)` （STROKE_RATE_STD_MAX = 3.0）
2. 鼓点间隔稳定性：`max(0, 1 - drum_interval_std / DRUM_INTERVAL_STD_MAX)` （DRUM_INTERVAL_STD_MAX = 0.05）
3. 船速稳定性：`max(0, 1 - speed_std / 1.0)`（仅当 speed_std > 0.3 时生效）

稳定判定：得分 ≥ `RHYTHM_STABILITY_THRESHOLD` (0.85) 为稳定。

### 3.5 鼓桨同步度（鼓点与桨频对齐）

方法：[_calculate_synchronization()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L330-L358)

两部分加权：

**频率比率（60%权重）**：
- 鼓点频率：`drum_rate = 60 / avg_drum_interval`
- 桨频与鼓频的接近程度：`min(drum_rate, stroke_rate) / max(drum_rate, stroke_rate)`

**稳定性因子（40%权重）**：
- 鼓点间隔变异系数：`drum_cv = std(intervals) / mean(intervals)`
- 桨频变异系数：`paddle_cv = std(rates) / mean(rates)`
- 稳定性因子：`1 - 0.5 × (drum_cv + paddle_cv)`

同步得分 = 0.6 × 频率比率 + 0.4 × 稳定性因子

> 注意：这是**频率层面**的同步度。时间层面的响应延迟在 `MetricsCalculator` 中单独计算。

### 3.6 鼓桨响应延迟（时间维度对齐）

方法：[MetricsCalculator._calculate_drum_paddle_latency()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L123-L166)

计算步骤：
1. 分别计算鼓点和划桨的**瞬时速率序列**（带时间戳）
2. 对每个划桨速率点，寻找 5 秒内最接近的鼓点速率点
3. 如果两者速率差异 < 20%，认为是匹配的一对
4. 取所有匹配对的时间差绝对值的平均值

阈值参考（`config.py`）：
- ≤0.05s → 正常 (RESPONSE_LATENCY_NORMAL)
- ≤0.1s → 警告 (RESPONSE_LATENCY_WARNING)
- >0.15s → 严重 (RESPONSE_LATENCY_CRITICAL)

### 3.7 疲劳判断

方法：[_calculate_fatigue_level()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L360-L413)

综合四个因素（取平均），结果范围 0~1：

**因素1：桨频下降（与前中段对比）**
- 参考基准：第1~3分段（加速段、途中划段）的平均桨频
- 下降比例 = (基准桨频 - 当前桨频) / 基准桨频
- 疲劳贡献 = min(1, 下降比例 / (STROKE_RATE_DROP_THRESHOLD / 基准桨频))
- STROKE_RATE_DROP_THRESHOLD = 5 桨/分

**因素2：船速下降（与前中段对比）**
- 同理，基准为前中段平均船速
- 疲劳贡献 = min(1, 速度下降比例 / SPEED_DECAY_THRESHOLD)
- SPEED_DECAY_THRESHOLD = 0.15 (15%)

**因素3：分段内桨频衰减**
- 当前分段内，前1/3与后1/3的桨频对比
- 下降比例 / 0.1 作为贡献度

**因素4：距离因素**
- 起点在 500m 以后的分段，距离越远疲劳越高
- 贡献 = min(1, (current_start - 500) / 500)

### 3.8 乱桨识别

方法：[_detect_chaos_points()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L415-L460)

四类检测逻辑，满足任一条件即标记乱桨点：

**1. 整段同步度低**
- synchronization < CHAOS_SYNC_THRESHOLD (0.5) → 整段疑似乱桨

**2. 桨频突变尖峰**
- 单条记录桨频与段平均偏差 > CHAOS_STROKE_RATE_SPIKE / avg_rate
- CHAOS_STROKE_RATE_SPIKE = 8 桨/分

**3. 速度骤降**
- 某点速度比段平均下降 > CHAOS_SPEED_DROP (20%)

**4. 桨频异常波动（三点检测）**
- 相邻三点中，中间点比前后都高出 20% 或都低出 20%
- 即 `curr > prev * 1.2 && curr > next * 1.2`（或反向）

每个乱桨点记录 `(距离位置, 描述文字)`。

### 3.9 性能下降原因识别

方法：[_identify_performance_drop_causes()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/rhythm_analyzer.py#L520-L548)

先计算三个问题得分（0~1，越高越严重）：

**鼓点延迟得分** `_calc_drum_latency_score()`：
- 鼓点间隔变异系数 > DRUM_INTERVAL_VOLATILITY_THRESHOLD (0.08) 时计分
- 段内鼓速变慢（前1/3 vs 后1/3间隔变大）额外加 0.5 权重

**疲劳得分**：直接用 `fatigue_level`

**船速掉档得分** `_calc_speed_drop_score()`：
- 修正后速度比之前所有分段平均下降 > SPEED_DROP_CAUSE_THRESHOLD (0.12) 时计分
- 600m 后与途中划段对比，下降严重 (> SPEED_DROP_SEVERE 0.20) 加重计分

原因判定规则（可多选）：
- drum_latency_score ≥ 0.5 → 鼓点延迟 (DRUM_LATENCY)
- fatigue_score ≥ FATIGUE_CAUSE_THRESHOLD (0.5) → 划桨疲劳 (PADDLE_FATIGUE)
- speed_drop_score ≥ 0.5 → 船速掉档 (SPEED_DROP)
- 都不满足但环境影响 ≥ 5% → 环境因素 (WEATHER_FACTOR)
- 都不满足但节奏/同步 < 0.6 → 未知原因 (UNKNOWN)

---

## 四、性能指标计算 (MetricsCalculator)

**核心文件**：[metrics_calculator.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py)

### 4.1 核心指标

入口方法：[MetricsCalculator.calculate()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L22-L70)

| 指标 | 计算方法 | 说明 |
|------|----------|------|
| 总用时 | 各分段有效耗时之和；若无则用首尾时间戳差 | `_calculate_total_time()` |
| 平均船速 | 1000m / 总用时 | `_calculate_avg_speed()` |
| 平均桨频 | 各分段 avg_stroke_rate 的平均 | `_calculate_avg_stroke_rate()` |
| 桨频波动度 | 各分段桨频的变异系数 (std/mean) | `_calculate_stroke_rate_volatility()` |
| 平均鼓频 | 60 / 平均鼓点间隔 | `_calculate_avg_drum_rate()` |
| 鼓桨响应延迟 | 见 3.6 节 | `_calculate_drum_paddle_latency()` |
| 冲刺段效率 | 见 4.2 节 | `_calculate_sprint_efficiency()` |
| 节奏一致性 | 见 4.3 节 | `_calculate_rhythm_consistency()` |
| 全队同步度 | 见 4.4 节 | `_calculate_team_sync_score()` |
| 疲劳趋势 | 后两段疲劳均值 - 前两段疲劳均值 | `_calculate_fatigue_trend()` |

### 4.2 冲刺段效率

方法：[_calculate_sprint_efficiency()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L168-L200)

基础效率（基于速度比）：
- 冲刺段速度 / 途中划段（第1~3段）平均速度 = speed_ratio
- speed_ratio ≥ 1.1 (SPRINT_SPEED_BOOST_THRESHOLD) → min(1.0, speed_ratio / 1.3)
- 1.0 ≤ speed_ratio < 1.1 → 0.5 + 0.5 × (speed_ratio - 1.0) / 0.1
- speed_ratio < 1.0 → speed_ratio

再乘两个修正系数：
- 节奏稳定性修正：0.7 + 0.3 × sprint.rhythm_stability
- 疲劳修正：1 - 0.3 × sprint.fatigue_level

### 4.3 全程节奏一致性

方法：[_calculate_rhythm_consistency()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L202-L231)

三部分加权：
- 40%：各分段节奏稳定性的平均值
- 30%：稳定分段数 / 总分段数
- 30%：途中划段（1~3段）桨频一致性（1 - 变异系数）

### 4.4 全队同步度得分

方法：[_calculate_team_sync_score()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L233-L248)

- 基础分：各分段同步度平均值
- 低同步分段惩罚：每段 <0.6 的扣 0.1
- 乱桨分段惩罚：每段有乱桨的扣 0.15

### 4.5 性能问题识别

方法：[_identify_performance_issues()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/metrics_calculator.py#L275-L328)

遍历每个分段，取鼓点延迟/疲劳/船速掉档三个得分中最高的作为主要原因。
严重度 < 0.3 的不记录。

---

## 五、队伍对比 (TeamComparator)

**核心文件**：[comparison.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py)

### 5.1 多队横向对比

方法：[TeamComparator.compare_teams()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L21-L45)

对比 10 项核心指标，每项单独排名：

| 指标 | 越低越好？ |
|------|-----------|
| 总用时 | 是 |
| 平均船速 | 否 |
| 平均桨频 | 否 |
| 桨频波动度 | 是 |
| 平均鼓频 | 否 |
| 鼓桨响应延迟 | 是 |
| 冲刺效率 | 否 |
| 节奏一致性 | 否 |
| 全队同步度 | 否 |
| 疲劳趋势 | 是 |

差距百分比：(最差 - 最好) / 最好 × 100%（越低越好的指标）或反向（越高越好的指标）。

### 5.2 节奏类型分类

方法：[_classify_rhythm_type()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L141-L158)

| 类型 | 判定条件 |
|------|----------|
| 稳健控制型 | 节奏一致性 ≥ 0.8 且 同步度 ≥ 0.8 |
| 后程发力型 | 冲刺效率 ≥ 0.8 且 疲劳趋势 < 0.2 |
| 起步冲刺激进型 | 启航段桨频 ≥ 85 且 疲劳趋势 > 0.3 |
| 高频匀速型 | 平均桨频 ≥ 80 且 波动度 < 0.08 |
| 低频高效型 | 平均桨频 ≤ 70 且 平均船速 ≥ 4.5 m/s |
| 综合型 | 以上都不满足 |

### 5.3 同队多轮纵向对比

类：[MultiRoundComparator](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L206-L432)

**综合得分排序**（[_sort_rounds()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L244-L259)）：
- 修正船速 × 0.35 + 节奏一致性 × 0.25 + 冲刺效率 × 0.25 + 同步度 × 0.15

**趋势分析**：
- 船速趋势：首尾轮修正后船速变化百分比
- 节奏趋势：首尾轮节奏一致性变化
- 疲劳趋势：首尾轮疲劳趋势值变化

**优先训练分段**（[_determine_priority_training()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L358-L421)）：
- 每分段问题得分 = 鼓点延迟×0.3 + 疲劳×0.35 + 船速掉档×0.35
- 不稳定加 0.2，有乱桨加 0.2
- 跨轮累加后取平均，得分最高的分段为优先训练段

---

## 六、训练建议 (TrainingAdvisor)

**核心文件**：[comparison.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py) 中的 `TrainingAdvisor` 类

### 6.1 建议生成逻辑

入口方法：[TrainingAdvisor.generate_suggestions()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L438-L456)

六个维度独立分析，最后按优先级排序：

| 分析维度 | 触发条件 | 方法 |
|----------|----------|------|
| 节奏稳定性 | 节奏一致性 < 0.6 或 桨频波动度 > 0.1 | `_analyze_rhythm_stability()` |
| 全队同步度 | 同步度 < 0.6 或 低同步分段 | `_analyze_synchronization()` |
| 冲刺能力 | 冲刺效率 < 0.6 | `_analyze_sprint_performance()` |
| 抗疲劳能力 | 疲劳趋势 > 0.2 | `_analyze_fatigue_resistance()` |
| 鼓点响应 | 响应延迟 > WARNING阈值 (0.1s) | `_analyze_response_time()` |
| 数据采集质量 | 数据质量为较差/无效或一般 | `_analyze_data_quality()` |

每条建议包含：方面、优先级、问题描述、具体训练方案、预期提升效果。

优先级分级：紧急 > 高 > 中 > 低

### 6.2 分段训练优先级

方法：[generate_training_priorities()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/comparison.py#L605-L651)

每个分段计算综合问题得分：
- 鼓点延迟 × 0.25
- 疲劳 × 0.30
- 船速掉档 × 0.30
- 不稳定 + 0.10
- 有乱桨 + 0.05
- 同步度 < 0.7 时额外：(0.7 - sync) × 0.3

取三个问题类型中得分最高的为主要问题，给出针对性训练方法。

---

## 七、训练复盘 (TrainingReplayAnalyzer)

**核心文件**：[training_replay.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/training_replay.py)

### 7.1 整体流程

入口方法：[TrainingReplayAnalyzer.generate_replay()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/training_replay.py#L27-L51)

1. 识别异常分段（`_identify_anomalous_segments`）
2. 将异常分段拆解为可训练小节（`_extract_training_segments`）
3. 生成教练摘要（`_generate_summary`）

### 7.2 训练小节类型

配置在 `config.py` 的 `TRAINING_TARGET_STROKE_RATE` 等表中：

| 训练类型 | 目标桨频 | 目标鼓点响应 | 目标恢复间隔 | 距离 |
|----------|----------|-------------|-------------|------|
| 起步十桨 | 85-95 桨/分 | 50ms | 0.8-1.0s | 50m |
| 转弯前 | 70-78 桨/分 | 80ms | 1.0-1.2s | 80m |
| 转弯后 | 78-85 桨/分 | 60ms | 0.9-1.1s | 80m |
| 冲刺段 | 90-100 桨/分 | 40ms | 0.7-0.9s | 100m |
| 节奏恢复 | 65-72 桨/分 | 100ms | 1.2-1.5s | 60m |
| 高强度区间 | 85-92 桨/分 | 50ms | 0.8-1.0s | 100m |

### 7.3 性能差距计算

方法：[_calculate_performance_gap()](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/training_replay.py#L770-L813)

综合四个维度的偏差：
1. 桨频偏离目标中值比例 / 0.3
2. 鼓点响应超出目标的比例
3. 恢复间隔偏离目标区间的比例
4. 稳定性低于 0.85 的程度

取平均值作为综合性能差距 (0-1)。

### 7.4 原始数据追溯

每个训练小节包含 `raw_data_refs` 字段，记录若干 (距离, 时间戳) 点，可追溯到原始划桨记录。

---

## 八、报告生成 (ReportGenerator)

**核心文件**：[report_generator.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/report_generator.py)

主程序最终输出的报告结构（由 [main.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/main.py) 组装）：

```
综合报告
├── 第一部分：各队伍各轮次详细分析
│   ├── 数据质量评估
│   ├── 分段节奏分析（含乱桨点）
│   ├── 核心性能指标
│   ├── 节奏特点分析
│   ├── 个性化训练建议
│   ├── 环境修正分析
│   ├── 性能下降原因分析
│   ├── 下次训练优先建议
│   └── 训练复盘报告
├── 第二部分：同轮次队伍横向对比
│   ├── 各项指标排名
│   └── 节奏特点对比
├── 第三部分：同队伍多轮纵向对比
│   ├── 各轮综合排名
│   ├── 趋势分析
│   ├── 关键指标横向对比
│   ├── 分段船速对比
│   ├── 改进方向
│   └── 下一次训练重点
└── 第四部分：综合分析与训练建议汇总
```

---

## 九、关键配置参数速查

所有配置集中在 [config.py](file:///Users/ding/Documents/SOLOCODE%203/0621/macmini/zj-00445-paddletempo-5/dragonboat_analyzer/config.py)

| 参数 | 值 | 含义 |
|------|----|------|
| RHYTHM_STABILITY_THRESHOLD | 0.85 | 节奏稳定判定阈值 |
| STROKE_RATE_STD_MAX | 3.0 | 桨频标准差上限（用于稳定性计算分母） |
| DRUM_INTERVAL_STD_MAX | 0.05 | 鼓点间隔标准差上限 |
| FATIGUE_THRESHOLD | 0.6 | 疲劳程度阈值 |
| SPEED_DECAY_THRESHOLD | 0.15 | 速度下降阈值（15%） |
| STROKE_RATE_DROP_THRESHOLD | 5 | 桨频下降阈值（桨/分） |
| CHAOS_STROKE_RATE_SPIKE | 8 | 乱桨桨频突变阈值（桨/分） |
| CHAOS_SYNC_THRESHOLD | 0.5 | 乱桨同步度阈值 |
| CHAOS_SPEED_DROP | 0.2 | 乱桨速度骤降阈值（20%） |
| RESPONSE_LATENCY_NORMAL | 0.05s | 响应延迟正常标准 |
| RESPONSE_LATENCY_WARNING | 0.1s | 响应延迟警告线 |
| SPRINT_SPEED_BOOST_THRESHOLD | 1.1 | 冲刺速度提升阈值（10%） |
| CONFIDENCE_DECAY_MISSING | 0.2 | 缺失数据可信度衰减 |
| CONFIDENCE_DECAY_OUTLIER | 0.15 | 异常值可信度衰减 |
| CONFIDENCE_DECAY_RECORDER_MISMATCH | 0.25 | 记录员不匹配衰减 |
| MIN_VALID_CONFIDENCE | 0.3 | 最低有效可信度 |
| NORMAL_STROKE_RATE_MIN/MAX | 40~120 | 正常桨频范围 |
| NORMAL_DRUM_RATE_MIN/MAX | 40~120 | 正常鼓频范围 |
| NORMAL_SPEED_MIN/MAX | 2.0~8.0 | 正常船速范围 |
