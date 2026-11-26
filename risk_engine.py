import re
from pydantic import BaseModel
from typing import Optional, List

class ParsedIntent(BaseModel):
    action: str
    feature_name: str
    environment: str
    traffic_percentage: int
    raw_prompt: str

class RiskAssessment(BaseModel):
    risk_level: str
    risk_score: int
    requires_approval: bool
    reasons: List[str]
    can_downgrade_canary: bool

def parse_natural_language(prompt: str, available_features: List[str]) -> ParsedIntent:
    text = prompt.lower()
    environment = "Production" if any(w in text for w in ["prod", "production", "live"]) else "Development"

    pct_match = re.search(r"(\d{1,3})\s*%", text)
    if any(w in text for w in ["disable", "turn off", "kill", "rollback", "stop"]):
        action = "disable"
        traffic = 0
    elif any(w in text for w in ["create", "new flag", "add flag"]):
        action = "create"
        traffic = 0
    elif pct_match:
        action = "rollout"
        traffic = min(100, max(0, int(pct_match.group(1))))
    else:
        action = "enable"
        traffic = 100

    matched_feature = None
    for feat in available_features:
        if feat.lower() in text:
            matched_feature = feat
            break

    if not matched_feature:
        snake_matches = re.findall(r"\b[a-z][a-z0-9_]{2,}\b", text)
        stopwords = {"turn", "enable", "disable", "flag", "feature", "production", "prod", "development", "dev", "rollout", "users", "create", "new", "for", "the", "with"}
        candidates = [w for w in snake_matches if w not in stopwords]
        matched_feature = candidates[0] if candidates else "new_checkout_ui"

    return ParsedIntent(
        action=action,
        feature_name=matched_feature,
        environment=environment,
        traffic_percentage=traffic,
        raw_prompt=prompt,
    )

def evaluate_risk(intent: ParsedIntent, feature_exists: bool, currently_enabled: Optional[bool]) -> RiskAssessment:
    score = 10
    reasons = []

    if intent.environment == "Production":
        score += 45
        reasons.append("Target environment is live PRODUCTION.")
    else:
        reasons.append("Target environment is non-production (Development).")

    if intent.action in ["enable", "rollout"] and intent.traffic_percentage > 20:
        score += 30
        reasons.append(f"High blast radius: {intent.traffic_percentage}% traffic exposure exceeds 20% canary threshold.")

    if intent.action == "disable" and intent.environment == "Production" and currently_enabled:
        score += 20
        reasons.append("Disabling an actively enabled Production feature may disrupt active user sessions.")

    if not feature_exists and intent.action != "create":
        score += 25
        reasons.append(f"Feature '{intent.feature_name}' does not exist yet in Flagsmith (will auto-create before toggling).")

    if score >= 75:
        level = "CRITICAL"
    elif score >= 50:
        level = "HIGH"
    elif score >= 30:
        level = "MEDIUM"
    else:
        level = "LOW"

    requires_approval = intent.environment == "Production" or score >= 50
    can_downgrade = (
        intent.environment == "Production"
        and intent.action in ["enable", "rollout"]
        and intent.traffic_percentage > 10
    )

    return RiskAssessment(
        risk_level=level,
        risk_score=min(100, score),
        requires_approval=requires_approval,
        reasons=reasons,
        can_downgrade_canary=can_downgrade,
    )
