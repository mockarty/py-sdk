# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

"""A collection's explicit namespace scopes just that request."""

import json

import pytest
import respx

from mockarty import AsyncMockartyClient, MockartyClient
from mockarty.models.common import Collection


@pytest.fixture
def routes(mock_api: respx.MockRouter) -> respx.MockRouter:
    mock_api.post("/api/v1/perf/run-collection").respond(200, json={})
    mock_api.post("/api/v1/api-tester/collections").respond(200, json={})
    mock_api.put("/api/v1/api-tester/collections/c1").respond(200, json={})
    mock_api.post("/api/v1/api-tester/collections/c1/execute").respond(200, json={})
    return mock_api


def check_namespaces(routes: respx.MockRouter) -> None:
    requests = [call.request for call in routes.calls]
    assert json.loads(requests[0].content) == {"collectionId": "c1", "namespace": "run"}
    assert json.loads(requests[1].content) == {"collectionId": "c1"}
    for header in ("X-Mockarty-Namespace", "X-Namespace"):
        assert [r.headers[header] for r in requests] == [
            "run", "test-ns", "create", "update", "test-ns", "test-ns"
        ]


def test_collection_namespace(client: MockartyClient, routes: respx.MockRouter) -> None:
    client.perf.run_collection({"collectionId": "c1", "namespace": "run"})
    client.perf.run_collection({"collectionId": "c1"})
    client.collections.create(Collection(namespace="create"))
    client.collections.update("c1", {"namespace": "update"})
    client.collections.execute("c1")
    client.perf.run_collection({"collectionId": "c1", "namespace": " "})
    check_namespaces(routes)


@pytest.mark.asyncio
async def test_async_collection_namespace(base_url: str, routes: respx.MockRouter) -> None:
    async with AsyncMockartyClient(base_url=base_url, namespace="test-ns") as client:
        await client.perf.run_collection({"collectionId": "c1", "namespace": "run"})
        await client.perf.run_collection({"collectionId": "c1"})
        await client.collections.create({"namespace": "create"})
        await client.collections.update("c1", Collection(namespace="update"))
        await client.collections.execute("c1")
        await client.perf.run_collection({"collectionId": "c1", "namespace": " "})
    check_namespaces(routes)
