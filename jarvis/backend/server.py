from __future__ import annotations

from typing import Any

import hmac
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool

from jarvis.backend.api_security import API_TOKEN_ENV, BIND_HOST_ENV, evaluate_bind_safety, is_loopback_host
from jarvis.backend.orchestrator import JarvisRuntime, create_runtime


class ChatRequest(BaseModel):
    message: str


class CoreInputRequest(BaseModel):
    message: str
    source: str = "api"
    context: dict[str, Any] = Field(default_factory=dict)
    include_debug: bool = False


class CoreCapabilityRequest(BaseModel):
    args: dict[str, Any] = Field(default_factory=dict)
    confirmed: StrictBool = False
    confirmation_kind: str | None = None
    include_debug: bool = False


class MemorySearchRequest(BaseModel):
    query: str
    limit: int = 5


class MemoryEmbedRequest(BaseModel):
    memory_id: int
    text: str | None = None


class VisionSmokeRequest(BaseModel):
    image_path: str
    prompt: str | None = None


class FilePathRequest(BaseModel):
    path: str
    limit: int = 200


class FileSearchRequest(BaseModel):
    query: str
    folder: str | None = None
    limit: int = 50


class CommandRequest(BaseModel):
    message: str
    simulate: bool = False


class ConfirmRequest(BaseModel):
    confirmed: StrictBool | None = None
    confirmation_kind: str | None = None
    pending_action_id: str | None = None


class TaskEngineRequest(BaseModel):
    goal: str
    domain: str = "unknown"


class ToolBuilderPlanRequest(BaseModel):
    step_id: str
    capability_id_needed: str
    description: str
    build_contract: dict[str, Any] | None = None


class ModelRouteRequest(BaseModel):
    task: str


class ModelTestRequest(BaseModel):
    role: str = "MAIN_CHAT"


class AppConnectorRequest(BaseModel):
    connector_id: str
    extra_args: list[str] = Field(default_factory=list)


class ConnectorBuilderCreateRequest(BaseModel):
    name: str
    executable: str = ""
    process_name: str = ""
    fallback_command: str = ""


class ConnectorTeachRequest(BaseModel):
    connector_id: str
    phrase: str
    expansion: str


class ActionRequest(BaseModel):
    args: dict[str, Any] = Field(default_factory=dict)
    original_command: str = ""
    confirmed: bool = False
    confirmation_kind: str | None = None


class ModeRequest(BaseModel):
    mode: str


_runtime: JarvisRuntime | None = None


def get_runtime() -> JarvisRuntime:
    global _runtime
    if _runtime is None:
        _runtime = create_runtime()
        _runtime.model_runtime.start_background()
        _runtime.app_discovery.start_background()
    return _runtime


app = FastAPI(title="A.R.I.S. Core Layer", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:1420",
        "http://localhost:1420",
        "http://tauri.localhost",
        "https://tauri.localhost",
        "tauri://localhost",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def protect_non_local_requests(request: Request, call_next: Any) -> Any:
    client_host = request.client.host if request.client is not None else ""
    if client_host and not is_loopback_host(client_host):
        expected = os.environ.get(API_TOKEN_ENV, "").strip()
        supplied = request.headers.get("X-ARIS-API-Token", "")
        if not expected:
            return JSONResponse(
                status_code=503,
                content={"status": "UNSAFE_CONFIG", "message": "Remote API access is blocked; ARIS_API_TOKEN is missing."},
            )
        if not hmac.compare_digest(supplied, expected):
            return JSONResponse(status_code=401, content={"status": "UNAUTHORIZED", "message": "Invalid API token."})
    return await call_next(request)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "A.R.I.S. Core Layer for Windows", "legacy_alias": "Jarvis", "phase": "core-phase-1"}


@app.get("/api/safety")
def api_safety() -> dict[str, Any]:
    host = os.environ.get(BIND_HOST_ENV, "127.0.0.1")
    safety = evaluate_bind_safety(host)
    return {
        "host": host,
        "status": safety.status,
        "message": safety.message,
        "allowed": safety.allowed,
        "token_required": safety.token_required,
        "remote_access_configured": safety.allowed and not is_loopback_host(host),
    }


@app.get("/health")
def health() -> dict[str, Any]:
    return get_runtime().health_monitor.run_checks().to_dict()


@app.get("/tools")
def tools() -> list[dict[str, Any]]:
    return get_runtime().tools.to_dict()


@app.get("/ai/models")
def ai_models() -> dict[str, Any]:
    runtime = get_runtime()
    status = runtime.model_registry.get_status()
    status.update(runtime.ai_workflow_status())
    return status


@app.get("/ai/workflows")
def ai_workflows() -> dict[str, Any]:
    return get_runtime().ai_workflow_status()


@app.post("/ai/chat")
def ai_chat(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().ai_chat(request.message)


@app.post("/ai/classify")
def ai_classify(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().classify_fast_command(request.message)


@app.post("/ai/memory/search")
def ai_memory_search(request: MemorySearchRequest) -> dict[str, Any]:
    return get_runtime().search_memory_embeddings(request.query, limit=request.limit)


@app.post("/ai/memory/embed")
def ai_memory_embed(request: MemoryEmbedRequest) -> dict[str, Any]:
    return get_runtime().store_memory_embedding(request.memory_id, text=request.text)


@app.post("/ai/vision/smoke")
def ai_vision_smoke(request: VisionSmokeRequest) -> dict[str, Any]:
    return get_runtime().vision_smoke_image(request.image_path, prompt=request.prompt)


@app.get("/files/allowed")
def files_allowed() -> dict[str, Any]:
    return get_runtime().broker.execute("files.allowed_folders", original_command="api files allowed").to_dict()


@app.post("/files/list")
def files_list(request: FilePathRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "files.list_folder",
        args={"path": request.path, "limit": request.limit},
        original_command="api files list",
    ).to_dict()


@app.post("/files/search")
def files_search(request: FileSearchRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "files.search",
        args={"query": request.query, "folder": request.folder, "limit": request.limit},
        original_command="api files search",
    ).to_dict()


@app.post("/files/info")
def files_info(request: FilePathRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "files.info",
        args={"path": request.path},
        original_command="api files info",
    ).to_dict()


@app.post("/ai/models/route")
def ai_model_route(request: ModelRouteRequest) -> dict[str, Any]:
    return get_runtime().model_router.route(request.task).to_dict()


@app.post("/ai/models/test")
def ai_model_test(request: ModelTestRequest) -> dict[str, Any]:
    return get_runtime().model_registry.test_role(request.role)


@app.get("/connectors")
def connectors() -> list[dict[str, Any]]:
    return get_runtime().connectors.to_dict()


@app.post("/chat")
def chat(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().handle_chat(request.message)


@app.post("/core/input")
def core_input(request: CoreInputRequest) -> dict[str, Any]:
    return get_runtime().handle_user_input(
        request.message,
        source=request.source,
        context=request.context,
        include_debug=request.include_debug,
    )


@app.get("/core/capabilities")
def core_capabilities() -> dict[str, Any]:
    core = get_runtime().aris_core()
    return {"identity": {"primary": "A.R.I.S.", "legacy_alias": "Jarvis"}, "capabilities": core.capabilities.to_dict()}


@app.post("/core/capabilities/{capability_id}/execute")
def core_execute_capability(capability_id: str, request: CoreCapabilityRequest) -> dict[str, Any]:
    return get_runtime().aris_core().execute_capability(
        capability_id,
        request.args,
        source="api",
        include_debug=request.include_debug,
        confirmed=False,
        confirmation_kind=None,
    )


@app.post("/ncu")
def parse_command(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().parse_command(request.message)


@app.post("/commands")
def run_command(request: CommandRequest) -> dict[str, Any]:
    return get_runtime().handle_natural_command(request.message, simulate=request.simulate)


@app.post("/commands/preview")
def preview_command(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().preview_natural_command(request.message)


@app.post("/commands/confirm")
def confirm_command(request: ConfirmRequest) -> dict[str, Any]:
    return get_runtime().confirm_pending_action(
        confirmed=request.confirmed,
        confirmation_kind=request.confirmation_kind,
        pending_id=request.pending_action_id,
    )


@app.post("/commands/context-choice/{choice_id}")
def choose_context(choice_id: str) -> dict[str, Any]:
    return get_runtime().choose_context_candidate(choice_id)


@app.post("/undo")
def undo_last() -> dict[str, Any]:
    return get_runtime().undo_last()


@app.get("/context")
def context() -> dict[str, Any]:
    return get_runtime().context_stack.snapshot()


@app.get("/queue")
def queue() -> list[dict[str, Any]]:
    return [item.to_dict() for item in get_runtime().action_queue.recent()]


@app.get("/jobs")
def jobs(limit: int = 50) -> dict[str, Any]:
    items = [job.to_dict(include_events=False) for job in get_runtime().jobs.list(limit=limit)]
    return {"status": "OK", "count": len(items), "jobs": items}


@app.get("/jobs/active")
def active_jobs() -> dict[str, Any]:
    items = [job.to_dict(include_events=False) for job in get_runtime().jobs.active()]
    return {"status": "OK", "count": len(items), "jobs": items}


@app.get("/jobs/{job_id}")
def job_detail(job_id: str) -> dict[str, Any]:
    job = get_runtime().jobs.get(job_id)
    if job is None:
        return {"status": "NOT_FOUND", "message": f"Unknown job: {job_id}", "job": None}
    return {"status": "OK", "job": job.to_dict()}


@app.get("/jobs/{job_id}/events")
def job_events(job_id: str) -> dict[str, Any]:
    job = get_runtime().jobs.get(job_id)
    if job is None:
        return {"status": "NOT_FOUND", "message": f"Unknown job: {job_id}", "events": []}
    return {"status": "OK", "job_id": job_id, "events": [event.to_dict() for event in job.events]}


@app.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    return get_runtime().jobs.cancel(job_id)


@app.post("/task-engine/submit")
def task_engine_submit(request: TaskEngineRequest) -> dict[str, Any]:
    """
    Submit a goal to the Universal Task Engine.
    Plans the task, matches capabilities, and submits to JobStore if possible.
    Returns a UniversalTask dict with status and plan details.
    BLOCKED = one or more capabilities are missing (see missing_capabilities).
    EXECUTING = task was submitted to JobStore (see job_id).
    Never injects confirmation inline; high-risk steps go through ActionBroker.
    """
    runtime = get_runtime()
    result = runtime.aris_core().task_engine.submit(
        goal=request.goal,
        domain=request.domain,
    )
    _inject_build_plans(runtime.aris_core().tool_builder, result)
    return {"status": "OK", "task": result}


@app.post("/task-engine/plan")
def task_engine_plan(request: TaskEngineRequest) -> dict[str, Any]:
    """
    Preview what A.R.I.S. would do for a given goal, without executing.
    Returns a planned + capability-matched UniversalTask dict.
    Use this to show the user what steps will happen before submitting.
    """
    runtime = get_runtime()
    result = runtime.aris_core().task_engine.plan_only(
        goal=request.goal,
        domain=request.domain,
    )
    _inject_build_plans(runtime.aris_core().tool_builder, result)
    return {"status": "OK", "task": result}


def _inject_build_plans(tool_builder: Any, result: dict[str, Any]) -> None:
    from jarvis.core.universal_task import MissingCapabilityRequest, ToolBuildContract, BuildType
    if result.get("status") == "BLOCKED" and "missing_capabilities" in result:
        plans = []
        for m in result["missing_capabilities"]:
            contract_dict = m.get("build_contract")
            contract = None
            if contract_dict:
                bt_val = contract_dict.get("build_type", "PYTHON_TOOL")
                bt = BuildType(bt_val) if bt_val in [e.value for e in BuildType] else BuildType.PYTHON_TOOL
                contract = ToolBuildContract(
                    capability_id=contract_dict.get("capability_id", ""),
                    tool_name=contract_dict.get("tool_name", ""),
                    description=contract_dict.get("description", ""),
                    inputs=contract_dict.get("inputs", []),
                    outputs=contract_dict.get("outputs", []),
                    build_type=bt,
                    estimated_effort=contract_dict.get("estimated_effort", "unknown"),
                    auto_buildable=contract_dict.get("auto_buildable", False),
                )
            req = MissingCapabilityRequest(
                step_id=m.get("step_id", ""),
                capability_id_needed=m.get("capability_id_needed", ""),
                description=m.get("description", ""),
                build_contract=contract,
            )
            plan = tool_builder.build_plan_from_request(req)
            plans.append(plan.to_dict())
        result["build_plans"] = plans


@app.post("/tool-builder/plan")
def tool_builder_plan(request: ToolBuilderPlanRequest) -> dict[str, Any]:
    from jarvis.core.universal_task import MissingCapabilityRequest, ToolBuildContract

    contract = None
    if request.build_contract:
        from jarvis.core.universal_task import BuildType
        bt_val = request.build_contract.get("build_type", "PYTHON_TOOL")
        bt = BuildType(bt_val) if bt_val in [e.value for e in BuildType] else BuildType.PYTHON_TOOL
        contract = ToolBuildContract(
            capability_id=request.build_contract.get("capability_id", ""),
            tool_name=request.build_contract.get("tool_name", ""),
            description=request.build_contract.get("description", ""),
            inputs=request.build_contract.get("inputs", []),
            outputs=request.build_contract.get("outputs", []),
            build_type=bt,
            estimated_effort=request.build_contract.get("estimated_effort", "unknown"),
            auto_buildable=request.build_contract.get("auto_buildable", False)
        )

    mcr = MissingCapabilityRequest(
        step_id=request.step_id,
        capability_id_needed=request.capability_id_needed,
        description=request.description,
        build_contract=contract,
    )

    runtime = get_runtime()
    tb = runtime.aris_core().tool_builder
    plan = tb.build_plan_from_request(mcr)
    return {"status": "OK", "plan": plan.to_dict()}


@app.get("/tool-builder/plans")
def tool_builder_plans() -> dict[str, Any]:
    runtime = get_runtime()
    tb = runtime.aris_core().tool_builder
    plans = tb.get_all_plans()
    return {"status": "OK", "plans": [p.to_dict() for p in plans]}


@app.get("/tool-builder/plans/{plan_id}")
def tool_builder_plan_get(plan_id: str) -> dict[str, Any]:
    runtime = get_runtime()
    tb = runtime.aris_core().tool_builder
    plan = tb.get_plan(plan_id)
    if not plan:
        return {"status": "NOT_FOUND", "message": "Plan not found"}
    return {"status": "OK", "plan": plan.to_dict()}


@app.post("/tool-builder/plans/{plan_id}/cancel")
def tool_builder_plan_cancel(plan_id: str) -> dict[str, Any]:
    runtime = get_runtime()
    tb = runtime.aris_core().tool_builder
    plan = tb.cancel_plan(plan_id)
    if not plan:
        return {"status": "NOT_FOUND", "message": "Plan not found"}
    return {"status": "OK", "plan": plan.to_dict()}


@app.get("/aliases")
def aliases() -> list[dict[str, Any]]:
    return get_runtime().aliases.to_dict()


@app.get("/macros")
def macros() -> list[dict[str, Any]]:
    return get_runtime().macros.to_dict()


@app.get("/android/status")
def android_status() -> dict[str, Any]:
    return get_runtime().android_status()


@app.post("/android/send-text")
def android_send_text(request: ChatRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "android.send_text",
        args={"title": "Jarvis", "message": request.message},
        original_command="api android send text",
    ).to_dict()


@app.post("/android/launch-scrcpy")
def android_launch_scrcpy(request: ConfirmRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "android.scrcpy_launch",
        args={},
        original_command="api launch scrcpy",
        confirmed=request.confirmed,
        confirmation_kind=request.confirmation_kind,
    ).to_dict()


@app.get("/setup/status")
def setup_status() -> dict[str, Any]:
    return get_runtime().broker.execute("setup.status", original_command="api setup status").to_dict()


@app.get("/brain/dashboard")
def brain_dashboard() -> dict[str, Any]:
    return get_runtime().broker.execute("brain.dashboard", original_command="api brain dashboard").to_dict()


@app.get("/autopilot/status")
def autopilot_status() -> dict[str, Any]:
    return get_runtime().broker.execute("autopilot.status", original_command="api autopilot status").to_dict()


@app.get("/smart-home/status")
def smart_home_status() -> dict[str, Any]:
    return get_runtime().broker.execute("smart_home.status", original_command="api smart home status").to_dict()


@app.post("/smart-home/discover")
def smart_home_discover() -> dict[str, Any]:
    return get_runtime().broker.execute("smart_home.discover", original_command="api smart home discover").to_dict()


@app.get("/app-connectors")
def app_connectors() -> dict[str, Any]:
    return get_runtime().app_connector_status()


@app.post("/app-connectors/launch")
def app_connector_launch(request: AppConnectorRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "app_connector.launch",
        args={"connector_id": request.connector_id, "extra_args": request.extra_args},
        original_command="api app connector launch",
    ).to_dict()


@app.get("/connector-builder")
def connector_builder_list() -> dict[str, Any]:
    return get_runtime().broker.execute("connector_builder.list").to_dict()


@app.post("/connector-builder/create")
def connector_builder_create(request: ConnectorBuilderCreateRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "connector_builder.create",
        args={
            "name": request.name,
            "executable": request.executable,
            "process_name": request.process_name,
            "fallback_command": request.fallback_command,
        },
        original_command="api connector builder create",
    ).to_dict()


@app.post("/connector-builder/teach-macro")
def connector_builder_teach_macro(request: ConnectorTeachRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        "connector_builder.teach_macro",
        args={
            "connector_id": request.connector_id,
            "phrase": request.phrase,
            "expansion": request.expansion,
        },
        original_command="api connector builder teach macro",
    ).to_dict()


@app.post("/mode")
def set_mode(request: ModeRequest) -> dict[str, Any]:
    return get_runtime().set_mode(request.mode)


@app.post("/actions/{tool_name}")
def run_action(tool_name: str, request: ActionRequest) -> dict[str, Any]:
    return get_runtime().broker.execute(
        tool_name=tool_name,
        args=request.args,
        original_command=request.original_command,
        confirmed=request.confirmed,
        confirmation_kind=request.confirmation_kind,
    ).to_dict()


@app.post("/emergency-stop")
def emergency_stop() -> dict[str, Any]:
    return get_runtime().broker.trigger_emergency_stop(source="api").to_dict()


@app.post("/emergency-stop/clear")
def clear_emergency_stop() -> dict[str, Any]:
    runtime = get_runtime()
    runtime.broker.clear_emergency_stop()
    return {"emergency_stop_active": runtime.broker.state.emergency_stop_active}
