"""片段借阅权限：数字化采集的口述片段 → 技艺图谱发放 → 班级现场播放 → 回执核对。

业务边界
--------
* 数字化采集只负责把录音拆成带播放范围的片段：``本班现场`` 或 ``公开``。
* 技艺图谱按「教学片段借阅凭证」向具体课程发放可播放段落，不直接对外开放媒体。
* 教员只能用本班借阅凭证、以本班身份播放已发放片段；外班即使拿到借阅号也不放行。
* 每次实际投放都生成播放回执，回执里冻结当时的许可范围，改派或结课之后仍可核对。
* 公开版教材只收 ``公开`` 片段；``本班现场`` 片段只在原授权班次内独立查阅。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.clip_store import (
    LOAN_ACCEPTED,
    LOAN_ENDED,
    LOAN_PENDING,
    PLAY_SCOPES,
    SCOPE_CLOSED,
    SCOPE_OPEN,
    clip_store,
    now_text,
)
from app.store import store

MODE_LIVE = "现场"
MODE_TEXTBOOK = "公开教材"
PLAY_MODES = (MODE_LIVE, MODE_TEXTBOOK)


def _fail(message: str, code: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "message": message, "code": code, **extra}


def _ok(message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": True, "message": message, **extra}


def _same_class(left: str | None, right: str | None) -> bool:
    return str(left or "").strip().casefold() == str(right or "").strip().casefold()


def _clip_refs(clip_nos: list[str]) -> list[dict[str, Any]]:
    rows = []
    for clip_no in clip_nos:
        row = clip_store.clip_ref(clip_no)
        if row is not None:
            rows.append(deepcopy(row))
    return rows


# ── 片段目录 ─────────────────────────────────────────────────────

def list_clips(digitization_id: int | None = None,
               skill_card_id: int | None = None) -> dict[str, Any]:
    """列出数字资源拆分出的片段，可按资源或技艺筛选。"""
    if digitization_id is not None and store.find("digitization", digitization_id) is None:
        return _fail(f"数字资源 {digitization_id} 不存在", "RESOURCE_NOT_FOUND")
    if skill_card_id is not None and store.find("skill_card", skill_card_id) is None:
        return _fail(f"技艺卡片 {skill_card_id} 不存在", "SKILL_NOT_FOUND")
    rows = clip_store.clips_of(
        digitization_id=digitization_id, skill_card_id=skill_card_id)
    return _ok(f"共 {len(rows)} 个片段", clips=rows, total=len(rows))


def register_clip(values: dict[str, Any]) -> dict[str, Any]:
    """登记一个片段及其播放范围；片段必须挂在已存在的数字资源和技艺上。"""
    digitization_id = int(values.get("所属资源ID") or 0)
    skill_card_id = int(values.get("技艺ID") or 0)
    resource = store.find("digitization", digitization_id)
    card = store.find("skill_card", skill_card_id)
    if resource is None:
        return _fail(f"数字资源 {digitization_id} 不存在", "RESOURCE_NOT_FOUND")
    if card is None:
        return _fail(f"技艺卡片 {skill_card_id} 不存在", "SKILL_NOT_FOUND")
    scope = str(values.get("播放范围") or "")
    if scope not in PLAY_SCOPES:
        return _fail(f"播放范围只能是「{SCOPE_CLOSED}」或「{SCOPE_OPEN}」", "INVALID_SCOPE")
    clip_no = str(values.get("片段编号") or "").strip()
    if not clip_no:
        return _fail("片段编号不能为空", "MISSING_CLIP_NO")
    if clip_store.clip_ref(clip_no) is not None:
        return _fail(f"片段 {clip_no} 已存在", "CLIP_EXISTS")
    if not str(values.get("内容说明") or "").strip():
        return _fail("内容说明不能为空", "MISSING_CONTENT")
    row = {
        "片段编号": clip_no,
        "所属资源ID": digitization_id,
        "资源登记编号": resource.get("登记编号", ""),
        "技艺ID": skill_card_id,
        "技艺名称": card.get("技艺名称", ""),
        "内容说明": str(values.get("内容说明")).strip(),
        "播放范围": scope,
        "媒体路径": str(values.get("媒体路径") or f"media://digitization/{digitization_id}/{clip_no}.mp4"),
        "时长": str(values.get("时长") or ""),
        "状态": "已入库",
    }
    clip_store.add_clip(row)
    return _ok(f"片段 {clip_no} 已登记为「{scope}」", clip=deepcopy(row))


# ── 教学片段借阅凭证 ─────────────────────────────────────────────

def list_loans(status: str | None = None, class_name: str | None = None,
               course_id: int | None = None) -> dict[str, Any]:
    rows = clip_store.all_loans()
    if status:
        rows = [row for row in rows if row.get("状态") == status]
    if class_name:
        rows = [row for row in rows if _same_class(row.get("班级"), class_name)]
    if course_id is not None:
        rows = [row for row in rows if int(row.get("课程ID") or 0) == course_id]
    return _ok(f"共 {len(rows)} 份教学片段借阅凭证", loans=rows, total=len(rows))


def _loan_view(loan: dict[str, Any]) -> dict[str, Any]:
    view = deepcopy(loan)
    view["片段清单"] = _clip_refs(loan.get("可播放片段", []))
    view["待播放申请"] = list(loan.get("待播放申请", []))
    return view


def get_loan(loan_no: str) -> dict[str, Any]:
    loan = clip_store.loan(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    return _ok(f"借阅凭证 {loan_no}", loan=_loan_view(loan))


def create_loan(values: dict[str, Any]) -> dict[str, Any]:
    """新建教学片段借阅凭证。默认待受理，受理后才由技艺图谱发放片段。"""
    class_name = str(values.get("班级") or "").strip()
    teacher = str(values.get("授权教员") or "").strip()
    course_name = str(values.get("课程名称") or "").strip()
    lesson = str(values.get("课次") or "").strip()
    skill_card_id = int(values.get("技艺ID") or values.get("技艺卡片ID") or 0)
    card = store.find("skill_card", skill_card_id)
    if not class_name:
        return _fail("班级不能为空", "MISSING_CLASS")
    if not teacher:
        return _fail("授权教员不能为空", "MISSING_TEACHER")
    if not course_name:
        return _fail("课程名称不能为空", "MISSING_COURSE")
    if not lesson:
        return _fail("课次不能为空", "MISSING_LESSON")
    if card is None:
        return _fail(f"技艺卡片 {skill_card_id} 不存在", "SKILL_NOT_FOUND")

    clip_nos = [str(item) for item in (values.get("可播放片段") or []) if str(item).strip()]
    if not clip_nos:
        clip_nos = [
            row["片段编号"] for row in clip_store.clips_of(skill_card_id=skill_card_id)
            if row.get("状态") == "已入库"
        ]
    for clip_no in clip_nos:
        clip = clip_store.clip_ref(clip_no)
        if clip is None:
            return _fail(f"片段 {clip_no} 不存在", "CLIP_NOT_FOUND")
        if int(clip.get("技艺ID") or 0) != skill_card_id:
            return _fail(
                f"片段 {clip_no} 不属于技艺 {card.get('技艺名称')}，不能写入该凭证",
                "CLIP_SKILL_MISMATCH",
            )

    authorized = [teacher]
    for name in values.get("获授权教员") or []:
        name = str(name).strip()
        if name and name not in authorized:
            authorized.append(name)
    scopes = {
        clip_store.clip_ref(no).get("播放范围", "") for no in clip_nos
    }
    license_scope = "+".join(
        scope for scope in (SCOPE_CLOSED, SCOPE_OPEN) if scope in scopes)
    code = clip_store.next_loan_no()
    loan = {
        "借阅号": code,
        "课程ID": int(values.get("课程ID") or 0),
        "课程名称": course_name,
        "课次": lesson,
        "班级": class_name,
        "授权教员": teacher,
        "当前限阅主持教员": teacher,
        "原授权教员": teacher,
        "获授权教员": authorized,
        "技艺ID": skill_card_id,
        "技艺名称": card.get("技艺名称", ""),
        "可播放片段": clip_nos,
        "许可范围": license_scope,
        "状态": LOAN_PENDING,
        "改派记录": [],
        "待播放申请": [],
        "片段发放记录": [],
    }
    clip_store.loans[code] = loan
    return _ok(f"教学片段借阅凭证 {code} 已提交，等待受理", loan=_loan_view(loan))


def accept_loan(loan_no: str, operator: str = "教务") -> dict[str, Any]:
    """受理借阅凭证；受理后技艺图谱才会发放片段。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    if loan.get("状态") == LOAN_ENDED:
        return _fail(f"借阅凭证 {loan_no} 已结束，不能重新受理", "LOAN_ENDED")
    if loan.get("状态") == LOAN_ACCEPTED:
        return _ok(f"借阅凭证 {loan_no} 已处于受理状态", loan=_loan_view(loan))
    loan["状态"] = LOAN_ACCEPTED
    loan["受理时间"] = now_text()
    loan["受理人"] = operator
    return _ok(f"借阅凭证 {loan_no} 已受理，技艺图谱可发放片段", loan=_loan_view(loan))


def end_loan(loan_no: str) -> dict[str, Any]:
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    if loan.get("状态") != LOAN_ACCEPTED:
        return _fail(f"借阅凭证 {loan_no} 当前状态为「{loan.get('状态')}」，不能结课", "LOAN_NOT_ACCEPTED")
    loan["状态"] = LOAN_ENDED
    loan["结束时间"] = now_text()
    for request in loan.get("待播放申请", []):
        if request.get("状态") == "待播放":
            request["状态"] = "已作废"
            request["拒绝原因"] = "课程已结束"
    return _ok(f"借阅凭证 {loan_no} 已结束，历史回执保留可供核对", loan=_loan_view(loan))


# ── 技艺图谱发放片段 ─────────────────────────────────────────────

def issue_segments(loan_no: str) -> dict[str, Any]:
    """技艺图谱按借阅凭证发放本课程可播放的段落。

    只发放凭证里列明、并且确实属于该技艺、已入库的片段；
    待受理的凭证不发放，已结束的凭证只返回历史发放清单。
    """
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    if loan.get("状态") == LOAN_PENDING:
        return _fail(
            f"借阅凭证 {loan_no} 尚未受理，技艺图谱不发放片段",
            "LOAN_NOT_ACCEPTED",
        )

    issued: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for clip_no in loan.get("可播放片段", []):
        clip = clip_store.clip_ref(clip_no)
        if clip is None:
            skipped.append({"片段编号": clip_no, "原因": "片段不存在"})
            continue
        if int(clip.get("技艺ID") or 0) != int(loan.get("技艺ID") or 0):
            skipped.append({"片段编号": clip_no, "原因": "片段不属于本课程技艺"})
            continue
        if clip.get("状态") != "已入库":
            skipped.append({"片段编号": clip_no, "原因": f"片段状态为{clip.get('状态')}"})
            continue
        issued.append(deepcopy(clip))

    if loan.get("状态") == LOAN_ACCEPTED:
        loan["片段发放记录"] = [
            {
                "发放时间": now_text(),
                "借阅号": loan_no,
                "片段编号": [row["片段编号"] for row in issued],
            }
        ]
    return _ok(
        f"技艺图谱已按借阅凭证 {loan_no} 向「{loan.get('班级')}」发放 {len(issued)} 个片段",
        loan_no=loan_no,
        course_name=loan.get("课程名称"),
        lesson=loan.get("课次"),
        class_name=loan.get("班级"),
        segments=issued,
        items=issued,
        skipped=skipped,
        read_only=loan.get("状态") == LOAN_ENDED,
    )


# ── 教员改派 ─────────────────────────────────────────────────────

def reassign_teacher(loan_no: str, new_teacher: str, reason: str = "",
                     operator: str = "资料员",
                     scopes: list[str] | None = None) -> dict[str, Any]:
    """资料员更正：把限阅片段的本次主持教员改为另一名获授权教员。

    改派只影响 ``本班现场`` 片段的当前主持教员；原教员仍保留在获授权名单中，
    可以继续播放公开片段。改派会作废原教员尚未开始的限阅片段播放申请。
    """
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    if loan.get("状态") == LOAN_PENDING:
        return _fail(f"借阅凭证 {loan_no} 尚未受理，不能改派", "LOAN_NOT_ACCEPTED")
    if loan.get("状态") == LOAN_ENDED:
        return _fail(f"借阅凭证 {loan_no} 已结束，不能再改派", "LOAN_ENDED")
    new_teacher = str(new_teacher or "").strip()
    if not new_teacher:
        return _fail("新教员不能为空", "MISSING_TEACHER")
    if new_teacher not in loan.get("获授权教员", []):
        return _fail(
            f"改派被拒绝：{new_teacher} 不在本班获授权教员名单内",
            "TEACHER_NOT_AUTHORIZED",
            authorized_teachers=deepcopy(loan.get("获授权教员", [])),
        )

    requested_scopes = scopes or [SCOPE_CLOSED]
    invalid = [scope for scope in requested_scopes if scope not in PLAY_SCOPES]
    if invalid:
        return _fail(f"未知播放范围：{'、'.join(invalid)}", "INVALID_SCOPE")

    previous = loan.get("当前限阅主持教员") or loan.get("授权教员")
    if previous == new_teacher:
        return _ok(f"借阅凭证 {loan_no} 当前限阅主持教员已是 {new_teacher}", loan=_loan_view(loan))

    voided: list[str] = []
    if SCOPE_CLOSED in requested_scopes:
        for request in loan.get("待播放申请", []):
            if request.get("状态") != "待播放":
                continue
            clip = clip_store.clip_ref(request.get("片段编号", ""))
            if clip and clip.get("播放范围") == SCOPE_CLOSED and request.get("教员") == previous:
                request["状态"] = "已作废"
                request["拒绝原因"] = f"限阅片段已改由 {new_teacher} 主持"
                request["处理时间"] = now_text()
                voided.append(request.get("申请号", ""))

    if SCOPE_CLOSED in requested_scopes:
        loan["当前限阅主持教员"] = new_teacher
        loan["授权教员"] = new_teacher
    loan.setdefault("改派记录", []).append({
        "改派时间": now_text(),
        "原教员": previous,
        "新教员": new_teacher,
        "范围": requested_scopes,
        "事由": reason or "资料员更正",
        "经办人": operator,
        "作废申请": voided,
    })
    return _ok(
        f"借阅凭证 {loan_no} 的限阅片段已改由 {new_teacher} 主持；原教员仍可播放公开片段",
        loan=_loan_view(loan),
        voided_requests=voided,
    )


# ── 播放申请与播放回执 ───────────────────────────────────────────

def _check_play(loan: dict[str, Any], *, teacher: str, class_name: str,
                clip_no: str, mode: str) -> dict[str, Any]:
    """播放前统一校验：凭证状态、班级、教员、片段发放范围与播放方式。"""
    if loan.get("状态") == LOAN_PENDING:
        return _fail(f"借阅凭证 {loan.get('借阅号')} 尚未受理，不能播放", "LOAN_NOT_ACCEPTED")
    if loan.get("状态") == LOAN_ENDED:
        return _fail(
            f"借阅凭证 {loan.get('借阅号')} 已结课，只能查阅当时的播放回执",
            "LOAN_ENDED",
        )
    if not _same_class(class_name, loan.get("班级")):
        return _fail(
            f"播放被拒绝：{class_name or '未知班级'} 不是本借阅凭证的授权班级「{loan.get('班级')}」，"
            "外班持原借阅号也不能越权播放",
            "OUT_OF_CLASS",
            authorized_class=loan.get("班级"),
        )
    teacher = str(teacher or "").strip()
    if teacher not in loan.get("获授权教员", []):
        return _fail(
            f"播放被拒绝：{teacher or '未知教员'} 不在本班获授权教员名单内",
            "TEACHER_NOT_AUTHORIZED",
            authorized_teachers=deepcopy(loan.get("获授权教员", [])),
        )
    if mode not in PLAY_MODES:
        return _fail(f"播放方式只能是「{MODE_LIVE}」或「{MODE_TEXTBOOK}」", "INVALID_MODE")
    clip = clip_store.clip_ref(clip_no)
    if clip is None:
        return _fail(f"片段 {clip_no} 不存在", "CLIP_NOT_FOUND")
    if clip_no not in loan.get("可播放片段", []):
        return _fail(
            f"播放被拒绝：片段 {clip_no} 未由技艺图谱发放给借阅凭证 {loan.get('借阅号')}",
            "CLIP_NOT_ISSUED",
        )
    if int(clip.get("技艺ID") or 0) != int(loan.get("技艺ID") or 0):
        return _fail(f"片段 {clip_no} 不属于本课程技艺", "CLIP_SKILL_MISMATCH")

    scope = clip.get("播放范围")
    if scope == SCOPE_CLOSED:
        if mode == MODE_TEXTBOOK:
            return _fail(
                f"播放被拒绝：片段 {clip_no} 是口述禁公开内容，不能进入公开版教材",
                "CLOSED_IN_PUBLIC_TEXTBOOK",
            )
        current_host = loan.get("当前限阅主持教员") or loan.get("授权教员")
        if teacher != current_host:
            return _fail(
                f"播放被拒绝：限阅片段 {clip_no} 本次由 {current_host} 主持，"
                f"{teacher} 不能播放",
                "CLOSED_HOST_MISMATCH",
                current_host=current_host,
            )
    return _ok("播放校验通过", clip=deepcopy(clip), scope=scope)


def _snapshot(loan: dict[str, Any], clip: dict[str, Any], *,
              teacher: str, class_name: str, mode: str) -> dict[str, Any]:
    return {
        "借阅号": loan.get("借阅号"),
        "课程名称": loan.get("课程名称"),
        "课次": loan.get("课次"),
        "班级": loan.get("班级"),
        "授权教员": loan.get("当前限阅主持教员") or loan.get("授权教员"),
        "原授权教员": loan.get("原授权教员"),
        "获授权教员": deepcopy(loan.get("获授权教员", [])),
        "技艺ID": loan.get("技艺ID"),
        "允许片段": deepcopy(loan.get("可播放片段", [])),
        "许可范围": loan.get("许可范围"),
        "片段播放范围": clip.get("播放范围"),
        "播放方式": mode,
        "播放班级": class_name,
        "播放教员": teacher,
    }


def _new_request_no(loan: dict[str, Any]) -> str:
    seq = len(loan.get("待播放申请", [])) + 1
    return f"REQ-{loan.get('借阅号', '')}-{seq:02d}"


def create_play_request(loan_no: str, *, teacher: str, class_name: str,
                        clip_no: str, mode: str = MODE_LIVE) -> dict[str, Any]:
    """提交播放申请（设备尚未开始播放）。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    check = _check_play(loan, teacher=teacher, class_name=class_name,
                        clip_no=clip_no, mode=mode)
    if not check["ok"]:
        return check
    request = {
        "申请号": _new_request_no(loan),
        "借阅号": loan_no,
        "片段编号": clip_no,
        "教员": str(teacher).strip(),
        "班级": class_name,
        "播放方式": mode,
        "状态": "待播放",
        "提交时间": now_text(),
        "设备状态": "未开始播放",
        "拒绝原因": "",
    }
    loan.setdefault("待播放申请", []).append(request)
    return _ok(f"播放申请 {request['申请号']} 已受理，等待设备开始播放",
               request=deepcopy(request))


def start_play_request(loan_no: str, request_no: str) -> dict[str, Any]:
    """设备开始播放：再次校验当下的许可，通过后登记播放回执。

    如果申请提交后发生改派，原教员的限阅申请已作废，这里会明确拒绝，不会补发回执。
    """
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    request = next(
        (row for row in loan.get("待播放申请", []) if row.get("申请号") == request_no),
        None,
    )
    if request is None:
        return _fail(f"播放申请 {request_no} 不存在", "REQUEST_NOT_FOUND")
    if request.get("状态") == "已作废":
        return _fail(
            f"播放被拒绝：申请 {request_no} 已作废，{request.get('拒绝原因', '许可已变化')}",
            "REQUEST_VOIDED",
            request=deepcopy(request),
        )
    if request.get("状态") != "待播放":
        return _fail(f"播放申请 {request_no} 当前状态为「{request.get('状态')}」", "REQUEST_NOT_PENDING")

    check = _check_play(
        loan, teacher=request.get("教员", ""), class_name=request.get("班级", ""),
        clip_no=request.get("片段编号", ""), mode=request.get("播放方式", MODE_LIVE),
    )
    if not check["ok"]:
        request["状态"] = "已拒绝"
        request["拒绝原因"] = check["message"]
        request["处理时间"] = now_text()
        return check
    result = _write_receipt(
        loan, check["clip"], teacher=request.get("教员", ""),
        class_name=request.get("班级", ""), mode=request.get("播放方式", MODE_LIVE),
    )
    request["状态"] = "已播放"
    request["回执号"] = result.get("receipt", {}).get("回执号")
    request["处理时间"] = now_text()
    return result


def play(loan_no: str, *, teacher: str, class_name: str,
         clip_no: str, mode: str = MODE_LIVE) -> dict[str, Any]:
    """一次完成校验与投放；设备已开始播放时直接返回播放回执。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    check = _check_play(loan, teacher=teacher, class_name=class_name,
                        clip_no=clip_no, mode=mode)
    if not check["ok"]:
        return check
    return _write_receipt(
        loan, check["clip"], teacher=teacher, class_name=class_name, mode=mode)


def _write_receipt(loan: dict[str, Any], clip: dict[str, Any], *,
                   teacher: str, class_name: str, mode: str) -> dict[str, Any]:
    receipt_no, sequence = clip_store.next_receipt_no()
    receipt = {
        "回执号": receipt_no,
        "借阅号": loan.get("借阅号"),
        "课程ID": loan.get("课程ID"),
        "课程名称": loan.get("课程名称"),
        "课次": loan.get("课次"),
        "片段编号": clip.get("片段编号"),
        "片段说明": clip.get("内容说明"),
        "实际媒体": clip.get("媒体路径"),
        "播放教员": teacher,
        "班级": class_name,
        "播放方式": mode,
        "播放时间": now_text(),
        "序号": sequence,
        "许可快照": _snapshot(
            loan, clip, teacher=teacher, class_name=class_name, mode=mode),
    }
    clip_store.add_receipt(receipt)
    return _ok(
        f"片段 {clip.get('片段编号')} 已投放，播放回执 {receipt_no} 已登记",
        receipt=deepcopy(receipt),
    )


# ── 回执核对 ─────────────────────────────────────────────────────

def list_receipts(loan_no: str | None = None,
                  course_id: int | None = None,
                  class_name: str | None = None) -> dict[str, Any]:
    rows = clip_store.all_receipts()
    if loan_no:
        rows = [row for row in rows if row.get("借阅号") == loan_no]
    if course_id is not None:
        rows = [row for row in rows if int(row.get("课程ID") or 0) == course_id]
    if class_name:
        rows = [row for row in rows if _same_class(row.get("班级"), class_name)]
    return _ok(f"共 {len(rows)} 条播放回执", receipts=rows, items=rows, total=len(rows))


def get_receipt(receipt_no: str) -> dict[str, Any]:
    """重新打开回执：返回当时冻结的片段号和许可范围，不受后续改派影响。"""
    receipt = clip_store.receipt(receipt_no)
    if receipt is None:
        return _fail(f"播放回执 {receipt_no} 不存在", "RECEIPT_NOT_FOUND")
    snapshot = receipt.get("许可快照", {})
    return _ok(
        f"回执 {receipt_no}：片段 {receipt.get('片段编号')}，"
        f"当时许可范围为「{snapshot.get('许可范围')}」",
        receipt=receipt,
        verification={
            "片段编号": receipt.get("片段编号"),
            "实际媒体": receipt.get("实际媒体"),
            "当时允许片段": snapshot.get("允许片段"),
            "当时许可范围": snapshot.get("许可范围"),
            "片段播放范围": snapshot.get("片段播放范围"),
            "播放教员": receipt.get("播放教员"),
            "播放班级": receipt.get("班级"),
            "播放方式": receipt.get("播放方式"),
        },
    )


def verify_lesson_receipts(loan_no: str, clip_no: str | None = None) -> dict[str, Any]:
    """按课次核对已使用的封闭课堂播放记录：片段号与当时许可范围。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    rows = [
        row for row in clip_store.all_receipts()
        if row.get("借阅号") == loan_no
        and (clip_no is None or row.get("片段编号") == clip_no)
    ]
    checks = [
        {
            "回执号": row.get("回执号"),
            "片段编号": row.get("片段编号"),
            "实际媒体": row.get("实际媒体"),
            "当时的许可范围": row.get("许可快照", {}).get("许可范围"),
            "当时允许片段": row.get("许可快照", {}).get("允许片段"),
            "片段播放范围": row.get("许可快照", {}).get("片段播放范围"),
            "播放教员": row.get("播放教员"),
            "在许可白名单内": row.get("片段编号") in row.get("许可快照", {}).get("允许片段", []),
        }
        for row in rows
    ]
    return _ok(
        f"借阅凭证 {loan_no} 共核对到 {len(rows)} 条播放记录",
        loan_no=loan_no,
        lesson=loan.get("课次"),
        receipts=rows,
        checks=checks,
        all_closed=all(
            check["片段播放范围"] == SCOPE_CLOSED for check in checks
        ) if checks else True,
    )


# ── 公开教材 / 独立查阅 ─────────────────────────────────────────

def public_textbook(loan_no: str) -> dict[str, Any]:
    """生成公开版教材的片段清单：只含公开片段，限阅片段明确剔除。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    published: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for clip_no in loan.get("可播放片段", []):
        clip = clip_store.clip_ref(clip_no)
        if clip is None:
            continue
        if clip.get("播放范围") == SCOPE_OPEN:
            published.append(deepcopy(clip))
        else:
            excluded.append({
                "片段编号": clip_no,
                "内容说明": clip.get("内容说明"),
                "原因": "口述禁公开，公开教材不含限阅段",
            })
    return _ok(
        f"公开版教材包含 {len(published)} 个公开片段，已剔除 {len(excluded)} 个限阅片段",
        loan_no=loan_no,
        course_name=loan.get("课程名称"),
        lesson=loan.get("课次"),
        published=published,
        items=published,
        excluded=excluded,
        contains_closed=any(
            row.get("播放范围") == SCOPE_CLOSED for row in published),
    )


def review_closed_clips(loan_no: str, class_name: str, teacher: str = "") -> dict[str, Any]:
    """限阅片段的独立查阅：只允许原授权班次，且只能查阅、不能外发。"""
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    if not _same_class(class_name, loan.get("班级")):
        return _fail(
            f"独立查阅被拒绝：限阅片段只供原授权班次「{loan.get('班级')}」查阅，"
            f"{class_name or '未知班级'} 无权查看",
            "OUT_OF_CLASS",
            authorized_class=loan.get("班级"),
        )
    if teacher and teacher not in loan.get("获授权教员", []):
        return _fail(
            f"独立查阅被拒绝：{teacher} 不在本班获授权教员名单内",
            "TEACHER_NOT_AUTHORIZED",
        )
    rows = [
        deepcopy(clip) for clip in _clip_refs(loan.get("可播放片段", []))
        if clip.get("播放范围") == SCOPE_CLOSED
    ]
    return _ok(
        f"原授权班次「{loan.get('班级')}」可独立查阅 {len(rows)} 个限阅片段",
        loan_no=loan_no,
        class_name=loan.get("班级"),
        clips=rows,
        items=rows,
        independent_only=True,
    )


# ── 场景串联：同一课材料的并发展开 ───────────────────────────────

def play_same_material(loan_no: str, applicants: list[dict[str, Any]]) -> dict[str, Any]:
    """按到达顺序处理多个播放申请，逐个给出明确结论。

    典型场景：原教员、新教员、外班同时申请同一课材料。外班的越权申请会被
    明确拒绝；改派后原教员的限阅申请被拒绝；新教员获准并产生回执。
    """
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    outcomes = []
    for applicant in applicants:
        result = play(
            loan_no,
            teacher=str(applicant.get("teacher") or applicant.get("教员") or ""),
            class_name=str(applicant.get("class_name") or applicant.get("班级") or ""),
            clip_no=str(applicant.get("clip_no") or applicant.get("片段编号") or ""),
            mode=str(applicant.get("mode") or applicant.get("播放方式") or MODE_LIVE),
        )
        outcomes.append({
            "申请人": applicant.get("teacher") or applicant.get("教员"),
            "班级": applicant.get("class_name") or applicant.get("班级"),
            "片段编号": applicant.get("clip_no") or applicant.get("片段编号"),
            "ok": result["ok"],
            "code": result.get("code"),
            "message": result["message"],
            "receipt": result.get("receipt"),
        })
    return _ok(
        f"已按到达顺序处理 {len(outcomes)} 个播放申请",
        loan_no=loan_no,
        outcomes=outcomes,
        receipts=[row["receipt"] for row in outcomes if row.get("receipt")],
    )


def concurrent_reassign_and_play(
    loan_no: str,
    *,
    new_teacher: str,
    applicants: list[dict[str, Any]],
    reason: str = "资料员更正",
    operator: str = "资料员",
) -> dict[str, Any]:
    """教师改派请求与播放申请同时到达。

    改派是教务更正，先落账再裁决播放，避免设备按旧主持教员起播；同时到达的
    外班申请不因改派而改变结论——一律明确拒绝。返回每一项的最终裁决和公开
    教材核查结果。
    """
    loan = clip_store.loan_ref(loan_no)
    if loan is None:
        return _fail(f"借阅凭证 {loan_no} 不存在", "LOAN_NOT_FOUND")
    reassignment = reassign_teacher(
        loan_no, new_teacher, reason=reason, operator=operator)
    if not reassignment["ok"]:
        return reassignment
    playback = play_same_material(loan_no, applicants)
    textbook = public_textbook(loan_no)
    rejected = [row for row in playback["outcomes"] if not row["ok"]]
    return _ok(
        f"改派已生效，{len(playback['outcomes'])} 个播放申请中 "
        f"{len(rejected)} 个被明确拒绝",
        loan_no=loan_no,
        reassignment={
            "original_teacher": loan.get("原授权教员"),
            "current_host": loan.get("当前限阅主持教员"),
            "voided_requests": reassignment.get("voided_requests", []),
        },
        outcomes=playback["outcomes"],
        rejected=rejected,
        public_textbook=textbook,
        public_textbook_has_closed=textbook.get("contains_closed", False),
    )

