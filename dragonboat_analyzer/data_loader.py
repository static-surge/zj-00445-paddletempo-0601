"""数据文件加载器 - 从JSON/CSV文件读取比赛数据，包含参数校验和异常处理"""

import json
import os
import csv
from typing import List, Optional, Tuple
from datetime import datetime
from .models import (
    TeamData, RaceType,
    SegmentTimeRecord, DrumRecord, PaddleRecord, SpeedRecord, WeatherRecord
)


class DataLoaderError(Exception):
    """数据加载自定义异常基类"""
    pass


class EmptyFileError(DataLoaderError):
    """空文件异常"""
    pass


class MissingColumnError(DataLoaderError):
    """缺失必要列异常"""
    def __init__(self, column_name: str, data_type: str):
        self.column_name = column_name
        self.data_type = data_type
        super().__init__(
            f"【数据格式错误】{data_type}数据缺少必要列: '{column_name}'。"
            f"请检查文件是否包含该列，并确保列名正确。"
        )


class FileFormatError(DataLoaderError):
    """文件格式错误异常"""
    def __init__(self, detail: str):
        super().__init__(f"【文件格式错误】{detail}")


class OutOfOrderTimestampsError(DataLoaderError):
    """时间戳乱序异常"""
    def __init__(self, data_type: str, count: int):
        super().__init__(
            f"【数据警告】{data_type}存在{count}条时间戳乱序记录。"
            f"系统将自动按时间戳排序，但建议检查原始数据采集过程。"
        )


class DataLoader:
    """比赛数据加载器"""

    REQUIRED_SEGMENT_COLS = ["segment_id", "start_distance", "end_distance", "timestamp"]
    REQUIRED_DRUM_COLS = ["timestamp", "beat_count"]
    REQUIRED_PADDLE_COLS = ["timestamp", "stroke_count"]
    REQUIRED_SPEED_COLS = ["timestamp", "boat_speed", "distance"]
    REQUIRED_WEATHER_COLS = [
        "timestamp", "water_level", "water_flow", "wind_speed",
        "wind_direction", "air_temp", "water_temp"
    ]

    def __init__(self):
        self.warnings: List[str] = []
        self.errors: List[str] = []

    def load(self, file_path: str) -> List[TeamData]:
        """
        从文件加载比赛数据

        Args:
            file_path: 数据文件路径（支持.json或.csv）

        Returns:
            队伍数据列表

        Raises:
            DataLoaderError: 加载失败时抛出具体异常
        """
        self.warnings = []
        self.errors = []

        self._validate_file_path(file_path)
        file_ext = os.path.splitext(file_path)[1].lower()

        if file_ext == ".json":
            return self._load_json(file_path)
        elif file_ext == ".csv":
            return self._load_csv(file_path)
        else:
            raise FileFormatError(
                f"不支持的文件格式 '{file_ext}'。仅支持 .json 和 .csv 格式。"
            )

    def _validate_file_path(self, file_path: str):
        """校验文件路径"""
        if not file_path:
            raise DataLoaderError("【参数错误】未指定输入文件路径。请使用 --input 参数指定。")

        if not os.path.exists(file_path):
            raise DataLoaderError(
                f"【文件不存在】找不到文件: '{file_path}'。请检查路径是否正确。"
            )

        if not os.path.isfile(file_path):
            raise DataLoaderError(
                f"【路径错误】'{file_path}' 不是一个文件。请指定正确的数据文件路径。"
            )

        if os.path.getsize(file_path) == 0:
            raise EmptyFileError(
                f"【空文件】'{file_path}' 是空文件。请确保文件包含有效的比赛数据。"
            )

    def _load_json(self, file_path: str) -> List[TeamData]:
        """从JSON文件加载数据"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if not content:
                    raise EmptyFileError(
                        f"【空文件】'{file_path}' 内容为空。请确保文件包含有效的JSON数据。"
                    )
                data = json.loads(content)
        except json.JSONDecodeError as e:
            raise FileFormatError(
                f"JSON解析失败: {e}。请检查文件是否为有效的JSON格式。"
            )

        if isinstance(data, list):
            teams = []
            for i, item in enumerate(data):
                try:
                    teams.append(self._parse_team_data(item, f"第{i+1}支队伍"))
                except DataLoaderError as e:
                    self.errors.append(str(e))
            if not teams:
                raise DataLoaderError(
                    "【数据错误】未能从JSON文件中解析出任何有效队伍数据。\n"
                    + "\n".join(self.errors)
                )
            return teams
        elif isinstance(data, dict):
            return [self._parse_team_data(data, "队伍")]
        else:
            raise FileFormatError(
                f"JSON根节点类型错误: 期望 list 或 dict，实际为 {type(data).__name__}。"
            )

    def _parse_team_data(self, data: dict, context: str) -> TeamData:
        """解析单支队伍数据"""
        if not isinstance(data, dict):
            raise DataLoaderError(f"【{context}】数据格式错误，应为JSON对象。")

        team_name = data.get("team_name")
        if not team_name:
            raise MissingColumnError("team_name", context)

        race_type_str = data.get("race_type", "预赛")
        try:
            race_type = RaceType(race_type_str)
        except ValueError:
            valid_values = [e.value for e in RaceType]
            raise FileFormatError(
                f"【{context}】race_type 值 '{race_type_str}' 无效。"
                f"有效值为: {', '.join(valid_values)}"
            )

        segment_times = self._parse_segment_times(
            data.get("segment_times", []), context
        )
        drum_records = self._parse_drum_records(
            data.get("drum_records", []), context
        )
        paddle_records = self._parse_paddle_records(
            data.get("paddle_records", []), context
        )
        speed_records = self._parse_speed_records(
            data.get("speed_records", []), context
        )
        weather_records = self._parse_weather_records(
            data.get("weather_records", []), context
        )

        return TeamData(
            team_name=team_name,
            race_type=race_type,
            segment_times=segment_times,
            drum_records=drum_records,
            paddle_records=paddle_records,
            speed_records=speed_records,
            weather_records=weather_records,
        )

    def _parse_timestamp(self, ts_str, context: str, col_name: str) -> datetime:
        """解析时间戳，支持多种格式"""
        if isinstance(ts_str, datetime):
            return ts_str

        if not ts_str:
            raise MissingColumnError(col_name, context)

        formats = [
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S.%f",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y%m%d%H%M%S",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(str(ts_str), fmt)
            except ValueError:
                continue

        raise FileFormatError(
            f"【{context}】时间戳格式无法解析: '{ts_str}'。"
            f"支持的格式示例: 2024-06-10 09:00:00 或 2024/06/10 09:00:00"
        )

    def _check_required_columns(
        self, records: List[dict], required_cols: List[str], data_type: str
    ):
        """检查必要列是否存在"""
        if not records:
            return

        sample = records[0]
        if isinstance(sample, dict):
            for col in required_cols:
                if col not in sample:
                    raise MissingColumnError(col, data_type)

    def _detect_out_of_order(
        self, records: List, data_type: str, timestamp_attr: str = "timestamp"
    ) -> List:
        """检测并排序乱序时间戳"""
        if len(records) < 2:
            return records

        sorted_records = sorted(
            records,
            key=lambda r: getattr(r, timestamp_attr) if hasattr(r, timestamp_attr) else r.get(timestamp_attr, datetime.min)
        )

        out_of_order_count = 0
        for i, (orig, sorted_r) in enumerate(zip(records, sorted_records)):
            orig_ts = getattr(orig, timestamp_attr, None) if hasattr(orig, timestamp_attr) else orig.get(timestamp_attr)
            sorted_ts = getattr(sorted_r, timestamp_attr, None) if hasattr(sorted_r, timestamp_attr) else sorted_r.get(timestamp_attr)
            if orig_ts != sorted_ts:
                out_of_order_count += 1

        if out_of_order_count > 0:
            warning = OutOfOrderTimestampsError(data_type, out_of_order_count)
            self.warnings.append(str(warning))

        return sorted_records

    def _parse_segment_times(
        self, records: List[dict], context: str
    ) -> List[SegmentTimeRecord]:
        """解析分段时间数据"""
        data_type = f"{context}-分段时间"
        self._check_required_columns(records, self.REQUIRED_SEGMENT_COLS, data_type)

        result = []
        for i, r in enumerate(records):
            try:
                if not isinstance(r, dict):
                    raise FileFormatError(f"第{i+1}条记录格式错误")

                for col in self.REQUIRED_SEGMENT_COLS:
                    if col not in r:
                        raise MissingColumnError(col, data_type)

                result.append(SegmentTimeRecord(
                    segment_id=int(r["segment_id"]),
                    start_distance=float(r["start_distance"]),
                    end_distance=float(r["end_distance"]),
                    timestamp=self._parse_timestamp(r["timestamp"], data_type, "timestamp"),
                    elapsed_time=float(r["elapsed_time"]) if r.get("elapsed_time") is not None else None,
                    recorder=str(r.get("recorder", "")),
                    confidence=float(r.get("confidence", 1.0)),
                ))
            except (ValueError, TypeError) as e:
                raise FileFormatError(f"【{data_type}】第{i+1}条记录解析失败: {e}")

        return self._detect_out_of_order(result, data_type)

    def _parse_drum_records(
        self, records: List[dict], context: str
    ) -> List[DrumRecord]:
        """解析鼓点记录"""
        data_type = f"{context}-鼓点记录"
        self._check_required_columns(records, self.REQUIRED_DRUM_COLS, data_type)

        result = []
        for i, r in enumerate(records):
            try:
                if not isinstance(r, dict):
                    raise FileFormatError(f"第{i+1}条记录格式错误")

                for col in self.REQUIRED_DRUM_COLS:
                    if col not in r:
                        raise MissingColumnError(col, data_type)

                result.append(DrumRecord(
                    timestamp=self._parse_timestamp(r["timestamp"], data_type, "timestamp"),
                    beat_count=int(r["beat_count"]),
                    interval=float(r["interval"]) if r.get("interval") is not None else None,
                    recorder=str(r.get("recorder", "")),
                    confidence=float(r.get("confidence", 1.0)),
                ))
            except (ValueError, TypeError) as e:
                raise FileFormatError(f"【{data_type}】第{i+1}条记录解析失败: {e}")

        return self._detect_out_of_order(result, data_type)

    def _parse_paddle_records(
        self, records: List[dict], context: str
    ) -> List[PaddleRecord]:
        """解析划桨记录"""
        data_type = f"{context}-划桨记录"
        self._check_required_columns(records, self.REQUIRED_PADDLE_COLS, data_type)

        result = []
        for i, r in enumerate(records):
            try:
                if not isinstance(r, dict):
                    raise FileFormatError(f"第{i+1}条记录格式错误")

                for col in self.REQUIRED_PADDLE_COLS:
                    if col not in r:
                        raise MissingColumnError(col, data_type)

                result.append(PaddleRecord(
                    timestamp=self._parse_timestamp(r["timestamp"], data_type, "timestamp"),
                    stroke_count=int(r["stroke_count"]),
                    stroke_rate=float(r["stroke_rate"]) if r.get("stroke_rate") is not None else None,
                    boat_speed=float(r["boat_speed"]) if r.get("boat_speed") is not None else None,
                    recorder=str(r.get("recorder", "")),
                    confidence=float(r.get("confidence", 1.0)),
                ))
            except (ValueError, TypeError) as e:
                raise FileFormatError(f"【{data_type}】第{i+1}条记录解析失败: {e}")

        return self._detect_out_of_order(result, data_type)

    def _parse_speed_records(
        self, records: List[dict], context: str
    ) -> List[SpeedRecord]:
        """解析船速记录"""
        data_type = f"{context}-船速记录"
        self._check_required_columns(records, self.REQUIRED_SPEED_COLS, data_type)

        result = []
        for i, r in enumerate(records):
            try:
                if not isinstance(r, dict):
                    raise FileFormatError(f"第{i+1}条记录格式错误")

                for col in self.REQUIRED_SPEED_COLS:
                    if col not in r:
                        raise MissingColumnError(col, data_type)

                result.append(SpeedRecord(
                    timestamp=self._parse_timestamp(r["timestamp"], data_type, "timestamp"),
                    boat_speed=float(r["boat_speed"]),
                    distance=float(r["distance"]),
                    recorder=str(r.get("recorder", "")),
                    confidence=float(r.get("confidence", 1.0)),
                ))
            except (ValueError, TypeError) as e:
                raise FileFormatError(f"【{data_type}】第{i+1}条记录解析失败: {e}")

        return self._detect_out_of_order(result, data_type)

    def _parse_weather_records(
        self, records: List[dict], context: str
    ) -> List[WeatherRecord]:
        """解析气象水文记录"""
        data_type = f"{context}-气象水文记录"
        self._check_required_columns(records, self.REQUIRED_WEATHER_COLS, data_type)

        result = []
        for i, r in enumerate(records):
            try:
                if not isinstance(r, dict):
                    raise FileFormatError(f"第{i+1}条记录格式错误")

                for col in self.REQUIRED_WEATHER_COLS:
                    if col not in r:
                        raise MissingColumnError(col, data_type)

                result.append(WeatherRecord(
                    timestamp=self._parse_timestamp(r["timestamp"], data_type, "timestamp"),
                    water_level=float(r["water_level"]),
                    water_flow=float(r["water_flow"]),
                    wind_speed=float(r["wind_speed"]),
                    wind_direction=str(r["wind_direction"]),
                    air_temp=float(r["air_temp"]),
                    water_temp=float(r["water_temp"]),
                    recorder=str(r.get("recorder", "")),
                    confidence=float(r.get("confidence", 1.0)),
                ))
            except (ValueError, TypeError) as e:
                raise FileFormatError(f"【{data_type}】第{i+1}条记录解析失败: {e}")

        return self._detect_out_of_order(result, data_type)

    def _load_csv(self, file_path: str) -> List[TeamData]:
        """从CSV文件加载数据（简化版，支持单队伍）"""
        raise FileFormatError(
            "CSV格式暂不直接支持，请将数据转换为JSON格式。\n"
            "JSON格式示例:\n"
            "{\n"
            '  "team_name": "队伍名称",\n'
            '  "race_type": "预赛",\n'
            '  "segment_times": [...],\n'
            '  "drum_records": [...],\n'
            '  "paddle_records": [...],\n'
            '  "speed_records": [...],\n'
            '  "weather_records": [...]\n'
            "}"
        )
