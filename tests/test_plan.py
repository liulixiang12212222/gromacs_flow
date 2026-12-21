from mdflow.plan import Plan, PlanStep


def test_plan_dry_run_serializes_steps(tmp_path):
    plan = Plan([PlanStep("prepare", [], "prepare inputs"), PlanStep("run", ["echo", "ok"], "run")])
    assert [step.name for step in plan.steps] == ["prepare", "run"]
    data = plan.to_dict()
    assert data["steps"][1]["command"] == ["echo", "ok"]
