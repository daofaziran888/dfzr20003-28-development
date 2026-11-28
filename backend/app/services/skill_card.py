"""技艺图谱：把技艺口述的限阅范围落到具体课程。

技艺卡片本身只描述工艺流程；当某次课程要用到采集片段时，由教学片段借阅凭证
确定“这一次、这个班、这些人能播哪些段落”。本模块负责按凭证发放，并保证
公开教材只拿到可公开的工序解说。
"""
from __future__ import annotations

from typing import Any

from app.clip_store import clip_store
from app.services import clip_loan
from app.services.base import BaseModuleService
from app.store import store


class SkillCardService(BaseModuleService):
    MODULE = "skill_card"
    ENTITY = "技艺卡片"
    OPERATION_TERM = "录入技艺"
    LIST_FIELDS = ["技艺名称", "工艺流程", "核心原料", "传承年限", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["技艺名称", "工艺流程", "核心原料"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"录入技艺": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []

    def issue_segments(self, loan_no: str) -> dict[str, Any]:
        """按教学片段借阅凭证向具体课程发放可播放段落。"""
        return clip_loan.issue_segments(loan_no)

    def issued_segments(self, skill_card_id: int) -> list[dict[str, Any]]:
        """列出属于该技艺、且已被某份借阅凭证发放过的片段。"""
        rows: list[dict[str, Any]] = []
        for loan in clip_store.all_loans():
            if int(loan.get("技艺ID") or 0) != int(skill_card_id):
                continue
            for clip_no in loan.get("可播放片段", []):
                clip = clip_store.clip(clip_no)
                if clip is None:
                    continue
                rows.append({
                    "借阅号": loan.get("借阅号"),
                    "课程名称": loan.get("课程名称"),
                    "班级": loan.get("班级"),
                    "凭证状态": loan.get("状态"),
                    **clip,
                })
        return rows

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        entry = super().get_entry(entry_id)
        if entry is None:
            return None
        enriched = dict(entry)
        enriched["已发放片段"] = self.issued_segments(entry_id)
        return enriched

    def domain_snapshot(self) -> dict[str, Any]:
        snapshot = super().domain_snapshot()
        rows = store.rows(self.MODULE)
        snapshot["issued"] = {
            int(row["id"]): len(self.issued_segments(int(row["id"])))
            for row in rows
        }
        return snapshot
