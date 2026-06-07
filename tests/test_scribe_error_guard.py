import asyncio

from backend.scribe.error_guard import ErrorGuard


class TestErrorGuard:
    def _make_verified_decision(self, guard, sprint, decision, assumption,
                                 was_correct, wasted_hours=0):
        did = guard.log_decision(
            sprint=sprint, decision=decision, assumption=assumption,
            verification_method="manual", verification_result="done",
        )
        guard.verify_decision(did, was_correct=was_correct, wasted_hours=wasted_hours)
        return did

    def test_log_and_verify_decision(self, scribe_db):
        guard = ErrorGuard()
        did = guard.log_decision(
            sprint="S1",
            decision="切换默认模型",
            assumption="本地模型延迟更低",
            verification_method="A/B 测试",
            verification_result="延迟降低 40%",
        )
        assert isinstance(did, int)
        assert did > 0

        guard.verify_decision(did, was_correct=True, wasted_hours=0)
        stats = guard.get_sprint_accuracy("S1")
        assert stats["total_decisions"] == 1
        assert stats["correct_decisions"] == 1
        assert stats["accuracy"] == 100.0

    def test_log_decision_minimal(self, scribe_db):
        guard = ErrorGuard()
        did = guard.log_decision(
            sprint="S1",
            decision="测试决策",
            assumption="测试假设",
        )
        assert isinstance(did, int)
        assert did > 0

    def test_get_sprint_accuracy_all_correct(self, scribe_db):
        guard = ErrorGuard()
        for i in range(3):
            self._make_verified_decision(
                guard, "S_acc", f"决策{i}", f"假设{i}", was_correct=True)
        stats = guard.get_sprint_accuracy("S_acc")
        assert stats["total_decisions"] == 3
        assert stats["correct_decisions"] == 3
        assert stats["accuracy"] == 100.0
        assert stats["alert_level"] == "green"

    def test_get_sprint_accuracy_all_wrong(self, scribe_db):
        guard = ErrorGuard()
        for i in range(3):
            self._make_verified_decision(
                guard, "S_wrong", f"dec{i}", f"ass{i}",
                was_correct=False, wasted_hours=2.0)
        stats = guard.get_sprint_accuracy("S_wrong")
        assert stats["total_decisions"] == 3
        assert stats["correct_decisions"] == 0
        assert stats["accuracy"] == 0.0
        assert stats["total_wasted_hours"] == 6.0

    def test_get_sprint_accuracy_mixed(self, scribe_db):
        guard = ErrorGuard()
        outcomes = [True, False, True, True]
        for i, correct in enumerate(outcomes):
            self._make_verified_decision(
                guard, "S_mix", f"dec{i}", "ass", was_correct=correct)
        stats = guard.get_sprint_accuracy("S_mix")
        assert stats["total_decisions"] == 4
        assert stats["correct_decisions"] == 3
        assert stats["accuracy"] == 75.0

    def test_get_sprint_accuracy_with_unverified(self, scribe_db):
        guard = ErrorGuard()
        self._make_verified_decision(guard, "S_part", "d1", "a1", was_correct=True)
        self._make_verified_decision(guard, "S_part", "d2", "a2", was_correct=False)
        guard.log_decision(
            sprint="S_part", decision="d3", assumption="a3",
        )
        stats = guard.get_sprint_accuracy("S_part")
        assert stats["total_decisions"] == 3
        assert stats["verified_decisions"] == 2
        assert stats["unverified_decisions"] == 1
        assert stats["accuracy"] == 50.0

    def test_get_unverified_decisions(self, scribe_db):
        guard = ErrorGuard()
        guard.log_decision(sprint="S1", decision="d1", assumption="a1")
        guard.log_decision(sprint="S1", decision="d2", assumption="a2")
        self._make_verified_decision(guard, "S1", "d3", "a3", was_correct=True)
        unverified = guard.get_unverified_decisions()
        assert len(unverified) == 2

    def test_alert_level_green_when_no_decisions(self, scribe_db):
        guard = ErrorGuard()
        stats = guard.get_sprint_accuracy("empty")
        assert stats["alert_level"] == "green"

    def test_alert_level_orange_when_unverified_over_half(self, scribe_db):
        guard = ErrorGuard()
        guard.log_decision(sprint="S_orange", decision="d1", assumption="a1")
        guard.log_decision(sprint="S_orange", decision="d2", assumption="a2")
        guard.log_decision(sprint="S_orange", decision="d3", assumption="a3")
        self._make_verified_decision(
            guard, "S_orange", "d4", "a4", was_correct=True)
        stats = guard.get_sprint_accuracy("S_orange")
        assert stats["alert_level"] == "orange"

    def test_alert_level_yellow_when_accuracy_between_70_and_90(self, scribe_db):
        guard = ErrorGuard()
        for i in range(4):
            self._make_verified_decision(
                guard, "S_yellow", f"d{i}", "a", was_correct=(i != 2))
        stats = guard.get_sprint_accuracy("S_yellow")
        assert stats["accuracy"] == 75.0
        assert stats["alert_level"] == "yellow"

    def test_alert_level_red_when_low_accuracy(self, scribe_db):
        guard = ErrorGuard()
        for i in range(4):
            self._make_verified_decision(
                guard, "S_red", f"d{i}", "a", was_correct=(i < 2))
        stats = guard.get_sprint_accuracy("S_red")
        assert stats["alert_level"] == "red"

    def test_health_check_returns_true(self, scribe_db):
        guard = ErrorGuard()
        result = asyncio.run(guard.health_check())
        assert result is True
