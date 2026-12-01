#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> terraform fmt"
terraform fmt -check -recursive

echo "==> terraform init (no backend)"
terraform init -backend=false -input=false

echo "==> terraform validate"
terraform validate

echo "==> bootstrap init + validate"
terraform -chdir=bootstrap init -backend=false -input=false >/dev/null
terraform -chdir=bootstrap validate

if command -v tflint >/dev/null 2>&1; then
  echo "==> tflint"
  tflint --init
  tflint --recursive
fi

if command -v checkov >/dev/null 2>&1; then
  echo "==> checkov"
  checkov -d . --quiet --compact
fi

echo "==> evidence reporter tests"
(cd tools/evidence-reporter && PYTHONPATH=. pytest -q tests)

if command -v hadolint >/dev/null 2>&1; then
  echo "==> hadolint"
  hadolint tools/evidence-reporter/Dockerfile
fi

if command -v actionlint >/dev/null 2>&1; then
  echo "==> actionlint"
  actionlint
fi

if command -v shellcheck >/dev/null 2>&1; then
  echo "==> shellcheck"
  shellcheck scripts/*.sh
fi

echo "validation complete"
