"""片段借阅权限测试：限阅范围、班级边界、改派并发和回执核对。

每条测试从同一份种子台账开始，避免上一条的播放回执影响下一条。
"""
from __future__ import annotations

import pytest

from app.clip_store import LOAN_ACCEPTED, LOAN_PENDING, clip_store
from app.services import clip_loan


@pytest.fixture(autouse=True)
def fresh_clip_store():
    clip_store.reset()
    yield
    clip_store.reset()


class TestClipInventory:
    """同一录音拆成限阅口述段和公开工序解说段。"""

    def test_resource_has_both_scopes(self):
        result = clip_loan.list_clips(digitization_id=1)
        assert result["ok"] is True
        scopes = {row["片段编号"]: row["播放范围"] for row in result["clips"]}
        assert scopes["CLIP-0001-A"] == "本班现场"
        assert scopes["CLIP-0001-B"] == "公开"

    def test_clip_scope_must_be_known(self):
        result = clip_loan.register_clip({
            "片段编号": "CLIP-X", "所属资源ID": 1, "技艺ID": 1,
            "内容说明": "测试", "播放范围": "随便播",
        })
        assert result["ok"] is False
        assert result["code"] == "INVALID_SCOPE"

    def test_new_loan_waits_for_acceptance_before_issue(self):
        created = clip_loan.create_loan({
            "课程名称": "青瓷第4期", "课次": "2026-A-04", "班级": "青瓷一班",
            "授权教员": "王守艺", "技艺ID": 1,
        })
        assert created["ok"] is True
        assert created["loan"]["状态"] == LOAN_PENDING

        issued = clip_loan.issue_segments(created["loan"]["借阅号"])
        assert issued["ok"] is False
        assert issued["code"] == "LOAN_NOT_ACCEPTED"


class TestIssueBySkillCard:
    """技艺图谱按借阅凭证发放，不直接对外开放全部片段。"""

    def test_issue_only_authorized_clips(self):
        result = clip_loan.issue_segments("LOAN-2026-002")
        assert result["ok"] is True
        assert [row["片段编号"] for row in result["segments"]] == ["CLIP-0001-B"]

    def test_issue_filters_other_skill(self):
        created = clip_loan.create_loan({
            "课程名称": "错课", "课次": "2026-X", "班级": "青瓷一班",
            "授权教员": "王守艺", "技艺ID": 2,
            "可播放片段": ["CLIP-0001-A"],
        })
        assert created["ok"] is False
        assert created["code"] == "CLIP_SKILL_MISMATCH"


class TestClassBoundary:
    """外班持原借阅号也不能越过本班边界。"""

    def test_out_of_class_rejected_even_with_loan_no(self):
        result = clip_loan.play(
            "LOAN-2026-001", teacher="赵启明", class_name="青瓷二班",
            clip_no="CLIP-0001-B",
        )
        assert result["ok"] is False
        assert result["code"] == "OUT_OF_CLASS"

    def test_teacher_must_be_authorized(self):
        result = clip_loan.play(
            "LOAN-2026-001", teacher="陌生人", class_name="青瓷一班",
            clip_no="CLIP-0001-B",
        )
        assert result["ok"] is False
        assert result["code"] == "TEACHER_NOT_AUTHORIZED"

    def test_clip_must_be_issued_on_this_loan(self):
        result = clip_loan.play(
            "LOAN-2026-002", teacher="赵启明", class_name="青瓷二班",
            clip_no="CLIP-0001-A",
        )
        assert result["ok"] is False
        assert result["code"] == "CLIP_NOT_ISSUED"


class TestReassignment:
    """已受理但未起播时，资料员更正限阅主持教员。"""

    def test_pending_request_voided_after_reassign(self):
        request = clip_loan.create_play_request(
            "LOAN-2026-001", teacher="王守艺", class_name="青瓷一班",
            clip_no="CLIP-0001-A",
        )
        assert request["ok"] is True
        assert request["request"]["设备状态"] == "未开始播放"

        reassigned = clip_loan.reassign_teacher(
            "LOAN-2026-001", "李承礼", reason="资料员更正")
        assert reassigned["ok"] is True
        assert reassigned["loan"]["当前限阅主持教员"] == "李承礼"
        assert reassigned["voided_requests"] == [request["request"]["申请号"]]

        started = clip_loan.start_play_request(
            "LOAN-2026-001", request["request"]["申请号"])
        assert started["ok"] is False
        assert started["code"] == "REQUEST_VOIDED"
        assert clip_loan.list_receipts(loan_no="LOAN-2026-001")["total"] == 0

    def test_new_host_plays_closed_clip(self):
        clip_loan.reassign_teacher("LOAN-2026-001", "李承礼")
        result = clip_loan.play(
            "LOAN-2026-001", teacher="李承礼", class_name="青瓷一班",
            clip_no="CLIP-0001-A",
        )
        assert result["ok"] is True
        assert result["receipt"]["播放教员"] == "李承礼"
        assert result["receipt"]["许可快照"]["片段播放范围"] == "本班现场"

    def test_reassign_to_unauthorized_teacher_rejected(self):
        result = clip_loan.reassign_teacher("LOAN-2026-001", "外聘人员")
        assert result["ok"] is False
        assert result["code"] == "TEACHER_NOT_AUTHORIZED"

    def test_original_teacher_keeps_public_access(self):
        clip_loan.reassign_teacher("LOAN-2026-001", "李承礼")
        result = clip_loan.play(
            "LOAN-2026-001", teacher="王守艺", class_name="青瓷一班",
            clip_no="CLIP-0001-B",
        )
        assert result["ok"] is True


class TestTextbookIsolation:
    """口述禁公开段不能进入公开版教材，只能原班独立查阅。"""

    def test_public_textbook_excludes_closed(self):
        result = clip_loan.public_textbook("LOAN-2026-001")
        assert result["ok"] is True
        assert [row["片段编号"] for row in result["published"]] == ["CLIP-0001-B"]
        assert result["contains_closed"] is False
        assert result["excluded"][0]["片段编号"] == "CLIP-0001-A"

    def test_closed_clip_cannot_be_published(self):
        result = clip_loan.play(
            "LOAN-2026-001", teacher="王守艺", class_name="青瓷一班",
            clip_no="CLIP-0001-A", mode="公开教材",
        )
        assert result["ok"] is False
        assert result["code"] == "CLOSED_IN_PUBLIC_TEXTBOOK"

    def test_review_only_original_class(self):
        own = clip_loan.review_closed_clips("LOAN-2026-001", "青瓷一班")
        assert own["ok"] is True
        assert own["independent_only"] is True
        assert [row["片段编号"] for row in own["clips"]] == ["CLIP-0001-A"]

        other = clip_loan.review_closed_clips("LOAN-2026-001", "青瓷二班")
        assert other["ok"] is False
        assert other["code"] == "OUT_OF_CLASS"


class TestConcurrentReassignAndPlay:
    """教师改派请求与播放申请同时到达。"""

    def test_out_of_class_rejected_and_textbook_clean(self):
        result = clip_loan.concurrent_reassign_and_play(
            "LOAN-2026-001",
            new_teacher="李承礼",
            applicants=[
                {"teacher": "王守艺", "class_name": "青瓷一班", "clip_no": "CLIP-0001-A"},
                {"teacher": "李承礼", "class_name": "青瓷一班", "clip_no": "CLIP-0001-A"},
                {"teacher": "赵启明", "class_name": "青瓷二班", "clip_no": "CLIP-0001-A"},
            ],
        )
        assert result["ok"] is True
        outcomes = result["outcomes"]
        assert [row["ok"] for row in outcomes] == [False, True, False]
        assert outcomes[0]["code"] == "CLOSED_HOST_MISMATCH"
        assert outcomes[1]["receipt"]["播放教员"] == "李承礼"
        assert outcomes[2]["code"] == "OUT_OF_CLASS"

        assert result["public_textbook_has_closed"] is False
        assert [
            row["片段编号"] for row in result["public_textbook"]["published"]
        ] == ["CLIP-0001-B"]

    def test_pending_old_request_is_voided_not_replayed(self):
        pending = clip_loan.create_play_request(
            "LOAN-2026-001", teacher="王守艺", class_name="青瓷一班",
            clip_no="CLIP-0001-A",
        )
        result = clip_loan.reassign_teacher("LOAN-2026-001", "李承礼")
        assert result["voided_requests"] == [pending["request"]["申请号"]]
        started = clip_loan.start_play_request(
            "LOAN-2026-001", pending["request"]["申请号"])
        assert started["ok"] is False
        assert started["code"] == "REQUEST_VOIDED"


class TestReceiptVerification:
    """已使用封闭课堂回执可核对片段号和当时许可范围。"""

    def test_reopen_previous_lesson_receipt(self):
        result = clip_loan.get_receipt("RCPT-2025-018")
        assert result["ok"] is True
        verification = result["verification"]
        assert verification["片段编号"] == "CLIP-0001-A"
        assert verification["片段播放范围"] == "本班现场"
        assert verification["当时允许片段"] == ["CLIP-0001-A", "CLIP-0001-B"]

    def test_verify_lesson_keeps_historical_scope(self):
        # 先对本期做一次改派，历史回执的许可快照不应被改写。
        clip_loan.reassign_teacher("LOAN-2026-001", "李承礼")
        result = clip_loan.verify_lesson_receipts("LOAN-2025-009")
        assert result["ok"] is True
        assert result["all_closed"] is False
        scopes = {
            row["片段编号"]: row["许可快照"].get("播放教员", row["播放教员"])
            for row in result["receipts"]
        }
        assert scopes == {"CLIP-0001-A": "王守艺", "CLIP-0001-B": "王守艺"}
        assert all(check["在许可白名单内"] for check in result["checks"])
        assert {check["当时的许可范围"] for check in result["checks"]} == {"本班现场+公开"}

    def test_ended_loan_only_allows_receipt_review(self):
        result = clip_loan.play(
            "LOAN-2025-009", teacher="王守艺", class_name="青瓷一班",
            clip_no="CLIP-0001-A",
        )
        assert result["ok"] is False
        assert result["code"] == "LOAN_ENDED"

        ended = clip_loan.verify_lesson_receipts("LOAN-2025-009")
        assert ended["ok"] is True
        assert len(ended["receipts"]) == 2


class TestAcceptedLoanState:
    def test_accept_only_once(self):
        loan = clip_loan.create_loan({
            "课程名称": "青瓷第4期", "课次": "2026-A-04", "班级": "青瓷一班",
            "授权教员": "王守艺", "技艺ID": 1,
        })["loan"]
        first = clip_loan.accept_loan(loan["借阅号"])
        assert first["ok"] is True
        assert first["loan"]["状态"] == LOAN_ACCEPTED
        second = clip_loan.accept_loan(loan["借阅号"])
        assert second["ok"] is True
        assert "已处于受理状态" in second["message"]
