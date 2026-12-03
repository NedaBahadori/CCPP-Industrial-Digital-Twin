import httpx

from dashboard.api_client import APIError, CCPPApiClient


def test_health_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(
            200,
            json={
                "status": "HEALTHY",
                "service_name": "CCPP-Digital-Twin-API",
                "version": "1.0.0",
                "model_loaded": True,
                "digital_twin_engine": "Active",
            },
        )

    client = CCPPApiClient(
        base_url="http://test",
        transport=httpx.MockTransport(handler),
    )

    result = client.health()
    assert result["status"] == "HEALTHY"
    assert result["model_loaded"] is True


def test_api_validation_error_is_readable():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            422,
            json={"detail": "AT must be less than or equal to 45"},
        )

    client = CCPPApiClient(
        base_url="http://test",
        transport=httpx.MockTransport(handler),
    )

    try:
        client.predict({"AT": 100.0, "V": 40.0, "AP": 1013.25, "RH": 60.0})
        assert False, "Expected APIError"
    except APIError as exc:
        assert exc.status_code == 422
        assert "AT" in str(exc)


def test_server_error_does_not_expose_internal_details():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={"detail": "secret stack trace"},
        )

    client = CCPPApiClient(
        base_url="http://test",
        transport=httpx.MockTransport(handler),
    )

    try:
        client.health()
        assert False, "Expected APIError"
    except APIError as exc:
        assert exc.status_code == 500
        assert "secret stack trace" not in str(exc)
