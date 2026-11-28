import uuid
import json
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Dict, Any

import flagsmith_client as fs
from risk_engine import parse_natural_language, evaluate_risk, ParsedIntent

app = FastAPI(title="FlagGate — Policy-Gated AI Feature Flag Co-Pilot")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PENDING_PROPOSALS: Dict[str, Dict[str, Any]] = {}
AUDIT_LOG = []

class PromptRequest(BaseModel):
    prompt: str

class DecisionRequest(BaseModel):
    decision: str

def log_event(event_type: str, details: Dict[str, Any]):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event_type,
        **details,
    }
    AUDIT_LOG.insert(0, entry)
    with open("audit_log.json", "w") as f:
        json.dump(AUDIT_LOG, f, indent=2)
    return entry

def execute_against_flagsmith(intent: ParsedIntent):
    env = fs.get_environment_by_name(intent.environment)
    if not env:
        raise HTTPException(status_code=404, detail=f"Environment '{intent.environment}' not found in Flagsmith.")

    feature = fs.get_feature_by_name(intent.feature_name)
    if not feature:
        feature = fs.create_feature(intent.feature_name)

    state = fs.get_environment_feature_state(env["api_key"], feature["id"])
    if not state:
        raise HTTPException(status_code=404, detail="Feature state not initialized in target environment.")

    if intent.action == "create":
        return {"status": "created", "feature": feature["name"], "environment": env["name"], "enabled": state["enabled"]}

    target_enabled = intent.action in ["enable", "rollout", "promote_winner"]
    rollout_note = f"winner_100pct" if intent.action == "promote_winner" else f"canary_{intent.traffic_percentage}pct" if target_enabled else "disabled_by_flaggate"

    updated = fs.update_feature_state(
        env_api_key=env["api_key"],
        feature_id=feature["id"],
        feature_state_id=state["id"],
        enabled=target_enabled,
        feature_state_value=rollout_note,
    )
    return {
        "status": "executed",
        "feature": feature["name"],
        "environment": env["name"],
        "enabled": updated["enabled"],
        "value": updated.get("feature_state_value"),
    }

@app.get("/")
def serve_ui():
    return FileResponse("static/index.html")

@app.get("/api/status")
def get_live_status():
    envs = fs.get_environments()
    features = fs.get_features()
    live_matrix = []
    for f in features:
        row = {"feature": f["name"], "id": f["id"], "environments": {}}
        for env in envs:
            st = fs.get_environment_feature_state(env["api_key"], f["id"])
            row["environments"][env["name"]] = {
                "enabled": st["enabled"] if st else False,
                "value": st.get("feature_state_value") if st else None,
            }
        live_matrix.append(row)
    return {"flags": live_matrix, "audit_log": AUDIT_LOG[:20]}

@app.post("/api/propose")
def propose_change(req: PromptRequest):
    features = fs.get_features()
    feature_names = [f["name"] for f in features]
    intent = parse_natural_language(req.prompt, feature_names)

    env = fs.get_environment_by_name(intent.environment)
    feature = fs.get_feature_by_name(intent.feature_name)
    currently_enabled = None
    if env and feature:
        st = fs.get_environment_feature_state(env["api_key"], feature["id"])
        currently_enabled = st["enabled"] if st else False

    risk = evaluate_risk(intent, feature_exists=bool(feature), currently_enabled=currently_enabled)
    proposal_id = str(uuid.uuid4())[:8]

    proposal = {
        "proposal_id": proposal_id,
        "intent": intent.model_dump(),
        "risk": risk.model_dump(),
        "before_state": {
            "exists": bool(feature),
            "enabled": currently_enabled,
            "environment": intent.environment,
        },
        "after_state": {
            "enabled": intent.action in ["enable", "rollout", "promote_winner"],
            "traffic_percentage": intent.traffic_percentage,
            "environment": intent.environment,
        },
    }

    if not risk.requires_approval:
        result = execute_against_flagsmith(intent)
        log_event("AUTO_EXECUTED_LOW_RISK", {"proposal_id": proposal_id, "intent": intent.model_dump(), "result": result})
        return {"status": "auto_executed", "proposal": proposal, "result": result}

    PENDING_PROPOSALS[proposal_id] = proposal
    log_event("BLOCKED_FOR_HUMAN_APPROVAL", {"proposal_id": proposal_id, "risk_level": risk.risk_level, "prompt": req.prompt})
    return {"status": "approval_required", "proposal": proposal}

@app.post("/api/decide/{proposal_id}")
def decide_proposal(proposal_id: str, req: DecisionRequest):
    proposal = PENDING_PROPOSALS.pop(proposal_id, None)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found or already resolved.")

    intent = ParsedIntent(**proposal["intent"])

    if req.decision == "reject":
        log_event("REJECTED_BY_HUMAN", {"proposal_id": proposal_id, "intent": intent.model_dump()})
        return {"status": "rejected", "proposal_id": proposal_id}

    if req.decision == "downgrade_canary":
        intent.action = "rollout"
        intent.traffic_percentage = 10

    result = execute_against_flagsmith(intent)
    log_event(f"EXECUTED_{req.decision.upper()}", {"proposal_id": proposal_id, "intent": intent.model_dump(), "result": result})
    return {"status": "executed", "decision": req.decision, "result": result}

@app.post("/api/rollback/{feature_name}")
def emergency_rollback(feature_name: str, environment: str = "Production"):
    intent = ParsedIntent(
        action="disable",
        feature_name=feature_name,
        environment=environment,
        traffic_percentage=0,
        raw_prompt=f"EMERGENCY ROLLBACK: {feature_name} in {environment}",
    )
    result = execute_against_flagsmith(intent)
    log_event("EMERGENCY_ROLLBACK_EXECUTED", {"feature": feature_name, "environment": environment, "result": result})
    return {"status": "rolled_back", "result": result}
