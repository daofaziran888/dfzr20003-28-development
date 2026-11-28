"""片段借阅权限的内存数据仓库。

数字化采集产出的口述录音会拆成多个片段，每个片段有自己的播放范围：
``本班现场`` 只允许原授权班次在封闭课堂现场播放，``公开`` 才能进入公开版教材。
教学片段借阅凭证把“哪个班、哪位教员、能播哪些片段”固定下来，播放回执则在
播放发生的当下把片段编号和许可快照一起留存，之后即使改派或撤回也能核对。

这些表不放进 ``store``：它们是片段借阅领域的内部台账，不属于工作台的 18 个
通用业务模块，避免总览和通用资源路由被内部明细污染。
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any

# 片段播放范围
SCOPE_CLOSED = "本班现场"
SCOPE_OPEN = "公开"
PLAY_SCOPES = (SCOPE_CLOSED, SCOPE_OPEN)

# 凭证状态
LOAN_PENDING = "待受理"
LOAN_ACCEPTED = "已受理"
LOAN_ENDED = "已结束"

CHINA_TZ = timezone(timedelta(hours=8))


def now_text() -> str:
    return datetime.now(CHINA_TZ).isoformat(timespec="seconds")


def _seed_clips() -> dict[str, dict[str, Any]]:
    rows = [
        {
            "片段编号": "CLIP-0001-A",
            "所属资源ID": 1,
            "资源登记编号": "DIGI-0001",
            "技艺ID": 1,
            "内容说明": "口述：釉料配比心诀（禁公开）",
            "播放范围": SCOPE_CLOSED,
            "媒体路径": "media://digitization/1/oral-formula-master.mp4",
            "时长": "03:20",
            "状态": "已入库",
        },
        {
            "片段编号": "CLIP-0001-B",
            "所属资源ID": 1,
            "资源登记编号": "DIGI-0001",
            "技艺ID": 1,
            "内容说明": "工序解说：练泥与拉坯",
            "播放范围": SCOPE_OPEN,
            "媒体路径": "media://digitization/1/process-throwing.mp4",
            "时长": "08:45",
            "状态": "已入库",
        },
        {
            "片段编号": "CLIP-0002-A",
            "所属资源ID": 2,
            "资源登记编号": "DIGI-0002",
            "技艺ID": 2,
            "内容说明": "口述：家族传承谱系（禁公开）",
            "播放范围": SCOPE_CLOSED,
            "媒体路径": "media://digitization/2/oral-lineage.mp4",
            "时长": "05:12",
            "状态": "已入库",
        },
        {
            "片段编号": "CLIP-0002-B",
            "所属资源ID": 2,
            "资源登记编号": "DIGI-0002",
            "技艺ID": 2,
            "内容说明": "工序解说：刻花刀法",
            "播放范围": SCOPE_OPEN,
            "媒体路径": "media://digitization/2/process-carving.mp4",
            "时长": "06:30",
            "状态": "已入库",
        },
        {
            "片段编号": "CLIP-0003-A",
            "所属资源ID": 3,
            "资源登记编号": "DIGI-0003",
            "技艺ID": 3,
            "内容说明": "工序解说：晾晒与烧成",
            "播放范围": SCOPE_OPEN,
            "媒体路径": "media://digitization/3/process-firing.mp4",
            "时长": "07:05",
            "状态": "已入库",
        },
    ]
    return {row["片段编号"]: row for row in rows}


def _seed_loans() -> dict[str, dict[str, Any]]:
    rows = [
        {
            "借阅号": "LOAN-2026-001",
            "课程ID": 1,
            "课程名称": "青瓷烧制技艺第3期",
            "课次": "2026-A-03",
            "班级": "青瓷一班",
            "授权教员": "王守艺",
            "原授权教员": "王守艺",
            "获授权教员": ["王守艺", "李承礼"],
            "技艺ID": 1,
            "可播放片段": ["CLIP-0001-A", "CLIP-0001-B"],
            "许可范围": f"{SCOPE_CLOSED}+{SCOPE_OPEN}",
            "状态": LOAN_ACCEPTED,
            "改派记录": [],
            "片段发放记录": [],
        },
        {
            "借阅号": "LOAN-2026-002",
            "课程ID": 2,
            "课程名称": "青瓷烧制技艺第3期（二班）",
            "课次": "2026-B-01",
            "班级": "青瓷二班",
            "授权教员": "赵启明",
            "原授权教员": "赵启明",
            "获授权教员": ["赵启明"],
            "技艺ID": 1,
            "可播放片段": ["CLIP-0001-B"],
            "许可范围": SCOPE_OPEN,
            "状态": LOAN_ACCEPTED,
            "改派记录": [],
            "片段发放记录": [],
        },
        {
            "借阅号": "LOAN-2025-009",
            "课程ID": 1,
            "课程名称": "青瓷烧制技艺第2期",
            "课次": "2025-A-08",
            "班级": "青瓷一班",
            "授权教员": "王守艺",
            "原授权教员": "王守艺",
            "获授权教员": ["王守艺", "李承礼"],
            "技艺ID": 1,
            "可播放片段": ["CLIP-0001-A", "CLIP-0001-B"],
            "许可范围": f"{SCOPE_CLOSED}+{SCOPE_OPEN}",
            "状态": LOAN_ENDED,
            "改派记录": [],
            "片段发放记录": [],
        },
    ]
    return {row["借阅号"]: row for row in rows}


def _seed_receipts() -> dict[str, dict[str, Any]]:
    receipt = {
        "回执号": "RCPT-2025-018",
        "借阅号": "LOAN-2025-009",
        "课程ID": 1,
        "课程名称": "青瓷烧制技艺第2期",
        "课次": "2025-A-08",
        "片段编号": "CLIP-0001-A",
        "片段说明": "口述：釉料配比心诀（禁公开）",
        "实际媒体": "media://digitization/1/oral-formula-master.mp4",
        "播放教员": "王守艺",
        "班级": "青瓷一班",
        "播放方式": "现场",
        "播放时间": "2025-11-12T09:15:00+08:00",
        "序号": 1,
        "许可快照": {
            "借阅号": "LOAN-2025-009",
            "课程名称": "青瓷烧制技艺第2期",
            "课次": "2025-A-08",
            "班级": "青瓷一班",
            "授权教员": "王守艺",
            "技艺ID": 1,
            "允许片段": ["CLIP-0001-A", "CLIP-0001-B"],
            "许可范围": f"{SCOPE_CLOSED}+{SCOPE_OPEN}",
            "片段播放范围": SCOPE_CLOSED,
            "播放方式": "现场",
        },
    }
    public_receipt = deepcopy(receipt)
    public_receipt.update({
        "回执号": "RCPT-2025-019",
        "片段编号": "CLIP-0001-B",
        "片段说明": "工序解说：练泥与拉坯",
        "实际媒体": "media://digitization/1/process-throwing.mp4",
        "播放方式": "现场",
        "播放时间": "2025-11-12T10:05:00+08:00",
        "序号": 2,
    })
    public_receipt["许可快照"] = deepcopy(receipt["许可快照"])
    public_receipt["许可快照"].update({
        "片段播放范围": SCOPE_OPEN,
        "播放方式": "现场",
    })
    return {row["回执号"]: row for row in (receipt, public_receipt)}


class ClipStore:
    """片段、借阅凭证和播放回执的进程内存储。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.clips: dict[str, dict[str, Any]] = _seed_clips()
        self.loans: dict[str, dict[str, Any]] = _seed_loans()
        self.receipts: dict[str, dict[str, Any]] = _seed_receipts()
        self._receipt_seq = 20
        self._loan_seq = 100

    # ── 片段 ──
    def clip(self, clip_no: str) -> dict[str, Any] | None:
        row = self.clips.get(clip_no)
        return deepcopy(row) if row else None

    def clip_ref(self, clip_no: str) -> dict[str, Any] | None:
        return self.clips.get(clip_no)

    def clips_of(self, *, digitization_id: int | None = None,
                 skill_card_id: int | None = None) -> list[dict[str, Any]]:
        rows = list(self.clips.values())
        if digitization_id is not None:
            rows = [row for row in rows if int(row.get("所属资源ID", 0)) == digitization_id]
        if skill_card_id is not None:
            rows = [row for row in rows if int(row.get("技艺ID", 0)) == skill_card_id]
        return [deepcopy(row) for row in rows]

    def add_clip(self, row: dict[str, Any]) -> None:
        self.clips[row["片段编号"]] = row

    # ── 借阅凭证 ──
    def loan(self, loan_no: str) -> dict[str, Any] | None:
        row = self.loans.get(loan_no)
        return deepcopy(row) if row else None

    def loan_ref(self, loan_no: str) -> dict[str, Any] | None:
        return self.loans.get(loan_no)

    def all_loans(self) -> list[dict[str, Any]]:
        return [deepcopy(row) for row in self.loans.values()]

    def next_loan_no(self) -> str:
        self._loan_seq += 1
        year = datetime.now(CHINA_TZ).year
        return f"LOAN-{year}-{self._loan_seq:03d}"

    # ── 播放回执 ──
    def receipt(self, receipt_no: str) -> dict[str, Any] | None:
        row = self.receipts.get(receipt_no)
        return deepcopy(row) if row else None

    def all_receipts(self) -> list[dict[str, Any]]:
        rows = sorted(self.receipts.values(), key=lambda row: int(row.get("序号", 0)))
        return [deepcopy(row) for row in rows]

    def add_receipt(self, row: dict[str, Any]) -> dict[str, Any]:
        self.receipts[row["回执号"]] = deepcopy(row)
        return deepcopy(row)

    def next_receipt_no(self) -> tuple[str, int]:
        self._receipt_seq += 1
        year = datetime.now(CHINA_TZ).year
        return f"RCPT-{year}-{self._receipt_seq:03d}", self._receipt_seq


clip_store = ClipStore()
