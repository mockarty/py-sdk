# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

"""Collection execution sends runAgainst only when opted in."""

import json

import pytest
import respx

from mockarty import AsyncMockartyClient, MockartyClient


def test_execute_run_against(client: MockartyClient, mock_api: respx.MockRouter) -> None:
    mock_api.post("/api/v1/api-tester/collections/c1/execute").respond(200, json={})
    client.collections.execute("c1")
    client.collections.execute("c1", run_against="mocks")

    requests = [call.request for call in mock_api.calls]
    assert requests[0].content == b""
    assert json.loads(requests[1].content) == {"runAgainst": "mocks"}


def test_execute_multiple_run_against(
    client: MockartyClient, mock_api: respx.MockRouter
) -> None:
    mock_api.post("/api/v1/api-tester/collections/execute-multiple").respond(
        200, json={}
    )
    client.collections.execute_multiple(["c1", "c2"])
    client.collections.execute_multiple(["c1", "c2"], run_against="mocks")

    requests = [call.request for call in mock_api.calls]
    assert json.loads(requests[0].content) == {"collectionIds": ["c1", "c2"]}
    assert json.loads(requests[1].content) == {
        "collectionIds": ["c1", "c2"],
        "runAgainst": "mocks",
    }


def test_execute_rejects_unknown_run_against(
    client: MockartyClient, mock_api: respx.MockRouter
) -> None:
    with pytest.raises(ValueError):
        client.collections.execute("c1", run_against="live")
    with pytest.raises(ValueError):
        client.collections.execute_multiple(["c1"], run_against="live")
    assert len(mock_api.calls) == 0


@pytest.mark.asyncio
async def test_async_execute_run_against(
    base_url: str, mock_api: respx.MockRouter
) -> None:
    mock_api.post("/api/v1/api-tester/collections/c1/execute").respond(200, json={})
    async with AsyncMockartyClient(base_url=base_url) as client:
        await client.collections.execute("c1")
        await client.collections.execute("c1", run_against="mocks")

    requests = [call.request for call in mock_api.calls]
    assert requests[0].content == b""
    assert json.loads(requests[1].content) == {"runAgainst": "mocks"}


@pytest.mark.asyncio
async def test_async_execute_multiple_run_against(
    base_url: str, mock_api: respx.MockRouter
) -> None:
    mock_api.post("/api/v1/api-tester/collections/execute-multiple").respond(
        200, json={}
    )
    async with AsyncMockartyClient(base_url=base_url) as client:
        await client.collections.execute_multiple(["c1"])
        await client.collections.execute_multiple(["c1"], run_against="mocks")

    requests = [call.request for call in mock_api.calls]
    assert json.loads(requests[0].content) == {"collectionIds": ["c1"]}
    assert json.loads(requests[1].content) == {
        "collectionIds": ["c1"],
        "runAgainst": "mocks",
    }


@pytest.mark.asyncio
async def test_async_execute_rejects_unknown_run_against(
    base_url: str, mock_api: respx.MockRouter
) -> None:
    async with AsyncMockartyClient(base_url=base_url) as client:
        with pytest.raises(ValueError):
            await client.collections.execute("c1", run_against="live")
        with pytest.raises(ValueError):
            await client.collections.execute_multiple(["c1"], run_against="live")
    assert len(mock_api.calls) == 0
