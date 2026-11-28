import os
import re
import json
import requests
from pydantic import BaseModel
from typing import Optional, List

class ParsedIntent(BaseModel):
    action: str                  # "enable", "disable", "rollout", "promote_winner", "create"
    feature_name: str
    environment: str             # "Production" or "Development"
    traffic_percentage: int      # 0 to 100
    parser_mode: str = "deterministic-rule-engine"
    cli_equivalent: str = ""
    raw_prompt: str

class RiskAssessment(BaseModel):
    risk_level: str              # "LOW", "MEDIUM", "HIGH", "CRITICAL"
    risk_score: int              # 0 to 100
    requires_approval: bool
    reasons: List[str]
    can_downgrade_canary: bool

def build_cli_preview(action: str, feature_name: str, environment: str, traffic: int) -> str:
    env_slug = "production" if environment == "Production" else "development"
    if action == "disable":
        return f"flagsmith feature disable {feature_name} --env {env_slug} --publish-v2"
    if action == "promote_winner":
        return f"flagsmith experiment promote-winner {feature_name} --env {env_slug} --traffic 100% --publish-v2"
    if action == "rollout":
        return f"flagsmith feature rollout {feature_name} --env {env_slug} --traffic {traffic}% --publish-v2"
    return f"flagsmith feature enable {feature_name} --env {env_slug} --publish-v2"

def parse_natural_language(prompt: str, available_features: List[str]) -> ParsedIntent:
    text = prompt.lower()
    environment = "Production" if any(w in text for w in ["prod", "production", "live", "winner", "winning"]) else "Development"

    pct_match = re.search(r"(\d{1,3})\s*%", text)
    if any(w in text for w in ["disable", "turn off", "kill", "rollback", "stop"]):
        action = "disable"
        traffic = 0
    elif any(w in text for w in ["winner", "winning", "promote", "graduate"]):
        action = "promote_winner"
        traffic = 100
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
        stopwords = {
            "turn", "enable", "disable", "flag", "feature", "production", "prod",
            "development", "dev", "rollout", "users", "create", "new", "for", "the",
            "with", "safely", "test", "canary", "winner", "winning", "promote", "after", "human", "approval"
        }
        candidates = [w for w in snake_matches if w not in stopwords]
        matched_feature = candidates[0] if candidates else "new_checkout_ui"

    cli_cmd = build_cli_preview(action, matched_feature, environment, traffic)
    return ParsedIntent(
        action=action,
        feature_name=matched_feature,
        environment=environment,
        traffic_percentage=traffic,
        parser_mode="deterministic-rule-engine",
        cli_equivalent=cli_cmd,
        raw_prompt=prompt,
    )

def evaluate_risk(intent: ParsedIntent, feature_exists: bool, currently_enabled: Optional[bool]) -> RiskAssessment:
    score = 10
    reasons = []

    if intent.environment == "Production":
        score += 45
        reasons.append("Policy 01 (Prod Gate): Target environment is live PRODUCTION.")
    else:
        reasons.append("Safe Zone: Target environment is non-production (Development).")

    if intent.action == "promote_winner":
        score += 30
        reasons.append("Experiment Graduation: Promoting winning A/B variant to 100% Production traffic requires sign-off.")
    elif intent.action in ["enable", "rollout"] and intent.traffic_percentage > 20:
        score += 30
        reasons.append(f"Policy 02 (Blast Radius): {intent.traffic_percentage}% exposure exceeds 20% canary threshold.")

    if intent.action in ["enable", "rollout"] and currently_enabled:
        score += 15
        reasons.append(f"Policy 03 (State Conflict): '{intent.feature_name}' is already active in {intent.environment}.")

    if intent.action == "disable" and intent.environment == "Production" and currently_enabled:
        score += 20
        reasons.append("Live Impact: Disabling an active Production flag affects live user sessions.")

    if not feature_exists and intent.action != "create":
        score += 25
        reasons.append(f"Auto-Provisioning: '{intent.feature_name}' will be created before toggling.")

    level = "CRITICAL" if score >= 75 else "HIGH" if score >= 50 else "MEDIUM" if score >= 30 else "LOW"
    requires_approval = intent.environment == "Production" or score >= 50
    can_downgrade = (
        intent.environment == "Production"
        and intent.action in ["enable", "rollout", "promote_winner"]
        and intent.traffic_percentage > 10
    )

    return RiskAssessment(
        risk_level=level,
        risk_score=min(100, score),
        requires_approval=requires_approval,
        reasons=reasons,
        can_downgrade_canary=can_downgrade,
    )
