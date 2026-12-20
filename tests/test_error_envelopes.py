import asyncio
import json

import httpx
import pytest
import respx

from mockarty import AsyncMockartyClient, MockartyClient
from mockarty.errors import (
    MockartyAPIError,
    MockartyConflictError,
    MockartyForbiddenError,
    MockartyNotFoundError,
)

BASE = "https://mockarty.test"

GATE_REFUSAL = {
    "error": {
        "code": "approval_requires_human",
        "message": "An approval gate is a person's decision: this call came from a programmatic credential, so nothing was read, reserved or changed.",
        "changed": False,
        "subjectKind": "coder_mission",
        "subjectId": "m-9",
        "decideUrl": "/ui/missions?mission=m-9",
        "humanAction": "A person with the approve permission decides this gate in the UI",
    }
}


@respx.mock
def test_nested_approval_refusal_keeps_code_message_and_status():
    route = respx.post(f"{BASE}/api/v1/coder/missions/m-9/approve").mock(
        return_value=httpx.Response(403, json=GATE_REFUSAL)
    )
    with MockartyClient(base_url=BASE, api_key="mk_test", namespace="team-a") as client:
        with pytest.raises(MockartyForbiddenError) as caught:
            client.coder_delivery.approve_mission("m-9", True)

    error = caught.value
    assert isinstance(error, MockartyAPIError)
    assert error.status_code == 403
    assert error.code == "approval_requires_human"
    assert error.message == GATE_REFUSAL["error"]["message"]
    assert "{" not in error.message and "code=" not in error.message
    assert "approval_requires_human" in str(error)
    assert json.loads(route.calls.last.request.content) == {"approve": True}


@respx.mock
def test_async_approve_refusal_keeps_code_message_and_status():
    respx.post(f"{BASE}/api/v1/coder/missions/m-1/approve").mock(
        return_value=httpx.Response(403, json=GATE_REFUSAL)
    )

    async def run():
        async with AsyncMockartyClient(base_url=BASE, api_key="mk_test", namespace="team-a") as client:
            with pytest.raises(MockartyForbiddenError) as caught:
                await client.coder_delivery.approve_mission("m-1", False)
        return caught.value

    error = asyncio.run(run())
    assert error.status_code == 403
    assert error.code == "approval_requires_human"
    assert error.message == GATE_REFUSAL["error"]["message"]


@respx.mock
def test_nested_envelope_reads_metadata_and_dispatches_by_nested_code():
    respx.get(f"{BASE}/api/v1/mocks/x").mock(
        return_value=httpx.Response(
            409,
            json={
                "error": {
                    "code": "conflict",
                    "message": "already decided",
                    "request_id": "req-nested",
                    "reason": "mock_id_unavailable",
                    "runId": "run-nested",
                }
            },
        )
    )
    with MockartyClient(base_url=BASE, api_key="mk_test", namespace="team-a") as client:
        with pytest.raises(MockartyConflictError) as caught:
            client.mocks.get("x")

    error = caught.value
    assert error.status_code == 409
    assert error.code == "conflict"
    assert error.message == "already decided"
    assert error.request_id == "req-nested"
    assert error.reason == "mock_id_unavailable"
    assert error.run_id == "run-nested"


@respx.mock
def test_flat_envelope_keeps_code_message_and_status():
    respx.get(f"{BASE}/api/v1/mocks/missing").mock(
        return_value=httpx.Response(
            404,
            json={"error": "mock not found", "code": "not_found", "request_id": "req-flat", "reason": "not_found"},
        )
    )
    with MockartyClient(base_url=BASE, api_key="mk_test", namespace="team-a") as client:
        with pytest.raises(MockartyNotFoundError) as caught:
            client.mocks.get("missing")

    error = caught.value
    assert error.status_code == 404
    assert error.code == "not_found"
    assert error.message == "mock not found"
    assert error.request_id == "req-flat"
    assert error.reason == "not_found"


@respx.mock
def test_status_fallback_still_dispatches_when_code_missing():
    respx.get(f"{BASE}/api/v1/mocks/legacy").mock(
        return_value=httpx.Response(403, json={"error": "forbidden"})
    )
    with MockartyClient(base_url=BASE, api_key="mk_test", namespace="team-a") as client:
        with pytest.raises(MockartyForbiddenError) as caught:
            client.mocks.get("legacy")
    assert caught.value.status_code == 403
    assert caught.value.code is None
    assert caught.value.message == "forbidden"
