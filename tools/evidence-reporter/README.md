# Evidence reporter

A small read-only FastAPI service that turns AWS control-plane APIs into a JSON evidence report. It is the runnable part of the landing-zone project: the Terraform creates the controls, and this service proves their current state.

## Local run

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements-dev.txt
AWS_PROFILE=your-sso-profile AWS_REGION=us-east-1 uvicorn app:app --port 8080
```

```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/report | python -m json.tool
```

Set REPORTER_TOKEN to require the X-Reporter-Token header. Run the service in a private subnet or behind SSO; the report contains account metadata.

## Container

```bash
docker build -t evidence-reporter:local .
docker run --rm -p 8080:8080 \
  -e AWS_REGION=us-east-1 \
  -e AWS_PROFILE=your-sso-profile \
  -v "$HOME/.aws:/app/.aws:ro" \
  evidence-reporter:local
```

The image runs as UID 10001, uses a read-only-friendly layout, and has a container health check. In AWS, run it on ECS Fargate or EKS with the task/pod role from iam-policy.json. Do not mount static access keys.

## Tests

```bash
PYTHONPATH=. pytest -q tests
```

## API

| Path | Purpose |
|---|---|
| /healthz | Liveness |
| /readyz | Readiness |
| /report | Control evidence; optional token |
| /docs | OpenAPI UI |

The report checks CloudTrail logging and validation, Config recording, GuardDuty, Security Hub, Access Analyzer, Backup plans, and Budgets. A failed check returns status fail or error with evidence; the HTTP call still succeeds so a dashboard can render partial results.
