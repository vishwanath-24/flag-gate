from risk_engine import parse_natural_language, evaluate_risk

def test_safe_dev_auto_executes():
    intent = parse_natural_language("Enable new_checkout_ui in Development", ["new_checkout_ui"])
    risk = evaluate_risk(intent, feature_exists=True, currently_enabled=False)
    assert intent.environment == "Development"
    assert risk.requires_approval is False

def test_high_risk_prod_rollout_blocked():
    intent = parse_natural_language("Roll out new_checkout_ui to 50% of Production users", ["new_checkout_ui"])
    risk = evaluate_risk(intent, feature_exists=True, currently_enabled=False)
    assert intent.environment == "Production"
    assert intent.traffic_percentage == 50
    assert risk.risk_level == "CRITICAL"
    assert risk.requires_approval is True
    assert risk.can_downgrade_canary is True

def test_promote_winner_requires_approval():
    intent = parse_natural_language("Promote winning version of new_checkout_ui to Production", ["new_checkout_ui"])
    risk = evaluate_risk(intent, feature_exists=True, currently_enabled=True)
    assert intent.action == "promote_winner"
    assert risk.requires_approval is True
