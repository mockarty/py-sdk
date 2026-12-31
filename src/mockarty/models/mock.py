# Copyright (c) 2026 Mockarty. All rights reserved.
# SPDX-License-Identifier: MIT

"""Core mock models matching the Mockarty server API."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator

from mockarty.models.contexts import (
    GraphQLRequestContext,
    GrpcRequestContext,
    HttpRequestContext,
    KafkaRequestContext,
    MCPRequestContext,
    RabbitMQRequestContext,
    SmtpRequestContext,
    SoapRequestContext,
    SocketRequestContext,
    SSERequestContext,
)


class SSEEvent(BaseModel):
    """A single event in an SSE event chain."""

    event_name: Optional[str] = Field(None, alias="eventName")
    data: Optional[Any] = None
    delay: Optional[int] = None
    id: Optional[str] = None
    retry: Optional[int] = None
    template_path: Optional[str] = Field(None, alias="templatePath")

    model_config = {"populate_by_name": True}


class SSEEventChain(BaseModel):
    """Chain of SSE events for streaming responses."""

    events: Optional[list[SSEEvent]] = None
    loop: Optional[bool] = None
    loop_delay: Optional[int] = Field(None, alias="loopDelay")
    heartbeat: Optional[int] = None
    max_loops: Optional[int] = Field(None, alias="maxLoops")
    max_time: Optional[int] = Field(None, alias="maxTime")
    log_batch: Optional[int] = Field(None, alias="logBatch")

    model_config = {"populate_by_name": True}


class GraphQLErrorLocation(BaseModel):
    """Location of a GraphQL error in the query."""

    line: int = 0
    column: int = 0


class GraphQLError(BaseModel):
    """GraphQL error per the June 2018 spec."""

    message: str = ""
    path: Optional[list[Any]] = None
    locations: Optional[list[GraphQLErrorLocation]] = None
    extensions: Optional[dict[str, Any]] = None


class SOAPFault(BaseModel):
    """SOAP 1.1 fault structure."""

    fault_code: str = Field("", alias="faultCode")
    fault_string: str = Field("", alias="faultString")
    fault_actor: Optional[str] = Field(None, alias="faultActor")
    detail: Optional[str] = None
    http_status: Optional[int] = Field(None, alias="httpStatus")

    model_config = {"populate_by_name": True}


class ErrorDetails(BaseModel):
    """Structured error detail (gRPC rich error model)."""

    type: Optional[str] = None
    details: Optional[dict[str, Any]] = None


class ResponseScript(BaseModel):
    """A JavaScript scripted response: the code receives ``request`` and fills
    ``response`` when the mock is hit. See the Scripted Responses guide."""

    code: str
    language: Optional[str] = None
    timeout_ms: Optional[int] = Field(None, alias="timeoutMs")
    allow_net: Optional[bool] = Field(None, alias="allowNet")

    model_config = {"populate_by_name": True}


class ContentResponse(BaseModel):
    """The response body and metadata a mock returns.

    Maps to the server ``ContentResponse`` struct.
    """

    headers: Optional[dict[str, list[str]]] = None
    status_code: Optional[int] = Field(None, alias="statusCode")
    decode: Optional[str] = None
    payload: Optional[Any] = None
    payload_template_path: Optional[str] = Field(None, alias="payloadTemplatePath")
    error: Optional[str] = None
    error_details: Optional[list[ErrorDetails]] = Field(None, alias="errorDetails")
    delay: Optional[int] = None
    sse_event_chain: Optional[SSEEventChain] = Field(None, alias="sseEventChain")
    graphql_errors: Optional[list[GraphQLError]] = Field(None, alias="graphqlErrors")
    soap_fault: Optional[SOAPFault] = Field(None, alias="soapFault")
    script: Optional[ResponseScript] = None
    mcp_is_error: Optional[bool] = Field(None, alias="mcpIsError")

    model_config = {"populate_by_name": True}


class OneOf(BaseModel):
    """Multiple response variants returned in order or randomly."""

    order: str = "order"
    offset: int = Field(0, alias="offset")
    responses: Optional[list[ContentResponse]] = None

    model_config = {"populate_by_name": True}


class Proxy(BaseModel):
    """Proxy configuration to forward requests to a real service."""

    target: Optional[str] = None


class Callback(BaseModel):
    """Webhook / messaging callback triggered after mock resolution.

    Supports HTTP, Kafka, and RabbitMQ callback types.
    """

    type: Optional[str] = None
    url: Optional[str] = None
    method: Optional[str] = None
    headers: Optional[dict[str, str]] = None
    body: Optional[Any] = None
    timeout: Optional[int] = None
    retry_count: Optional[int] = Field(None, alias="retryCount")
    retry_delay: Optional[int] = Field(None, alias="retryDelay")
    async_: Optional[bool] = Field(None, alias="async")
    trigger: Optional[str] = None
    # Kafka-specific
    kafka_brokers: Optional[str] = Field(None, alias="kafkaBrokers")
    kafka_topic: Optional[str] = Field(None, alias="kafkaTopic")
    kafka_key: Optional[str] = Field(None, alias="kafkaKey")
    kafka_username: Optional[str] = Field(None, alias="kafkaUsername")
    kafka_password: Optional[str] = Field(None, alias="kafkaPassword")
    kafka_use_sasl: Optional[bool] = Field(None, alias="kafkaUseSASL")
    kafka_use_tls: Optional[bool] = Field(None, alias="kafkaUseTLS")
    # RabbitMQ-specific
    rabbit_url: Optional[str] = Field(None, alias="rabbitURL")
    rabbit_exchange: Optional[str] = Field(None, alias="rabbitExchange")
    rabbit_routing_key: Optional[str] = Field(None, alias="rabbitRoutingKey")
    rabbit_queue: Optional[str] = Field(None, alias="rabbitQueue")
    rabbit_mandatory: Optional[bool] = Field(None, alias="rabbitMandatory")

    model_config = {"populate_by_name": True}


class Extract(BaseModel):
    """Extract configuration for storing values from requests into stores."""

    m_store: Optional[dict[str, Any]] = Field(None, alias="mStore")
    c_store: Optional[dict[str, Any]] = Field(None, alias="cStore")
    g_store: Optional[dict[str, Any]] = Field(None, alias="gStore")

    model_config = {"populate_by_name": True}


class Mock(BaseModel):
    """The primary mock definition object.

    A mock pairs request-matching contexts (HTTP, gRPC, MCP, etc.) with
    response definitions and optional features such as TTL, priority,
    callbacks, and store extraction.

    JSON field aliases match the server API exactly.
    """

    id: Optional[str] = None
    chain_id: Optional[str] = Field(None, alias="chainId")
    namespace: Optional[str] = None
    path_prefix: Optional[str] = Field(None, alias="pathPrefix")
    server_name: Optional[str] = Field(None, alias="serverName")
    # Protocol contexts
    http: Optional[HttpRequestContext] = None
    grpc: Optional[GrpcRequestContext] = None
    mcp: Optional[MCPRequestContext] = None
    socket: Optional[SocketRequestContext] = None
    soap: Optional[SoapRequestContext] = None
    graphql: Optional[GraphQLRequestContext] = None
    sse: Optional[SSERequestContext] = None
    kafka: Optional[KafkaRequestContext] = None
    rabbitmq: Optional[RabbitMQRequestContext] = None
    smtp: Optional[SmtpRequestContext] = None
    # Response
    response: Optional[ContentResponse] = None
    one_of: Optional[OneOf] = Field(None, alias="oneOf")
    proxy: Optional[Proxy] = None
    callbacks: Optional[list[Callback]] = Field(None, alias="webhooks")
    # Lifecycle
    ttl: Optional[int] = None
    use_limiter: Optional[int] = Field(None, alias="useLimiter")
    use_counter: Optional[int] = Field(None, alias="useCounter")
    created_at: Optional[int] = Field(None, alias="createdAt")
    last_use: Optional[int] = Field(None, alias="lastUse")
    expire_at: Optional[int] = Field(None, alias="expireAt")
    closed_at: Optional[int] = Field(None, alias="closedAt")
    @model_validator(mode="before")
    @classmethod
    def read_lifecycle_metadata(cls, value: Any) -> Any:
        """Read GET's audit envelope without changing caller-owned input."""
        if isinstance(value, dict) and value.get("closedAt") is None and value.get("closed_at") is None:
            meta = value.get("_meta")
            if isinstance(meta, dict) and meta.get("closedAt") is not None:
                value = {**value, "closedAt": meta["closedAt"]}
        return value

    # Organization
    priority: Optional[int] = None
    tags: Optional[list[str]] = None
    folder_id: Optional[str] = Field(None, alias="folderId")
    # Stores
    extract: Optional[Extract] = None
    mock_store: Optional[dict[str, Any]] = Field(None, alias="mStore")

    model_config = {"populate_by_name": True}


class MockVersion(BaseModel):
    """One entry of a mock's version history.

    The server stores the mock body of every revision alongside the revision
    metadata, so a version row is NOT a :class:`Mock` — the mock itself lives
    on :attr:`mock`. Decoding rows straight into ``Mock`` produced entries
    whose ``id`` was the version-row id and whose body was empty.
    """

    id: Optional[str] = None
    mock_id: Optional[str] = Field(None, alias="mock_id")
    version: int = 0
    """Revision number, as passed to ``get_version`` / ``restore_version``."""
    mock: Optional[Mock] = None
    """The mock body as it was at this revision."""
    tags: Optional[list[str]] = None
    lifecycle_state: Optional[str] = Field(None, alias="lifecycle_state")
    environment: Optional[str] = None
    created_at: Optional[int] = Field(None, alias="created_at")
    created_by: Optional[str] = Field(None, alias="created_by")
    created_by_email: Optional[str] = Field(None, alias="created_by_email")
    modified_by: Optional[str] = Field(None, alias="modified_by")
    modified_by_email: Optional[str] = Field(None, alias="modified_by_email")
    closed_at: Optional[int] = Field(None, alias="closed_at")

    model_config = {"populate_by_name": True}


class PluginProtocol(BaseModel):
    """One active plugin-supplied codec served by the unified listener."""

    key: str
    name: str
    description: Optional[str] = None
    transport: str
    magic: str
    plugin_id: str = Field(alias="pluginId")
    mock_protocol: str = Field(alias="mockProtocol")
    server_name: str = Field(alias="serverName")

    model_config = {"populate_by_name": True}


class PluginProtocolCatalogue(BaseModel):
    """Namespace-scoped catalogue returned by ``list_plugin_protocols``."""

    protocols: list[PluginProtocol] = Field(default_factory=list)
    listener: str = ""
    usage: str = ""
    count: int = 0


class SaveMockResponse(BaseModel):
    """Response returned by the mock create/update endpoint.

    Wire shape (admin node, ``POST /api/v1/mocks``). As of 2026-06-21 (G2
    envelope unification) the server emits the mock's fields at the TOP LEVEL
    — matching ``GET /mocks/:id`` — and retains the ``mock`` wrapper as a
    deprecated mirror for one release cycle::

        {
          "id":      "<mock-id>",
          "name":    "...", "method": "...", ...   # flat mock fields (new)
          "mock":    {...full mock...},            # deprecated wrapper (kept)
          "isNew":   <true|false>,   # true = a brand-new mock was created
          "success": true,
          "message": "Mock created successfully"
        }

    This model reads ``mock`` when present and falls back to reconstructing it
    from the top-level fields, so it parses both the legacy wrapped shape and a
    future flat-only server.

    ``isNew`` follows the admin's meaning (server fix MOCK-41, 2026-07-13):
    true when the call created a brand-new mock, false when it replaced an
    existing mock with the same id. The deprecated ``overwritten`` attribute
    is its inverse (true = an existing mock was replaced) and is derived by
    the after-validator, so existing call sites that read "was overwrite"
    keep getting the right value. A legacy wire shape carrying only
    ``overwritten`` (never emitted by the admin) is still accepted and read
    as the "was overwrite" flag directly.
    """

    mock: Mock = Field(default_factory=Mock)
    id: Optional[str] = None
    message: Optional[str] = None
    is_new: bool = Field(False, alias="isNew")
    # ``overwritten`` is the deprecated inverse of ``is_new`` (true = an
    # existing mock was replaced), derived after model_validate so legacy
    # callers that read "was overwrite" keep the right value. On input it is
    # still accepted as the legacy alias.
    overwritten: bool = False
    success: bool = False

    model_config = {"populate_by_name": True}

    @model_validator(mode="before")
    @classmethod
    def _accept_legacy_overwritten(cls, data: Any) -> Any:
        """Reconcile the canonical ``isNew`` field with the legacy
        ``overwritten`` alias. ``isNew`` is true for a brand-new mock and
        false when an existing mock with the same id was replaced; the legacy
        ``overwritten`` flag is its inverse. Resolution rules:

        * Only ``overwritten`` present → ``isNew = not overwritten``.
        * Only ``isNew`` (or snake-case ``is_new``) present → kept as-is.
        * Both present and consistent (``isNew == not overwritten``) → kept.
        * Both present and inconsistent → raise ``ValueError`` so the caller
          learns about the wire-shape inconsistency instead of silently
          dropping the legacy value.
        """
        if not isinstance(data, dict):
            return data
        # G2 flat-shape fallback: when the server omits the deprecated "mock"
        # wrapper (future flat-only response), reconstruct it from the
        # top-level mock fields so `.mock` stays populated. Status/envelope
        # keys are excluded — everything else is a mock field.
        if "mock" not in data:
            # NOTE: "id" is NOT an envelope key here — in the flat shape the
            # top-level "id" IS the mock's id, so it must flow into the
            # reconstructed mock. The envelope's own identifier is "mockId"
            # (convert endpoint), which stays excluded.
            envelope_keys = {
                "message", "isNew", "is_new", "overwritten", "success",
                "mockId", "protocol", "requestId", "warning",
                "shadowsProxyMockId", "_meta",
            }
            flat = {k: v for k, v in data.items() if k not in envelope_keys}
            if flat:
                data = dict(data)
                data["mock"] = flat
        canonical_key = (
            "isNew" if "isNew" in data else ("is_new" if "is_new" in data else None)
        )
        legacy_present = "overwritten" in data
        if canonical_key is None and legacy_present:
            data = dict(data)
            data["isNew"] = not bool(data["overwritten"])
        elif canonical_key is not None and legacy_present:
            # Legacy ``overwritten`` is the inverse of the canonical isNew:
            # isNew=true pairs with overwritten=false, isNew=false with
            # overwritten=true.
            if bool(data[canonical_key]) == bool(data["overwritten"]):
                raise ValueError(
                    f"SaveMockResponse received conflicting fields: "
                    f"{canonical_key}={data[canonical_key]!r} but "
                    f"overwritten={data['overwritten']!r} "
                    f"(overwritten is the deprecated inverse of {canonical_key})."
                )
        return data

    @model_validator(mode="after")
    def _mirror_is_new_to_overwritten(self) -> "SaveMockResponse":
        self.overwritten = not self.is_new
        return self
