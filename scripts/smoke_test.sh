#!/usr/bin/env bash
# =============================================================================
# Smoke Test Script for CCPP Digital Twin Container
# =============================================================================
set -e

HOST="http://localhost:8000"
echo "=== Starting Smoke Tests on $HOST ==="

# 1. Healthcheck Test
echo -n "Checking /health: "
HEALTH_RESP=$(curl -s -o /dev/null -w "%{http_code}" "$HOST/health")
if [ "$HEALTH_RESP" -eq 200 ]; then
    echo "PASSED (200 OK)"
else
    echo "FAILED ($HEALTH_RESP)"
    exit 1
fi

# 2. Prediction Test
echo -n "Checking /predict: "
PREDICT_RESP=$(curl -s -X POST "$HOST/predict" \
    -H "Content-Type: application/json" \
    -d '{"AT": 15.0, "V": 40.0, "AP": 1013.25, "RH": 60.0}')

if echo "$PREDICT_RESP" | grep -q "expected_pe_mw"; then
    echo "PASSED"
else
    echo "FAILED: $PREDICT_RESP"
    exit 1
fi

# 3. Prometheus Metrics Endpoint
echo -n "Checking /metrics: "
METRICS_RESP=$(curl -s -o /dev/null -w "%{http_code}" "$HOST/metrics")
if [ "$METRICS_RESP" -eq 200 ]; then
    echo "PASSED (200 OK)"
else
    echo "FAILED ($METRICS_RESP)"
    exit 1
fi

echo "=== All Container Smoke Tests Passed Successfully ==="
