# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

import asyncio

import httpx
import pytest
import respx

from mockarty import AsyncMockartyClient, MockartyClient
from mockarty.errors import MockartyError

ORIGIN = "http://127.0.0.1:50505"


@pytest.mark.parametrize("response", [{"id": "other"}, {}, {"success": False, "id": "a"}])
def test_failed_item_stops_batch(response: dict) -> None:
    with respx.mock() as router, MockartyClient(base_url=ORIGIN) as client:
        route = router.post(ORIGIN + "/api/v1/mocks").mock(
            return_value=httpx.Response(200, json=response)
        )
        with pytest.raises(MockartyError):
            client.mocks.batch_create([{"id": "a"}, {"id": "b"}])
        assert route.call_count == 1


def test_async_failed_item_stops_batch() -> None:
    async def run() -> None:
        async with AsyncMockartyClient(base_url=ORIGIN) as client:
            with respx.mock() as router:
                route = router.post(ORIGIN + "/api/v1/mocks").mock(
                    return_value=httpx.Response(200, json={"mock": {"id": "other"}})
                )
                with pytest.raises(MockartyError):
                    await client.mocks.batch_create([{"id": "a"}, {"id": "b"}])
                assert route.call_count == 1

    asyncio.run(run())
