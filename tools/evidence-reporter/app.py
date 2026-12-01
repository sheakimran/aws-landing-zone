"""Read-only AWS control evidence reporter.

Runs as a container in a private subnet or locally with an SSO profile. It
never mutates AWS state. Each control is evaluated independently so one
AccessDenied does not hide the rest of the report.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Callable

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, Header, HTTPException

app = FastAPI(
    title="AWS Landing Zone Evidence Reporter",
    version="1.0.0",
    description="Read-only control status for CloudTrail, Config, GuardDuty, Security Hub, Backup and Budgets.",
)

REPORTER_TOKEN = os.getenv("REPORTER_TOKEN", "")
REGION = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1"))


def _client(service: str):
    return boto3.client(service, region_name=REGION)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def _check(check_id: str, fn: Callable[[], tuple[bool, str]]) -> dict[str, Any]:
    try:
        ok, evidence = fn()
        return {"id": check_id, "status": "pass" if ok else "fail", "evidence": evidence}
    except (ClientError, BotoCoreError) as exc:
        return {"id": check_id, "status": "error", "evidence": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:  # noqa: BLE001 - the report must survive one bad API shape
        return {"id": check_id, "status": "error", "evidence": f"{type(exc).__name__}: {exc}"}


def cloudtrail_check() -> tuple[bool, str]:
    ct = _client("cloudtrail")
    trails = ct.describe_trails(includeShadowTrails=False).get("trailList", [])
    if not trails:
        return False, "no trail found"
    trail = trails[0]
    status = ct.get_trail_status(Name=trail["Name"])
    logging = bool(status.get("IsLogging"))
    latest = _iso(status.get("LatestDeliveryTime"))
    validation = bool(trail.get("LogFileValidationEnabled"))
    return logging and validation, f"trail={trail['Name']} logging={logging} validation={validation} latest={latest}"


def config_check() -> tuple[bool, str]:
    cfg = _client("config")
    recorders = cfg.describe_configuration_recorder_status().get("ConfigurationRecordersStatus", [])
    if not recorders:
        return False, "no configuration recorder"
    rec = recorders[0]
    return bool(rec.get("recording")), f"recorder={rec.get('name')} recording={rec.get('recording')} lastStatus={rec.get('lastStatus')}"


def guardduty_check() -> tuple[bool, str]:
    gd = _client("guardduty")
    detectors = gd.list_detectors().get("DetectorIds", [])
    if not detectors:
        return False, "no GuardDuty detector"
    detail = gd.get_detector(DetectorId=detectors[0])
    return detail.get("Status") == "ENABLED", f"detector={detectors[0]} status={detail.get('Status')} findingFrequency={detail.get('FindingPublishingFrequency')}"


def securityhub_check() -> tuple[bool, str]:
    sh = _client("securityhub")
    hub = sh.describe_hub()
    return True, f"hub={hub.get('HubArn')} subscribedAt={_iso(hub.get('SubscribedAt'))}"


def access_analyzer_check() -> tuple[bool, str]:
    aa = _client("accessanalyzer")
    analyzers = aa.list_analyzers(type="ACCOUNT").get("analyzers", [])
    active = [a for a in analyzers if a.get("status") == "ACTIVE"]
    return bool(active), f"activeAnalyzers={len(active)} total={len(analyzers)}"


def backup_check() -> tuple[bool, str]:
    backup = _client("backup")
    vaults = backup.list_backup_vaults().get("BackupVaultList", [])
    if not vaults:
        return False, "no backup vault"
    vault = vaults[0]
    plans = backup.list_backup_plans().get("BackupPlansList", [])
    return bool(plans), f"vault={vault.get('BackupVaultName')} plans={len(plans)}"


def budget_check(account_id: str) -> tuple[bool, str]:
    budgets = _client("budgets")
    found = budgets.describe_budgets(AccountId=account_id).get("Budgets", [])
    if not found:
        return False, "no budget"
    names = ", ".join(b.get("BudgetName", "?") for b in found)
    return True, f"budgets={names}"


def summarize(checks: list[dict[str, Any]]) -> dict[str, int]:
    summary = {"pass": 0, "fail": 0, "error": 0}
    for item in checks:
        status = item.get("status", "error")
        summary[status] = summary.get(status, 0) + 1
    return summary


def build_report() -> dict[str, Any]:
    sts = _client("sts")
    account_id = sts.get_caller_identity()["Account"]

    checks = [
        _check("cloudtrail.logging_and_validation", cloudtrail_check),
        _check("config.recorder_enabled", config_check),
        _check("guardduty.detector_enabled", guardduty_check),
        _check("securityhub.hub_enabled", securityhub_check),
        _check("accessanalyzer.active", access_analyzer_check),
        _check("backup.vault_and_plan", backup_check),
        _check("budgets.present", lambda: budget_check(account_id)),
    ]

    return {
        "account_id": account_id,
        "region": REGION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summarize(checks),
        "checks": checks,
    }


def require_token(x_reporter_token: str | None = Header(default=None)) -> None:
    if REPORTER_TOKEN and x_reporter_token != REPORTER_TOKEN:
        raise HTTPException(status_code=401, detail="invalid reporter token")


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "landing-zone-evidence-reporter", "docs": "/docs", "report": "/report"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    return {"status": "ready"}


@app.get("/report", dependencies=[Depends(require_token)])
def report() -> dict[str, Any]:
    return build_report()
