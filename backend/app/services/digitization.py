"""数字化采集：设备与规格入库之外，还要把口述录音按播放范围拆成片段。

片段本身归本模块管理（谁采的、什么设备、哪段能公开），但“借给哪个班、
哪次课能播”属于片段借阅权限，交给 ``clip_loan`` 领域服务。
"""
from __future__ import annotations

from typing import Any

from app.clip_store import clip_store
from app.services.base import BaseModuleService
from app.store import store


class DigitizationService(BaseModuleService):
    MODULE = "digitization"
    ENTITY = "数字资源"
    OPERATION_TERM = "入库资源"
    LIST_FIELDS = ["资源类型", "采集设备", "分辨率规格", "存储路径", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["资源类型", "采集设备", "分辨率规格"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"入库资源": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = []

    def clips(self, entry_id: int) -> list[dict[str, Any]]:
        """返回该数字资源拆分出的口述/工序片段及其播放范围。"""
        return clip_store.clips_of(digitization_id=entry_id)

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        entry = super().get_entry(entry_id)
        if entry is None:
            return None
        enriched = dict(entry)
        enriched["片段清单"] = self.clips(entry_id)
        enriched["片段汇总"] = self.clip_summary(entry_id)
        return enriched

    def clip_summary(self, entry_id: int) -> dict[str, Any]:
        rows = self.clips(entry_id)
        return {
            "片段数": len(rows),
            "限阅片段": [row["片段编号"] for row in rows if row.get("播放范围") == "本班现场"],
            "公开片段": [row["片段编号"] for row in rows if row.get("播放范围") == "公开"],
        }

    def domain_snapshot(self) -> dict[str, Any]:
        snapshot = super().domain_snapshot()
        snapshot["clips"] = {
            int(row["id"]): self.clip_summary(int(row["id"]))
            for row in store.rows(self.MODULE)
        }
        return snapshot
