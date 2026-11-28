"""片段借阅权限接口：片段目录、借阅凭证、技艺图谱发放、播放回执与教材隔离。

固定前缀 ``/api/clips`` 必须在通用资源路由 ``/api/{module}`` 之前注册，
否则 ``clips`` 会被当成业务模块、``loans`` 会被当成 entry_id。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import clip_loan

router = APIRouter(prefix="/api/clips", tags=["片段借阅权限"])


class ClipPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class LoanPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class ReassignPayload(BaseModel):
    new_teacher: str
    reason: str = ""
    operator: str = "资料员"
    scopes: list[str] | None = None


class PlayPayload(BaseModel):
    teacher: str
    class_name: str
    clip_no: str
    mode: str = clip_loan.MODE_LIVE


class PlayRequestPayload(BaseModel):
    teacher: str
    class_name: str
    clip_no: str
    mode: str = clip_loan.MODE_LIVE


class ApplicantPayload(BaseModel):
    teacher: str
    class_name: str
    clip_no: str
    mode: str = clip_loan.MODE_LIVE


class BatchPlayPayload(BaseModel):
    applicants: list[ApplicantPayload]


class ConcurrentPayload(BaseModel):
    new_teacher: str
    reason: str = "资料员更正"
    operator: str = "资料员"
    applicants: list[ApplicantPayload]


class ReviewPayload(BaseModel):
    class_name: str
    teacher: str = ""


def _unwrap(result: dict[str, Any]) -> dict[str, Any]:
    if not result.get("ok"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": result.get("code", "CLIP_LOAN_REJECTED"),
                "message": result.get("message", "片段借阅请求被拒绝"),
                "extra": {
                    key: value for key, value in result.items()
                    if key not in {"ok", "message", "code"}
                },
            },
        )
    return result


# ── 片段目录 ──

@router.get("")
def list_clips(digitization_id: int | None = None,
               skill_card_id: int | None = None) -> dict[str, Any]:
    return _unwrap(clip_loan.list_clips(digitization_id, skill_card_id))


@router.post("")
def register_clip(payload: ClipPayload) -> dict[str, Any]:
    return _unwrap(clip_loan.register_clip(payload.values))


# ── 播放回执（固定路径，先于 /loans/{loan_no} 注册）──

@router.get("/receipts")
def list_receipts(loan_no: str | None = None, course_id: int | None = None,
                  class_name: str | None = None) -> dict[str, Any]:
    return clip_loan.list_receipts(loan_no, course_id, class_name)


@router.get("/receipts/{receipt_no}")
def get_receipt(receipt_no: str) -> dict[str, Any]:
    return _unwrap(clip_loan.get_receipt(receipt_no))


# ── 借阅凭证 ──

@router.get("/loans")
def list_loans(status: str | None = None, class_name: str | None = None,
               course_id: int | None = None) -> dict[str, Any]:
    return clip_loan.list_loans(status, class_name, course_id)


@router.post("/loans")
def create_loan(payload: LoanPayload) -> dict[str, Any]:
    return _unwrap(clip_loan.create_loan(payload.values))


@router.get("/loans/{loan_no}")
def get_loan(loan_no: str) -> dict[str, Any]:
    return _unwrap(clip_loan.get_loan(loan_no))


@router.post("/loans/{loan_no}/accept")
def accept_loan(loan_no: str, operator: str = "教务") -> dict[str, Any]:
    return _unwrap(clip_loan.accept_loan(loan_no, operator))


@router.post("/loans/{loan_no}/end")
def end_loan(loan_no: str) -> dict[str, Any]:
    return _unwrap(clip_loan.end_loan(loan_no))


@router.post("/loans/{loan_no}/issue")
def issue_segments(loan_no: str) -> dict[str, Any]:
    """技艺图谱按借阅凭证发放本课程可播放的段落。"""
    return _unwrap(clip_loan.issue_segments(loan_no))


@router.post("/loans/{loan_no}/reassign")
def reassign_teacher(loan_no: str, payload: ReassignPayload) -> dict[str, Any]:
    """资料员更正：限阅片段本次改由另一名获授权教员主持。"""
    return _unwrap(clip_loan.reassign_teacher(
        loan_no, payload.new_teacher, payload.reason, payload.operator, payload.scopes))


# ── 播放 ──

@router.post("/loans/{loan_no}/requests")
def create_play_request(loan_no: str, payload: PlayRequestPayload) -> dict[str, Any]:
    """教员提交播放申请，设备尚未开始播放。"""
    return _unwrap(clip_loan.create_play_request(
        loan_no, teacher=payload.teacher, class_name=payload.class_name,
        clip_no=payload.clip_no, mode=payload.mode))


@router.post("/loans/{loan_no}/requests/{request_no}/start")
def start_play_request(loan_no: str, request_no: str) -> dict[str, Any]:
    """设备开始播放：按当下的许可复核并登记回执。"""
    return _unwrap(clip_loan.start_play_request(loan_no, request_no))


@router.post("/loans/{loan_no}/play")
def play(loan_no: str, payload: PlayPayload) -> dict[str, Any]:
    return _unwrap(clip_loan.play(
        loan_no, teacher=payload.teacher, class_name=payload.class_name,
        clip_no=payload.clip_no, mode=payload.mode))


@router.post("/loans/{loan_no}/play-batch")
def play_same_material(loan_no: str, payload: BatchPlayPayload) -> dict[str, Any]:
    """原教员、新教员、外班同时申请同一课材料时，按到达顺序逐个裁决。"""
    return _unwrap(clip_loan.play_same_material(
        loan_no, [item.model_dump() for item in payload.applicants]))


@router.post("/loans/{loan_no}/concurrent")
def concurrent_reassign_and_play(loan_no: str, payload: ConcurrentPayload) -> dict[str, Any]:
    """教师改派请求与播放申请同时到达：改派先落账，越权申请明确拒绝。"""
    return _unwrap(clip_loan.concurrent_reassign_and_play(
        loan_no,
        new_teacher=payload.new_teacher,
        applicants=[item.model_dump() for item in payload.applicants],
        reason=payload.reason,
        operator=payload.operator,
    ))


# ── 公开教材 / 限阅独立查阅 ──

@router.get("/loans/{loan_no}/public-textbook")
def public_textbook(loan_no: str) -> dict[str, Any]:
    return _unwrap(clip_loan.public_textbook(loan_no))


@router.post("/loans/{loan_no}/review")
def review_closed_clips(loan_no: str, payload: ReviewPayload) -> dict[str, Any]:
    return _unwrap(clip_loan.review_closed_clips(
        loan_no, payload.class_name, payload.teacher))


# ── 回执核对 ──

@router.get("/loans/{loan_no}/verification")
def verify_lesson_receipts(loan_no: str, clip_no: str | None = None) -> dict[str, Any]:
    """重新打开上一期课的回执，核对当时允许播放的片段。"""
    return _unwrap(clip_loan.verify_lesson_receipts(loan_no, clip_no))
