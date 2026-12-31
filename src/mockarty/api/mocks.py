# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

"""Mock CRUD API resource."""

from __future__ import annotations

from typing import Any, Optional

from mockarty.api._base import AsyncAPIBase, SyncAPIBase
from mockarty.errors import MockartyError
from mockarty.models.common import MockLogs, Page, RequestLog
from mockarty.models.mock import (
    Mock,
    MockVersion,
    PluginProtocolCatalogue,
    SaveMockResponse,
)


# Mapping of ``_meta`` keys → top-level Mock field aliases. The admin
# nests lifecycle/audit timestamps under ``_meta`` on GET responses so
# the wire shape stays back-compatible with old UI builds, but the SDK
# exposes them as ordinary attributes. Whenever we model_validate a raw
# mock response we lift these so callers can do ``mock.closed_at`` after
# a soft delete (or any other audit-driven flow).
_META_LIFT: dict[str, str] = {
    "closedAt": "closedAt",
    "createdAt": "createdAt",
    "lastUse": "lastUse",
    "expireAt": "expireAt",
}


def _parse_versions(data: Any) -> list[MockVersion]:
    """Decode the GET /mocks/:id/versions envelope into revision rows.

    Wire shape: ``{mock_id, versions: [...], count}``. A bare list is still
    accepted for the oldest path.
    """
    if isinstance(data, dict):
        rows = data.get("versions") or []
    elif isinstance(data, list):
        rows = data
    else:
        rows = []
    return [MockVersion.model_validate(row) for row in rows]


def _parse_version_envelope(
    data: Any, mock_id: str, version: int
) -> tuple[MockVersion, Optional[MockVersion]]:
    """Decode ``{version, previous_version}`` into (current, previous).

    A null ``version`` means the revision does not exist — raising beats
    handing back an empty row that reads as "revision 0 exists".
    """
    if not isinstance(data, dict):
        raise ValueError(f"unexpected mock-version payload for {mock_id}: {data!r}")
    current = data.get("version")
    if current is None:
        raise ValueError(f"mock {mock_id} has no version {version}")
    previous = data.get("previous_version")
    return (
        MockVersion.model_validate(current),
        MockVersion.model_validate(previous) if previous else None,
    )


def _decode_mock_list(data: Any, offset: int, limit: int) -> Page[Mock]:
    """Decode the GET /api/v1/mocks response into a Page[Mock].

    The current server and standalone CLI return count for this page
    and total for the entire filtered collection. Older servers only
    include count.

    Older drafts of the API emitted ``{"items": [...], "total": N}`` —
    we still accept that shape so a downgraded server keeps working.
    A bare JSON array is also accepted for the very oldest path.

    Surfaced 2026-05-17 by the sibling-instance hunt after the
    SaveMockResponse.isNew fix. Centralised here so the sync + async
    APIs share one decoder and the next response-shape fix lives in
    one place.
    """
    if isinstance(data, list):
        mocks = [Mock.model_validate(_unwrap_meta(m)) for m in data]
        return Page[Mock](items=mocks, total=len(mocks), offset=offset, limit=limit)
    if isinstance(data, dict):
        items = data.get("mocks")
        if items is None:
            items = data.get("items") or []
        mocks = [Mock.model_validate(_unwrap_meta(m)) for m in items]
        total = data.get("total")
        if total is None:
            total = data.get("count")
        if total is None:
            total = len(mocks)
        return Page[Mock](
            items=mocks,
            total=total,
            offset=data.get("offset", offset),
            limit=data.get("limit", limit),
        )
    return Page[Mock](items=[], total=0, offset=offset, limit=limit)


def _unwrap_meta(data: Any) -> Any:
    """Promote known ``_meta`` keys to top-level so Mock model_validate
    picks them up via the existing aliases. Non-dict input is returned
    untouched so list endpoints that already return flat dicts keep
    working. Always returns a new dict — never mutates the caller's
    response payload."""
    if not isinstance(data, dict):
        return data
    meta = data.get("_meta")
    if not isinstance(meta, dict):
        return data
    out = dict(data)
    for src, dst in _META_LIFT.items():
        # never overwrite an explicit top-level value (defensive against
        # future server versions that duplicate the field at the root)
        if dst not in out and src in meta:
            out[dst] = meta[src]
    return out


def _unwrap_mock_envelope(data: Any) -> Any:
    """Unwrap the PATCH /api/v1/mocks/{id} response envelope.

    The admin answers PATCH with ``{"message": "...", "mock": {...}}`` — both for
    an applied patch and for "No updates applied". Validating the envelope
    directly produced an all-None Mock and silently dropped the patched rows.
    A flat mock body is still accepted for older server builds.
    """
    if isinstance(data, dict) and isinstance(data.get("mock"), dict):
        return _unwrap_meta(data["mock"])
    return _unwrap_meta(data)


def _confirmed_item(
    requested: Mock | dict[str, Any], result: SaveMockResponse
) -> SaveMockResponse:
    expected = requested.get("id") if isinstance(requested, dict) else requested.id
    received = result.mock.id or result.id
    if (
        not received
        or (expected and received != expected)
        or (result.id and result.id != received)
        or ("success" in result.model_fields_set and not result.success)
    ):
        raise MockartyError("Mock save was not confirmed. Check saved IDs before retrying.")
    return result


class MockAPI(SyncAPIBase):
    """Synchronous Mock API resource."""

    def create(
        self, mock: Mock | dict[str, Any], intent: str | None = None
    ) -> SaveMockResponse:
        """Create a new mock. Returns whether a brand-new record was created.

        The response's ``is_new`` is true when a brand-new mock was created
        and false when an existing mock with the same id was replaced; the
        deprecated ``overwritten`` attribute mirrors the inverse.

        When a similar mock already exists the server returns HTTP 409
        ``duplicate_entity``. Pass ``intent="create_new"`` to keep both (e.g.
        several condition-differentiated mocks on one route) or
        ``intent="overwrite"`` to replace the existing one in place.
        """
        params = {"intent": intent} if intent else None
        resp = self._request("POST", "/api/v1/mocks", json=mock, params=params)
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("mock"), dict):
            data = dict(data)
            data["mock"] = _unwrap_meta(data["mock"])
        return SaveMockResponse.model_validate(data)

    def get(self, mock_id: str) -> Mock:
        """Retrieve a mock by its ID."""
        resp = self._request("GET", f"/api/v1/mocks/{mock_id}")
        return Mock.model_validate(_unwrap_meta(resp.json()))

    def list(
        self,
        *,
        namespace: str | None = None,
        tags: list[str] | None = None,
        search: str | None = None,
        folder_id: str | None = None,
        protocol: str | None = None,
        only_active: bool = False,
        offset: int = 0,
        limit: int = 50,
    ) -> Page[Mock]:
        """List mocks with optional filtering and pagination."""
        params: dict[str, Any] = {"offset": offset, "limit": limit}
        if namespace is not None:
            params["namespace"] = namespace
        if tags is not None:
            params["tags"] = ",".join(tags)
        if search is not None:
            params["search"] = search
        if folder_id is not None:
            params["folderId"] = folder_id
        if protocol is not None:
            params["protocol"] = protocol
        if only_active:
            params["onlyActive"] = "true"

        resp = self._request("GET", "/api/v1/mocks", params=params)
        return _decode_mock_list(resp.json(), offset, limit)

    def list_plugin_protocols(
        self, *, namespace: str | None = None
    ) -> PluginProtocolCatalogue:
        """List plugin protocol codecs active in a namespace."""
        params = {"namespace": namespace} if namespace is not None else None
        resp = self._request("GET", "/api/v1/plugin-protocols", params=params)
        return PluginProtocolCatalogue.model_validate(resp.json())

    def update(self, mock_id: str, mock: Mock | dict[str, Any]) -> Mock:
        """Update a mock by re-creating it (full replacement).

        The admin's PATCH endpoint applies only ``tags``, so this is the call
        that changes a mock's response, conditions, or any other field.
        """
        # Mockarty uses POST /api/v1/mocks with the same ID to update
        if isinstance(mock, dict):
            mock["id"] = mock_id
        else:
            mock.id = mock_id
        resp = self._request("POST", "/api/v1/mocks", json=mock)
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("mock"), dict):
            data = dict(data)
            data["mock"] = _unwrap_meta(data["mock"])
        result = SaveMockResponse.model_validate(data)
        return result.mock

    def patch(self, mock_id: str, patch: dict[str, Any]) -> Mock:
        """Partially update a mock. Sends only changed fields.

        Only ``tags`` is applied: the admin's PATCH handler binds the
        ``{"tags": [...]}`` body and ignores every other field. A patch carrying
        only ``response`` (e.g. a new ``statusCode``) is answered with HTTP 200
        ``{"message": "No updates applied", "mock": {...}}`` and the unchanged
        mock comes back — nothing is silently changed. Use :meth:`update` for a
        full replacement.
        """
        resp = self._request("PATCH", f"/api/v1/mocks/{mock_id}", json=patch)
        return Mock.model_validate(_unwrap_mock_envelope(resp.json()))

    def delete(self, mock_id: str) -> None:
        """Soft-delete a mock by ID."""
        self._request("DELETE", f"/api/v1/mocks/{mock_id}")

    def restore(self, mock_id: str) -> None:
        """Restore a previously soft-deleted mock.

        Routes through POST /api/v1/mocks/batch/restore with a single ID.
        The per-mock route is GET /mocks/{id}/restore (a write disguised as
        a GET); the batch action is the canonical, proven path the Go SDK
        also uses, so all three SDKs restore identically.
        """
        self._request(
            "POST", "/api/v1/mocks/batch/restore", json={"mockIds": [mock_id]}
        )

    def purge(self, mock_id: str) -> None:
        """Permanently delete a mock (cannot be restored)."""
        self._request("DELETE", f"/api/v1/mocks/{mock_id}/purge")

    def batch_create(
        self, mocks: list[Mock | dict[str, Any]]
    ) -> list[SaveMockResponse]:
        """Create mocks in order. Stop on the first unconfirmed save."""
        results: list[SaveMockResponse] = []
        for mock in mocks:
            results.append(_confirmed_item(mock, self.create(mock)))
        return results

    def batch_delete(self, ids: list[str]) -> None:
        """Delete multiple mocks by their IDs."""
        self._request("DELETE", "/api/v1/mocks/batch", json={"mockIds": ids})

    def batch_restore(self, ids: list[str]) -> None:
        """Restore multiple soft-deleted mocks."""
        self._request("POST", "/api/v1/mocks/batch/restore", json={"mockIds": ids})

    def logs(self, mock_id: str, offset: int = 0, limit: int = 50) -> MockLogs:
        """Retrieve request logs for a specific mock."""
        resp = self._request(
            "GET",
            f"/api/v1/mocks/{mock_id}/logs",
            params={"offset": offset, "limit": limit},
        )
        data = resp.json()

        if isinstance(data, list):
            logs = [RequestLog.model_validate(entry) for entry in data]
            return MockLogs(logs=logs, total=len(logs))

        if isinstance(data, dict):
            # Server returns model.LogsMock -> {"id", "requests": [...]}.
            # "requests" is the real key; logs/items kept as forward-compat
            # fallbacks so a future envelope rename doesn't silently zero out.
            raw_logs = (
                data.get("requests") or data.get("logs") or data.get("items") or []
            )
            logs = [RequestLog.model_validate(entry) for entry in raw_logs]
            return MockLogs(logs=logs, total=data.get("total", len(logs)))

        return MockLogs()

    def list_versions(self, mock_id: str) -> list[MockVersion]:
        """List a mock's version history, newest first.

        Wire shape: ``{mock_id, versions: [...], count}``. The rows are
        revision records, not mocks — the mock body of a revision hangs off
        ``.mock``. (The envelope used to be treated as a bare list, so this
        silently returned ``[]`` for every mock that had a history.)
        """
        resp = self._request("GET", f"/api/v1/mocks/{mock_id}/versions")
        return _parse_versions(resp.json())

    def get_version(self, mock_id: str, version: int) -> MockVersion:
        """Get a specific revision of a mock.

        Wire shape: ``{version: {...}, previous_version: {...}}``. Use
        :meth:`get_version_with_previous` when the preceding revision is
        needed for a diff.
        """
        current, _ = self.get_version_with_previous(mock_id, version)
        return current

    def get_version_with_previous(
        self, mock_id: str, version: int
    ) -> tuple[MockVersion, Optional[MockVersion]]:
        """Get a revision together with the one before it (None for v1)."""
        resp = self._request("GET", f"/api/v1/mocks/{mock_id}/versions/{version}")
        return _parse_version_envelope(resp.json(), mock_id, version)

    def restore_version(self, mock_id: str, version: int) -> None:
        """Restore a mock to a specific version."""
        self._request("POST", f"/api/v1/mocks/{mock_id}/versions/{version}/restore")

    def delete_logs(self, mock_id: str) -> None:
        """Delete all request logs for a mock."""
        self._request("DELETE", f"/api/v1/mocks/{mock_id}/logs")

    def copy_to_namespace(self, ids: list[str], target_namespace: str) -> None:
        """Copy mocks to another namespace."""
        self._request(
            "POST",
            "/api/v1/mocks/copy-to-namespace",
            json={"mockIds": ids, "targetNamespace": target_namespace},
        )

    def move_to_folder(self, ids: list[str], folder_id: str | None) -> None:
        """Move mocks to a folder."""
        self._request(
            "PATCH",
            "/api/v1/mocks/batch/move",
            json={"mockIds": ids, "folderId": folder_id},
        )

    def batch_update_tags(self, ids: list[str], tags: list[str]) -> None:
        """Batch update tags for multiple mocks."""
        self._request(
            "PATCH",
            "/api/v1/mocks/batch/tags",
            json={"mockIds": ids, "tagsToAdd": tags},
        )


    def get_chain(self, chain_id: str) -> list[Mock]:
        """Get all mocks in a chain by chain ID."""
        resp = self._request("GET", f"/api/v1/mocks/chains/{chain_id}")
        data = resp.json()
        if isinstance(data, list):
            return [Mock.model_validate(m) for m in data]
        return []

    def delete_chain(self, chain_id: str) -> None:
        """Delete all mocks in a chain."""
        self._request("DELETE", f"/api/v1/mocks/chains/{chain_id}")


class AsyncMockAPI(AsyncAPIBase):
    """Asynchronous Mock API resource."""

    async def create(
        self, mock: Mock | dict[str, Any], intent: str | None = None
    ) -> SaveMockResponse:
        """Create a new mock.

        When a similar mock already exists the server returns HTTP 409
        ``duplicate_entity``. Pass ``intent="create_new"`` to keep both, or
        ``intent="overwrite"`` to replace the existing one in place.
        """
        params = {"intent": intent} if intent else None
        resp = await self._request("POST", "/api/v1/mocks", json=mock, params=params)
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("mock"), dict):
            data = dict(data)
            data["mock"] = _unwrap_meta(data["mock"])
        return SaveMockResponse.model_validate(data)

    async def get(self, mock_id: str) -> Mock:
        """Retrieve a mock by its ID."""
        resp = await self._request("GET", f"/api/v1/mocks/{mock_id}")
        return Mock.model_validate(_unwrap_meta(resp.json()))

    async def list(
        self,
        *,
        namespace: str | None = None,
        tags: list[str] | None = None,
        search: str | None = None,
        folder_id: str | None = None,
        protocol: str | None = None,
        only_active: bool = False,
        offset: int = 0,
        limit: int = 50,
    ) -> Page[Mock]:
        """List mocks with optional filtering and pagination."""
        params: dict[str, Any] = {"offset": offset, "limit": limit}
        if namespace is not None:
            params["namespace"] = namespace
        if tags is not None:
            params["tags"] = ",".join(tags)
        if search is not None:
            params["search"] = search
        if folder_id is not None:
            params["folderId"] = folder_id
        if protocol is not None:
            params["protocol"] = protocol
        if only_active:
            params["onlyActive"] = "true"

        resp = await self._request("GET", "/api/v1/mocks", params=params)
        return _decode_mock_list(resp.json(), offset, limit)

    async def list_plugin_protocols(
        self, *, namespace: str | None = None
    ) -> PluginProtocolCatalogue:
        """List plugin protocol codecs active in a namespace."""
        params = {"namespace": namespace} if namespace is not None else None
        resp = await self._request(
            "GET", "/api/v1/plugin-protocols", params=params
        )
        return PluginProtocolCatalogue.model_validate(resp.json())

    async def update(self, mock_id: str, mock: Mock | dict[str, Any]) -> Mock:
        """Update a mock by re-creating it (full replacement).

        The admin's PATCH endpoint applies only ``tags``, so this is the call
        that changes a mock's response, conditions, or any other field.
        """
        if isinstance(mock, dict):
            mock["id"] = mock_id
        else:
            mock.id = mock_id
        resp = await self._request("POST", "/api/v1/mocks", json=mock)
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("mock"), dict):
            data = dict(data)
            data["mock"] = _unwrap_meta(data["mock"])
        result = SaveMockResponse.model_validate(data)
        return result.mock

    async def patch(self, mock_id: str, patch: dict[str, Any]) -> Mock:
        """Partially update a mock. Sends only changed fields.

        Only ``tags`` is applied: the admin's PATCH handler binds the
        ``{"tags": [...]}`` body and ignores every other field. A patch carrying
        only ``response`` (e.g. a new ``statusCode``) is answered with HTTP 200
        ``{"message": "No updates applied", "mock": {...}}`` and the unchanged
        mock comes back — nothing is silently changed. Use :meth:`update` for a
        full replacement.
        """
        resp = await self._request("PATCH", f"/api/v1/mocks/{mock_id}", json=patch)
        return Mock.model_validate(_unwrap_mock_envelope(resp.json()))

    async def delete(self, mock_id: str) -> None:
        """Soft-delete a mock by ID."""
        await self._request("DELETE", f"/api/v1/mocks/{mock_id}")

    async def restore(self, mock_id: str) -> None:
        """Restore a previously soft-deleted mock.

        Routes through POST /api/v1/mocks/batch/restore with a single ID —
        the canonical path the Go SDK uses, so all SDKs restore identically.
        """
        await self._request(
            "POST", "/api/v1/mocks/batch/restore", json={"mockIds": [mock_id]}
        )

    async def purge(self, mock_id: str) -> None:
        """Permanently delete a mock."""
        await self._request("DELETE", f"/api/v1/mocks/{mock_id}/purge")

    async def batch_create(
        self, mocks: list[Mock | dict[str, Any]]
    ) -> list[SaveMockResponse]:
        """Create mocks in order. Stop on the first unconfirmed save."""
        results: list[SaveMockResponse] = []
        for mock in mocks:
            results.append(_confirmed_item(mock, await self.create(mock)))
        return results

    async def batch_delete(self, ids: list[str]) -> None:
        """Delete multiple mocks."""
        await self._request("DELETE", "/api/v1/mocks/batch", json={"mockIds": ids})

    async def batch_restore(self, ids: list[str]) -> None:
        """Restore multiple soft-deleted mocks."""
        await self._request(
            "POST", "/api/v1/mocks/batch/restore", json={"mockIds": ids}
        )

    async def logs(self, mock_id: str, offset: int = 0, limit: int = 50) -> MockLogs:
        """Retrieve request logs for a specific mock."""
        resp = await self._request(
            "GET",
            f"/api/v1/mocks/{mock_id}/logs",
            params={"offset": offset, "limit": limit},
        )
        data = resp.json()

        if isinstance(data, list):
            logs = [RequestLog.model_validate(entry) for entry in data]
            return MockLogs(logs=logs, total=len(logs))

        if isinstance(data, dict):
            # Server returns model.LogsMock -> {"id", "requests": [...]}.
            # "requests" is the real key; logs/items kept as forward-compat
            # fallbacks so a future envelope rename doesn't silently zero out.
            raw_logs = (
                data.get("requests") or data.get("logs") or data.get("items") or []
            )
            logs = [RequestLog.model_validate(entry) for entry in raw_logs]
            return MockLogs(logs=logs, total=data.get("total", len(logs)))

        return MockLogs()

    async def list_versions(self, mock_id: str) -> list[MockVersion]:
        """List a mock's version history, newest first (see the sync twin)."""
        resp = await self._request("GET", f"/api/v1/mocks/{mock_id}/versions")
        return _parse_versions(resp.json())

    async def get_version(self, mock_id: str, version: int) -> MockVersion:
        """Get a specific revision of a mock (see the sync twin)."""
        current, _ = await self.get_version_with_previous(mock_id, version)
        return current

    async def get_version_with_previous(
        self, mock_id: str, version: int
    ) -> tuple[MockVersion, Optional[MockVersion]]:
        """Get a revision together with the one before it (None for v1)."""
        resp = await self._request("GET", f"/api/v1/mocks/{mock_id}/versions/{version}")
        return _parse_version_envelope(resp.json(), mock_id, version)

    async def restore_version(self, mock_id: str, version: int) -> None:
        """Restore a mock to a specific version."""
        await self._request(
            "POST", f"/api/v1/mocks/{mock_id}/versions/{version}/restore"
        )

    async def delete_logs(self, mock_id: str) -> None:
        """Delete all request logs for a mock."""
        await self._request("DELETE", f"/api/v1/mocks/{mock_id}/logs")

    async def copy_to_namespace(self, ids: list[str], target_namespace: str) -> None:
        """Copy mocks to another namespace."""
        await self._request(
            "POST",
            "/api/v1/mocks/copy-to-namespace",
            json={"mockIds": ids, "targetNamespace": target_namespace},
        )

    async def move_to_folder(self, ids: list[str], folder_id: str | None) -> None:
        """Move mocks to a folder."""
        await self._request(
            "PATCH",
            "/api/v1/mocks/batch/move",
            json={"mockIds": ids, "folderId": folder_id},
        )

    async def batch_update_tags(self, ids: list[str], tags: list[str]) -> None:
        """Batch update tags for multiple mocks."""
        await self._request(
            "PATCH",
            "/api/v1/mocks/batch/tags",
            json={"mockIds": ids, "tagsToAdd": tags},
        )

    async def get_chain(self, chain_id: str) -> list[Mock]:
        """Get all mocks in a chain by chain ID."""
        resp = await self._request("GET", f"/api/v1/mocks/chains/{chain_id}")
        data = resp.json()
        if isinstance(data, list):
            return [Mock.model_validate(m) for m in data]
        return []

    async def delete_chain(self, chain_id: str) -> None:
        """Delete all mocks in a chain."""
        await self._request("DELETE", f"/api/v1/mocks/chains/{chain_id}")
