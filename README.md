<p align="center">
  <img src="https://raw.githubusercontent.com/mockarty/py-sdk/main/logo.svg" alt="Mockarty" width="400">
</p>

<h1 align="center">Python SDK</h1>

<p align="center">
  Official Python client library for <a href="https://mockarty.ru">Mockarty</a> — a multi-protocol mock server for HTTP, gRPC, MCP, GraphQL, SOAP, SSE, WebSocket, Kafka, RabbitMQ, and SMTP.
</p>

<p align="center">
  <a href="https://pypi.org/project/mockarty/"><img src="https://img.shields.io/pypi/v/mockarty" alt="PyPI"></a>
  <a href="https://pypi.org/project/mockarty/"><img src="https://img.shields.io/pypi/pyversions/mockarty" alt="Python"></a>
  <a href="https://github.com/mockarty/py-sdk/blob/main/LICENSE"><img src="https://img.shields.io/github/license/mockarty/py-sdk" alt="License"></a>
</p>

## Installation

```bash
python -m pip install 'mockarty==0.4.0rc1'
```

This command pins the published 0.4 preview. For async HTTP/2 support, use the same version with the async extra.

```bash
python -m pip install 'mockarty[async]==0.4.0rc1'
```

## Quick Start

### Synchronous Client

```python
from mockarty import MockartyClient, MockBuilder, AssertAction

# Create a client
client = MockartyClient(
    base_url="http://localhost:5770",
    api_key="your-api-key",
    namespace="sandbox",
)

# Create a mock using the builder
mock = (
    MockBuilder.http("/api/users/:id", "GET")
    .id("user-get")
    .respond(200, body={"id": "$.pathParam.id", "name": "$.fake.FirstName"})
    .ttl(3600)
    .build()
)

result = client.mocks.create(mock)
print(f"Created mock: {result.mock.id}")

# List mocks
page = client.mocks.list(namespace="sandbox", limit=10)
for m in page.items:
    print(f"  {m.id}")

# PATCH applies tags only — anything else (response, conditions) is ignored by
# the server and comes back unchanged as "No updates applied".
tagged = client.mocks.patch("user-get", {"tags": ["auth", "smoke"]})
# Use update() for a full replacement of any other field.
replaced = client.mocks.update("user-get", mock)

# Discover active plugin wire codecs and their Socket routing name.
protocols = client.mocks.list_plugin_protocols(namespace="sandbox")
print([item.server_name for item in protocols.protocols])

# Health check
health = client.health.check()
print(f"Status: {health.status}")

client.close()
```

### Async Client

```python
import asyncio
from mockarty import AsyncMockartyClient, MockBuilder

async def main():
    async with AsyncMockartyClient(base_url="http://localhost:5770") as client:
        mock = MockBuilder.http("/api/hello", "GET").respond(200, body={"msg": "hello"}).build()
        result = await client.mocks.create(mock)
        print(f"Created: {result.mock.id}")

asyncio.run(main())
```

### Context Manager

```python
with MockartyClient() as client:
    client.mocks.create(mock)
    # client.close() is called automatically
```

### Mock Builder

```python
from mockarty import MockBuilder, AssertAction

# HTTP mock with conditions
mock = (
    MockBuilder.http("/api/orders", "POST")
    .id("create-order")
    .namespace("production")
    .tags("orders", "v2")
    .priority(10)
    .condition("$.body.amount", AssertAction.NOT_EMPTY)
    .header_condition("Authorization", AssertAction.NOT_EMPTY)
    .respond(201, body={
        "orderId": "$.fake.UUID",
        "amount": "$.req.amount",
        "status": "created",
    })
    .callback("https://webhook.site/test", method="POST", body={"event": "order.created"})
    .ttl(7200)
    .build()
)

# gRPC mock
grpc_mock = (
    MockBuilder.grpc("user.UserService", "GetUser")
    .id("grpc-get-user")
    .condition("$.id", AssertAction.NOT_EMPTY)
    .respond(200, body={"id": "$.req.id", "name": "$.fake.FirstName"})
    .build()
)

# MCP mock
mcp_mock = (
    MockBuilder.mcp("get_weather")
    .id("mcp-weather")
    .respond(200, body={"temperature": 22, "city": "$.req.city"})
    .build()
)
```

### Working with Stores

```python
with MockartyClient() as client:
    # Global store
    client.stores.global_set("counter", 0)
    data = client.stores.global_get()
    print(data)  # {"counter": 0}

    # Chain store
    client.stores.chain_set("order-flow", "orderId", "abc-123")
    chain_data = client.stores.chain_get("order-flow")
    print(chain_data)  # {"orderId": "abc-123"}
```

### Error Handling

```python
from mockarty import MockartyClient
from mockarty.errors import MockartyNotFoundError, MockartyAPIError

client = MockartyClient()
try:
    mock = client.mocks.get("non-existent")
except MockartyNotFoundError:
    print("Mock not found")
except MockartyAPIError as e:
    print(f"API error {e.status_code}: {e.message}")
```

## Configuration

The client reads these environment variables as defaults:

| Variable | Description | Default |
|---|---|---|
| `MOCKARTY_BASE_URL` | Mockarty server URL | `http://localhost:5770` |
| `MOCKARTY_API_KEY` | API authentication key | `None` |

## Fluent Tester DSL

For end-to-end tests that exercise multiple protocols, the
`mockarty.tester` sub-package provides a fluent chain that mirrors the
Go SDK 1:1 — so the same test reads identically across Go / Python /
Java codebases:

```python
from mockarty.tester import Tester

def test_user_signup():
    with Tester(base_url="http://localhost:8080") as t:
        (t.http().post("/signup")
            .json({"email": "a@b.c"})
            .expect_status(201)
            .extract("$.token", "token"))
        (t.http().get("/me")
            .header("Authorization", "Bearer {{token}}")
            .expect_status(200)
            .expect_json_path("$.email", "a@b.c"))
        t.graphql("/gql").query(
            "{ me { id } }", None,
        ).expect_status(200).expect_no_errors()

        assert t.ok(), t.errors()
```

Vocabulary: `expect_status`, `expect_header`, `expect_body_contains`,
`expect_json_path`, `expect_json_array_len`, `extract`. Each chain
emits one step record; group with `wrap(t, "name", fn)`, retry with
`eventually(t, within, interval, fn)`, fan out with
`parallel(t, branch_a, branch_b)`.

### Upload to TCM external runs

Ship a Tester chain as a TCM external run in one call:

```python
from mockarty import MockartyClient
from mockarty.tester import Tester, to_report_kwargs

with MockartyClient(base_url="http://...", api_key="...", namespace="qa") as client:
    with Tester(base_url="http://localhost:8080") as t:
        t.http().get("/me").expect_status(200)

        client.external_runs.report(
            **to_report_kwargs(t, case_name="me-endpoint", auto_create=True),
        )
```

`to_report_kwargs(t, **opts)` maps the Tester report to the
`ExternalRunsAPI.report()` kwargs shape: per-step
`protocol/method/url/statusOrCode` go into `metadata`, multi-failure
errors join with `"; "`, ISO-8601 UTC timestamps. Same vocabulary as
the Go (`tester.ToExternalRun`) and Java (`ExternalRunBridge`) SDKs.

### Sync the test inventory to TCM (discovery)

Where `external_runs` ships per-test *results*, **discovery** ships the
full *inventory* of tests your suite knows about so the TCM catalogue
mirrors the code base — including tests that didn't run. New tests are
created, existing ones keep their human-authored metadata, and (with
`prune_missing=True`) tests removed from the code are marked orphaned.

```python
from mockarty import DiscoveryCase, MockartyClient

with MockartyClient(base_url="http://...", api_key="...", namespace="qa") as client:
    result = client.discovery.sync(
        source="pytest:auth-suite",   # scope key; pruning is scoped to it
        cases=[
            DiscoveryCase(
                full_name="tests/auth_test.py::test_login",  # deterministic identity
                name="test_login",
                suite="auth",
                source_ref="tests/auth_test.py:12",
                labels=["smoke"],
            ),
        ],
        framework="pytest",
        prune_missing=True,
    )
    print(result.created, result.updated, result.orphaned, result.total)
```

Or let the bundled pytest plugin build the manifest from every collected
item for you — opt in with the `--mockarty-discover` flag:

```bash
MOCKARTY_BASE_URL=http://... MOCKARTY_API_KEY=... \
    pytest --mockarty-discover --mockarty-discover-source pytest:auth-suite
```

Add `--mockarty-discover-prune` to orphan tests removed from the code.
The plugin is dormant until the flag (or `MOCKARTY_DISCOVER=1`) is set.

## Protocol Clients

Beyond *configuring* mocks, the SDK ships test clients to *drive* the
system under test for SOAP / GraphQL / SSE / WebSocket — each captures
every call as a TCM step so the external run shows a per-call timeline:

- `mockarty.protocols.soap`      — SOAP 1.1 / 1.2 with stdlib XML parsing
- `mockarty.protocols.graphql`   — GraphQL with auto operation-name extraction
- `mockarty.protocols.sse`       — Server-Sent Events (WHATWG parser, `collect` + `stream`)
- `mockarty.protocols.websocket` — WebSocket via the optional `protocols` extra
- `mockarty.protocols.telemetry` — shared `Step` / `AccumulatingRecorder`

```python
from mockarty import Client
from mockarty.protocols import AccumulatingRecorder
from mockarty.protocols.graphql import GraphQLClient

client = Client("http://localhost:5770", api_token="...")
rec = AccumulatingRecorder()

gql = GraphQLClient("http://app/graphql", recorder=rec)
gql.execute("query GetUser { user { id } }")

# At test finish, push the captured timeline:
client.external_runs.report(case_name="my case", auto_create=True, status="passed", steps=rec.steps())
```

For WebSocket support:

```bash
python -m pip install "mockarty[protocols]==0.4.0rc1"
```

Full cross-language reference (Python / Go / Java side-by-side, every
protocol, options, classification rules, troubleshooting):
**[SDK Protocol Clients](https://mockarty.ru/docs/sdk-protocol-clients)**.

## MCP Client

Drive Mockarty's agent-facing tool surface programmatically over the admin
node's Model Context Protocol endpoint — list the tools the server exposes and
call them with typed arguments. Reuses the client's server URL + API key; tool
licensing is enforced server-side. Handshake, session, and JSON/SSE framing are
handled for you.

```python
mcp = client.mcp
for tool in mcp.list_tools():          # discover available tools
    print(tool.name, tool.description)

result = mcp.call_tool("list_mocks", {})
print(result.text)                      # JSON result text
```

Async: `await async_client.mcp.list_tools()`. See `examples/mcp_client.py`.

## Agent Tasks (submit-and-wait)

Dispatch a free-form task into Mockarty's autonomous agent network and block
for its result:

```python
task = client.agent_tasks.submit_and_wait(
    {"title": "audit", "prompt": "Fuzz the /users API and summarise"})
print(task["result"])   # MockartyTaskError is raised if the task fails/cancels
```

## Issue Tracker (task automation)

Create/read/update/transition issues, comment, search, claim the next issue,
and manage projects/sprints:

```python
it = client.issue_tracker
issue = it.create_issue({"projectId": pid, "type": "bug", "title": "500 on /pay"})
it.add_comment(issue["id"], "repro attached")
it.move_issue(issue["id"], "in_progress")
it.update_issue(issue["id"], {"type": "task"})  # filed as the wrong type? change it
nxt = it.next_issue(assigneeId=me)
```

## Test Case Management (TCM)

Author cases, run them, poll case-runs, file defects, manage folders +
attachments:

```python
tcm = client.tcm
case = tcm.create_case({"folderId": fid, "name": "Checkout smoke"})
run = tcm.run_case(case["id"])
cr = tcm.get_case_run(run["id"])
if cr["status"] == "failed":
    tcm.create_defect({"title": "checkout broke", "caseRunId": run["id"]})
```

The [TCM case workflow](./examples/tcm_case_steps.py) also saves structured
steps and custom fields, verifies PNG attachment bytes, and starts a manual run.
Set `MOCKARTY_SOURCE_CASE_ID` to a stable source identity so later creates
resolve to the same case; wait for an active run to finish before editing its
steps. Use a unique `MOCKARTY_CASE_NAME` if source cases share a title.

## pytest Integration

Use a disposable Space with write access. For a local CLI instance started with `mockarty-cli serve` on port 8080, use a clean shell without account credentials and set `MOCKARTY_BASE_URL=http://127.0.0.1:8080`.

Install the test extras. The pytest plugin registers both fixtures automatically. Save the example as `test_sample.py`.

```bash
python -m pip install 'mockarty[test]==0.4.0rc1'
python -m pytest test_sample.py
```

```python
from uuid import uuid4

from mockarty import MockBuilder


def test_create_mock(mockarty_client, mock_cleanup):
    mock_id = "smoke-" + uuid4().hex
    mock = (
        MockBuilder.http("/sample/" + mock_id, "GET")
        .id(mock_id)
        .namespace(mockarty_client.namespace)
        .respond(200, body={"ok": True})
        .build()
    )
    created = mock_cleanup(mock)
    assert mockarty_client.mocks.get(created.id).id == mock_id
```

### Move a Test IT style pytest case to Mockarty

Replace the Test IT pytest adapter dependency with `mockarty[test]`, set
`MOCKARTY_BASE_URL`, `MOCKARTY_API_KEY` and `MOCKARTY_NAMESPACE`, and change
the import in the test:

```python
import mockarty.testit as testit

@testit.displayName("Login smoke")
@testit.externalId("login-smoke")
def test_login():
    with testit.step("Check response"):
        testit.addAttachments("OK", is_text=True, name="response.txt")
        assert True
```

Run `pytest --testit -q`. The familiar flag reports collected tests to
Mockarty TCM through its external-run API; the supported Test IT style
annotations also activate reporting when the flag is omitted. `externalId`,
`displayName`, simple steps, text attachments and file-path attachments are
supported. A missing Mockarty destination or rejected upload makes the pytest
run fail, so CI cannot report green while losing results. File bytes and media
type are retained up to 256 KiB per file, 1 MiB and 32 files per result.
Attachments added inside a step appear at the
**result** level; nested test-body steps are flattened, and fixture/setup
steps are outside this subset. This adapter does not reuse
`TMS_PRIVATE_TOKEN`, `TMS_PROJECT_ID`, `TMS_CONFIGURATION_ID` or
`TMS_TEST_RUN_ID`; use a Mockarty API key and namespace. Remove the vendor
pytest adapter from the environment so its `--testit` option and vendor
reporter cannot load alongside Mockarty's. See the runnable
[transition example](./examples/testit_pytest_transition.py).

## Examples

Run standalone examples from the SDK repository root as modules, for example
`python -m examples.tcm_case_steps` or
`python -m examples.allure_upload ./allure-results`. Set `MOCKARTY_SERVER`,
`MOCKARTY_API_KEY` and `MOCKARTY_NAMESPACE` for these examples.

The [`examples/`](./examples/) directory has 25+ runnable scripts
covering every facet of the SDK. The two most useful starting points:

| Example | What it shows |
|---------|---------------|
| [`kitchen_sink/`](./examples/kitchen_sink/) | Full adopter showcase — Tester DSL chain (`token-chain` → HTTP → GraphQL → JSONPath assertions), `wrap()` grouping, TCM external-run upload via `to_report_kwargs`. Runs against the testbackend; no external infrastructure. |
| [`ci_cd_pipeline.py`](./examples/ci_cd_pipeline.py) | Pytest test that emits a TCM run from a CI step — JUnit-style structure, Allure-compatible attachments. |
| [`agent_tasks.py`](./examples/agent_tasks.py) | Tester DSL emitting external-run reports straight from a pytest function. |

For protocol-specific snippets see `http_mocks.py`, `graphql_mocks.py`,
`grpc_mocks.py`, `soap_mocks.py`, `messaging_mocks.py`,
`sse_mocks.py`.

## Allure Compatibility (default-ON)

Mockarty ships **seamless Allure interop** — existing Allure-based test
suites run through Mockarty with **zero refactor**. Three usage styles
work in the same project, in the same test file, mixed freely:

```bash
python -m pip install 'mockarty[allure]==0.4.0rc1'   # pulls in allure-pytest 2.13+
```

1.  **Pure Allure** — your existing code:

    ```python
    import allure

    @allure.feature("auth")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_login():
        with allure.step("submit login form"):
            ...
    ```

    Steps, attachments and labels flow into Mockarty's test-case
    accumulator automatically. The native `allure-results/` output
    continues to work too — both sinks receive every event.

2.  **Mockarty native**:

    ```python
    from mockarty.testing import test_case, step, attach

    @test_case("CASE-LOGIN-1")
    def test_login():
        with step("submit login form"):
            attach("payload.json", b"{...}", content_type="application/json")
    ```

3.  **Drop-in alias** — for migrating codebases that prefer a clean
    `import` swap:

    ```python
    import mockarty.allure as allure   # surface mirrors `allure` 1:1

    @allure.feature("auth")
    def test_login():
        with allure.step("submit"):
            ...
    ```

### Configuration

| Env var | Default | Effect |
|---|---|---|
| `MOCKARTY_ALLURE_MIRROR` | `on` | Set to `off` to disable the Allure → Mockarty mirror entirely. The pytest plugin's listener is not registered when off. |
| `MOCKARTY_ALLURE_SHIM` | `off` | Set to `on` (advisory) to register `mockarty.allure` as `sys.modules["allure"]` *when allure-pytest is not installed*. Lets pure-Allure code run as no-op in environments without the real package. |

### How it works

The pytest plugin's `pytest_configure` hook registers a listener with
`allure_commons.plugin_manager` that observes Allure's native lifecycle
hooks (`start_step`, `stop_step`, `attach_data`, `add_label`, etc.).
Each observed event is mirrored onto the active Mockarty `CaseFrame`
— if the user's test has no explicit `@mockarty.testing.test_case`
binding, the plugin opens an implicit frame keyed on the test node id
so Allure decorators still produce a Mockarty case run.

The reverse direction (`mockarty.testing.step` → `allure.step`) has
existed since `0.3.0` and continues to work. When both decorator
families participate in a single step, the suppression context-var
prevents double-counting.

## License

The SDK is available under the MIT License. See [LICENSE](LICENSE). Access to
a connected Mockarty server uses that server's terms and workspace permissions.

SDK распространяется по лицензии MIT. См. [LICENSE](LICENSE). При подключении
к серверу Mockarty действуют условия сервера и права доступа в пространстве.
