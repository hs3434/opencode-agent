from src.orchestrator import normalize_profile_input


def test_normalize_structured_profile_keeps_fields():
    payload = {
        "occupation": "Uber司机",
        "income_source": "每天接单收入",
        "cost_structure": ["油费", "车辆维护"],
        "concerns": ["油价上涨", "订单减少"],
        "risk_preference": "保守",
    }

    result = normalize_profile_input(payload=payload, user_profile=None)

    assert result["occupation"] == "Uber司机"
    assert result["income_source"] == "每天接单收入"
    assert result["cost_structure"] == ["油费", "车辆维护"]
    assert result["concerns"] == ["油价上涨", "订单减少"]
    assert result["risk_preference"] == "保守"
    assert result["freeform_summary"] == ""


def test_normalize_freeform_profile_wraps_text():
    result = normalize_profile_input(
        payload=None,
        user_profile="我是 Uber 司机，担心油价上涨。",
    )

    assert result["occupation"] == ""
    assert result["income_source"] == ""
    assert result["cost_structure"] == []
    assert result["concerns"] == []
    assert result["risk_preference"] == ""
    assert result["freeform_summary"] == "我是 Uber 司机，担心油价上涨。"
