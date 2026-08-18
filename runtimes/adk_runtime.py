"""ADK live runtime adapter (Constitution VIII/X, contracts/runtime-adapter.md).

Performs a REAL Google ADK-backed model invocation, requires structured output, and maps
it back into the framework-agnostic AgentResult. The orchestrator never depends on ADK
APIs directly — only this adapter does.

Seam for testing: pass `model_invoker=callable(prompt, model) -> json_text` to exercise the
mapping deterministically without credentials. When `model_invoker` is None the live path
uses Google ADK and fails explicitly (never silently) if the SDK or credentials are absent.

The live invocation is isolated on a dedicated worker thread with its own event loop so it
runs correctly even though the orchestrator drives the scheduler inside `asyncio.run(...)`
(a nested `asyncio.run` would otherwise raise "loop already running").

Division of responsibility (do NOT move orchestration into ADK):
  * ADK      -> model interaction, prompt execution, structured agent result generation.
  * Agent    -> real tool side-effects (file writes, test execution) where allowed.
  * Engine   -> scheduling, gates, approvals, retries, fallback, rollback, replan, audit.
"""
from __future__ import annotations

import json
import os
from typing import Callable, Optional

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult

ModelInvoker = Callable[[str, str], str]

_APP_NAME = "orchestrator"
_USER_ID = "orchestrator"
_SESSION_ID = "run"


class AdkRuntime:
    name = "adk"

    def __init__(
        self,
        model: str | None = None,
        model_invoker: Optional[ModelInvoker] = None,
        ca_bundle: str | None = None,
    ) -> None:
        self.model = model or os.environ.get("ADK_MODEL", "gemini-3.6-flash")
        self.model_invoker = model_invoker
        # Optional custom CA bundle for outbound TLS (e.g. behind a TLS-intercepting proxy).
        # Precedence: explicit arg > ADK_CA_BUNDLE > SSL_CERT_FILE. When
        # unset, outbound TLS uses the default trust store (certifi). Verification is NEVER
        # disabled and the bundle is NEVER required for environments without SSL inspection.
        self.ca_bundle = ca_bundle or os.environ.get("ADK_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
        self._credentials = os.environ.get("GOOGLE_API_KEY") or os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS"
        )

    # ---- TLS trust ----
    def _apply_tls_trust(self) -> str:
        """Make an optional custom CA bundle the trust source for outbound ADK/HTTP TLS.

        google-genai builds its SSL context from ``SSL_CERT_FILE`` (falling back to certifi),
        so when a bundle is configured we simply export it in-process before the client is
        built. When none is configured we leave the default trust store untouched. This never
        disables certificate verification.

        Returns a short description of the effective trust source.
        """
        if not self.ca_bundle:
            return "system-default (certifi)"
        if not os.path.isfile(self.ca_bundle):
            raise RuntimeError(
                f"Configured ADK CA bundle not found: {self.ca_bundle}. "
                "Unset runtime.ca_bundle / SSL_CERT_FILE to use the default trust store."
            )
        os.environ["SSL_CERT_FILE"] = self.ca_bundle
        os.environ.setdefault("REQUESTS_CA_BUNDLE", self.ca_bundle)
        return f"custom-bundle ({self.ca_bundle})"

    # ---- readiness ----
    @staticmethod
    def _sdk_available() -> bool:
        try:
            import google.adk  # noqa: F401
            import google.genai  # noqa: F401
        except ImportError:
            return False
        return True

    def has_credentials(self) -> bool:
        return bool(self._credentials)

    def _ensure_ready(self) -> None:
        if self.model_invoker is not None:
            return  # injected seam (tests) — no live creds required
        if not self._credentials:
            raise RuntimeError(
                "ADK runtime requires GOOGLE_API_KEY or GOOGLE_APPLICATION_CREDENTIALS. "
                "Use --runtime mock for offline/deterministic runs."
            )
        if not self._sdk_available():
            raise RuntimeError(
                "google-adk is not installed. Install with `pip install .[adk]` or run with --runtime mock."
            )
        # Apply the optional custom CA bundle (no-op when none is configured).
        self._apply_tls_trust()

    def preflight(self) -> dict:
        """Offline readiness probe: assemble the REAL ADK Agent/Runner/session/content
        objects (no network / no model call) to prove the live wiring is correct.

        Returns a structured report; never raises. `ready` is True only when the SDK is
        importable, the objects assemble, and credentials are present.
        """
        report: dict = {
            "model": self.model,
            "sdk_installed": self._sdk_available(),
            "credentials_present": self.has_credentials(),
            "wiring_ok": False,
            "ready": False,
            "tls_trust": "system-default (certifi)",
            "detail": "",
        }
        if not report["sdk_installed"]:
            report["detail"] = "google-adk / google-genai not importable"
            return report
        try:
            report["tls_trust"] = self._apply_tls_trust()
        except RuntimeError as exc:
            report["detail"] = str(exc)
            return report
        try:
            self._build_adk_objects("preflight readiness probe")
            report["wiring_ok"] = True
        except Exception as exc:  # pragma: no cover - depends on SDK internals
            report["detail"] = f"ADK object assembly failed: {exc}"
            return report
        if not report["credentials_present"]:
            report["detail"] = (
                "SDK + wiring OK; set GOOGLE_API_KEY (or GOOGLE_APPLICATION_CREDENTIALS) "
                "to enable a live run."
            )
            return report
        report["ready"] = True
        report["detail"] = "ADK runtime ready for a live model invocation."
        return report

    # ---- model invocation ----
    def _invoke_model(self, prompt: str) -> str:
        if self.model_invoker is not None:
            return self.model_invoker(prompt, self.model)
        return self._live_invoke(prompt)  # pragma: no cover - requires live creds

    def _build_adk_objects(self, prompt: str):
        """Construct the real ADK Agent + InMemoryRunner + user Content (no network)."""
        from google.adk.agents import Agent
        from google.adk.runners import InMemoryRunner
        from google.genai import types  # type: ignore

        agent = Agent(
            name="engineering_agent",
            model=self.model,
            instruction=prompt,
            generate_content_config=types.GenerateContentConfig(
                response_mime_type="application/json"
            ),
        )
        runner = InMemoryRunner(agent=agent, app_name=_APP_NAME)
        content = types.Content(role="user", parts=[types.Part(text=prompt)])
        return runner, content

    def _live_invoke(self, prompt: str) -> str:  # pragma: no cover - requires live creds
        """Real ADK invocation, isolated on a worker thread with a fresh event loop so it
        never collides with the orchestrator's running scheduler loop."""
        import threading

        box: dict = {}

        def worker() -> None:
            try:
                box["text"] = self._run_adk_blocking(prompt)
            except Exception as exc:  # noqa: BLE001 - re-raised on the caller thread
                box["error"] = exc

        thread = threading.Thread(target=worker, name="adk-invoke", daemon=True)
        thread.start()
        thread.join()
        if "error" in box:
            raise RuntimeError(f"ADK model invocation failed: {box['error']}") from box["error"]
        return box.get("text") or "{}"

    def _run_adk_blocking(self, prompt: str) -> str:  # pragma: no cover - requires live creds
        import asyncio

        runner, content = self._build_adk_objects(prompt)

        async def go() -> str:
            await runner.session_service.create_session(
                app_name=_APP_NAME, user_id=_USER_ID, session_id=_SESSION_ID
            )
            texts: list[str] = []
            try:
                async for event in runner.run_async(
                    user_id=_USER_ID, session_id=_SESSION_ID, new_message=content
                ):
                    parts = getattr(getattr(event, "content", None), "parts", None) or []
                    for part in parts:
                        if getattr(part, "text", None):
                            texts.append(part.text)
            finally:
                # Drain the underlying async HTTP client so the loop closes cleanly.
                close = getattr(runner, "close", None)
                if close is not None:
                    try:
                        await close()
                    except Exception:  # noqa: BLE001 - teardown best-effort
                        pass
            return "".join(texts)

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(go()) or "{}"
            # Let any lingering aiohttp connector callbacks finish before closing.
            loop.run_until_complete(asyncio.sleep(0))
            return result
        finally:
            loop.close()

    @staticmethod
    def _coerce_json(raw: str) -> dict:
        raw = (raw or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            # drop an optional leading language tag (e.g. ```json)
            if raw[:4].lower() == "json":
                raw = raw[4:]
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]
        return json.loads(raw)

    # ---- runtime contract ----
    def run(self, agent: EngineeringAgent, context: AgentContext, task: Task) -> AgentResult:
        self._ensure_ready()
        prompt = agent.build_prompt(context, task)
        try:
            raw = self._invoke_model(prompt)
            data = self._coerce_json(raw)
        except Exception as exc:
            # Record model/runtime failure explicitly (fail-closed).
            raise RuntimeError(f"ADK runtime error for agent '{agent.name}': {exc}") from exc

        model_result = agent.parse_result(task, data)
        # Real tool side-effects remain orchestrator-owned and deterministic; the model
        # supplies structured reasoning that we fold into decision lineage.
        effect = agent.execute(context, task)
        effect.decisions = list(model_result.decisions) + list(effect.decisions)
        effect.payload = {**effect.payload, "adk_model": data}
        return effect
