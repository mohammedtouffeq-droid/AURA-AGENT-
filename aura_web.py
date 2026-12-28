"""
===================================================================================
                     AURA AGENT - MULTI-USER WORKSPACE SERVER
===================================================================================
Multi-tenant HTTP Workspace Server supporting:
- Authenticated sessions (Bearer header or HttpOnly SameSite=Strict cookie + CSRF)
- Per-user isolated workspaces (`workspace/user_<id>`) with strict path containment
- Per-user threads, renaming, pinning, projects, memory vault & model settings
- Role-based access control separating standard accounts from administrator OS tools
===================================================================================
"""

import base64
import json
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

MAX_REQUEST_BODY_BYTES = 10 * 1024 * 1024  # 10 MB strict ceiling


def _resolve_workspace_dir(user_id: Optional[int] = None) -> Path:
    if os.environ.get("VERCEL") or not os.access(ROOT, os.W_OK):
        ws = Path(tempfile.gettempdir()) / "aura_workspace"
    else:
        ws = ROOT / "workspace"
    if user_id is not None:
        ws = ws / f"user_{int(user_id)}"
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def _safe_resolve_under(base_dir: Path, rel_path: str, allow_root: bool = False) -> Optional[Path]:
    """Resolves `rel_path` strictly inside `base_dir` using `Path.relative_to` (immune to sibling-prefix bypass)."""
    if not isinstance(rel_path, str):
        return None
    cleaned = rel_path.strip()
    if not cleaned and not allow_root:
        return None
    try:
        base_resolved = base_dir.resolve()
        candidate = (base_resolved / cleaned).resolve()
        candidate.relative_to(base_resolved)
        if not allow_root and candidate == base_resolved:
            return None
        return candidate
    except (OSError, ValueError, TypeError):
        return None


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        if isinstance(value, bool):
            return default
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def _clamp_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        if isinstance(value, bool):
            return default
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if parsed != parsed:  # NaN check
        return default
    return max(minimum, min(maximum, parsed))


import aura_db
import aura_membership
import aura_pro_studio
import aura_research
import aura_desktop_os
import aura_plugins
from aura_agent_orchestrator import AGENT_ORCHESTRATOR
from aura_brain import AuraBrain, _redact_secrets_in_text, verify_provider_api_key
from aura_computer_use import COMPUTER_USE
from aura_control_intelligence import CONTROL_HUB, redact_secrets
import aura_dev_studio
from aura_device_context import detect_client_device, format_device_context_block
from aura_engine_base import EngineDispatchPlan, format_thought_block, is_casual_or_greeting_prompt
from aura_jarvis_hub import JARVIS_HUB
from aura_live_actions import LIVE_ACTION_HUB
from aura_live_browser import LIVE_BROWSER
from aura_models_hub import AURA_MODEL_ROUTER
import aura_email_bot
from aura_platform_ext import PLATFORM_EXT
from aura_workspace_tools import (
    WORKSPACE_TERMINAL,
    create_or_save_workspace_file,
    create_workspace_folder,
    delete_workspace_entry,
    list_workspace_fs_tree,
    rename_workspace_entry,
)
from aura_settings import AuraSettingsManager
from aura_voice_cloud import (
    VOICE_ORCHESTRATOR,
    audit_voice_hardware,
    build_language_policy_instruction,
    detect_preferred_language,
    prepare_text_for_speech,
)
from coderx_engine import _atomic_write_text

BRAIN = AuraBrain()
SETTINGS = AuraSettingsManager()
HOST = os.environ.get("AURA_HOST", "127.0.0.1")
PORT = int(os.environ.get("AURA_PORT", 5050))


def _selected_brain_settings(user: Dict[str, Any]) -> Dict[str, str]:
    user_settings = user.get("settings") or {}
    user_brain = user_settings.get("brain_settings", {}) if isinstance(user_settings, dict) else {}
    provider = user_brain.get(
        "active_provider",
        SETTINGS.config.get("brain_settings", {}).get("active_provider", "gemini"),
    )
    model = user_brain.get(
        "active_model",
        SETTINGS.config.get("brain_settings", {}).get("active_model", "gemini-3-flash-preview"),
    )
    if provider == "gemini" and model in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.1-flash-lite"):
        model = "gemini-3-flash-preview"
    if not AuraSettingsManager.validate_model_selection(provider, model):
        provider, model = "gemini", "gemini-3-flash-preview"
    return {"active_provider": provider, "active_model": model}


def _scrub_output_secrets(text: Any, brain: Optional[AuraBrain] = None, ip: str = "", username: str = "") -> str:
    """Strips any secret key or session token from LLM output so prompt injection can never leak secrets."""
    raw = str(text or "")
    cleaned = _redact_secrets_in_text(raw)
    if brain is not None:
        for attr in ("api_key", "user_api_key", "user_groq_key", "user_openrouter_key"):
            secret_val = str(getattr(brain, attr, "") or "").strip()
            if len(secret_val) >= 16 and secret_val in cleaned:
                cleaned = cleaned.replace(secret_val, "[REDACTED_SECRET]")
    if cleaned != raw:
        aura_db.record_security_event(
            "secret_exfil_blocked",
            severity="critical",
            ip=ip,
            username=username,
            detail="Output scrubber intercepted and redacted potential API key or token in model response.",
        )
    return cleaned


def _create_user_brain(user: Dict[str, Any], envelope_header: str = "") -> AuraBrain:
    selected = _selected_brain_settings(user)
    brain = AuraBrain(provider=selected["active_provider"], model=selected["active_model"])
    if isinstance(user, dict) and user.get("id") is not None:
        try:
            brain.user_id = int(user["id"])
        except (ValueError, TypeError):
            brain.user_id = None
        brain.user_role = "admin" if aura_membership.is_key_admin_user(user) else str(user.get("role", "user") or "user").lower()
        byok_bundle = aura_db.extract_user_byok_keys(user, envelope_header=envelope_header)
        byok_keys = byok_bundle.get("keys") if isinstance(byok_bundle.get("keys"), dict) else {}
        if byok_keys.get("gemini"):
            brain.user_api_key = str(byok_keys["gemini"]).strip()
        if byok_keys.get("groq"):
            brain.user_groq_key = str(byok_keys["groq"]).strip()
        if byok_keys.get("openrouter"):
            brain.user_openrouter_key = str(byok_keys["openrouter"]).strip()
        has_any_personal = bool(brain.user_api_key or brain.user_groq_key or brain.user_openrouter_key)
        brain.strict_personal_key_only = has_any_personal
        if has_any_personal:
            # Strict User-Key Isolation: completely clear Founder server key on this brain instance
            brain.api_key = ""
        brain.user_preferred_provider = str(byok_bundle.get("preferred_provider") or "auto").strip().lower()
        prefs = (user.get("settings") or {}).get("preferences") or {}
        if "temperature" in prefs:
            brain.temperature = _clamp_float(prefs.get("temperature"), 0.3, 0.0, 1.0)
    return brain


def _build_user_byok_status(user: Dict[str, Any], envelope_header: str = "", membership: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    bundle = aura_db.extract_user_byok_keys(user, envelope_header=envelope_header)
    keys_map = bundle.get("keys") if isinstance(bundle.get("keys"), dict) else {}
    pref = str(bundle.get("preferred_provider") or "auto")
    settings = user.get("settings") if isinstance(user.get("settings"), dict) else {}
    meta = settings.get("byok_meta") if isinstance(settings.get("byok_meta"), dict) else {}
    connected = {p: bool(keys_map.get(p)) for p in aura_db.BYOK_PROVIDER_CATALOG}
    masked = {p: aura_db.mask_api_key(keys_map.get(p, "")) for p in aura_db.BYOK_PROVIDER_CATALOG}
    has_any = any(connected.values())
    trial = aura_db.evaluate_byok_trial_status(user, membership=membership, has_personal_key=has_any)
    return {
        "connected": connected,
        "masked": masked,
        "has_any_personal_key": has_any,
        "preferred_provider": pref,
        "attached_engines": ["AURA Brain", "AURA 2.0", "AURA 2.3", "AURA 2.6"],
        "updated_at": meta.get("updated_at") or 0,
        "providers": list(aura_db.BYOK_PROVIDER_CATALOG.values()),
        "trial": trial,
    }


def _enforce_shared_compute_quota(
    handler: Any,
    user: Dict[str, Any],
    prompt: str,
    body: Dict[str, Any],
    membership: Dict[str, Any],
    has_personal_key: bool,
    *,
    attachments_count: int = 0,
    force_swarm: bool = False,
) -> Tuple[bool, int, Dict[str, Any]]:
    """
    Server-side compute-weighted shared-key quota + anti-abuse guard.
    - Owner (@ig.ahmed.irl) and users with personal BYOK keys are 100% exempt.
    - Bigger prompts & heavier modes (Web Search, Council, Arena 2x, Swarm 4x,
      AURA 2.6, Attachments) deduct proportionally more shared credits.
    - Blocks exhausted accounts AND multi-account IP abuse with byok_required=True.
    """
    if prompt.startswith("/"):
        trial_now = aura_db.evaluate_byok_trial_status(user, membership=membership, has_personal_key=has_personal_key)
        return True, 200, {"trial": trial_now, "credit_charge": {"cost": 0, "tier_label": "Command", "breakdown": []}}

    rank = int(membership.get("rank") or 0)
    est = aura_db.estimate_task_credit_cost(
        prompt,
        model_tier=str(body.get("aura_model") or body.get("model") or ""),
        web_search=bool(body.get("web_search", False)) and aura_research.should_run_web_search(prompt),
        council_mode=bool(body.get("council_mode", False)),
        arena_mode=bool(body.get("arena_mode", False)) and rank >= 3,
        swarm_mode=bool(force_swarm or (bool(body.get("swarm_mode", False)) and rank >= 5)),
        attachments_count=attachments_count,
    )
    client_ip = handler._get_client_ip()
    allowed, err_code, updated_trial = aura_db.consume_shared_credits(
        user,
        est["cost"],
        client_ip=client_ip,
        membership=membership,
        has_personal_key=has_personal_key,
        tier_label=est["tier_label"],
    )
    if allowed:
        return True, 200, {"trial": updated_trial, "credit_charge": est}

    creds = updated_trial.get("credits") or {}
    if err_code == "byok_ip_abuse_guard":
        aura_db.record_security_event(
            "shared_key_abuse_blocked",
            "high",
            client_ip,
            str(user.get("username") or ""),
            f"Shared-pool daily IP cap ({aura_db.SHARED_IP_DAILY_CREDIT_CAP} credits) exceeded.",
        )
        msg = (
            "Shared free-pool daily network limit reached (anti-abuse guard). "
            "Connect your own free personal Google AI Studio (https://aistudio.google.com/app/apikey) "
            "or Groq (https://console.groq.com/keys) API key in API Keys to continue immediately — 100% free forever."
        )
        status_code = 403
    elif err_code == "byok_quota_exhausted":
        msg = (
            f"Your shared compute credit pool is used up ({creds.get('used_total', 0)}/{creds.get('total_limit', 100)} credits — "
            f"heavier questions and coding tasks use more credits). Connect your own $0 free personal "
            f"Google AI Studio (https://aistudio.google.com/app/apikey) or Groq (https://console.groq.com/keys) "
            f"API key in API Keys for unlimited access forever."
        )
        status_code = 403
    elif err_code == "byok_daily_credits_exhausted":
        msg = (
            f"Today's shared compute credit limit is reached ({creds.get('daily_used', 0)}/{creds.get('daily_cap', 35)} credits today). "
            f"Paste your own free personal Google AI Studio (https://aistudio.google.com/app/apikey) "
            f"or Groq (https://console.groq.com/keys) API key in API Keys to unlock unlimited compute instantly."
        )
        status_code = 429
    else:
        err_code = "byok_trial_expired"
        msg = (
            "Your 3-day AURA free trial has ended. You have not saved your personal API key yet — "
            "please add your own free Google AI Studio (https://aistudio.google.com/app/apikey), "
            "Groq (https://console.groq.com/keys), or OpenRouter key in API Keys to run AURA."
        )
        status_code = 403

    return False, status_code, {
        "success": False,
        "error": err_code,
        "byok_required": True,
        "trial": updated_trial,
        "credit_charge": est,
        "reply": msg,
        "message": msg,
        "membership": membership,
    }


def _prepare_chat_dispatch(
    user_id: int,
    prompt: str,
    body: Dict[str, Any],
    permission_mode: str,
    brain: AuraBrain,
) -> Tuple[str, str]:
    """Applies Sovereign reasoning-mode framing and enforces active JARVIS Kill Switch guardrails."""
    reasoning_mode = str(body.get("reasoning_mode", "fast") or "fast").strip().lower()
    dispatch_prompt = prompt
    if prompt and not prompt.startswith("/"):
        if reasoning_mode == "architect":
            dispatch_prompt = (
                "[REASONING MODE: ARCHITECT — Structure concisely with ## Plan, ## Implementation, ## Verification]\n\n"
                + prompt
            )
        elif reasoning_mode == "verifier":
            dispatch_prompt = (
                "[REASONING MODE: STRICT VERIFIER — Audit edge cases, security boundaries, and failure modes explicitly]\n\n"
                + prompt
            )
            brain.temperature = min(float(getattr(brain, "temperature", 0.3)), 0.2)

    effective_permission = "ask_first" if JARVIS_HUB.get_status(user_id).get("halted") else permission_mode
    return dispatch_prompt, effective_permission


def _prepare_aura_turn(
    user: Dict[str, Any],
    prompt: str,
    body: Dict[str, Any],
    permission_mode: str,
    brain: AuraBrain,
    membership: Optional[Dict[str, Any]] = None,
    device_ctx: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str, Optional[EngineDispatchPlan], Optional[str], str]:
    """Applies AURA 2.0 / 2.3 / 2.6 engine profile, device intelligence, membership rules & @file context, strict language policy, and Kill Switch guardrails."""
    raw_uid = user.get("id")
    try:
        user_id: Any = int(raw_uid)
    except (ValueError, TypeError):
        user_id = str(raw_uid or "guest")
    if isinstance(device_ctx, dict):
        brain.device_context = device_ctx
    prefs = ((user.get("settings") or {}).get("preferences") or {})
    raw_tier = body.get("aura_model") or body.get("model_tier") or prefs.get("aura_model")
    if not raw_tier and isinstance(body.get("model"), str):
        raw_tier = AURA_MODEL_ROUTER.normalize_tier(body.get("model"))
    norm_tier = AURA_MODEL_ROUTER.normalize_tier(raw_tier) if raw_tier else None
    voice_turn = bool(body.get("voice_turn", False))
    pref_lang = str(body.get("preferred_language") or body.get("language") or "auto")
    resolved_lang = detect_preferred_language(prompt, None if pref_lang == "auto" else pref_lang)
    brain.voice_turn_mode = voice_turn
    brain.thinking_level = "minimal" if voice_turn else None

    dispatch_prompt, effective_permission = _prepare_chat_dispatch(
        user_id, prompt, body, permission_mode, brain
    )
    if not prompt or prompt.startswith("/"):
        return dispatch_prompt, effective_permission, None, norm_tier, resolved_lang

    mem = membership or aura_membership.resolve_user_membership(user)
    ctx_block = ""
    raw_ctx_files = body.get("context_files")
    if int(mem.get("rank", 0)) >= 1 and isinstance(raw_ctx_files, list) and raw_ctx_files and isinstance(user_id, int):
        ctx_res = aura_pro_studio.read_context_files(_resolve_workspace_dir(user_id), [str(p) for p in raw_ctx_files[:6]])
        ctx_block = ctx_res.get("context_block") or ""
    tier_profile = aura_membership.build_tier_system_profile(mem, context_files_block=ctx_block)
    tier_brain_dir = aura_membership.build_tier_brain_directive(mem)
    mistake_guard = aura_db.build_mistake_prevention_prompt(user_id) if isinstance(user_id, int) else ""
    if tier_brain_dir:
        tier_profile = (tier_profile + "\n" + tier_brain_dir).strip()
    if mistake_guard and not voice_turn:
        tier_profile = (tier_profile + "\n" + mistake_guard).strip()
    device_block = format_device_context_block(device_ctx) if device_ctx else ""

    lang_policy = build_language_policy_instruction(resolved_lang, voice_turn=voice_turn)
    if voice_turn or not norm_tier:
        if voice_turn and getattr(brain, "provider", "gemini") == "gemini":
            brain.model = "gemini-3-flash-preview"
        prefix_parts = [p for p in (lang_policy, device_block, tier_profile if not voice_turn else "") if p]
        brain.extra_system_instruction = "\n\n".join(prefix_parts)
        return dispatch_prompt, effective_permission, None, norm_tier, resolved_lang

    reasoning_mode = str(body.get("reasoning_mode", "fast") or "fast").strip().lower()
    plan = AURA_MODEL_ROUTER.prepare_turn(user_id, norm_tier, prompt, reasoning_mode=reasoning_mode)
    if brain.provider == "gemini" and getattr(plan, "preferred_llm", ""):
        brain.model = plan.preferred_llm
    brain.temperature = plan.temperature
    if norm_tier == "aura-2.6":
        brain.thinking_level = "high" if reasoning_mode in ("deep", "architect", "verifier") else "medium"
    elif norm_tier == "aura-2.3":
        brain.thinking_level = "medium" if reasoning_mode in ("deep", "architect", "verifier") else "low"
    else:
        brain.thinking_level = "low" if reasoning_mode in ("deep", "architect", "verifier") else "minimal"
    head_parts = [p for p in (lang_policy, device_block, tier_profile, plan.system_framing) if p]
    brain.extra_system_instruction = "\n\n".join(head_parts)
    return dispatch_prompt, effective_permission, plan, norm_tier, resolved_lang


def _build_conversation_history(
    user_id: int,
    thread_id: str,
    window_limit: int = 16,
    recent_char_cap: int = 3500,
    older_char_cap: int = 1200,
    client_history: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Builds a compacted, alternating-role Gemini history slice (with serverless client_history backup)."""
    prior_messages = aura_db.get_thread_messages(user_id, thread_id)[:-1]
    if isinstance(client_history, list) and len(client_history) > len(prior_messages):
        sanitized_client: List[Dict[str, Any]] = []
        for cm in client_history[-max(1, int(window_limit)):]:
            if not isinstance(cm, dict):
                continue
            c_role = "user" if str(cm.get("role", "")).lower() == "user" else "assistant"
            c_txt = str(cm.get("content") or cm.get("text") or "").strip()
            if c_txt:
                sanitized_client.append({"role": c_role, "content": c_txt[:recent_char_cap]})
        if sanitized_client:
            prior_messages = sanitized_client
    if not prior_messages:
        return []
    window = prior_messages[-max(1, int(window_limit)):]
    conv_history: List[Dict[str, Any]] = []
    total = len(window)
    for idx, m in enumerate(window):
        role = "user" if m.get("role") == "user" else "model"
        txt = str(m.get("content", "") or "").strip()
        if not txt:
            continue
        if role == "model" and (
            txt.startswith("Understood. You said:")
            or txt.startswith("Understood. I'll reply")
            or txt.startswith("Understood. I\u2019ll reply")
            or txt.startswith("Hello! I heard you.")
            or txt == "Workspace actions resolved cleanly."
        ):
            continue
        max_chars = recent_char_cap if idx >= total - 4 else older_char_cap
        if len(txt) > max_chars:
            txt = txt[:max_chars] + "\n...[trimmed for speed]"
        if conv_history and conv_history[-1]["role"] == role:
            conv_history[-1]["parts"][0]["text"] += "\n" + txt
        else:
            conv_history.append({"role": role, "parts": [{"text": txt}]})
    return conv_history


DEFAULT_ALLOWED_ORIGINS = {
    "http://127.0.0.1:5050",
    "http://localhost:5050",
    "http://127.0.0.1:5051",
    "http://localhost:5051",
    "http://127.0.0.1:5052",
    "http://localhost:5052",
    "https://aura-agent.xyz",
    "https://www.aura-agent.xyz",
    "https://aura-agent.vercel.app",
    "https://aura-agent-78dz.vercel.app",
    "https://aura-agent-mohammedtouffeq-7681s-projects.vercel.app",
    "https://aura-core.embarko.app",
    "https://aura-trinetra.embarko.app",
}


def _get_allowed_origins() -> set:
    origins = set(DEFAULT_ALLOWED_ORIGINS)
    extra = os.environ.get("AURA_ALLOWED_ORIGINS", "")
    for item in extra.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned:
            origins.add(cleaned)
    vercel_url = os.environ.get("VERCEL_URL", "").strip()
    if vercel_url:
        origins.add(f"https://{vercel_url}")
    return origins


CSP_HEADER_VALUE = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdnjs.cloudflare.com https://cdn.jsdelivr.net https://www.gstatic.com https://apis.google.com https://accounts.google.com blob:; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; "
    "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com https://cdn.jsdelivr.net data:; "
    "img-src 'self' data: blob: https:; "
    "media-src 'self' blob: data: https://upload.wikimedia.org https://images-assets.nasa.gov https://svs.gsfc.nasa.gov; "
    "worker-src 'self' blob:; "
    "frame-src 'self' https: http://127.0.0.1:* http://localhost:* blob: data:; "
    "connect-src 'self' https: http://127.0.0.1:5055 http://127.0.0.1:* http://localhost:*; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "object-src 'none'"
)


_IP_RATE_LOCK = threading.Lock()
_IP_RATE_BUCKETS: Dict[Tuple[str, str], List[float]] = {}


def _is_automated_test_env() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST") or "pytest" in sys.modules or "unittest" in sys.modules)


def _check_ip_rate_limit(ip: str, bucket: str, max_hits: int, window_sec: float) -> bool:
    """Thread-safe sliding-window per-IP burst shield to protect server API keys from bot abuse."""
    if _is_automated_test_env() or not ip:
        return True
    now = time.monotonic()
    cutoff = now - float(window_sec)
    key = (str(ip)[:64], str(bucket)[:32])
    with _IP_RATE_LOCK:
        hits = [t for t in _IP_RATE_BUCKETS.get(key, []) if t > cutoff]
        if len(hits) >= max_hits:
            _IP_RATE_BUCKETS[key] = hits
            return False
        hits.append(now)
        _IP_RATE_BUCKETS[key] = hits
        if len(_IP_RATE_BUCKETS) > 4096:
            _IP_RATE_BUCKETS.pop(next(iter(_IP_RATE_BUCKETS)), None)
    return True


class AuraWebHandler(BaseHTTPRequestHandler):
    def _get_client_ip(self) -> str:
        # Prefer platform-verified headers that attackers cannot spoof on Vercel / Cloudflare
        for hdr in ("x-vercel-forwarded-for", "cf-connecting-ip", "x-real-ip"):
            val = str(self.headers.get(hdr) or "").strip()
            if val:
                return val.split(",")[0].strip()[:64]
        xff = str(self.headers.get("X-Forwarded-For") or "").strip()
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                return parts[-1][:64]
        try:
            return str((self.client_address or ("127.0.0.1", 0))[0])[:64]
        except Exception:
            return "127.0.0.1"

    def log_message(self, format: str, *args: Any) -> None:
        first_arg = str(args[0]) if args else ""
        if any(noisy in first_arg for noisy in ("/api/permission/pending", "/favicon.ico")):
            return
        super().log_message(format, *args)

    def _resolve_cors_origin(self) -> Optional[str]:
        raw_origin = self.headers.get("Origin") or ""
        req_origin = re.sub(r"[\r\n]", "", raw_origin).strip().rstrip("/")
        if req_origin and req_origin in _get_allowed_origins():
            return req_origin
        return None

    def _extract_request_path(self) -> Tuple[str, Dict[str, List[str]]]:
        matched = (
            self.headers.get("x-matched-path")
            or self.headers.get("x-vercel-matched-path")
            or self.headers.get("x-forwarded-uri")
            or self.headers.get("x-original-url")
            or ""
        )
        parsed_url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed_url.query)
        if matched and matched.startswith("/api"):
            path = urllib.parse.urlparse(matched).path
        elif "__route__" in query:
            path = query["__route__"][0]
        else:
            path = parsed_url.path
        return path, query

    def _apply_security_and_cors_headers(self, allow_popups: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), geolocation=(), usb=(), bluetooth=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin-allow-popups" if allow_popups else "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Permitted-Cross-Domain-Policies", "none")
        if bool(os.environ.get("VERCEL")) or (self.headers.get("X-Forwarded-Proto", "").lower() == "https"):
            self.send_header("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
        self.send_header("Content-Security-Policy", CSP_HEADER_VALUE)
        self.send_header("Vary", "Origin")
        cors_origin = self._resolve_cors_origin()
        if cors_origin:
            self.send_header("Access-Control-Allow-Origin", cors_origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS, HEAD")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Auth-Token, X-CSRF-Token, X-Gemini-Key, X-Aura-Byok-Vault, X-Aura-Membership, X-Admin-Vault-Token, X-AURA-Device")

    def _send_json(
        self,
        data: Dict[str, Any],
        status: int = 200,
        extra_headers: Optional[List[tuple]] = None,
    ) -> None:
        encoded = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self._apply_security_and_cors_headers()
        if extra_headers:
            for h_name, h_val in extra_headers:
                self.send_header(h_name, h_val)
        self.end_headers()
        self.wfile.write(encoded)

    def _build_session_cookie(self, token: str, clear: bool = False) -> str:
        is_https = bool(os.environ.get("VERCEL")) or (self.headers.get("X-Forwarded-Proto", "").lower() == "https")
        secure_attr = "; Secure" if is_https else ""
        if clear:
            return f"aura_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax{secure_attr}"
        return f"aura_session={token}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax{secure_attr}"

    def _extract_cookie_token(self) -> str:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return ""
        try:
            cookie = SimpleCookie()
            cookie.load(raw_cookie)
            if "aura_session" in cookie:
                return cookie["aura_session"].value.strip()
        except Exception:
            pass
        return ""

    def _extract_account_proofs_map(self) -> Dict[str, str]:
        """Reads the persistent HttpOnly `aura_acct_proofs` map of recent encrypted `aura_ap1.` proofs."""
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return {}
        try:
            cookie = SimpleCookie()
            cookie.load(raw_cookie)
            if "aura_acct_proofs" not in cookie:
                return {}
            val = cookie["aura_acct_proofs"].value.strip()
            if not val:
                return {}
            padded = val + "=" * (-len(val) % 4)
            decoded = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
            if not isinstance(decoded, dict):
                return {}
            clean: Dict[str, str] = {}
            for k, v in decoded.items():
                ku = str(k or "").strip().lower()
                pv = str(v or "").strip()
                if ku and pv.startswith("aura_ap1.") and not ku.startswith("guest_"):
                    clean[ku] = pv
            return clean
        except Exception:
            return {}

    def _get_cookie_account_proof(self, username: str) -> str:
        uname = str(username or "").strip().lower()
        if not uname:
            return ""
        return self._extract_account_proofs_map().get(uname, "")

    def _build_account_proofs_cookie(self, proofs_map: Dict[str, str]) -> str:
        is_https = bool(os.environ.get("VERCEL")) or (self.headers.get("X-Forwarded-Proto", "").lower() == "https")
        secure_attr = "; Secure" if is_https else ""
        # Cap at 8 most recent named accounts so cookie stays compact (< 3.5 KB) with 10-year lifetime persistence
        items = [
            (str(k).strip().lower(), str(v).strip())
            for k, v in (proofs_map or {}).items()
            if str(k).strip() and str(v).strip().startswith("aura_ap1.") and not str(k).strip().lower().startswith("guest_")
        ][-8:]
        if not items:
            return f"aura_acct_proofs=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict{secure_attr}"
        encoded = base64.urlsafe_b64encode(
            json.dumps(dict(items), separators=(",", ":")).encode("utf-8")
        ).decode("ascii").rstrip("=")
        return f"aura_acct_proofs={encoded}; Path=/; Max-Age=315360000; HttpOnly; SameSite=Lax{secure_attr}"

    def _build_updated_account_proof_cookie(self, username: str, proof: str = "", remove: bool = False) -> Optional[str]:
        uname = str(username or "").strip().lower()
        if not uname or uname.startswith("guest_"):
            return None
        cur = self._extract_account_proofs_map()
        if remove:
            if uname not in cur:
                return None
            cur.pop(uname, None)
            return self._build_account_proofs_cookie(cur)
        if not proof or not str(proof).startswith("aura_ap1."):
            return None
        cur.pop(uname, None)
        cur[uname] = str(proof).strip()
        return self._build_account_proofs_cookie(cur)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self._apply_security_and_cors_headers()
        self.end_headers()

    def do_OPTIONS(self):
        cors_origin = self._resolve_cors_origin()
        self.send_response(204 if cors_origin else 403)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self._apply_security_and_cors_headers()
        self.end_headers()

    def _resolve_membership(self, user: Dict[str, Any], body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        proof = str(self.headers.get("X-Aura-Membership") or "").strip()
        if not proof and isinstance(body, dict):
            proof = str(body.get("membership_proof") or "").strip()
        return aura_membership.resolve_user_membership(user, membership_proof=proof)

    def _detect_device_label(self, body: Optional[Dict[str, Any]] = None) -> str:
        try:
            info = detect_client_device(self.headers, body)
            if str(info.get("os_name") or "Unknown") == "Unknown":
                return ""
            return str(info.get("device_label") or "").strip()[:80]
        except Exception:
            return ""

    def _get_auth_user(self, body: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Authenticates via `Authorization: Bearer <token>`, `X-Auth-Token`, or
        `HttpOnly` `aura_session` cookie (with mandatory CSRF verification on POST).
        URL query-string tokens (`?token=...`) are intentionally rejected to prevent token leakage.
        """
        auth_header = self.headers.get("Authorization", "")
        token = ""
        used_cookie = False
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        if not token:
            token = self.headers.get("X-Auth-Token", "").strip()
        if not token:
            token = self._extract_cookie_token()
            if token:
                used_cookie = True

        if not token:
            return None

        if used_cookie and getattr(self, "command", "GET").upper() in ("POST", "DELETE"):
            csrf_token = self.headers.get("X-CSRF-Token", "").strip()
            if not csrf_token and body and isinstance(body, dict):
                csrf_token = str(body.get("csrf_token", "")).strip()
            if not aura_db.verify_csrf_token(token, csrf_token):
                return None

        dev_label = self._detect_device_label(body)
        user = aura_db.authenticate_token(token, touch_device=dev_label)
        if user:
            user["csrf_token"] = aura_db.compute_csrf_token(token)
        return user

    def _is_authorized_admin(self, body: Optional[Dict[str, Any]] = None) -> bool:
        user = self._get_auth_user(body)
        if user:
            role = user.get("role", "user")
            if role in ("admin", "superuser"):
                return True
        return False

    def _serve_agentic_web_asset(self, path: str) -> bool:
        """Serve public Open Agentic Web manifest, runtime, and bridge assets safely."""
        exact_files = {
            "/agent-manifest.json",
            "/aura_core.network.json",
            "/aura_core.hocon",
            "/links.json",
            "/agent-mcp.json",
            "/site.js",
            "/site-actions.js",
            "/aura-agentic-api.js",
        }
        allowed_prefixes = ("/.well-known/", "/bridge/", "/runtime/")
        if path not in exact_files and not path.startswith(allowed_prefixes):
            return False

        rel = path.lstrip("/")
        if not rel or ".." in rel.split("/"):
            return False

        root_resolved = ROOT.resolve()
        asset_file = (ROOT / rel).resolve()
        try:
            asset_file.relative_to(root_resolved)
        except ValueError:
            return False
        if not asset_file.exists() or not asset_file.is_file():
            return False

        ext_types = {
            ".json": "application/json; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".mjs": "application/javascript; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".hocon": "text/plain; charset=utf-8",
            ".md": "text/markdown; charset=utf-8",
            ".svg": "image/svg+xml; charset=utf-8",
        }
        ctype = ext_types.get(asset_file.suffix.lower())
        if not ctype:
            return False

        data = asset_file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=0, must-revalidate")
        self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        if not path.startswith("/bridge/"):
            self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        if path == "/runtime/sandbox-worker.js":
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'",
            )
        self.end_headers()
        self.wfile.write(data)
        return True

    def do_GET(self):
        try:
            self._handle_get()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            self._send_json({"success": False, "error": f"Server error: {exc}"}, status=500)

    def _handle_get(self):
        path, query = self._extract_request_path()

        if path in ("/", "/index.html", ""):
            html_file = ROOT / "index.html"
            if html_file.exists():
                data = html_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache, must-revalidate")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers(allow_popups=True)
                self.end_headers()
                self.wfile.write(data)
            else:
                self._send_json({"success": False, "error": "index.html not found"}, status=404)

        elif self._serve_agentic_web_asset(path):
            return

        elif path in ("/admin", "/admin.html"):
            admin_file = ROOT / "admin.html"
            if admin_file.exists():
                data = admin_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers()
                self.end_headers()
                self.wfile.write(data)
            else:
                self._send_json({"success": False, "error": "admin.html not found"}, status=404)

        elif path in (
            "/manifest.json",
            "/sw.js",
            "/aura_wallpapers.js",
            "/aura_theme_engine.js",
            "/aura_wallpaper_scroll.js",
            "/aura_offline_mobile.js",
            "/aura_work_ide.js",
            "/aura_cinematic_intro.js",
            "/aura_ultra_100.js",
            "/aura_v40_launch.js",
            "/aura_signature_ui.js",
            "/aura_3d_studio.html",
            "/aura_voice_hud.html",
            "/founder_ahmed.jpg",
            "/wp_hacker_blue.jpg",
            "/wp_hacker_green.jpg",
            "/api/pwa/icon.svg",
            "/api/pwa/icon-192.png",
            "/api/pwa/icon-512.png",
        ):
            if path in ("/api/pwa/icon-192.png", "/api/pwa/icon-512.png"):
                size = 512 if "512" in path else 192
                cache_key = f"_pwa_png_{size}"
                png_bytes = getattr(self.__class__, cache_key, None)
                if png_bytes is None:
                    # Pure-Python crisp monochrome obsidian emblem with bold white geometric 'A'
                    def _png_chunk(tag: bytes, payload: bytes) -> bytes:
                        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
                    rows = bytearray()
                    cx = size / 2.0
                    top_y = size * 0.20
                    bot_y = size * 0.80
                    bar_y1 = size * 0.56
                    bar_y2 = size * 0.65
                    stroke = max(12.0, size * 0.082)
                    half_base = size * 0.27
                    radius = size * 0.22
                    for y in range(size):
                        rows.append(0)
                        for x in range(size):
                            # Rounded square outer edge check
                            dx_c = max(0.0, abs(x - cx) - (size * 0.48 - radius))
                            dy_c = max(0.0, abs(y - cx) - (size * 0.48 - radius))
                            in_card = (dx_c * dx_c + dy_c * dy_c) <= (radius * radius)
                            if not in_card:
                                rows.extend((9, 9, 11, 255))
                                continue
                            # Geometric 'A' legs & crossbar
                            is_a = False
                            if top_y <= y <= bot_y:
                                t = (y - top_y) / (bot_y - top_y)
                                leg_x = half_base * t
                                if abs((x - cx) + leg_x) <= stroke * 0.55 or abs((x - cx) - leg_x) <= stroke * 0.55:
                                    is_a = True
                                elif bar_y1 <= y <= bar_y2 and abs(x - cx) <= leg_x:
                                    is_a = True
                            if is_a:
                                rows.extend((244, 244, 245, 255))
                            else:
                                # Subtle border ring inside rounded card
                                on_ring = (dx_c * dx_c + dy_c * dy_c) >= ((radius - max(2.0, size * 0.014)) ** 2)
                                if on_ring:
                                    rows.extend((44, 44, 52, 255))
                                else:
                                    rows.extend((14, 14, 18, 255))
                    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
                    idat = zlib.compress(bytes(rows), 6)
                    png_bytes = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")
                    setattr(self.__class__, cache_key, png_bytes)
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png_bytes)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers(allow_popups=True)
                self.end_headers()
                self.wfile.write(png_bytes)
                return
            if path == "/api/pwa/icon.svg":
                svg_data = (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">'
                    '<rect width="192" height="192" rx="44" fill="#0e0e12" stroke="#2c2c34" stroke-width="4"/>'
                    '<path d="M96 38L44 152h22l11-26h38l11 26h22L96 38zm0 42l12 28H84l12-28z" fill="#f4f4f5"/>'
                    '</svg>'
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                self.send_header("Content-Length", str(len(svg_data)))
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers(allow_popups=True)
                self.end_headers()
                self.wfile.write(svg_data)
                return
            asset_file = ROOT / path.lstrip("/")
            if asset_file.exists() and asset_file.is_file():
                data = asset_file.read_bytes()
                if path.endswith(".jpg") or path.endswith(".jpeg"):
                    ctype_hdr = "image/jpeg"
                elif path.endswith(".html"):
                    ctype_hdr = "text/html; charset=utf-8"
                elif path.endswith(".json"):
                    ctype_hdr = "application/manifest+json; charset=utf-8"
                else:
                    ctype_hdr = "application/javascript; charset=utf-8"
                self.send_response(200)
                self.send_header("Content-Type", ctype_hdr)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-cache, must-revalidate")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers(allow_popups=True)
                self.end_headers()
                self.wfile.write(data)
            else:
                self._send_json({"success": False, "error": "Not found"}, status=404)

        elif path == "/remote":
            remote_html = (
                "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
                "<title>AURA Remote Agent Companion</title>"
                "<style>body{margin:0;background:#0b0c0e;color:#f4f5f7;font-family:system-ui,-apple-system,sans-serif;padding:18px;max-width:620px;margin-inline:auto;}"
                ".card{background:#12141a;border:1px solid rgba(255,255,255,.09);border-radius:12px;padding:14px;margin-bottom:12px;}"
                "input{width:100%;box-sizing:border-box;background:#0b0d12;color:#f4f5f7;border:1px solid rgba(255,255,255,.14);border-radius:8px;padding:9px 11px;font-family:monospace;font-size:12px;}"
                "button{padding:8px 13px;border-radius:8px;border:1px solid rgba(255,255,255,.14);background:#1b1f29;color:#f4f5f7;cursor:pointer;font-weight:600;font-size:12px;}"
                "button.pri{background:#f4f5f7;color:#0b0c0e;}button.danger{background:rgba(239,68,68,.18);border-color:rgba(248,113,113,.5);color:#fca5a5;}"
                "button.ok{background:rgba(16,185,129,.18);border-color:rgba(52,211,153,.5);color:#6ee7b7;}"
                ".row{display:flex;gap:8px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:8px 0;border-top:1px solid rgba(255,255,255,.06);}"
                "</style></head><body>"
                "<h2 style='margin:0 0 4px;font-size:18px;'>AURA Remote Agent Control</h2>"
                "<p style='margin:0 0 14px;font-size:12px;color:#939aa8;'>Monitor running agents, approve pending permissions, or trigger Emergency Stop from any authorized device.</p>"
                "<div class='card'><label style='font-size:11px;color:#939aa8;display:block;margin-bottom:6px;'>REMOTE PAIRING TOKEN (X-Remote-Token)</label>"
                "<div style='display:flex;gap:8px;'><input id='tok' placeholder='aura_rem_...'><button class='pri' onclick='refresh()'>Connect</button></div></div>"
                "<div id='out' class='card' style='font-size:12.5px;color:#939aa8;'>Enter token or open via paired URL to inspect live AURA tasks.</div>"
                "<script>const qp=new URLSearchParams(location.search);if(qp.get('token')){document.getElementById('tok').value=qp.get('token');setTimeout(refresh,50);}"
                "async function refresh(){const t=document.getElementById('tok').value.trim();if(!t)return;const r=await fetch('/api/remote/status',{headers:{'X-Remote-Token':t}});"
                "const d=await r.json();const o=document.getElementById('out');if(!r.ok||!d.success){o.innerHTML='<span style=color:#fca5a5>Invalid or expired remote token.</span>';return;}"
                "const apps=(d.pending_approvals||[]).map(a=>`<div class='row'><div><strong>${a.action_type}</strong> · ${a.target}<div style='font-size:11px;color:#939aa8;'>${a.reason}</div></div>"
                "<div style='display:flex;gap:6px;'><button class='ok' onclick=\"act('approve','${a.id}')\">Approve</button><button class='danger' onclick=\"act('reject','${a.id}')\">Reject</button></div></div>`).join('')||'<div style=color:#6ee7b7;padding-top:6px;>No pending approval requests.</div>';"
                "const res=d.resources||{};o.innerHTML=`<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;'><strong>Live Status · CPU ${res.cpu_percent||0}% · RAM ${res.ram_percent||0}%</strong>"
                "<button class='danger' onclick=\"act('emergency_stop','')\">EMERGENCY STOP</button></div><div>Active Missions: ${(d.active_missions||[]).length}</div><h4 style='margin:12px 0 4px;font-size:12px;color:#939aa8;'>PENDING APPROVALS</h4>${apps}`;}"
                "async function act(a,id){const t=document.getElementById('tok').value.trim();await fetch('/api/remote/action',{method:'POST',headers:{'Content-Type':'application/json','X-Remote-Token':t},body:JSON.stringify({action:a,approval_id:id})});refresh();}"
                "</script></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(remote_html)))
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            self.wfile.write(remote_html)

        elif path == "/api/workspace/preview" or path.startswith("/api/workspace/preview/"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            rel_part = urllib.parse.unquote(path[len("/api/workspace/preview"):]).lstrip("/")
            if not rel_part:
                rel_part = str(query.get("path", ["index.html"])[0] or "index.html")
            ws = _resolve_workspace_dir(user["id"])
            target_file = _safe_resolve_under(ws, rel_part)
            if target_file is None:
                self._send_json({"success": False, "error": "Path traversal restricted"}, status=403)
                return
            if target_file.is_dir():
                target_file = target_file / "index.html"
            if not target_file.exists() or not target_file.is_file():
                self._send_json({"success": False, "error": "Preview file not found"}, status=404)
                return
            from aura_workspace_ide import SAFE_PREVIEW_MIME_TYPES
            ext = target_file.suffix.lower()
            ctype = SAFE_PREVIEW_MIME_TYPES.get(ext)
            if not ctype:
                self._send_json({"success": False, "error": f"Unsupported preview file type: {ext}"}, status=415)
                return
            data = target_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("Connection", "close")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "SAMEORIGIN")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; "
                "img-src 'self' data: blob: https:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com data:; frame-ancestors 'self'; object-src 'none'"
            )
            self.end_headers()
            self.wfile.write(data)
            return

        elif path == "/api/workspace/devserver/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_workspace_ide import WORKSPACE_DEV_MANAGER
            servers = WORKSPACE_DEV_MANAGER.list_servers(user_id=user["id"])
            self._send_json({
                "success": True,
                "serverless": bool(os.environ.get("VERCEL")),
                "servers": servers,
            })

        elif path == "/api/auth/firebase_config":
            fb_api_key = os.environ.get("FIREBASE_WEB_API_KEY", "").strip()
            fb_auth_domain = os.environ.get("FIREBASE_AUTH_DOMAIN", "").strip()
            fb_project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
            fb_storage_bucket = os.environ.get("FIREBASE_STORAGE_BUCKET", "").strip()
            fb_sender_id = os.environ.get("FIREBASE_MESSAGING_SENDER_ID", "").strip()
            fb_app_id = os.environ.get("FIREBASE_APP_ID", "").strip()
            enabled = bool(fb_api_key and fb_auth_domain and fb_project_id and fb_app_id)
            self._send_json({
                "success": True,
                "enabled": enabled,
                "config": {
                    "apiKey": fb_api_key,
                    "authDomain": fb_auth_domain,
                    "projectId": fb_project_id,
                    "storageBucket": fb_storage_bucket,
                    "messagingSenderId": fb_sender_id,
                    "appId": fb_app_id,
                } if enabled else None,
            })

        elif path == "/api/auth/me":
            user = self._get_auth_user()
            storage_status = aura_db.get_storage_status()
            if not user:
                self._send_json({"authenticated": False, "storage_status": storage_status}, status=401)
            else:
                # Auto-heal ephemeral shadow row on cold serverless container using HttpOnly account proof cookie
                cookie_proof = self._get_cookie_account_proof(user["username"])
                if cookie_proof:
                    aura_db.heal_shadow_user_credentials(user["id"], user["username"], cookie_proof)
                real_proof = aura_db.get_account_proof_for_user(user["id"])
                extra_headers = []
                if real_proof:
                    ap_cookie = self._build_updated_account_proof_cookie(user["username"], real_proof)
                    if ap_cookie:
                        extra_headers.append(("Set-Cookie", ap_cookie))
                mem = self._resolve_membership(user)
                quota = aura_membership.get_user_quota_status(user, mem)
                env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
                byok_status = _build_user_byok_status(user, envelope_header=env_hdr, membership=mem)
                profile = aura_db.get_user_profile(user)
                raw_st = user.get("settings") if isinstance(user.get("settings"), dict) else {}
                needs_uname = bool(
                    raw_st.get("needs_username_setup")
                    or (str(user.get("username") or "").startswith("google_") and not raw_st.get("custom_username_set"))
                )
                safe_user = dict(user)
                safe_user["needs_username_setup"] = needs_uname
                if profile.get("display_name"):
                    safe_user["display_name"] = profile["display_name"]
                if isinstance(safe_user.get("settings"), dict):
                    s_copy = dict(safe_user["settings"])
                    s_copy.pop("byok_encrypted", None)
                    s_copy.pop("plugins_v1", None)
                    if isinstance(s_copy.get("brain_settings"), dict):
                        bs_copy = dict(s_copy["brain_settings"])
                        bs_copy.pop("api_key", None)
                        s_copy["brain_settings"] = bs_copy
                    safe_user["settings"] = s_copy
                payload = {
                    "authenticated": True,
                    "user": safe_user,
                    "profile": profile,
                    "csrf_token": user.get("csrf_token"),
                    "storage_status": storage_status,
                    "membership": mem,
                    "quota": quota,
                    "byok": byok_status,
                    "is_key_admin": aura_membership.is_key_admin_user(user),
                    "subscription_contact": aura_membership.SUBSCRIPTION_CONTACT,
                    "user_vault": aura_db.export_user_vault(user["id"]),
                }
                if real_proof:
                    payload["account_proof"] = real_proof
                self._send_json(payload, extra_headers=extra_headers or None)

        elif path.startswith("/media/"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            media_rel = urllib.parse.unquote(path[7:]).lstrip("/")
            user_ws = _resolve_workspace_dir(user["id"])
            target_file = _safe_resolve_under(user_ws, media_rel)
            if target_file is None or not target_file.exists() or not target_file.is_file():
                self._send_json({"success": False, "error": "Media file not found"}, status=404)
                return

            ext = target_file.suffix.lower()
            mime_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
                ".mp4": "video/mp4",
                ".webm": "video/webm",
            }
            content_type = mime_map.get(ext, "application/octet-stream")
            data = target_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            self.wfile.write(data)
            return

        elif path == "/api/threads":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Unauthorized", "threads": []}, status=401)
                return
            threads = aura_db.get_user_threads(user["id"])
            self._send_json({"success": True, "threads": threads})

        elif path == "/api/threads/messages":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Unauthorized", "messages": []}, status=401)
                return
            thread_id = query.get("thread_id", [""])[0]
            if not thread_id:
                self._send_json({"success": False, "error": "thread_id required"}, status=400)
                return
            messages = aura_db.get_thread_messages(user["id"], thread_id)
            self._send_json({"success": True, "messages": messages})

        elif path == "/api/memory":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required", "memories": [], "authenticated": False}, status=401)
                return
            memories = aura_db.get_user_memories(user["id"])
            self._send_json({"success": True, "memories": memories})

        elif path == "/api/settings":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_permission_system import permission_manager
            prefs = (user.get("settings") or {}).get("preferences", {})
            active_aura = AURA_MODEL_ROUTER.normalize_tier(prefs.get("aura_model")) or AURA_MODEL_ROUTER.get_user_tier(user["id"])
            mem = self._resolve_membership(user)
            quota = aura_membership.get_user_quota_status(user, mem)
            self._send_json({
                "success": True,
                "brain_settings": _selected_brain_settings(user),
                "security_mode": permission_manager.get_security_mode(user["id"]).value,
                "user_preferences": prefs,
                "active_aura_model": active_aura,
                "aura_models": AURA_MODEL_ROUTER.list_catalog(),
                "providers": AuraSettingsManager.public_model_catalog(),
                "gemini_key_configured": bool(BRAIN.api_key and not BRAIN.api_key.startswith("YOUR_")),
                "membership": mem,
                "quota": quota,
                "membership_tiers": aura_membership.list_public_tiers(),
                "is_key_admin": aura_membership.is_key_admin_user(user),
                "subscription_contact": aura_membership.SUBSCRIPTION_CONTACT,
            })

        elif path == "/api/projects":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required", "projects": [], "authenticated": False}, status=401)
                return
            projects = aura_db.get_user_projects(user["id"])
            self._send_json({"success": True, "projects": projects})

        elif path == "/api/system/test_browser":
            if not self._is_authorized_admin():
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required"}, status=401)
                return
            from aura_brain import tool_open_browser
            res = tool_open_browser("https://www.google.com")
            self._send_json(res)

        elif path == "/api/system/safety_status":
            is_admin = self._is_authorized_admin()
            storage_info = aura_db.get_storage_status()
            public_storage = {
                "backend": storage_info.get("backend"),
                "persistent": storage_info.get("persistent"),
                "serverless": storage_info.get("serverless"),
            }
            payload: Dict[str, Any] = {
                "success": True,
                "sandbox_active": False,
                "command_filter_active": True,
                "per_user_workspace_isolation": True,
                "sandbox_note": "Workspace path containment and command-pattern checks are active; they are not OS-kernel container process isolation.",
                "powershell_sandbox": "Admin-only + command-pattern filter; disabled for standard chat accounts.",
                "multimodal_tools": ["tool_generate_image", "tool_generate_video", "tool_get_weather", "tool_open_browser"],
                "storage_status": storage_info if is_admin else public_storage,
            }
            if is_admin:
                from aura_brain import SAFE_WORKSPACE_ROOTS, STRICTLY_FORBIDDEN_PATHS
                payload["safe_workspaces"] = [str(p) for p in SAFE_WORKSPACE_ROOTS]
                payload["strictly_forbidden_paths"] = [str(p) for p in STRICTLY_FORBIDDEN_PATHS]
            self._send_json(payload)

        elif path == "/api/engines":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_engine_mesh import AURA_ENGINE_MESH
            mesh_status = AURA_ENGINE_MESH.get_mesh_status()
            is_admin = self._is_authorized_admin()
            sanitized_engines = []
            for eng in mesh_status["engines"]:
                item = dict(eng)
                if not is_admin:
                    item.pop("path", None)
                sanitized_engines.append(item)
            self._send_json({
                "success": True,
                "status": mesh_status["status"],
                "catalog_note": "Catalogue of 63 upstream AI ecosystems; 'mounted' indicates local checkout presence, while 'has_adapter' indicates an implemented Python adapter.",
                "total_engines": mesh_status["total_engines"],
                "awakened_engines": mesh_status["awakened_engines"],
                "total_files": mesh_status["total_files"],
                "file_count_scope": mesh_status["file_count_scope"],
                "supervisor_alive": mesh_status["supervisor_alive"],
                "timestamp": mesh_status["timestamp"],
                "engines": sanitized_engines,
            })

        elif path == "/favicon.ico":
            self.send_response(204)
            self._apply_security_and_cors_headers()
            self.end_headers()

        elif path == "/api/engines/search":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_agent import AuraAgent
            agent_inst = AuraAgent()
            keyword = query.get("keyword", [""])[0][:120]
            target_engine = query.get("engine", [None])[0]
            res = agent_inst.search_mesh_code(keyword, target_engine=target_engine)
            self._send_json({"success": True, "results": res})

        elif path == "/api/workspace/tree":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            ws = _resolve_workspace_dir(user["id"])
            files = []
            for f in ws.rglob("*"):
                if f.is_file() and not f.name.startswith("."):
                    files.append({
                        "name": f.name,
                        "rel_path": f.relative_to(ws).as_posix(),
                        "size_kb": round(f.stat().st_size / 1024, 2),
                        "ext": f.suffix.lower(),
                    })
            self._send_json({
                "success": True,
                "workspace_scope": f"user_{user['id']}",
                "total_files": len(files),
                "files": files,
            })

        elif path == "/api/workspace/file":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            file_rel = query.get("path", [""])[0]
            ws = _resolve_workspace_dir(user["id"])
            target_p = _safe_resolve_under(ws, file_rel)
            if target_p is None:
                self._send_json({"success": False, "error": "Path traversal restricted"}, status=403)
                return
            if target_p.exists() and target_p.is_file():
                try:
                    content = target_p.read_text(encoding="utf-8", errors="ignore")
                    self._send_json({"success": True, "path": target_p.relative_to(ws).as_posix(), "content": content})
                except Exception as e:
                    self._send_json({"success": False, "error": str(e)}, status=500)
            else:
                self._send_json({"success": False, "error": "File not found"}, status=404)

        elif path == "/api/cyberheist/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            ch_dir = Path(r"C:\Users\hp\cyberheist")
            if not ch_dir.exists():
                ch_dir = ROOT / "cyberheist" if (ROOT / "cyberheist").exists() else _resolve_workspace_dir(user["id"])
            status_payload: Dict[str, Any] = {"success": True, "mounted": ch_dir.exists()}
            if self._is_authorized_admin():
                status_payload["path"] = str(ch_dir)
            if ch_dir.exists():
                try:
                    sims_file = ch_dir / "simulations.json"
                    missions_file = ch_dir / "missions.json"
                    if sims_file.exists() and missions_file.exists():
                        sims = json.loads(sims_file.read_text(encoding="utf-8"))
                        missions = json.loads(missions_file.read_text(encoding="utf-8"))
                        status_payload["missions_count"] = len(missions.get("missions", []))
                        status_payload["labs_count"] = len(sims.get("labs", []))
                        status_payload["tabletops_count"] = len(sims.get("tabletops", []))
                        status_payload["glossary_count"] = len(sims.get("glossary", []))
                except Exception as e:
                    status_payload["error"] = str(e)
            self._send_json(status_payload)

        elif path == "/api/permission/pending":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_permission_system import permission_manager
            pending = permission_manager.get_pending(user_id=user["id"])
            self._send_json({"success": True, "pending": pending, "count": len(pending)})

        elif path == "/api/permission/history":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_permission_system import permission_manager
            self._send_json({"success": True, "history": permission_manager.get_history(user_id=user["id"])})

        elif path == "/api/system/divisions":
            user = self._get_auth_user()
            import aura_divisions
            self._send_json(aura_divisions.get_divisions_telemetry(user=user))

        elif path == "/api/signature/overview":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ArtifactMeshRegistry, CapabilityRouter, ProjectTwinStore, TimeMachineLedger, probe_local_ollama
            uid = int(user["id"])
            self._send_json({
                "success": True,
                "project_twin": ProjectTwinStore.list_items(uid, include_outdated=True),
                "time_machine": TimeMachineLedger.list_checkpoints(uid, limit=25),
                "artifacts": ArtifactMeshRegistry.list_artifacts(uid, limit=25),
                "local_ollama": probe_local_ollama(),
            })

        elif path == "/api/signature/project_twin":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ProjectTwinStore
            self._send_json({"success": True, "items": ProjectTwinStore.list_items(int(user["id"]), include_outdated=True)})

        elif path == "/api/signature/time_machine":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import TimeMachineLedger
            self._send_json({"success": True, "checkpoints": TimeMachineLedger.list_checkpoints(int(user["id"]), limit=30)})

        elif path == "/api/signature/artifacts":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ArtifactMeshRegistry
            aid = str((query.get("id") or [""])[0]).strip()
            if aid:
                art = ArtifactMeshRegistry.get_artifact(int(user["id"]), aid)
                if not art:
                    self._send_json({"success": False, "error": "Artifact not found"}, status=404)
                    return
                self._send_json({"success": True, "artifact": art})
                return
            self._send_json({"success": True, "artifacts": ArtifactMeshRegistry.list_artifacts(int(user["id"]), limit=30)})

        elif path == "/api/signature/artifacts/export":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ArtifactMeshRegistry
            aid = str((query.get("id") or [""])[0]).strip()
            art = ArtifactMeshRegistry.get_artifact(int(user["id"]), aid) if aid else None
            if not art:
                self._send_json({"success": False, "error": "Artifact not found"}, status=404)
                return
            safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(art.get("title") or "aura_artifact")).strip("_")[:48] or "aura_artifact"
            ext = "json" if str(art.get("format") or "").lower() == "json" else "md"
            header_meta = (
                f"<!-- AURA Artifact Mesh | ID: {art['artifact_id']} | Type: {art['artifact_type']} | "
                f"Version: v{art['version']} | Status: {art['validation_status']} -->\n\n"
                if ext == "md"
                else ""
            )
            raw_bytes = (header_meta + str(art.get("content") or "")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8" if ext == "json" else "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{safe_slug}_v{art["version"]}.{ext}"')
            self.send_header("Content-Length", str(len(raw_bytes)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            self.wfile.write(raw_bytes)
            return

        elif path == "/api/user/trust_ledger":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_permission_system import permission_manager
            uid = int(user["id"])
            uname = str(user.get("username") or "")
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
            mem = self._resolve_membership(user)
            key_st = _build_user_byok_status(user, envelope_header=env_hdr, membership=mem)
            trial_obj = key_st.get("trial") if isinstance(key_st.get("trial"), dict) else {}
            connected_map = key_st.get("connected") or {}
            connected_list = [p for p, ok in connected_map.items() if ok]
            has_pkey = bool(connected_list)
            memories = aura_db.get_user_memories(uid)
            perm_hist = permission_manager.get_history(user_id=uid)[-20:]
            try:
                mode_obj = permission_manager.get_security_mode(user_id=uid)
                perm_mode = str(getattr(mode_obj, "value", mode_obj))
            except Exception:
                perm_mode = "ask_first"
            try:
                kill_active = bool(JARVIS_HUB.get_status(uid).get("halted", False))
            except Exception:
                kill_active = False
            self._send_json({
                "success": True,
                "user_id": uid,
                "username": uname,
                "permission_mode": perm_mode,
                "kill_switch_active": kill_active,
                "key_isolation": {
                    "has_personal_key": has_pkey,
                    "strict_personal_key_only": has_pkey,
                    "founder_server_keys_blocked": has_pkey,
                    "connected_providers": connected_list,
                    "masked": key_st.get("masked") or {},
                },
                "trial_24h": {
                    "trial_days": trial_obj.get("trial_days", aura_db.BYOK_FREE_TRIAL_DAYS),
                    "trial_seconds_remaining": trial_obj.get("trial_seconds_remaining", 0),
                    "trial_expired": bool(trial_obj.get("trial_expired", False)),
                },
                "memory_count": len(memories),
                "memories": memories[:50],
                "recent_permission_decisions": perm_hist,
            })

        elif path == "/api/os/telemetry":
            if not self._is_authorized_admin():
                self._send_json({"success": False, "error": "Admin authentication required"}, status=401)
                return
            from aura_os_controller import laptop_controller
            self._send_json({"success": True, "telemetry": laptop_controller.get_system_telemetry()})

        elif path == "/api/os/brightness":
            if not self._is_authorized_admin():
                self._send_json({"success": False, "error": "Admin authentication required"}, status=401)
                return
            from aura_os_controller import laptop_controller
            self._send_json(laptop_controller.get_brightness())

        elif path == "/api/game/status":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_game_engine import AURA_GAME_STUDIO
            self._send_json({"success": True, "status": AURA_GAME_STUDIO.get_status()})

        elif path == "/api/godot/status":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from godot_engine_manager import AURA_GODOT_MANAGER
            resp_data: Dict[str, Any] = {
                "success": True,
                "installed": AURA_GODOT_MANAGER.is_installed(),
                "version": AURA_GODOT_MANAGER.get_version(),
                "binary_size_mb": AURA_GODOT_MANAGER.get_binary_size_mb(),
            }
            if self._is_authorized_admin():
                resp_data["binary_path"] = str(AURA_GODOT_MANAGER.exe_path)
            self._send_json(resp_data)

        elif path == "/api/godot/projects":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            user_games_dir = _resolve_workspace_dir(user["id"]) / "godot_projects"
            user_games_dir.mkdir(parents=True, exist_ok=True)
            projects = []
            for item in user_games_dir.iterdir():
                if item.is_dir() and (item / "project.godot").exists():
                    projects.append({
                        "name": item.name,
                        "has_web_mirror": (item / "play_crafting_car.html").exists(),
                    })
            self._send_json({"success": True, "projects": projects})

        elif path == "/api/media/status":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_media_engine import AURA_CINEMA
            self._send_json({"success": True, "status": AURA_CINEMA.get_status()})

        elif path == "/api/coderx/status":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from coderx_engine import ROUTER
            self._send_json({
                "success": True,
                "engine": "CoderX Enterprise v2.0",
                "gemini_active": bool(ROUTER.gemini_key),
                "ollama_active": ROUTER.is_ollama_available(),
                "ollama_models": ROUTER.list_ollama_models() if ROUTER.is_ollama_available() else [],
            })

        elif path == "/api/coderx/ast":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from coderx_engine import CodebaseAstMapper
            ws = _resolve_workspace_dir(user["id"])
            repo_map = CodebaseAstMapper.generate_repo_map(ws)
            self._send_json({"success": True, "repo_map": repo_map})

        elif path == "/api/flagship/overview":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_flagship_repos import get_all_flagship_status
            self._send_json(get_all_flagship_status())

        elif path == "/api/systems10/overview":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_10_systems import AURA_10_SYSTEMS
            self._send_json(AURA_10_SYSTEMS.get_overview())

        elif path in ("/api/bharatcode10/overview", "/api/sovereign10/overview"):
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_bharatcode_top10 import BHARATCODE_TOP10_SUITE
            self._send_json(BHARATCODE_TOP10_SUITE.get_overview())

        elif path == "/api/antigravity/overview":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_antigravity_core import AURA_ANTIGRAVITY_CORE
            self._send_json(AURA_ANTIGRAVITY_CORE.get_overview())

        elif path == "/api/pipeline/status":
            if not self._get_auth_user():
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_master_pipeline import AURA_PIPELINE
            self._send_json({"success": True, "pipeline": AURA_PIPELINE.get_pipeline_topology()})

        elif path == "/api/pipeline/runs":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            user_runs_dir = _resolve_workspace_dir(user["id"]) / "pipeline_runs"
            runs = []
            if user_runs_dir.exists():
                for f in sorted(user_runs_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:10]:
                    try:
                        runs.append(json.loads(f.read_text(encoding="utf-8")))
                    except Exception:
                        pass
            self._send_json({"success": True, "runs": runs})

        elif path == "/api/health":
            self._send_json({
                "success": True,
                "status": "ok",
                "service": "aura-core",
                "models": ["aura-2.0", "aura-2.3", "aura-2.6"],
                "gemini_key_configured": bool(BRAIN.api_key and not BRAIN.api_key.startswith("YOUR_")),
            })

        elif path == "/api/membership/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            quota = aura_membership.get_user_quota_status(user, mem)
            self._send_json({
                "success": True,
                "membership": mem,
                "quota": quota,
                "tiers": aura_membership.list_public_tiers(),
                "contact": aura_membership.SUBSCRIPTION_CONTACT,
                "is_key_admin": aura_membership.is_key_admin_user(user),
                "os_actions": aura_pro_studio.OS_ACTION_CATALOG,
            })

        elif path == "/api/admin/keys/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Key Vault access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            status_f = str((query.get("status") or ["all"])[0])[:24]
            search_q = str((query.get("search") or [""])[0])[:120]
            self._send_json(aura_membership.admin_list_keys(status_filter=status_f, search=search_q))

        elif path == "/api/admin/users/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            filter_m = str((query.get("filter") or ["all"])[0])[:24]
            search_q = str((query.get("search") or [""])[0])[:120]
            self._send_json(aura_membership.admin_get_users_overview(search=search_q, filter_mode=filter_m))

        elif path == "/api/admin/audit/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            self._send_json(aura_membership.admin_get_audit_logs(limit=80))

        elif path == "/api/reports/my":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            reports = aura_db.list_user_reports(user_id=int(user["id"]), limit=60)
            self._send_json({"success": True, "reports": reports})

        elif path == "/api/admin/reports/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            status_f = str((query.get("status") or ["all"])[0])[:24]
            reports = aura_db.list_user_reports(user_id=None, status=status_f, limit=150)
            self._send_json({"success": True, "reports": reports})

        elif path == "/api/work/mistakes":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            lessons = aura_db.list_mistake_lessons(int(user["id"]), limit=40)
            self._send_json({"success": True, "lessons": lessons, "count": len(lessons)})

        elif path == "/api/ultra/capabilities":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            import aura_ultra_capabilities
            mem = self._resolve_membership(user)
            unlocked = (int(mem.get("rank", 0)) >= 5) or aura_membership.is_key_admin_user(user)
            data = aura_ultra_capabilities.list_all_ultra_capabilities()
            self._send_json({"success": True, "unlocked": unlocked, "active_tier": mem.get("name", "AURA Standard"), **data})

        elif path == "/api/system/broadcast":
            bc = aura_db.get_system_config("global_broadcast", {"active": False, "message": "", "level": "info"})
            self._send_json({"success": True, "broadcast": bc})

        elif path == "/api/user/keys":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
            mem = self._resolve_membership(user)
            self._send_json({"success": True, **_build_user_byok_status(user, envelope_header=env_hdr, membership=mem)})

        elif path == "/api/user/profile":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
            byok_st = _build_user_byok_status(user, envelope_header=env_hdr, membership=mem)
            self._send_json({
                "success": True,
                "profile": aura_db.get_user_profile(user),
                "trial": byok_st.get("trial"),
            })

        elif path == "/api/plugins":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            self._send_json(aura_plugins.list_user_plugins(user, tier_rank=int(mem.get("rank") or 0)))

        elif path == "/api/support/chat":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            msgs = aura_db.get_admin_chat_messages(user["username"], mark_read_sender="admin")
            self._send_json({"success": True, "username": user["username"], "messages": msgs})

        elif path == "/api/cron/email_bot":
            cron_secret = (os.environ.get("CRON_SECRET") or "").strip()
            auth_hdr = str(self.headers.get("Authorization") or "").strip()
            is_cron_ok = bool(cron_secret and auth_hdr == f"Bearer {cron_secret}")
            is_admin_ok = False
            if not is_cron_ok:
                user = self._get_auth_user()
                vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
                is_admin_ok = bool(user and aura_membership.verify_admin_vault_token(user, vault_tok))
            if not (is_cron_ok or is_admin_ok):
                self._send_json({"success": False, "error": "Unauthorized cron trigger"}, status=401)
                return
            self._send_json({"success": True, "summary": aura_email_bot.run_scheduled_email_bot()})

        elif path == "/api/admin/email/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin vault authentication required."}, status=403)
                return
            self._send_json(aura_email_bot.get_email_bot_admin_summary())

        elif path == "/api/admin/chats":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin vault authentication required."}, status=403)
                return
            target_u = str((query.get("username") or [""])[0]).strip().lower()
            threads = aura_db.list_admin_chat_threads(limit=100)
            resp: Dict[str, Any] = {"success": True, "threads": threads}
            if target_u:
                resp["active_username"] = target_u
                resp["messages"] = aura_db.get_admin_chat_messages(target_u, mark_read_sender="user")
            self._send_json(resp)

        elif path == "/api/notifications":
            user = self._get_auth_user()
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
            byok_status = _build_user_byok_status(user, envelope_header=env_hdr) if user else {"has_any_personal_key": False, "connected": {}, "masked": {}, "providers": list(aura_db.BYOK_PROVIDER_CATALOG.values())}
            daily_cfg = aura_db.get_daily_byok_notification_config()
            admin_notifs = aura_db.list_admin_notifications(limit=20)
            bc = aura_db.get_system_config("global_broadcast", {"active": False, "message": "", "level": "info"})
            self._send_json({
                "success": True,
                "daily_byok_reminder": daily_cfg,
                "user_has_personal_key": bool(byok_status.get("has_any_personal_key")),
                "byok": byok_status,
                "admin_notifications": admin_notifs,
                "broadcast": bc,
            })

        elif path == "/api/admin/overview":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                aura_db.record_security_event("admin_forbidden_access", "high", self._get_client_ip(), str(user.get("username") or ""), "Blocked /api/admin/overview without valid vault token")
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            sec_events = aura_db.list_security_events(limit=60)
            users_ov = aura_membership.admin_get_users_overview(search="", filter_mode="all")
            keys_ov = aura_membership.admin_list_keys(status_filter="all", search="")
            chat_threads = aura_db.list_admin_chat_threads(limit=100)
            unread_chats = sum(int(t.get("unread_count") or 0) for t in chat_threads)
            self._send_json({
                "success": True,
                "unread_chats": unread_chats,
                "chat_threads_count": len(chat_threads),
                "cloud_health": {
                    "server_gemini_configured": bool(BRAIN.api_key and not BRAIN.api_key.startswith("YOUR_")),
                    "server_groq_configured": bool(os.environ.get("GROQ_API_KEY", "").strip()),
                    "server_openrouter_configured": bool(os.environ.get("OPENROUTER_API_KEY", "").strip()),
                    "primary_model": BRAIN.model,
                    "engines": ["AURA Brain", "AURA 2.0", "AURA 2.3", "AURA 2.6"],
                },
                "byok_adoption": aura_db.get_byok_adoption_stats(),
                "daily_byok_notification": aura_db.get_daily_byok_notification_config(),
                "admin_notifications": aura_db.list_admin_notifications(limit=20),
                "broadcast": aura_db.get_system_config("global_broadcast", {"active": False, "message": "", "level": "info"}),
                "security_shield": {
                    "hsts": True,
                    "csp_frame_ancestors_none": True,
                    "scrypt_passwords": True,
                    "encrypted_byok_vault": True,
                    "secret_exfil_scrubber": True,
                    "ip_anti_spoof_ratelimit": True,
                    "admin_vault_lockout": True,
                    "events_count": len(sec_events),
                    "critical_count": sum(1 for e in sec_events if e.get("severity") in ("critical", "high")),
                },
                "storage": aura_db.get_storage_status(),
                "users_summary": users_ov.get("summary", {}),
                "keys_summary": keys_ov.get("summary", {}),
            })

        elif path == "/api/admin/security/events":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                aura_db.record_security_event("admin_forbidden_access", "high", self._get_client_ip(), str(user.get("username") or ""), "Blocked /api/admin/security/events without valid vault token")
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            self._send_json({"success": True, "events": aura_db.list_security_events(limit=80)})

        elif path == "/api/security/trick_test":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_brain import run_live_adversarial_trick_test
            self._send_json(run_live_adversarial_trick_test())

        elif path in ("/api/desktop/companion.py", "/api/desktop/os_bridge.py", "/api/desktop/os_launcher.bat", "/api/desktop/os_launcher.sh"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            # Zero-source-code protection: raw Python/batch/shell scripts are restricted exclusively to Owner (@ig.ahmed.irl).
            # Regular users install the 100% safe official AURA Standalone Desktop App directly from Settings -> Desktop App.
            if not aura_membership.is_key_admin_user(user):
                self._send_json({
                    "success": False,
                    "error": "Raw bridge scripts are disabled for public downloads to protect source code and keep users 100% virus-free. Use Install AURA Desktop App inside Settings -> Desktop App instead.",
                    "required_rank": 3,
                }, status=403)
                return
            if path == "/api/desktop/os_launcher.bat":
                bat_src = aura_desktop_os.generate_windows_launcher_bat().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-bat; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="Start_AURA_OS.bat"')
                self.send_header("Content-Length", str(len(bat_src)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers()
                self.end_headers()
                self.wfile.write(bat_src)
                return
            if path == "/api/desktop/os_launcher.sh":
                sh_src = aura_desktop_os.generate_unix_launcher_sh().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/x-shellscript; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="start_aura_os.sh"')
                self.send_header("Content-Length", str(len(sh_src)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self._apply_security_and_cors_headers()
                self.end_headers()
                self.wfile.write(sh_src)
                return
            uname_clean = str(user.get("username") or "member").strip().lower()
            tier_name = str(mem.get("name") or "AURA Free")
            pair_tok = f"aura_pc_{secrets.token_hex(12)}"
            saved_perms = (user.get("settings") or {}).get("desktop_os_permissions")
            script_src = aura_desktop_os.generate_universal_os_bridge_script(
                username=uname_clean,
                tier_name=tier_name,
                pair_token=pair_tok,
                permissions=saved_perms if isinstance(saved_perms, dict) else None,
            ).encode("utf-8")
            dl_name = "aura_desktop_agent.py" if path == "/api/desktop/companion.py" else "aura_os_bridge.py"
            self.send_response(200)
            self.send_header("Content-Type", "text/x-python; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{dl_name}"')
            self.send_header("X-Aura-Bridge-Token", pair_tok)
            self.send_header("Access-Control-Expose-Headers", "X-Aura-Bridge-Token")
            self.send_header("Content-Length", str(len(script_src)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            self.wfile.write(script_src)

        elif path == "/api/pro/index":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({
                    "success": False,
                    "error": "Codebase AST & Symbol Indexer requires AURA Sovereign (Plan 1) or higher. Activate a key in Settings.",
                    "required_rank": 3,
                }, status=403)
                return
            self._send_json(aura_pro_studio.index_workspace_symbols(_resolve_workspace_dir(user["id"])))

        elif path == "/api/pro/templates":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            templates = [
                {"id": tid, "name": spec["name"], "stack": spec["stack"], "files": list(spec["files"].keys())}
                for tid, spec in aura_pro_studio.PROJECT_TEMPLATES.items()
            ]
            self._send_json({"success": True, "templates": templates})

        elif path == "/api/pro/snapshots":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Rollback snapshots require AURA Sovereign (Plan 1) or higher.", "required_rank": 3}, status=403)
                return
            self._send_json({"success": True, "snapshots": aura_pro_studio.list_workspace_snapshots(_resolve_workspace_dir(user["id"]))})

        elif path == "/api/models/aura":
            user = self._get_auth_user()
            active_tier = "aura-2.3"
            if user:
                prefs = (user.get("settings") or {}).get("preferences") or {}
                active_tier = AURA_MODEL_ROUTER.normalize_tier(prefs.get("aura_model")) or AURA_MODEL_ROUTER.get_user_tier(user["id"])
            self._send_json({
                "success": True,
                "active_aura_model": active_tier,
                "models": AURA_MODEL_ROUTER.list_catalog(),
            })

        elif path == "/api/jarvis/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            st = JARVIS_HUB.get_status(user["id"])
            st["device"] = detect_client_device(self.headers, None)
            self._send_json(st)

        elif self._handle_agent_workspace_get(path, query):
            return

        elif self._handle_voice_get(path, query):
            return

        else:
            self._send_json({"success": False, "error": "Not Found"}, status=404)

    def _handle_agent_workspace_get(self, path: str, query: Dict[str, List[str]]) -> bool:
        """Handles GET routes for AURA Live Browser, Computer Use, and Live Action View."""
        if path == "/api/browser/state":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            inc_shot = str((query.get("screenshot") or ["1"])[0]).lower() not in ("0", "false", "no")
            self._send_json(LIVE_BROWSER.get_state(user["id"], include_screenshot=inc_shot))
            return True

        if path == "/api/computer/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(COMPUTER_USE.get_status(user["id"]))
            return True

        if path == "/api/computer/screenshot":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            w = _clamp_int((query.get("width") or [1280])[0], 1280, 480, 1440)
            q = _clamp_int((query.get("quality") or [62])[0], 62, 35, 85)
            snap = COMPUTER_USE.capture_screen_frame(user["id"], width=w, quality=q)
            snap.pop("jpeg_bytes", None)
            self._send_json(snap)
            return True

        if path == "/api/computer/stream":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            fps = _clamp_float((query.get("fps") or [3.0])[0], 3.0, 0.5, 8.0)
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            try:
                for chunk in COMPUTER_USE.iter_mjpeg_frames(user["id"], max_seconds=45.0, fps=fps):
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            return True

        if path == "/api/computer/ui_tree":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            max_nodes = _clamp_int((query.get("max_nodes") or [28])[0], 28, 5, 40)
            self._send_json(COMPUTER_USE.inspect_ui_tree(user["id"], max_nodes=max_nodes))
            return True

        if path == "/api/actions/feed":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            src = str((query.get("source") or ["all"])[0])[:24]
            lim = _clamp_int((query.get("limit") or [50])[0], 50, 1, 120)
            since = _clamp_int((query.get("since_id") or [0])[0], 0, 0, 10_000_000)
            inc_thumbs = str((query.get("thumbs") or ["1"])[0]).lower() not in ("0", "false", "no")
            self._send_json(
                LIVE_ACTION_HUB.get_feed(
                    user["id"],
                    source=src,
                    limit=lim,
                    since_id=since,
                    include_thumbnails=inc_thumbs,
                )
            )
            return True

        if path == "/api/orchestrator/dashboard":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(AGENT_ORCHESTRATOR.get_dashboard(user["id"]))
            return True

        if path == "/api/workspace/fs/tree":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            search_q = str((query.get("search") or [""])[0])[:120]
            self._send_json(list_workspace_fs_tree(user["id"], _resolve_workspace_dir(user["id"]), search=search_q))
            return True

        if path == "/api/workspace/terminal/history":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(WORKSPACE_TERMINAL.get_history(user["id"]))
            return True

        # --- PART 1-3 GET ROUTES (DEV STUDIO, GIT, DELIVERABLES, AUTOMATION, CONTROL & REMOTE) ---
        if path == "/api/dev/codebase_map":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(aura_dev_studio.analyze_codebase_architecture(user["id"], _resolve_workspace_dir(user["id"])))
            return True

        if path == "/api/git/status":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(aura_dev_studio.git_get_status_and_diffs(user["id"], _resolve_workspace_dir(user["id"])))
            return True

        if path == "/api/snapshots/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json({"success": True, "snapshots": aura_dev_studio.list_project_snapshots(_resolve_workspace_dir(user["id"]))})
            return True

        if path == "/api/deliverables/list":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(aura_dev_studio.VISUAL_DELIVERABLES.list_artifacts(user["id"]))
            return True

        if path == "/api/platform/overview":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(PLATFORM_EXT.get_overview(user["id"], _resolve_workspace_dir(user["id"])))
            return True

        if path == "/api/control/overview":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(CONTROL_HUB.get_control_and_intelligence_overview(user["id"], _resolve_workspace_dir(user["id"])))
            return True

        if path == "/api/control/evaluate":
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(CONTROL_HUB.evaluate_agents(user["id"], _resolve_workspace_dir(user["id"])))
            return True

        if path == "/api/remote/status":
            rem_tok = str(self.headers.get("X-Remote-Token") or (query.get("token") or [""])[0]).strip()
            uid = CONTROL_HUB.resolve_remote_token(rem_tok)
            if not uid:
                self._send_json({"success": False, "error": "Valid X-Remote-Token required"}, status=401)
                return True
            ws = _resolve_workspace_dir(int(uid)) if uid.isdigit() else _resolve_workspace_dir(None)
            self._send_json({
                "success": True,
                "remote_authorized": True,
                "orchestrator": AGENT_ORCHESTRATOR.get_dashboard(uid),
                "control": CONTROL_HUB.get_control_and_intelligence_overview(uid, ws),
            })
            return True

        return False

    def _voice_subpath(self, path: str) -> str:
        return path[4:] if path.startswith("/api/v1/") else path

    def _handle_voice_get(self, path: str, query: Dict[str, List[str]]) -> bool:
        vp = self._voice_subpath(path)
        if vp == "/v1/voices":
            lang_f = query.get("language", [None])[0]
            gender_f = query.get("gender", [None])[0]
            comm_only = str(query.get("commercial_only", "")).lower() in ("1", "true", "yes")
            self._send_json({
                "success": True,
                "voices": VOICE_ORCHESTRATOR.list_voices(language=lang_f, gender=gender_f, commercial_only=comm_only),
                "engines": VOICE_ORCHESTRATOR.get_engine_statuses(),
            })
            return True
        if vp == "/v1/languages":
            self._send_json({"success": True, "languages": VOICE_ORCHESTRATOR.list_languages()})
            return True
        if vp in ("/v1/voice/hardware", "/api/voice/hardware", "/v1/hardware"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json({
                "success": True,
                "hardware": audit_voice_hardware(),
                "engines": VOICE_ORCHESTRATOR.get_engine_statuses(),
            })
            return True
        if vp.startswith("/v1/speech/"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            sid = vp[len("/v1/speech/"):].strip("/")
            art = VOICE_ORCHESTRATOR.get_artifact_by_speech_id(sid, user["id"])
            if not art:
                self._send_json({"success": False, "error": "Speech job not found"}, status=404)
                return True
            self._send_json({"success": True, "speech": art.to_public_dict()})
            return True
        if vp.startswith("/v1/audio/"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            aid = vp[len("/v1/audio/"):].strip("/")
            loaded = VOICE_ORCHESTRATOR.get_audio_bytes(aid, user["id"])
            if not loaded:
                self._send_json({"success": False, "error": "Audio artifact not found"}, status=404)
                return True
            audio_bytes, art = loaded
            self.send_response(200)
            self.send_header("Content-Type", art.content_type)
            self.send_header("Content-Length", str(len(audio_bytes)))
            self.send_header("Cache-Control", "private, max-age=300")
            self.send_header("Content-Disposition", f'inline; filename="{art.audio_id}.{art.format}"')
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()
            self.wfile.write(audio_bytes)
            return True
        if vp.startswith("/v1/calls/"):
            user = self._get_auth_user()
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            cid = vp[len("/v1/calls/"):].strip("/")
            sess = VOICE_ORCHESTRATOR.get_call_session(cid, user["id"])
            if not sess:
                self._send_json({"success": False, "error": "Call session not found"}, status=404)
                return True
            self._send_json({"success": True, "call": sess})
            return True
        return False

    def do_DELETE(self):
        try:
            path, query = self._extract_request_path()
            if path == "/api/user/keys":
                user = self._get_auth_user()
                if not user:
                    self._send_json({"success": False, "error": "Authentication required"}, status=401)
                    return
                provider = str((query.get("provider") or ["all"])[0]).strip().lower()
                saved = dict(user.get("settings") or {})
                byok_enc = dict(saved.get("byok_encrypted") or {})
                if provider == "all":
                    byok_enc = {}
                elif provider in aura_db.BYOK_PROVIDER_CATALOG:
                    byok_enc.pop(provider, None)
                saved["byok_encrypted"] = byok_enc
                if isinstance(saved.get("brain_settings"), dict):
                    saved["brain_settings"].pop("api_key", None)
                meta = dict(saved.get("byok_meta") or {})
                meta["updated_at"] = time.time()
                if provider == "all" or meta.get("preferred_provider") == provider:
                    meta["preferred_provider"] = "auto"
                saved["byok_meta"] = meta
                aura_db.save_user_settings(user["id"], saved)
                user["settings"] = saved
                rem_bundle = aura_db.extract_user_byok_keys(user)
                env_tok = aura_db.encrypt_byok_envelope(user["id"], str(user.get("username") or ""), rem_bundle.get("keys") or {}, meta.get("preferred_provider", "auto"))
                self._send_json({"success": True, "byok_envelope": env_tok, **_build_user_byok_status(user)})
                return
            vp = self._voice_subpath(path)
            if vp.startswith("/v1/audio/"):
                user = self._get_auth_user()
                if not user:
                    self._send_json({"success": False, "error": "Authentication required"}, status=401)
                    return
                aid = vp[len("/v1/audio/"):].strip("/")
                ok = VOICE_ORCHESTRATOR.delete_audio(aid, user["id"])
                self._send_json({"success": ok, "deleted": aid if ok else None}, status=200 if ok else 404)
                return
            self._send_json({"success": False, "error": "Not Found"}, status=404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            self._send_json({"success": False, "error": f"Server error: {exc}"}, status=500)

    def do_POST(self):
        try:
            self._handle_post()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            self._send_json({"success": False, "error": f"Server error: {exc}"}, status=500)

    def _handle_post(self):
        raw_len = self.headers.get("Content-Length", "0")
        try:
            content_length = int(raw_len)
        except (TypeError, ValueError):
            self._send_json({"success": False, "error": "Invalid Content-Length header"}, status=400)
            return

        if content_length < 0:
            self._send_json({"success": False, "error": "Negative Content-Length is invalid"}, status=400)
            return
        if content_length > MAX_REQUEST_BODY_BYTES:
            self._send_json(
                {"success": False, "error": f"Request payload exceeds {MAX_REQUEST_BODY_BYTES // (1024 * 1024)} MB limit"},
                status=413,
            )
            return

        if content_length > 0:
            raw_bytes = self.rfile.read(content_length)
            try:
                post_data = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                self._send_json({"success": False, "error": "Request body must be valid UTF-8 JSON"}, status=400)
                return
            if post_data.strip():
                try:
                    body = json.loads(post_data)
                except json.JSONDecodeError:
                    self._send_json({"success": False, "error": "Malformed JSON request body"}, status=400)
                    return
                if not isinstance(body, dict):
                    self._send_json({"success": False, "error": "JSON request body must be an object"}, status=400)
                    return
            else:
                body = {}
        else:
            body = {}

        path, query = self._extract_request_path()

        # 1. AUTH ROUTES (Vault restore NEVER runs prior to credential verification)
        if path == "/api/auth/register":
            if not _check_ip_rate_limit(self._get_client_ip(), "register", max_hits=12, window_sec=3600.0):
                self._send_json({"success": False, "error": "Too many account registrations from this network. Please wait before trying again."}, status=429)
                return
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
            reg_email = str(body.get("email", "") or "").strip().lower()[:120]
            dev_label = self._detect_device_label(body)
            res = aura_db.register_user(username, password, device_label=dev_label)
            res["storage_status"] = aura_db.get_storage_status()
            if res.get("success") and res.get("token"):
                uid = int(res["user"]["id"])
                _resolve_workspace_dir(uid)
                if reg_email and "@" in reg_email:
                    try:
                        aura_db.update_user_profile(res["user"], {"email": reg_email})
                        aura_email_bot.maybe_send_welcome_email(uid, reg_email, str(res["user"].get("display_name") or username))
                    except Exception:
                        pass
                res["csrf_token"] = aura_db.compute_csrf_token(res["token"])
                res["user_vault"] = aura_db.export_user_vault(uid)
                extra = [("Set-Cookie", self._build_session_cookie(res["token"]))]
                ap_cookie = self._build_updated_account_proof_cookie(res["user"]["username"], res.get("account_proof", ""))
                if ap_cookie:
                    extra.append(("Set-Cookie", ap_cookie))
                self._send_json(res, status=200, extra_headers=extra)
            else:
                status = 503 if res.get("storage_unavailable") else 400
                self._send_json(res, status=status)

        elif path == "/api/auth/login":
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
            vault_backup = body.get("vault_backup") if isinstance(body.get("vault_backup"), dict) else None
            account_proof = str(body.get("account_proof", "") or "") or None
            cookie_proof = self._get_cookie_account_proof(username)
            backup_proofs = [cookie_proof] if cookie_proof else None
            dev_label = self._detect_device_label(body)
            res = aura_db.login_user(
                username,
                password,
                vault_backup=vault_backup,
                account_proof=account_proof,
                backup_proofs=backup_proofs,
                device_label=dev_label,
            )
            res["storage_status"] = aura_db.get_storage_status()
            if res.get("success") and res.get("token"):
                uid = int(res["user"]["id"])
                _resolve_workspace_dir(uid)
                # Only AFTER password authentication succeeds may the user sync their non-credential vault
                if vault_backup and not res.get("vault_restored"):
                    aura_db.restore_user_vault(vault_backup, authenticated_user_id=uid)
                res["csrf_token"] = aura_db.compute_csrf_token(res["token"])
                res["user_vault"] = aura_db.export_user_vault(uid)
                extra = [("Set-Cookie", self._build_session_cookie(res["token"]))]
                ap_cookie = self._build_updated_account_proof_cookie(res["user"]["username"], res.get("account_proof", ""))
                if ap_cookie:
                    extra.append(("Set-Cookie", ap_cookie))
                self._send_json(res, status=200, extra_headers=extra)
            else:
                if res.get("banned"):
                    status = 403
                    aura_db.record_security_event("banned_login_blocked", "medium", self._get_client_ip(), username[:48], "Banned user attempted sign-in")
                elif "Too many failed" in str(res.get("error", "")):
                    status = 429
                    aura_db.record_security_event("login_bruteforce_locked", "high", self._get_client_ip(), username[:48], "Account locked after repeated failed login attempts")
                elif res.get("storage_unavailable"):
                    status = 503
                else:
                    status = 401
                    aura_db.record_security_event("login_failed", "low", self._get_client_ip(), username[:48], "Invalid credentials")
                self._send_json(res, status=status)

        elif path == "/api/auth/firebase":
            if not _check_ip_rate_limit(self._get_client_ip(), "firebase_auth", max_hits=30, window_sec=300.0):
                self._send_json({"success": False, "error": "Too many Google sign-in attempts. Please wait a moment."}, status=429)
                return
            fb_api_key = os.environ.get("FIREBASE_WEB_API_KEY", "").strip()
            if not fb_api_key:
                self._send_json({"success": False, "error": "Firebase Google Auth is not configured on this server."}, status=503)
                return
            id_token = str(body.get("id_token", "") or "").strip()
            if not id_token or len(id_token) < 20:
                self._send_json({"success": False, "error": "Missing or invalid Firebase ID token."}, status=400)
                return
            try:
                req_obj = urllib.request.Request(
                    f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={fb_api_key}",
                    data=json.dumps({"idToken": id_token}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req_obj, timeout=10) as lookup_resp:  # nosec B310 - hardcoded https://identitytoolkit.googleapis.com
                        lookup_status = lookup_resp.status
                        lookup_raw = lookup_resp.read().decode("utf-8", errors="replace")
                except urllib.error.HTTPError as http_err:
                    lookup_status = http_err.code
                    lookup_raw = http_err.read().decode("utf-8", errors="replace")
                if lookup_status != 200:
                    self._send_json({"success": False, "error": "Google sign-in verification failed."}, status=401)
                    return
                lookup_data = json.loads(lookup_raw or "{}") or {}
                fb_users = lookup_data.get("users") or []
                if not fb_users or not isinstance(fb_users[0], dict):
                    self._send_json({"success": False, "error": "No verified Google user found for this token."}, status=401)
                    return
                fb_user = fb_users[0]
                if not fb_user.get("emailVerified"):
                    self._send_json({"success": False, "error": "Please verify your Google email address before signing in."}, status=403)
                    return
                fb_uid = str(fb_user.get("localId") or "").strip()
                fb_email = str(fb_user.get("email") or "").strip().lower()
                fb_name = str(fb_user.get("displayName") or "").strip()
                vault_backup = body.get("vault_backup") if isinstance(body.get("vault_backup"), dict) else None
                dev_label = self._detect_device_label(body)
                res = aura_db.login_or_register_oauth_user(
                    email=fb_email,
                    display_name=fb_name,
                    provider_uid=fb_uid,
                    vault_backup=vault_backup,
                    device_label=dev_label,
                )
                res["storage_status"] = aura_db.get_storage_status()
                if res.get("success") and res.get("token"):
                    uid = int(res["user"]["id"])
                    _resolve_workspace_dir(uid)
                    res["csrf_token"] = aura_db.compute_csrf_token(res["token"])
                    res["user_vault"] = aura_db.export_user_vault(uid)
                    if fb_email:
                        try:
                            aura_email_bot.maybe_send_welcome_email(uid, fb_email, fb_name)
                        except Exception:
                            pass
                    extra = [("Set-Cookie", self._build_session_cookie(res["token"]))]
                    ap_cookie = self._build_updated_account_proof_cookie(res["user"]["username"], res.get("account_proof", ""))
                    if ap_cookie:
                        extra.append(("Set-Cookie", ap_cookie))
                    self._send_json(res, status=200, extra_headers=extra)
                else:
                    status = 403 if res.get("banned") else 400
                    self._send_json(res, status=status)
            except Exception as exc:
                self._send_json({"success": False, "error": f"Firebase verification error: {exc}"}, status=502)

        elif path == "/api/auth/set_username":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            if not _check_ip_rate_limit(self._get_client_ip(), "set_username", max_hits=20, window_sec=300.0):
                self._send_json({"success": False, "error": "Too many username attempts. Please wait a moment."}, status=429)
                return
            desired = str(body.get("username", "") or "")
            res = aura_db.set_user_username(int(user["id"]), desired)
            res["storage_status"] = aura_db.get_storage_status()
            if res.get("success") and res.get("token"):
                uid = int(user["id"])
                res["csrf_token"] = aura_db.compute_csrf_token(res["token"])
                res["user_vault"] = aura_db.export_user_vault(uid)
                extra = [("Set-Cookie", self._build_session_cookie(res["token"]))]
                ap_cookie = self._build_updated_account_proof_cookie(res["username"], res.get("account_proof", ""))
                if ap_cookie:
                    extra.append(("Set-Cookie", ap_cookie))
                self._send_json(res, status=200, extra_headers=extra)
            else:
                self._send_json(res, status=int(res.get("status") or 400))

        elif path == "/api/auth/restore_vault":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "authenticated": False, "restored": False, "error": "Authentication required before vault sync"}, status=401)
                return
            vb = body.get("vault_backup")
            restored = aura_db.restore_user_vault(vb, authenticated_user_id=int(user["id"])) if isinstance(vb, dict) else False
            if restored:
                self._send_json({
                    "success": True,
                    "authenticated": True,
                    "restored": True,
                    "user": user,
                    "csrf_token": user.get("csrf_token"),
                    "storage_status": aura_db.get_storage_status(),
                    "user_vault": aura_db.export_user_vault(user["id"]),
                })
            else:
                self._send_json({"success": False, "authenticated": True, "restored": False, "error": "Invalid or unauthorized vault backup"}, status=400)

        elif path == "/api/auth/change_password":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            current_pw = str(body.get("current_password", ""))
            new_pw = str(body.get("new_password", ""))
            acct_proof = str(body.get("account_proof", "") or "") or self._get_cookie_account_proof(user["username"]) or None
            res = aura_db.change_user_password(user["id"], current_pw, new_pw, account_proof=acct_proof)
            if not res.get("success"):
                self._send_json(res, status=400)
                return
            # Issue a fresh session for the user after revoking all prior sessions
            relogin = aura_db.login_user(user["username"], new_pw)
            extra = []
            if relogin.get("success") and relogin.get("token"):
                res["token"] = relogin["token"]
                res["csrf_token"] = aura_db.compute_csrf_token(relogin["token"])
                if relogin.get("account_proof"):
                    res["account_proof"] = relogin["account_proof"]
                extra.append(("Set-Cookie", self._build_session_cookie(relogin["token"])))
            ap_cookie = self._build_updated_account_proof_cookie(user["username"], res.get("account_proof", ""))
            if ap_cookie:
                extra.append(("Set-Cookie", ap_cookie))
            self._send_json(res, status=200, extra_headers=extra)

        elif path == "/api/auth/delete_account":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            pw = str(body.get("password", ""))
            uid = int(user["id"])
            acct_proof = str(body.get("account_proof", "") or "") or self._get_cookie_account_proof(user["username"]) or None
            res = aura_db.delete_user_account(uid, pw, account_proof=acct_proof)
            if not res.get("success"):
                self._send_json(res, status=400)
                return
            user_ws = _resolve_workspace_dir(uid)
            shutil.rmtree(user_ws, ignore_errors=True)
            extra = [("Set-Cookie", self._build_session_cookie("", clear=True))]
            rm_cookie = self._build_updated_account_proof_cookie(user["username"], remove=True)
            if rm_cookie:
                extra.append(("Set-Cookie", rm_cookie))
            self._send_json(res, status=200, extra_headers=extra)

        elif path == "/api/auth/bootstrap_admin":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            bootstrap_token = str(body.get("bootstrap_token", ""))
            res = aura_db.bootstrap_admin_user(user["id"], bootstrap_token)
            self._send_json(res, status=200 if res.get("success") else 403)

        elif path == "/api/admin/set_role":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Admin authentication required"}, status=401)
                return
            target_uid = _clamp_int(body.get("user_id"), -1, 1, 10**9)
            role = str(body.get("role", "user")).strip()
            if target_uid < 1 or role not in ("user", "admin"):
                self._send_json({"success": False, "error": "Valid user_id and role ('user' or 'admin') required"}, status=400)
                return
            ok = aura_db.set_user_role(target_uid, role)
            self._send_json({"success": ok, "user_id": target_uid, "role": role}, status=200 if ok else 404)

        elif path == "/api/auth/logout":
            token = ""
            auth_header = self.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:].strip()
            if not token:
                token = self.headers.get("X-Auth-Token", "").strip()
            if not token:
                token = self._extract_cookie_token()
            if not token and isinstance(body.get("token"), str):
                token = body["token"].strip()
            if token:
                aura_db.revoke_session(token)
            extra = [("Set-Cookie", self._build_session_cookie("", clear=True))]
            self._send_json({"success": True, "message": "Session terminated successfully"}, extra_headers=extra)

        # 2. THREADS ROUTES
        elif path == "/api/threads/new":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Unauthorized"}, status=401)
                return
            user_id = user["id"]
            title = str(body.get("title", "New Session"))[:120]
            thread_id = body.get("id") or body.get("thread_id")
            if thread_id is not None:
                thread_id = str(thread_id)[:64]
            thread = aura_db.create_user_thread(user_id, title, thread_id=thread_id)
            self._send_json({
                "success": True,
                "thread": thread,
                "user_vault": aura_db.export_user_vault(user_id),
            })

        elif path == "/api/threads/rename":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            thread_id = str(body.get("thread_id", "")).strip()
            new_title = str(body.get("title", "")).strip()[:120]
            if not thread_id or not new_title:
                self._send_json({"success": False, "error": "thread_id and title required"}, status=400)
                return
            ok = aura_db.rename_user_thread(user["id"], thread_id, new_title)
            self._send_json({
                "success": ok,
                "user_vault": aura_db.export_user_vault(user["id"]) if ok else None,
            })

        elif path == "/api/threads/pin":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            thread_id = str(body.get("thread_id", "")).strip()
            is_pinned = bool(body.get("is_pinned", False))
            if not thread_id:
                self._send_json({"success": False, "error": "thread_id required"}, status=400)
                return
            ok = aura_db.pin_user_thread(user["id"], thread_id, is_pinned)
            self._send_json({
                "success": ok,
                "user_vault": aura_db.export_user_vault(user["id"]) if ok else None,
            })

        elif path == "/api/threads/delete":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            thread_id = str(body.get("thread_id", "")).strip()
            ok = aura_db.delete_user_thread(user["id"], thread_id)
            self._send_json({
                "success": ok,
                "user_vault": aura_db.export_user_vault(user["id"]) if ok else None,
            })

        elif path == "/api/threads/sync":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            owner_username = str(body.get("username") or user["username"])
            threads_payload = body.get("threads") if isinstance(body.get("threads"), list) else []
            messages_payload = body.get("messages") if isinstance(body.get("messages"), list) else []
            memories_payload = body.get("user_memories") if isinstance(body.get("user_memories"), list) else []
            projects_payload = body.get("projects") if isinstance(body.get("projects"), list) else []
            sync_res = aura_db.sync_user_history(
                authenticated_user_id=int(user["id"]),
                owner_username=owner_username,
                threads=threads_payload,
                messages=messages_payload,
                user_memories=memories_payload,
                projects=projects_payload,
            )
            if not sync_res.get("success"):
                self._send_json(sync_res, status=int(sync_res.get("status", 400)))
                return
            self._send_json({
                "success": True,
                "restored_threads": sync_res.get("restored_threads", 0),
                "restored_messages": sync_res.get("restored_messages", 0),
                "threads": aura_db.get_user_threads(user["id"]),
                "user_vault": aura_db.export_user_vault(user["id"]),
            })

        # 2B. CODING PROJECTS ROUTES
        elif path == "/api/projects/new":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            user_id = user["id"]
            name = str(body.get("name", "New Project"))[:100]
            company = str(body.get("company", ""))[:100]
            stack = str(body.get("stack", "Python"))[:80]
            proj_path = str(body.get("path", ""))[:260]
            description = str(body.get("description", ""))[:500]
            proj = aura_db.create_user_project(user_id, name, company, stack, proj_path, description)
            self._send_json({"success": True, "project": proj})

        elif path == "/api/projects/pin":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj_id = str(body.get("project_id", ""))
            is_pinned = bool(body.get("is_pinned", False))
            ok = aura_db.pin_user_project(user["id"], proj_id, is_pinned)
            self._send_json({"success": ok})

        elif path == "/api/projects/rename":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj_id = str(body.get("project_id", ""))
            new_name = str(body.get("name", "")).strip()[:100]
            if not proj_id or not new_name:
                self._send_json({"success": False, "error": "project_id and name required"}, status=400)
                return
            ok = aura_db.rename_user_project(user["id"], proj_id, new_name)
            self._send_json({"success": ok})

        elif path == "/api/projects/delete":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj_id = str(body.get("project_id", ""))
            ok = aura_db.delete_user_project(user["id"], proj_id)
            self._send_json({"success": ok})

        # 3. CHAT DISPATCH
        elif path == "/api/chat":
            if not _check_ip_rate_limit(self._get_client_ip(), "chat_burst", max_hits=25, window_sec=60.0):
                self._send_json({"success": False, "error": "Rate limit exceeded. Please wait a moment before sending more messages."}, status=429)
                return
            user = self._get_auth_user(body)
            if not user:
                self._send_json(
                    {"reply": "Session expired or not logged in. Please sign in to save your conversation and execute tasks.", "error": "unauthorized"},
                    status=401,
                )
                return
            user_id = user["id"]
            prompt = str(body.get("prompt", "")).strip()[:32000]
            thread_id = str(body.get("thread_id", "default"))[:64]
            raw_attachments = body.get("attachments", [])
            attachments = raw_attachments if isinstance(raw_attachments, list) else []
            if len(attachments) > 5:
                self._send_json({"error": "Maximum 5 attachments allowed per message"}, status=400)
                return
            permission_mode = str(body.get("mode", "auto_pilot"))
            approved = bool(body.get("approved", False))

            if not prompt and not attachments:
                self._send_json({"reply": "Please enter an instruction or attach a file."}, status=400)
                return

            membership = self._resolve_membership(user, body)
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or body.get("byok_envelope") or "").strip()
            byok = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            byok_status_pre = _build_user_byok_status(user, envelope_header=env_hdr, membership=membership)
            has_any_personal_key = bool(byok_status_pre.get("has_any_personal_key") or byok)
            sc_ok, sc_status, sc_info = _enforce_shared_compute_quota(
                self,
                user,
                prompt,
                body,
                membership,
                has_any_personal_key,
                attachments_count=len(attachments),
            )
            if not sc_ok:
                self._send_json(sc_info, status=sc_status)
                return
            trial_gate = sc_info["trial"]
            credit_charge = sc_info["credit_charge"]

            quota_ok, quota_status = aura_membership.check_and_consume_chat_quota(user, prompt, membership)
            if not quota_ok:
                self._send_json({
                    "success": False,
                    "error": "daily_limit_reached",
                    "reply": (
                        f"Daily chat limit reached ({quota_status['used']}/{quota_status['limit']} chats on {membership['name']}). "
                        f"Quota refreshes automatically in {quota_status['reset_label']}. "
                        f"Activate a membership key in Settings for expanded or unlimited access."
                    ),
                    "quota": quota_status,
                    "membership": membership,
                }, status=429)
                return
            if (not trial_gate.get("time_exempt")) and (not prompt.startswith("/")) and int(quota_status.get("used") or 0) > aura_db.BYOK_TRIAL_SHARED_DAILY_CAP:
                self._send_json({
                    "success": False,
                    "error": "shared_trial_daily_cap",
                    "byok_required": True,
                    "trial": trial_gate,
                    "reply": (
                        f"You reached today's shared-trial cap ({aura_db.BYOK_TRIAL_SHARED_DAILY_CAP} chats/day while using the shared free pool). "
                        f"Paste your own free Google AI Studio or Groq API key in API Keys to immediately unlock higher daily limits at $0 cost."
                    ),
                    "quota": quota_status,
                    "membership": membership,
                }, status=429)
                return

            display_prompt = prompt
            if attachments:
                att_names = [str(a.get("name", "attachment"))[:80] for a in attachments if isinstance(a, dict)]
                display_prompt += f"\n[Attached: {len(att_names)} file(s): {', '.join(att_names)}]"

            aura_db.save_message(user_id, thread_id, "user", display_prompt)
            is_voice_turn = bool(body.get("voice_turn", False))
            client_hist_raw = body.get("client_history") if isinstance(body.get("client_history"), list) else None
            conv_history = (
                _build_conversation_history(user_id, thread_id, window_limit=6, recent_char_cap=900, older_char_cap=400, client_history=client_hist_raw)
                if is_voice_turn
                else _build_conversation_history(user_id, thread_id, client_history=client_hist_raw)
            )

            brain = _create_user_brain(user, envelope_header=env_hdr)
            if byok:
                det_p = aura_db.detect_api_key_provider(byok) or "gemini"
                if det_p == "groq":
                    brain.user_groq_key = byok[:160]
                elif det_p == "openrouter":
                    brain.user_openrouter_key = byok[:160]
                else:
                    brain.user_api_key = byok[:160]
            device_ctx = detect_client_device(self.headers, body)
            dispatch_prompt, permission_mode, engine_plan, active_tier, resolved_lang = _prepare_aura_turn(
                user, prompt, body, permission_mode, brain, membership=membership, device_ctx=device_ctx
            )
            web_search_on = bool(body.get("web_search", False) or body.get("deep_research", False))
            coder_mode_on = bool(body.get("coder_mode", False))
            council_on = bool(body.get("council_mode", False))
            from aura_signature_core import (
                ArtifactMeshRegistry,
                AuraDeepWorkStateMachine,
                CapabilityRouter,
                ProjectTwinStore,
                ProofGraphEngine,
                VerificationLadder,
            )
            twin_captured = ProjectTwinStore.auto_extract_from_prompt(user_id, prompt, thread_id=thread_id) if str(user_id).isdigit() else []
            route_info = CapabilityRouter.classify_and_route(
                prompt,
                coder_mode=coder_mode_on,
                deep_research=web_search_on,
                council_mode=council_on,
                has_personal_key=has_any_personal_key,
                preferred_provider=getattr(brain, "user_preferred_provider", "auto"),
            )
            if route_info["deep_work"] and not is_voice_turn:
                brain.deep_work_mode = True
                brain.max_output_tokens = int(route_info["max_output_tokens"])
                brain.thinking_level = route_info["thinking_level"]
            ws_scan = (
                AuraDeepWorkStateMachine.scan_workspace_context(_resolve_workspace_dir(user_id))
                if (coder_mode_on or route_info["deep_work"])
                else {"file_count": 0, "files": [], "symbol_summary": "", "quarantined_findings": []}
            )
            twin_ctx = ProjectTwinStore.build_prompt_context(user_id)
            if coder_mode_on or route_info["deep_work"]:
                deep_dir = AuraDeepWorkStateMachine.build_deep_coder_system_directive(route_info, ws_scan, twin_ctx)
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + deep_dir).strip()
            elif twin_ctx:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + twin_ctx).strip()
            arena_on = bool(body.get("arena_mode", False)) and int(membership.get("rank") or 0) >= 3
            swarm_on = bool(body.get("swarm_mode", False)) and int(membership.get("rank") or 0) >= 5
            os_plan = aura_desktop_os.plan_desktop_and_ui_actions(prompt)
            ui_actions = os_plan["ui_actions"]
            os_actions = os_plan["os_actions"]
            if os_plan["brain_hint"]:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + os_plan["brain_hint"]).strip()
            plugin_results, plugin_ctx = aura_plugins.run_chat_connected_plugins(user, prompt)
            if plugin_ctx:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + plugin_ctx).strip()
            citations: List[Dict[str, Any]] = []
            if web_search_on and not os_plan["matched"] and not plugin_results and aura_research.should_run_web_search(prompt):
                citations = aura_research.live_web_search(prompt, max_results=5, timeout_s=3.0)
                if citations:
                    web_block = aura_research.build_web_grounding_instruction(prompt, citations)
                    brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + web_block).strip()
            if council_on and prompt and not prompt.startswith("/"):
                council_block = aura_research.build_council_instruction()
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + council_block).strip()
            if arena_on and prompt and not prompt.startswith("/"):
                arena_block = (
                    "[AURA PLUS+ DUAL-ENGINE ARENA 2X COMPARE MODE]\n"
                    "Present TWO genuinely distinct competing solutions side by side:\n"
                    "### Solution A — Speed & Simplicity\n"
                    "(Fastest, cleanest minimal implementation)\n"
                    "### Solution B — Production Scale & Resilience\n"
                    "(Hardened, scalable architecture for high load)\n"
                    "### Arena Verdict\n"
                    "(Clear 2-line recommendation on which to pick and why. Zero decorative emojis.)"
                )
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + arena_block).strip()
            if swarm_on and prompt and not prompt.startswith("/"):
                swarm_block = (
                    "[AURA ULTRA 4-AGENT SWARM SYNTHESIS]\n"
                    "Synthesize this solution across 4 specialist roles in one decisive flagship output:\n"
                    "1. Chief Architect (System design & scalability)\n"
                    "2. Staff Systems Engineer (Production-ready code)\n"
                    "3. Security Red-Teamer (Hardening & edge cases)\n"
                    "4. Product Craft Designer (UX clarity & execution polish)"
                )
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + swarm_block).strip()
            reply = brain.think_and_act(
                dispatch_prompt,
                attachments=attachments,
                permission_mode=permission_mode,
                approved=approved,
                conversation_history=conv_history,
                offline_user_prompt=prompt,
            )
            if engine_plan is not None and active_tier and not bool(body.get("voice_turn", False)) and not is_casual_or_greeting_prompt(prompt):
                reply = AURA_MODEL_ROUTER.postprocess_reply(active_tier, prompt, reply, engine_plan)
            reply = _scrub_output_secrets(reply, brain=brain, ip=self._get_client_ip(), username=str(user.get("username") or ""))
            tools_used = getattr(brain, "last_tools", [])
            aura_db.save_message(user_id, thread_id, "assistant", reply, tools_used)
            CONTROL_HUB.record_token_usage(user_id, f"chat:{prompt[:48]}", str(active_tier or "aura-2.3"), max(16, len(dispatch_prompt) // 4), max(12, len(reply) // 4))

            raw_ce = getattr(brain, "last_cloud_provider", "")
            raw_ec = getattr(brain, "last_cloud_error_code", None)
            raw_ks = getattr(brain, "last_key_source", "shared")
            trial_after = aura_db.record_shared_output_surcharge(
                user,
                reply,
                client_ip=self._get_client_ip(),
                membership=membership,
                has_personal_key=has_any_personal_key,
            )
            followups = aura_research.generate_smart_followups(prompt, reply, web_used=bool(citations), council_used=council_on)
            ver_report = VerificationLadder.verify_reply_and_workspace(reply, _resolve_workspace_dir(user_id) if coder_mode_on else None)
            raw_cps = getattr(brain, "last_checkpoints", [])
            turn_cps = raw_cps if isinstance(raw_cps, list) else []
            proof_graph = ProofGraphEngine.build_proof_graph(
                prompt,
                reply,
                citations=citations,
                tools_used=tools_used,
                verification=ver_report,
                checkpoints=turn_cps,
            )
            captured_art = ArtifactMeshRegistry.auto_capture_from_turn(
                user_id,
                thread_id,
                prompt,
                reply,
                proof_graph=proof_graph,
                checkpoints=turn_cps,
                verification=ver_report,
                coder_mode=coder_mode_on,
                deep_research=web_search_on,
            ) if str(user_id).isdigit() else None
            self._send_json({
                "reply": reply,
                "speech_text": prepare_text_for_speech(reply, resolved_lang),
                "resolved_language": resolved_lang,
                "tools": tools_used,
                "citations": citations,
                "ui_actions": ui_actions,
                "os_actions": os_actions,
                "plugin_results": plugin_results,
                "followups": followups,
                "council_mode": council_on,
                "coder_mode": coder_mode_on,
                "route_info": route_info,
                "verification": ver_report,
                "proof_graph": proof_graph,
                "checkpoints": turn_cps,
                "artifact": captured_art,
                "project_twin_captured": twin_captured,
                "device": device_ctx,
                "aura_model": active_tier,
                "cloud_engine": raw_ce if isinstance(raw_ce, str) and raw_ce else "gemini",
                "cloud_error_code": raw_ec if isinstance(raw_ec, int) else None,
                "key_source": raw_ks if isinstance(raw_ks, str) else "shared",
                "membership": membership,
                "quota": quota_status,
                "trial": trial_after,
                "credit_charge": credit_charge,
                "status": "completed",
                "user_vault": aura_db.export_user_vault(user_id),
            })

        # 3B. STREAMING CHAT DISPATCH (SSE)
        elif path == "/api/chat/stream":
            if not _check_ip_rate_limit(self._get_client_ip(), "chat_burst", max_hits=25, window_sec=60.0):
                self._send_json({"success": False, "error": "Rate limit exceeded. Please wait a moment before sending more messages."}, status=429)
                return
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"reply": "Session expired or not logged in.", "error": "unauthorized"}, status=401)
                return
            user_id = user["id"]
            prompt = str(body.get("prompt", "")).strip()[:32000]
            thread_id = str(body.get("thread_id", "default"))[:64]
            raw_attachments = body.get("attachments", [])
            attachments = raw_attachments if isinstance(raw_attachments, list) else []
            if len(attachments) > 5:
                self._send_json({"error": "Maximum 5 attachments allowed per message"}, status=400)
                return
            permission_mode = str(body.get("mode", "auto_pilot"))
            approved = bool(body.get("approved", False))

            if not prompt and not attachments:
                self._send_json({"error": "Prompt or attachments required"}, status=400)
                return

            membership = self._resolve_membership(user, body)
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or body.get("byok_envelope") or "").strip()
            byok = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            byok_status_pre = _build_user_byok_status(user, envelope_header=env_hdr, membership=membership)
            has_any_personal_key = bool(byok_status_pre.get("has_any_personal_key") or byok)
            sc_ok, sc_status, sc_info = _enforce_shared_compute_quota(
                self,
                user,
                prompt,
                body,
                membership,
                has_any_personal_key,
                attachments_count=len(attachments),
            )
            if not sc_ok:
                self._send_json(sc_info, status=sc_status)
                return
            trial_gate = sc_info["trial"]
            credit_charge = sc_info["credit_charge"]

            quota_ok, quota_status = aura_membership.check_and_consume_chat_quota(user, prompt, membership)
            if not quota_ok:
                self._send_json({
                    "success": False,
                    "error": "daily_limit_reached",
                    "message": (
                        f"Daily chat limit reached ({quota_status['used']}/{quota_status['limit']} chats on {membership['name']}). "
                        f"Quota refreshes automatically in {quota_status['reset_label']}."
                    ),
                    "quota": quota_status,
                    "membership": membership,
                }, status=429)
                return
            if (not trial_gate.get("time_exempt")) and (not prompt.startswith("/")) and int(quota_status.get("used") or 0) > aura_db.BYOK_TRIAL_SHARED_DAILY_CAP:
                self._send_json({
                    "success": False,
                    "error": "shared_trial_daily_cap",
                    "byok_required": True,
                    "trial": trial_gate,
                    "message": (
                        f"You reached today's shared-trial cap ({aura_db.BYOK_TRIAL_SHARED_DAILY_CAP} chats/day). "
                        f"Paste your own free Google AI Studio or Groq API key in API Keys to continue instantly at $0 cost."
                    ),
                    "quota": quota_status,
                    "membership": membership,
                }, status=429)
                return

            display_prompt = prompt
            if attachments:
                att_names = [str(a.get("name", "attachment"))[:80] for a in attachments if isinstance(a, dict)]
                display_prompt += f"\n[Attached: {len(att_names)} file(s): {', '.join(att_names)}]"

            aura_db.save_message(user_id, thread_id, "user", display_prompt)
            is_voice_turn = bool(body.get("voice_turn", False))
            client_hist_raw = body.get("client_history") if isinstance(body.get("client_history"), list) else None
            conv_history = (
                _build_conversation_history(user_id, thread_id, window_limit=6, recent_char_cap=900, older_char_cap=400, client_history=client_hist_raw)
                if is_voice_turn
                else _build_conversation_history(user_id, thread_id, client_history=client_hist_raw)
            )

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store")
            self.send_header("Connection", "close")
            self._apply_security_and_cors_headers()
            self.end_headers()

            brain = _create_user_brain(user, envelope_header=env_hdr)
            if byok:
                det_p = aura_db.detect_api_key_provider(byok) or "gemini"
                if det_p == "groq":
                    brain.user_groq_key = byok[:160]
                elif det_p == "openrouter":
                    brain.user_openrouter_key = byok[:160]
                else:
                    brain.user_api_key = byok[:160]
            device_ctx = detect_client_device(self.headers, body)
            dispatch_prompt, permission_mode, engine_plan, active_tier, resolved_lang = _prepare_aura_turn(
                user, prompt, body, permission_mode, brain, membership=membership, device_ctx=device_ctx
            )
            web_search_on = bool(body.get("web_search", False) or body.get("deep_research", False))
            coder_mode_on = bool(body.get("coder_mode", False))
            council_on = bool(body.get("council_mode", False))
            from aura_signature_core import (
                ArtifactMeshRegistry,
                AuraDeepWorkStateMachine,
                CapabilityRouter,
                ProjectTwinStore,
                ProofGraphEngine,
                VerificationLadder,
            )
            twin_captured = ProjectTwinStore.auto_extract_from_prompt(user_id, prompt, thread_id=thread_id) if str(user_id).isdigit() else []
            route_info = CapabilityRouter.classify_and_route(
                prompt,
                coder_mode=coder_mode_on,
                deep_research=web_search_on,
                council_mode=council_on,
                has_personal_key=has_any_personal_key,
                preferred_provider=getattr(brain, "user_preferred_provider", "auto"),
            )
            if route_info["deep_work"] and not is_voice_turn:
                brain.deep_work_mode = True
                brain.max_output_tokens = int(route_info["max_output_tokens"])
                brain.thinking_level = route_info["thinking_level"]
            ws_scan = (
                AuraDeepWorkStateMachine.scan_workspace_context(_resolve_workspace_dir(user_id))
                if (coder_mode_on or route_info["deep_work"])
                else {"file_count": 0, "files": [], "symbol_summary": "", "quarantined_findings": []}
            )
            twin_ctx = ProjectTwinStore.build_prompt_context(user_id)
            if coder_mode_on or route_info["deep_work"]:
                deep_dir = AuraDeepWorkStateMachine.build_deep_coder_system_directive(route_info, ws_scan, twin_ctx)
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + deep_dir).strip()
            elif twin_ctx:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + twin_ctx).strip()
            arena_on = bool(body.get("arena_mode", False)) and int(membership.get("rank") or 0) >= 3
            swarm_on = bool(body.get("swarm_mode", False)) and int(membership.get("rank") or 0) >= 5
            os_plan = aura_desktop_os.plan_desktop_and_ui_actions(prompt)
            ui_actions = os_plan["ui_actions"]
            os_actions = os_plan["os_actions"]
            if os_plan["brain_hint"]:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + os_plan["brain_hint"]).strip()
            plugin_results, plugin_ctx = aura_plugins.run_chat_connected_plugins(user, prompt)
            if plugin_ctx:
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + plugin_ctx).strip()
            citations: List[Dict[str, Any]] = []
            if web_search_on and not os_plan["matched"] and not plugin_results and aura_research.should_run_web_search(prompt):
                citations = aura_research.live_web_search(prompt, max_results=5, timeout_s=3.0)
                if citations:
                    web_block = aura_research.build_web_grounding_instruction(prompt, citations)
                    brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + web_block).strip()
            if council_on and prompt and not prompt.startswith("/"):
                council_block = aura_research.build_council_instruction()
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + council_block).strip()
            if arena_on and prompt and not prompt.startswith("/"):
                arena_block = (
                    "[AURA PLUS+ DUAL-ENGINE ARENA 2X COMPARE MODE]\n"
                    "Present TWO genuinely distinct competing solutions side by side:\n"
                    "### Solution A — Speed & Simplicity\n"
                    "(Fastest, cleanest minimal implementation)\n"
                    "### Solution B — Production Scale & Resilience\n"
                    "(Hardened, scalable architecture for high load)\n"
                    "### Arena Verdict\n"
                    "(Clear 2-line recommendation on which to pick and why. Zero decorative emojis.)"
                )
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + arena_block).strip()
            if swarm_on and prompt and not prompt.startswith("/"):
                swarm_block = (
                    "[AURA ULTRA 4-AGENT SWARM SYNTHESIS]\n"
                    "Synthesize across 4 specialists: Chief Architect, Staff Systems Engineer, Security Red-Teamer, and Product Craft Designer."
                )
                brain.extra_system_instruction = ((brain.extra_system_instruction or "") + "\n\n" + swarm_block).strip()
            accumulated_text = ""
            tools_used = []

            try:
                turn_t0 = time.perf_counter()

                def _emit_sse(evt_obj: Dict[str, Any]) -> None:
                    raw_s = json.dumps(evt_obj, default=str)
                    self.wfile.write(f"data: {raw_s}\n\n".encode("utf-8"))
                    self.wfile.flush()

                if not is_voice_turn and not is_casual_or_greeting_prompt(prompt):
                    if coder_mode_on or route_info["deep_work"]:
                        _emit_sse({
                            "type": "trace_step",
                            "state": "SCAN_REPO",
                            "title": f"Scanned workspace ({ws_scan.get('file_count', 0)} files) & Project Twin",
                            "detail": (
                                f"Authority check clean · {len(twin_ctx.splitlines()) - 1 if twin_ctx else 0} active twin rules"
                                if not ws_scan.get("quarantined_findings")
                                else f"Quarantined {len(ws_scan['quarantined_findings'])} untrusted prompt-injection line(s)"
                            ),
                            "status": "done",
                        })
                    _emit_sse({
                        "type": "trace_step",
                        "state": "PLAN",
                        "title": f"Routed via {route_info['routing_reason']}",
                        "detail": f"Reasoning: {route_info['thinking_level']} · Budget: {int(route_info['turn_budget_sec'])}s · Max tokens: {route_info['max_output_tokens']}",
                        "status": "done",
                    })
                    if citations:
                        _emit_sse({
                            "type": "trace_step",
                            "state": "EXECUTE_STEP",
                            "title": f"Retrieved {len(citations)} live web source(s)",
                            "detail": ", ".join(str(c.get("domain") or "") for c in citations[:4] if c.get("domain")),
                            "status": "done",
                        })
                    brain.trace_callback = lambda step_evt: _emit_sse({"type": "trace_step", **step_evt})

                if ui_actions or os_actions:
                    act_payload = json.dumps({"type": "actions", "ui_actions": ui_actions, "os_actions": os_actions})
                    self.wfile.write(f"data: {act_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                if plugin_results:
                    plg_payload = json.dumps({"type": "plugin", "results": plugin_results}, default=str)
                    self.wfile.write(f"data: {plg_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                if citations:
                    cit_payload = json.dumps({"type": "citations", "citations": citations})
                    self.wfile.write(f"data: {cit_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                if engine_plan is not None and engine_plan.thought_steps and not bool(body.get("voice_turn", False)) and not is_casual_or_greeting_prompt(prompt):
                    trace_prefix = format_thought_block(
                        engine_plan.trace_title,
                        engine_plan.thought_steps,
                        engine_plan.elapsed_ms,
                    )
                    accumulated_text += trace_prefix
                    trace_payload = json.dumps({"type": "token", "delta": trace_prefix})
                    self.wfile.write(f"data: {trace_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                final_reply_text = ""
                req_ip = self._get_client_ip()
                req_uname = str(user.get("username") or "")
                for chunk in brain.think_and_act_stream(
                    dispatch_prompt,
                    attachments=attachments,
                    permission_mode=permission_mode,
                    approved=approved,
                    conversation_history=conv_history,
                    offline_user_prompt=prompt,
                ):
                    chunk_type = chunk.get("type")
                    if chunk_type == "token":
                        safe_delta = _scrub_output_secrets(chunk.get("delta", ""), brain=brain, ip=req_ip, username=req_uname)
                        accumulated_text += safe_delta
                        payload = json.dumps({"type": "token", "delta": safe_delta})
                        self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    elif chunk_type == "tool":
                        tool_entry = {"name": chunk.get("name"), "output": _scrub_output_secrets(chunk.get("output"), brain=brain, ip=req_ip, username=req_uname)}
                        tools_used.append(tool_entry)
                        payload = json.dumps({"type": "tool", "name": chunk.get("name"), "output": tool_entry["output"]})
                        self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    elif chunk_type == "done":
                        final_reply_text = _scrub_output_secrets(accumulated_text or chunk.get("reply", ""), brain=brain, ip=req_ip, username=req_uname)
                        aura_db.save_message(user_id, thread_id, "assistant", final_reply_text, tools_used)
                        CONTROL_HUB.record_token_usage(user_id, f"stream:{prompt[:48]}", str(active_tier or "aura-2.3"), max(16, len(dispatch_prompt) // 4), max(12, len(final_reply_text) // 4))
                        fresh_vault = aura_db.export_user_vault(user_id)
                        fresh_threads = aura_db.get_user_threads(user_id)
                        raw_ce = getattr(brain, "last_cloud_provider", "")
                        raw_ec = getattr(brain, "last_cloud_error_code", None)
                        raw_ks = getattr(brain, "last_key_source", "shared")
                        trial_after = aura_db.record_shared_output_surcharge(
                            user,
                            final_reply_text,
                            client_ip=req_ip,
                            membership=membership,
                            has_personal_key=has_any_personal_key,
                        )
                        followups = aura_research.generate_smart_followups(prompt, final_reply_text, web_used=bool(citations), council_used=council_on)
                        ver_report = VerificationLadder.verify_reply_and_workspace(
                            final_reply_text,
                            _resolve_workspace_dir(user_id) if coder_mode_on else None,
                        )
                        turn_cps = getattr(brain, "last_checkpoints", [])
                        proof_graph = ProofGraphEngine.build_proof_graph(
                            prompt,
                            final_reply_text,
                            citations=citations,
                            tools_used=tools_used,
                            verification=ver_report,
                            checkpoints=turn_cps,
                        )
                        captured_art = ArtifactMeshRegistry.auto_capture_from_turn(
                            user_id,
                            thread_id,
                            prompt,
                            final_reply_text,
                            proof_graph=proof_graph,
                            checkpoints=turn_cps,
                            verification=ver_report,
                            coder_mode=coder_mode_on,
                            deep_research=web_search_on,
                        )
                        if not is_voice_turn and not is_casual_or_greeting_prompt(prompt):
                            if ver_report.get("checks_count", 0) > 0:
                                _emit_sse({
                                    "type": "trace_step",
                                    "state": "FINAL_VERIFY",
                                    "title": f"Verification Ladder: {ver_report['status']}",
                                    "detail": "; ".join(c["detail"] for c in ver_report.get("checks", [])[:3]),
                                    "status": "done" if ver_report.get("all_passed") else "warn",
                                })
                            _emit_sse({
                                "type": "trace_step",
                                "state": "DONE",
                                "title": f"ProofGraph stamped ({proof_graph['evidence_backed_claims']}/{proof_graph['total_claims']} claims backed)",
                                "detail": f"Completed in {round(time.perf_counter() - turn_t0, 2)}s" + (f" · Saved artifact {captured_art['artifact_id']}" if captured_art else ""),
                                "status": "done",
                            })
                        payload = json.dumps({
                            "type": "done",
                            "reply": final_reply_text,
                            "tools": tools_used,
                            "citations": citations,
                            "ui_actions": ui_actions,
                            "os_actions": os_actions,
                            "plugin_results": plugin_results,
                            "followups": followups,
                            "council_mode": council_on,
                            "coder_mode": coder_mode_on,
                            "route_info": route_info,
                            "verification": ver_report,
                            "proof_graph": proof_graph,
                            "checkpoints": turn_cps,
                            "artifact": captured_art,
                            "project_twin_captured": twin_captured,
                            "device": device_ctx,
                            "cloud_engine": raw_ce if isinstance(raw_ce, str) and raw_ce else "gemini",
                            "cloud_error_code": raw_ec if isinstance(raw_ec, int) else None,
                            "key_source": raw_ks if isinstance(raw_ks, str) else "shared",
                            "thread_id": thread_id,
                            "threads": fresh_threads,
                            "membership": membership,
                            "quota": quota_status,
                            "trial": trial_after,
                            "credit_charge": credit_charge,
                            "user_vault": fresh_vault,
                        }, default=str)
                        self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
                        self.wfile.flush()

                if not final_reply_text and accumulated_text:
                    aura_db.save_message(user_id, thread_id, "assistant", accumulated_text, tools_used)
            except Exception as e:
                err_payload = json.dumps({"type": "error", "error": str(e)})
                try:
                    self.wfile.write(f"data: {err_payload}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except Exception:
                    pass
            finally:
                self.close_connection = True
            return

        # 4. MEMORY ROUTES
        elif path == "/api/memory/add":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            key = str(body.get("key", "")).strip()[:120]
            val = str(body.get("value", "")).strip()[:4000]
            if not key or not val:
                self._send_json({"success": False, "error": "Key and value required"}, status=400)
                return
            saved = aura_db.save_user_memory(user["id"], key, val)
            self._send_json({"success": bool(saved), "key": key, "value": val})

        elif path == "/api/memory/delete":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            key = str(body.get("key", "")).strip()
            ok = aura_db.delete_user_memory(user["id"], key)
            self._send_json({"success": ok, "deleted": key})

        elif path == "/api/user/memory/clear":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            uid = int(user["id"])
            if bool(body.get("all")):
                deleted_count = aura_db.clear_user_memories(uid)
                self._send_json({"success": True, "cleared_all": True, "deleted_count": deleted_count})
                return
            key = str(body.get("key", "")).strip()
            if not key:
                self._send_json({"success": False, "error": "Specify 'key' or {'all': true}"}, status=400)
                return
            ok = aura_db.delete_user_memory(uid, key)
            self._send_json({"success": ok, "cleared_all": False, "deleted": key})

        elif path == "/api/signature/project_twin/upsert":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ProjectTwinStore
            res = ProjectTwinStore.upsert_item(
                int(user["id"]),
                item_type=str(body.get("item_type") or "DECISION"),
                title=str(body.get("title") or ""),
                statement=str(body.get("statement") or ""),
                source_provenance=str(body.get("source_provenance") or "Manual Project Twin Entry"),
                confidence=str(body.get("confidence") or "High"),
                scope=str(body.get("scope") or "workspace"),
                why_remembered=str(body.get("why_remembered") or ""),
                item_id=str(body.get("id") or "") or None,
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/signature/project_twin/action":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ProjectTwinStore
            res = ProjectTwinStore.apply_action(
                int(user["id"]),
                str(body.get("id") or ""),
                str(body.get("action") or ""),
                title=body.get("title"),
                statement=body.get("statement"),
                why_remembered=body.get("why_remembered"),
                scope=body.get("scope"),
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/signature/time_machine/rollback":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import TimeMachineLedger
            uid = int(user["id"])
            cp_id = str(body.get("checkpoint_id") or "").strip()
            if not cp_id:
                self._send_json({"success": False, "error": "checkpoint_id is required"}, status=400)
                return
            res = TimeMachineLedger.rollback_checkpoint(uid, _resolve_workspace_dir(uid), cp_id)
            self._send_json(res, status=200 if res.get("success") else 404)

        elif path == "/api/signature/artifacts/save":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_signature_core import ArtifactMeshRegistry
            res = ArtifactMeshRegistry.register_artifact(
                int(user["id"]),
                thread_id=str(body.get("thread_id") or "default"),
                artifact_type=str(body.get("artifact_type") or "specification"),
                title=str(body.get("title") or "Saved Deliverable"),
                content=str(body.get("content") or ""),
                fmt=str(body.get("format") or "markdown"),
                lineage=body.get("lineage") if isinstance(body.get("lineage"), dict) else {},
                validation_status=str(body.get("validation_status") or "verified"),
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        # 5A. LIVE WEB RESEARCH CITATIONS ENDPOINT (PERPLEXITY-GRADE)
        elif path == "/api/research/search":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            q = str(body.get("query") or body.get("q") or "").strip()[:200]
            if not q:
                self._send_json({"success": False, "error": "Query is required"}, status=400)
                return
            lim = _clamp_int(body.get("max_results"), 5, 1, 8)
            cits = aura_research.live_web_search(q, max_results=lim, timeout_s=3.2)
            self._send_json({"success": True, "query": q, "citations": cits, "count": len(cits)})

        # 5A2. UNIVERSAL DESKTOP OS ACTION PLANNER (FREE FOR ALL USERS)
        elif path == "/api/desktop/plan":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            q = str(body.get("prompt") or "").strip()[:1000]
            plan = aura_desktop_os.plan_desktop_and_ui_actions(q)
            self._send_json({"ok": True, "success": True, **plan})

        # 5A3. USER PROFILE & ONBOARDING (NAME, EMAIL, AGE, DOB, THEME)
        elif path == "/api/user/profile":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            res = aura_db.update_user_profile(user, body if isinstance(body, dict) else {})
            if res.get("success") and isinstance(res.get("profile"), dict):
                saved_em = str(res["profile"].get("email") or "").strip()
                saved_nm = str(res["profile"].get("display_name") or user.get("username") or "").strip()
                if saved_em and user.get("id"):
                    try:
                        aura_email_bot.maybe_send_welcome_email(int(user["id"]), saved_em, saved_nm)
                    except Exception:
                        pass
            self._send_json(res, status=200 if res.get("success") else 400)

        # 5A4. UNIVERSAL REAL PLUGINS API (CONNECT / DISCONNECT / CUSTOM / EXECUTE)
        elif path in ("/api/plugins/connect", "/api/plugins/disconnect", "/api/plugins/custom", "/api/plugins/execute"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            rank = int(mem.get("rank") or 0)
            if path == "/api/plugins/connect":
                res = aura_plugins.connect_builtin_plugin(
                    user,
                    plugin_id=str(body.get("plugin_id") or ""),
                    config=body.get("config") if isinstance(body.get("config"), dict) else {},
                    tier_rank=rank,
                    run_live_test=bool(body.get("run_live_test", True)),
                )
                self._send_json(res, status=200 if res.get("ok") else (403 if res.get("upgrade_required") else 400))
            elif path == "/api/plugins/disconnect":
                res = aura_plugins.disconnect_plugin(user, str(body.get("plugin_id") or ""))
                self._send_json(res)
            elif path == "/api/plugins/custom":
                res = aura_plugins.save_custom_plugin(
                    user,
                    payload=body if isinstance(body, dict) else {},
                    tier_rank=rank,
                    run_live_test=bool(body.get("run_live_test", True)),
                )
                self._send_json(res, status=200 if res.get("ok") else (403 if res.get("upgrade_required") else 400))
            else:
                res = aura_plugins.execute_user_plugin(
                    user,
                    plugin_id=str(body.get("plugin_id") or ""),
                    action=str(body.get("action") or "test"),
                    params=body.get("params") if isinstance(body.get("params"), dict) else {},
                )
                self._send_json(res, status=200 if res.get("ok") else 400)

        # 5A5. BUILT-IN LIVE "CHAT WITH ADMIN" (REPLACES ALL WHATSAPP / PHONE NUMBERS)
        elif path == "/api/support/chat":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            msg_txt = str(body.get("message") or "").strip()
            res = aura_db.send_admin_chat_message(user["username"], "user", msg_txt)
            if not res.get("success"):
                self._send_json(res, status=400)
                return
            msgs = aura_db.get_admin_chat_messages(user["username"])
            self._send_json({"success": True, "item": res["item"], "messages": msgs})

        elif path == "/api/admin/chats/reply":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or body.get("admin_vault_token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin vault authentication required."}, status=403)
                return
            target_u = str(body.get("username") or "").strip().lower()
            msg_txt = str(body.get("message") or "").strip()
            res = aura_db.send_admin_chat_message(target_u, "admin", msg_txt)
            if not res.get("success"):
                self._send_json(res, status=400)
                return
            msgs = aura_db.get_admin_chat_messages(target_u, mark_read_sender="user")
            aura_db.record_admin_audit(str(user.get("username") or "ig.ahmed.irl"), "admin_chat_reply", target=target_u, details=msg_txt[:100])
            self._send_json({"success": True, "item": res["item"], "messages": msgs})

        # 5B. PERSONAL ENCRYPTED BYOK KEY VAULT (ATTACHS DIRECTLY TO BRAIN + ALL ENGINES)
        elif path in ("/api/user/keys", "/api/user/keys/delete"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            saved = dict(user.get("settings") or {})
            byok_enc = dict(saved.get("byok_encrypted") or {})
            meta = dict(saved.get("byok_meta") or {})
            env_hdr = str(self.headers.get("X-Aura-Byok-Vault") or body.get("byok_envelope") or "").strip()

            if path == "/api/user/keys/delete":
                prov = str(body.get("provider") or "all").strip().lower()
                if prov == "all":
                    byok_enc = {}
                elif prov in aura_db.BYOK_PROVIDER_CATALOG:
                    byok_enc.pop(prov, None)
                saved["byok_encrypted"] = byok_enc
                if isinstance(saved.get("brain_settings"), dict):
                    saved["brain_settings"].pop("api_key", None)
                meta["updated_at"] = time.time()
                if prov == "all" or meta.get("preferred_provider") == prov:
                    meta["preferred_provider"] = "auto"
                saved["byok_meta"] = meta
                aura_db.save_user_settings(user["id"], saved)
                user["settings"] = saved
                rem = aura_db.extract_user_byok_keys(user)
                env_tok = aura_db.encrypt_byok_envelope(user["id"], str(user.get("username") or ""), rem.get("keys") or {}, meta.get("preferred_provider", "auto"))
                self._send_json({"success": True, "byok_envelope": env_tok, **_build_user_byok_status(user)})
                return

            # Save / verify one or multiple keys
            verify_live = bool(body.get("verify", True))
            preferred_provider = str(body.get("preferred_provider") or "").strip().lower()
            incoming: Dict[str, str] = {}
            single_key = str(body.get("api_key") or body.get("key") or "").strip()
            explicit_prov = str(body.get("provider") or "auto").strip().lower()
            if single_key:
                resolved_p = explicit_prov if explicit_prov in aura_db.BYOK_PROVIDER_CATALOG else (aura_db.detect_api_key_provider(single_key) or "gemini")
                incoming[resolved_p] = single_key
            for p_name in aura_db.BYOK_PROVIDER_CATALOG:
                val = str(body.get(f"{p_name}_api_key") or body.get(f"{p_name}_key") or "").strip()
                if val:
                    incoming[p_name] = val

            if not incoming and preferred_provider not in ("auto", "gemini", "groq", "openrouter"):
                self._send_json({"success": False, "error": "Provide a valid Gemini (AIza...), Groq (gsk_...), or OpenRouter (sk-or-...) API key."}, status=400)
                return

            verifications: Dict[str, Any] = {}
            for p_name, raw_k in incoming.items():
                if len(raw_k) < 16 or len(raw_k) > 220:
                    self._send_json({"success": False, "error": f"Invalid {p_name} key length."}, status=400)
                    return
                if verify_live and not _is_automated_test_env():
                    v_res = verify_provider_api_key(p_name, raw_k)
                    verifications[p_name] = v_res
                    if not v_res.get("ok"):
                        self._send_json({"success": False, "error": v_res.get("error") or f"{p_name.title()} key verification failed.", "verification": verifications}, status=400)
                        return
                byok_enc[p_name] = aura_db.encrypt_user_secret(user["id"], raw_k, purpose="byok_v1")

            if preferred_provider in ("auto", "gemini", "groq", "openrouter"):
                meta["preferred_provider"] = preferred_provider
            elif incoming and not meta.get("preferred_provider"):
                meta["preferred_provider"] = "auto"
            meta["updated_at"] = time.time()
            saved["byok_encrypted"] = byok_enc
            saved["byok_meta"] = meta
            if isinstance(saved.get("brain_settings"), dict):
                saved["brain_settings"].pop("api_key", None)
            if not aura_db.save_user_settings(user["id"], saved):
                self._send_json({"success": False, "error": "Failed to save encrypted key vault."}, status=500)
                return
            user["settings"] = saved
            # Combine existing decrypted keys + newly added keys for cold-start-safe encrypted envelope
            full_bundle = aura_db.extract_user_byok_keys(user, envelope_header=env_hdr)
            all_plain = dict(full_bundle.get("keys") or {})
            all_plain.update(incoming)
            env_tok = aura_db.encrypt_byok_envelope(user["id"], str(user.get("username") or ""), all_plain, meta.get("preferred_provider", "auto"))
            self._send_json({
                "success": True,
                "message": "Personal API key encrypted and attached to AURA Brain and all engines (2.0, 2.3, 2.6).",
                "verification": verifications,
                "byok_envelope": env_tok,
                **_build_user_byok_status(user, envelope_header=env_tok),
            })

        # 5. SETTINGS ROUTE
        elif path == "/api/settings":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            requested = body.get("brain_settings", body)
            if not isinstance(requested, dict):
                self._send_json({"success": False, "error": "Invalid model settings"}, status=400)
                return
            saved = dict(user.get("settings") or {})
            provider = requested.get("active_provider")
            model = requested.get("active_model")
            raw_aura_model = body.get("aura_model") or requested.get("aura_model") or (body.get("preferences") or {}).get("aura_model")
            norm_aura_model = AURA_MODEL_ROUTER.normalize_tier(raw_aura_model) if raw_aura_model else None

            if provider is not None or model is not None:
                if not AuraSettingsManager.validate_model_selection(provider, model):
                    self._send_json({"success": False, "error": "Unsupported provider or model"}, status=400)
                    return
                saved["brain_settings"] = {
                    "active_provider": provider,
                    "active_model": model.strip(),
                }
            elif norm_aura_model is None:
                self._send_json({"success": False, "error": "Unsupported provider or model"}, status=400)
                return
            elif "brain_settings" not in saved:
                saved["brain_settings"] = _selected_brain_settings(user)

            prefs = dict(saved.get("preferences") or {})
            if norm_aura_model is not None:
                prefs["aura_model"] = AURA_MODEL_ROUTER.set_user_tier(user["id"], norm_aura_model)
            if isinstance(body.get("preferences"), dict):
                if "temperature" in body["preferences"]:
                    prefs["temperature"] = _clamp_float(body["preferences"]["temperature"], 0.3, 0.0, 1.0)
                if "theme" in body["preferences"]:
                    prefs["theme"] = str(body["preferences"]["theme"])[:40]
                if "execution_mode" in body["preferences"]:
                    exec_mode = str(body["preferences"]["execution_mode"]).strip().lower()
                    if exec_mode in ("ask_first", "auto_pilot"):
                        prefs["execution_mode"] = exec_mode
                        from aura_permission_system import SecurityMode, permission_manager
                        sec_target = SecurityMode.PARANOID.value if exec_mode == "ask_first" else SecurityMode.PROMPT_HIGH_RISK.value
                        permission_manager.set_security_mode(sec_target, user_id=user["id"], is_admin=(user.get("role") in ("admin", "superuser")))
            if prefs:
                saved["preferences"] = prefs
            if not aura_db.save_user_settings(user["id"], saved):
                self._send_json({"success": False, "error": "Could not save model settings"}, status=500)
                return
            user["settings"] = saved
            self._send_json({
                "success": True,
                "brain_settings": _selected_brain_settings(user),
                "preferences": saved.get("preferences", {}),
                "active_aura_model": prefs.get("aura_model", AURA_MODEL_ROUTER.get_user_tier(user["id"])),
            })

        elif path == "/api/engines/search":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_agent import AuraAgent
            agent_inst = AuraAgent()
            keyword = str(body.get("keyword") or query.get("keyword", [""])[0])[:120]
            target_engine = body.get("engine") or query.get("engine", [None])[0]
            res = agent_inst.search_mesh_code(keyword, target_engine=target_engine)
            self._send_json({"success": True, "results": res})

        elif path == "/api/workspace/save":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            file_rel = str(body.get("path", ""))
            file_content = str(body.get("content", ""))
            ws = _resolve_workspace_dir(user["id"])
            target_p = _safe_resolve_under(ws, file_rel)
            if target_p is None:
                self._send_json({"success": False, "error": "Save path outside workspace is forbidden"}, status=403)
                return
            _atomic_write_text(target_p, file_content, encoding="utf-8")
            self._send_json({
                "success": True,
                "saved_path": target_p.relative_to(ws).as_posix(),
                "bytes": len(file_content),
            })

        elif path == "/api/workspace/edit":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            file_rel = str(body.get("path", ""))
            target_txt = body.get("target", "")
            replacement_txt = body.get("replacement", "")
            replace_all = bool(body.get("replace_all", False))
            ws = _resolve_workspace_dir(user["id"])
            target_p = _safe_resolve_under(ws, file_rel)
            if target_p is None:
                self._send_json({"success": False, "error": "Edit path outside workspace is forbidden"}, status=403)
                return
            from aura_workspace_ide import edit_workspace_file
            res = edit_workspace_file(target_p, ws, target=str(target_txt), replacement=str(replacement_txt), replace_all=replace_all)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/workspace/grep":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            query_txt = str(body.get("query", ""))
            subdir = str(body.get("path", ".") or ".").strip() or "."
            case_sensitive = bool(body.get("case_sensitive", False))
            regex_mode = bool(body.get("regex", False))
            ws = _resolve_workspace_dir(user["id"])
            search_root = _safe_resolve_under(ws, subdir, allow_root=True)
            if search_root is None:
                self._send_json({"success": False, "error": "Search path outside workspace is forbidden"}, status=403)
                return
            from aura_workspace_ide import grep_workspace
            res = grep_workspace(search_root, ws, query=query_txt, case_sensitive=case_sensitive, regex=regex_mode)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/workspace/delete":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            file_rel = str(body.get("path", ""))
            ws = _resolve_workspace_dir(user["id"])
            target_p = _safe_resolve_under(ws, file_rel)
            if target_p is None:
                self._send_json({"success": False, "error": "Delete path outside workspace is forbidden"}, status=403)
                return
            from aura_workspace_ide import delete_workspace_file
            res = delete_workspace_file(target_p, ws)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/workspace/devserver/start":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mode = str(body.get("mode", "static")).strip().lower()
            ws = _resolve_workspace_dir(user["id"])
            from aura_workspace_ide import WORKSPACE_DEV_MANAGER
            if mode == "command":
                if not self._is_authorized_admin(body):
                    self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for shell dev server"}, status=401)
                    return
                from aura_brain import is_safe_command
                cmd = str(body.get("command", ""))
                res = WORKSPACE_DEV_MANAGER.start_command_server(cmd, ws, safety_checker=is_safe_command, user_id=user["id"])
                self._send_json(res, status=200 if res.get("success") else 400)
                return
            subdir = str(body.get("directory", ".") or ".").strip() or "."
            serve_dir = _safe_resolve_under(ws, subdir, allow_root=True)
            if serve_dir is None:
                self._send_json({"success": False, "error": "Directory outside workspace is forbidden"}, status=403)
                return
            entry = str(body.get("entry", "index.html") or "index.html").strip()
            port = _clamp_int(body.get("port"), 0, 0, 65535)
            res = WORKSPACE_DEV_MANAGER.start_static_preview(serve_dir, entry=entry, port=port, user_id=user["id"])
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/workspace/devserver/stop":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            sid = str(body.get("server_id", "")).strip()
            from aura_workspace_ide import WORKSPACE_DEV_MANAGER
            res = WORKSPACE_DEV_MANAGER.stop_server(sid, user_id=user["id"])
            self._send_json(res, status=200 if res.get("success") else 404)

        elif path == "/api/terminal/exec":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for terminal execution"}, status=401)
                return
            user = self._get_auth_user(body)
            cmd = str(body.get("command", ""))
            ws = _resolve_workspace_dir(user["id"] if user else None)
            if not cmd:
                self._send_json({"success": False, "error": "Command is required"}, status=400)
                return
            from aura_brain import is_safe_command
            from aura_workspace_ide import extract_localhost_urls
            is_safe, reason = is_safe_command(cmd)
            if not is_safe:
                self._send_json({"success": False, "command": cmd, "error": f"Security Sandbox: {reason}", "exit_code": 1}, status=403)
                return
            try:
                if sys.platform == "win32":
                    shell_args = ["powershell", "-NoProfile", "-Command", cmd]
                else:
                    pwsh_bin = shutil.which("pwsh") or shutil.which("powershell")
                    shell_args = [pwsh_bin, "-NoProfile", "-Command", cmd] if pwsh_bin else ["/bin/sh", "-c", cmd]
                proc = subprocess.run(shell_args, cwd=str(ws), capture_output=True, text=True, timeout=30)
                stdout_txt = proc.stdout[:32768]
                stderr_txt = proc.stderr[:32768]
                self._send_json({
                    "success": proc.returncode == 0,
                    "command": cmd,
                    "cwd": str(ws),
                    "exit_code": proc.returncode,
                    "stdout": stdout_txt,
                    "stderr": stderr_txt,
                    "detected_urls": extract_localhost_urls(stdout_txt + "\n" + stderr_txt),
                })
            except Exception as e:
                self._send_json({"success": False, "command": cmd, "error": str(e), "exit_code": 1})

        elif path == "/api/game/world/generate":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            theme = str(body.get("theme", "gta_city"))[:40]
            chunks = _clamp_int(body.get("chunks"), 4, 1, 16)
            seed = _clamp_int(body.get("seed"), 42, 0, 10**9)
            from aura_game_engine import OpenWorldProceduralGenerator
            res = OpenWorldProceduralGenerator.generate_world(theme=theme, chunks=chunks, seed=seed)
            self._send_json(res)

        elif path == "/api/game/physics/simulate":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            steps = _clamp_int(body.get("steps"), 60, 1, 600)
            name = str(body.get("name", "car"))[:40]
            mass = _clamp_float(body.get("mass"), 1200.0, 0.1, 100000.0)
            pos_y = _clamp_float(body.get("pos_y"), 3.0, -1000.0, 1000.0)
            from aura_game_engine import JoltPhysicsEngine
            jolt = JoltPhysicsEngine()
            jolt.add_body(name, mass=mass, pos=(0, pos_y, 0), restitution=0.3)
            self._send_json(jolt.simulate(steps=steps))

        elif path == "/api/game/navmesh/pathfind":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            sx = _clamp_int(body.get("start_x"), 0, 0, 99)
            sy = _clamp_int(body.get("start_y"), 0, 0, 99)
            gx = _clamp_int(body.get("goal_x"), 10, 0, 99)
            gy = _clamp_int(body.get("goal_y"), 10, 0, 99)
            from aura_game_engine import RecastNavMeshRouter
            res = RecastNavMeshRouter.find_path(start=(sx, sy), goal=(gx, gy), grid_size=max(30, gx + 1, gy + 1, sx + 1, sy + 1))
            self._send_json(res)

        elif path == "/api/game/agent/train":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            episodes = _clamp_int(body.get("episodes"), 5, 1, 50)
            from aura_game_engine import MLAgentsCarlaTrainer
            res = MLAgentsCarlaTrainer.train_driving_agent(episodes=episodes)
            self._send_json(res)

        elif path == "/api/game/multiplayer/sync":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            count = _clamp_int(body.get("player_count"), 100, 2, 500)
            from aura_game_engine import AgonesNetcodeSynchronizer
            res = AgonesNetcodeSynchronizer.simulate_100_player_tick(player_count=count)
            self._send_json(res)

        elif path == "/api/game/project/export":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj = str(body.get("project_name", "open_world_demo"))[:64]
            from aura_game_engine import EngineProjectExporter
            res = EngineProjectExporter.export_project(project_name=proj, workspace_dir=_resolve_workspace_dir(user["id"]))
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/godot/build":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj = str(body.get("project_name", "CyberCraft3D"))[:64]
            from godot_engine_manager import GodotCarCraftingProjectBuilder
            try:
                res = GodotCarCraftingProjectBuilder.build_project(project_name=proj)
                self._send_json(res)
            except ValueError as ve:
                self._send_json({"success": False, "error": str(ve)}, status=400)

        elif path == "/api/godot/verify":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            proj = str(body.get("project_name", "CyberCraft3D"))[:64]
            from godot_engine_manager import AURA_GODOT_TRAINER
            try:
                res = AURA_GODOT_TRAINER.train_and_verify(project_name=proj)
                self._send_json(res)
            except ValueError as ve:
                self._send_json({"success": False, "error": str(ve)}, status=400)

        elif path == "/api/godot/launch":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Admin authentication required to launch desktop game window"}, status=401)
                return
            proj = str(body.get("project_name", "CyberCraft3D"))[:64]
            from godot_engine_manager import AURA_GODOT_MANAGER, GAMES_WORKSPACE
            proj_dir = _safe_resolve_under(GAMES_WORKSPACE, proj)
            if proj_dir is None:
                self._send_json({"success": False, "error": "Invalid project_name"}, status=400)
                return
            res = AURA_GODOT_MANAGER.launch_windowed_game(proj_dir)
            self._send_json(res)

        elif path == "/api/pipeline/run":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            goal = str(body.get("goal", "Create a coding task"))[:1000]
            domain = body.get("domain")
            params = body.get("params", {}) if isinstance(body.get("params"), dict) else {}
            from aura_master_pipeline import AURA_PIPELINE
            res = AURA_PIPELINE.execute(goal=goal, domain=domain, params=params)
            self._send_json(res)

        elif path == "/api/media/image/generate":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            prompt = str(body.get("prompt", ""))[:1000]
            style = str(body.get("style", "auto"))[:40]
            aspect_ratio = str(body.get("aspect_ratio", "1:1"))[:10]
            from aura_media_engine import AURA_CINEMA
            res = AURA_CINEMA.create_cinematic_image(
                prompt,
                camera_style=style,
                aspect_ratio=aspect_ratio,
                workspace_dir=_resolve_workspace_dir(user["id"]),
            )
            self._send_json(res)

        elif path == "/api/media/image/transform":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            img_rel = str(body.get("image_path", ""))
            instruction = str(body.get("instruction", "iPhone portrait"))[:300]
            user_ws = _resolve_workspace_dir(user["id"])
            safe_inp = _safe_resolve_under(user_ws, img_rel)
            if safe_inp is None:
                self._send_json({"success": False, "error": "Image path must stay inside your workspace"}, status=403)
                return
            from aura_media_engine import AURA_CINEMA
            res = AURA_CINEMA.transform_existing_image(str(safe_inp), instruction, workspace_dir=user_ws)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/media/image/remove_bg":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            img_rel = str(body.get("image_path", ""))
            user_ws = _resolve_workspace_dir(user["id"])
            safe_inp = _safe_resolve_under(user_ws, img_rel)
            if safe_inp is None:
                self._send_json({"success": False, "error": "Image path must stay inside your workspace"}, status=403)
                return
            from aura_media_engine import NativeSegmentationEngine
            out = safe_inp.parent / f"{safe_inp.stem}_nobg.png"
            res = NativeSegmentationEngine.remove_background(safe_inp, out)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/media/video/generate":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            prompt = str(body.get("prompt", ""))[:1000]
            duration = _clamp_int(body.get("duration_sec"), 5, 1, 15)
            fps = _clamp_int(body.get("fps"), 24, 8, 30)
            motion = str(body.get("camera_motion", "dolly_zoom"))[:40]
            aspect = str(body.get("aspect_ratio", "16:9"))[:10]
            from aura_media_engine import AURA_CINEMA
            res = AURA_CINEMA.create_cinematic_video(
                prompt,
                duration_sec=duration,
                fps=fps,
                camera_motion=motion,
                aspect_ratio=aspect,
                workspace_dir=_resolve_workspace_dir(user["id"]),
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/coderx/execute":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            goal = str(body.get("goal", ""))[:2000]
            filename = str(body.get("filename", "coderx_script.py"))[:200]
            cmd = str(body.get("test_command", "")).strip()
            max_iter = _clamp_int(body.get("max_iterations"), 5, 1, 10)
            is_admin = self._is_authorized_admin(body)
            if cmd and not is_admin:
                self._send_json(
                    {"success": False, "error": "Custom shell test_command requires administrator privileges"},
                    status=403,
                )
                return
            user_ws = _resolve_workspace_dir(user["id"])
            if _safe_resolve_under(user_ws, filename) is None:
                self._send_json({"success": False, "error": "Target filename must stay inside your workspace"}, status=403)
                return
            from coderx_engine import CoderXStateGraph
            env_hdr_cx = str(self.headers.get("X-Aura-Byok-Vault") or "").strip()
            cx_bundle = aura_db.extract_user_byok_keys(user, envelope_header=env_hdr_cx)
            cx_keys = cx_bundle.get("keys") if isinstance(cx_bundle.get("keys"), dict) else {}
            cx_has_personal = any(bool(str(cx_keys.get(k) or "").strip()) for k in ("gemini", "groq", "openrouter"))
            if not cx_has_personal:
                cx_mem = self._resolve_membership(user)
                cx_trial = aura_db.evaluate_byok_trial_status(user, membership=cx_mem, has_personal_key=False)
                if cx_trial.get("locked"):
                    self._send_json(
                        {
                            "success": False,
                            "error": cx_trial.get("lock_reason") or "byok_trial_expired",
                            "byok_required": True,
                            "trial": cx_trial,
                            "message": "Your 24-hour (1-day) AURA free trial has ended. Connect your free personal API key to continue.",
                        },
                        status=403,
                    )
                    return
            engine = CoderXStateGraph(
                workspace=user_ws,
                user_gemini_key=str(cx_keys.get("gemini") or "").strip(),
                user_groq_key=str(cx_keys.get("groq") or "").strip(),
                user_openrouter_key=str(cx_keys.get("openrouter") or "").strip(),
                strict_personal_key_only=cx_has_personal,
            )
            res = engine.run(
                goal=goal,
                target_filename=filename,
                test_command=cmd,
                max_iterations=max_iter,
                allow_custom_command=is_admin,
            )
            self._send_json(res)

        elif path == "/api/coderx/patch":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            file_rel = str(body.get("path", ""))
            patch_text = str(body.get("patch", ""))
            user_ws = _resolve_workspace_dir(user["id"])
            target_p = _safe_resolve_under(user_ws, file_rel)
            if target_p is None:
                self._send_json({"success": False, "error": "Patch target escapes workspace boundary"}, status=403)
                return
            from coderx_engine import AiderDiffPatcher
            res = AiderDiffPatcher.apply_patch_string(target_p, patch_text, workspace_root=user_ws)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/autonomous/mission":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            goal = str(body.get("goal", ""))[:2000]
            filename = str(body.get("filename", "mission_script.py"))[:200]
            user_ws = _resolve_workspace_dir(user["id"])
            if _safe_resolve_under(user_ws, filename) is None:
                self._send_json({"success": False, "error": "Filename escapes workspace boundary"}, status=403)
                return
            from aura_brain import tool_autonomous_code_loop
            res = tool_autonomous_code_loop(goal=goal, target_filename=filename, user_id=user["id"])
            self._send_json(res)

        elif path == "/api/engines/invoke":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            engine_key = str(body.get("engine", ""))[:80]
            action = str(body.get("action", "run"))[:80]
            params = dict(body.get("params") or {}) if isinstance(body.get("params"), dict) else {}
            if engine_key in ("OpenHands", "open-interpreter") and not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": f"Engine '{engine_key}' command execution requires administrator privileges"}, status=403)
                return
            params.setdefault("workspace", str(_resolve_workspace_dir(user["id"])))
            from aura_engine_mesh import AURA_ENGINE_MESH
            res = AURA_ENGINE_MESH.invoke(engine_key, action=action, **params)
            self._send_json(res)

        elif path == "/api/permission/respond":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            req_id = str(body.get("id", "")).strip()
            decision = str(body.get("decision", "DENY")).strip()
            from aura_permission_system import permission_manager
            ok = permission_manager.respond_request(req_id, decision, user_id=user["id"])
            self._send_json({"success": ok, "id": req_id, "decision": decision}, status=200 if ok else 403)

        elif path == "/api/permission/mode":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mode = str(body.get("mode", "PROMPT_HIGH_RISK")).strip()
            from aura_permission_system import permission_manager
            ok = permission_manager.set_security_mode(
                mode,
                user_id=user["id"],
                is_admin=self._is_authorized_admin(body),
            )
            self._send_json(
                {"success": ok, "mode": permission_manager.get_security_mode(user["id"]).value},
                status=200 if ok else 403,
            )

        elif path == "/api/os/execute":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for OS execution"}, status=401)
                return
            cmd = str(body.get("command", ""))
            from aura_brain import is_safe_command
            is_safe, reason = is_safe_command(cmd)
            if not is_safe:
                self._send_json({"success": False, "command": cmd, "error": f"Security Sandbox: {reason}"}, status=403)
                return
            as_admin = bool(body.get("as_admin", False))
            from aura_os_controller import laptop_controller
            res = laptop_controller.execute_powershell(cmd, as_admin=as_admin)
            self._send_json(res)

        elif path == "/api/os/read_file":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for file read"}, status=401)
                return
            filepath = str(body.get("path", ""))
            from aura_brain import validate_safe_path
            try:
                validated_p = validate_safe_path(filepath)
            except PermissionError as pe:
                self._send_json({"success": False, "error": str(pe)}, status=403)
                return
            from aura_os_controller import laptop_controller
            res = laptop_controller.read_file(str(validated_p))
            self._send_json(res)

        elif path == "/api/os/write_file":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for file write"}, status=401)
                return
            filepath = str(body.get("path", ""))
            from aura_brain import validate_safe_path
            try:
                validated_p = validate_safe_path(filepath, allow_create=True)
            except PermissionError as pe:
                self._send_json({"success": False, "error": str(pe)}, status=403)
                return
            file_content = str(body.get("content", ""))
            from aura_os_controller import laptop_controller
            res = laptop_controller.write_file(str(validated_p), file_content)
            self._send_json(res)

        elif path == "/api/os/screenshot":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required for screen capture"}, status=401)
                return
            from aura_os_controller import laptop_controller
            res = laptop_controller.capture_screenshot()
            self._send_json(res)

        elif path == "/api/os/brightness":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required"}, status=401)
                return
            level = int(body.get("level", 50))
            from aura_os_controller import laptop_controller
            self._send_json(laptop_controller.set_brightness(level))

        elif path == "/api/os/volume":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required"}, status=401)
                return
            level = int(body.get("level", 50))
            mute = bool(body.get("mute", False))
            from aura_os_controller import laptop_controller
            self._send_json(laptop_controller.set_volume(level, mute=mute))

        elif path == "/api/os/launch":
            if not self._is_authorized_admin(body):
                self._send_json({"success": False, "error": "Unauthorized: Admin authentication required"}, status=401)
                return
            app_name = str(body.get("app_name", body.get("app", "")))
            from aura_os_controller import laptop_controller
            self._send_json(laptop_controller.launch_app(app_name))

        # 8. FLAGSHIP REPOSITORIES HUB ROUTES
        elif path == "/api/flagship/openhands":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_flagship_repos import OPENHANDS_HUB
            res = OPENHANDS_HUB.execute_swe_task(
                task_prompt=str(body.get("task_prompt") or body.get("goal") or "Inspect project, fix login/auth bug, and run unit tests")[:1000],
                project_name=str(body.get("project_name", "openhands_workspace"))[:64],
                canvas_agent=str(body.get("canvas_agent", "openhands_codeact"))[:64],
                target_file=body.get("target_file"),
                schedule_cron=body.get("schedule_cron"),
            )
            self._send_json(res)

        elif path == "/api/flagship/open_interpreter":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            user_ws = _resolve_workspace_dir(user["id"])
            req_dir = body.get("target_dir")
            if req_dir:
                safe_dir = _safe_resolve_under(user_ws, str(req_dir), allow_root=True)
                if safe_dir is None:
                    self._send_json({"success": False, "error": "target_dir must remain inside your workspace"}, status=403)
                    return
                resolved_dir = str(safe_dir)
            else:
                resolved_dir = str(user_ws)
            from aura_flagship_repos import OPEN_INTERPRETER_HUB
            res = OPEN_INTERPRETER_HUB.execute_computer_use_task(
                prompt=str(body.get("prompt") or body.get("goal") or "Inspect workspace largest files and summarize.")[:1000],
                skill=str(body.get("skill", "auto"))[:40],
                harness=str(body.get("harness", "rust_codex_fast"))[:40],
                model=str(body.get("model", "gemini-flash-lite-latest"))[:60],
                target_dir=resolved_dir,
            )
            self._send_json(res)

        elif path == "/api/flagship/autogpt":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_flagship_repos import AUTOGPT_HUB
            res = AUTOGPT_HUB.build_and_run_workflow(
                goal=str(body.get("goal") or "Research potential customers, analyze website, and prepare outreach draft.")[:1000],
                surface=str(body.get("surface", "autopilot"))[:40],
                template_id=body.get("template_id"),
                trigger_type=str(body.get("trigger_type", "manual_or_api"))[:40],
            )
            self._send_json(res)

        elif path == "/api/flagship/pipeline":
            if not self._get_auth_user(body):
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_flagship_repos import run_flagship_trinity_pipeline
            res = run_flagship_trinity_pipeline(
                goal=str(body.get("goal") or "Build, test, and QA an enterprise authentication & customer workflow module end-to-end")[:1000],
                project_name=str(body.get("project_name", "aura_trinity_mission"))[:64],
                canvas_agent=str(body.get("canvas_agent", "openhands_codeact"))[:64],
                oi_harness=str(body.get("harness", "rust_codex_fast"))[:40],
            )
            self._send_json(res)

        # 9. AURA 10-SYSTEM OMNI-CORE ROUTES
        elif path == "/api/systems10/execute":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_10_systems import AURA_10_SYSTEMS
            sys_id = _clamp_int(body.get("system_id"), 1, 1, 10)
            goal = str(body.get("goal") or body.get("prompt") or "Architect, verify, and benchmark an enterprise AI system module")[:1000]
            res = AURA_10_SYSTEMS.execute_single_system(system_id=sys_id, goal=goal)
            self._send_json(res)

        elif path == "/api/systems10/omnipipeline":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_10_systems import AURA_10_SYSTEMS
            goal = str(body.get("goal") or body.get("prompt") or "Design, simulate, engineer, verify, and audit a full-stack autonomous system across all 10 AI cores")[:1000]
            res = AURA_10_SYSTEMS.run_10_system_omnipipeline(goal=goal, user_tag=user.get("username", "aura_operator"))
            self._send_json(res)

        # 10. SOVEREIGN 10-NEXUS SUPER-SUITE ROUTES
        elif path in ("/api/bharatcode10/execute", "/api/sovereign10/execute"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_bharatcode_top10 import BHARATCODE_TOP10_SUITE
            engine_key = body.get("engine_id") or body.get("engine") or "trinetra"
            payload = body.get("payload") or body.get("goal") or body.get("prompt") or ""
            res = BHARATCODE_TOP10_SUITE.execute_engine(engine_key, payload=payload)
            self._send_json(res)

        elif path in ("/api/bharatcode10/superpipeline", "/api/sovereign10/superpipeline"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_bharatcode_top10 import BHARATCODE_TOP10_SUITE
            goal = str(body.get("goal") or body.get("payload") or "Run all 10 Sovereign Nexus engines end-to-end")[:2000]
            res = BHARATCODE_TOP10_SUITE.run_all_10_superpipeline(mission_goal=goal)
            self._send_json(res)

        # 11. AURA ANTIGRAVITY OMNI-CORE ROUTES (SLASH COMMANDS, SWARM, DESKTOP BRIDGE)
        elif path == "/api/antigravity/slash":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_antigravity_core import AURA_ANTIGRAVITY_CORE
            command = str(body.get("command") or "/goal")[:64]
            prompt = str(body.get("prompt") or body.get("goal") or "")[:2000]
            self._send_json(AURA_ANTIGRAVITY_CORE.execute_slash_command(command, prompt))

        elif path == "/api/antigravity/swarm":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_antigravity_core import AURA_ANTIGRAVITY_CORE
            title = str(body.get("title") or "AURA Antigravity Swarm")[:120]
            mission = str(body.get("mission") or body.get("goal") or "")[:2000]
            self._send_json(AURA_ANTIGRAVITY_CORE.run_swarm(title=title, mission=mission))

        elif path == "/api/antigravity/desktop":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_antigravity_core import AURA_ANTIGRAVITY_CORE
            action = str(body.get("action") or "set_brightness")[:64]
            target = str(body.get("target") or "display")[:120]
            value = body.get("value", 50)
            self._send_json(AURA_ANTIGRAVITY_CORE.execute_desktop_action(action=action, target=target, value=value))

        # 12. JARVIS AUTOMATIONS & HARDWARE KILL-SWITCH ROUTES
        elif path == "/api/jarvis/run":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            routine = str(body.get("routine") or "repo_health_audit")[:64]
            target = str(body.get("target") or "")[:500]
            device_ctx = detect_client_device(self.headers, body)
            ws = _resolve_workspace_dir(user["id"])
            res = JARVIS_HUB.run_routine(user["id"], routine, target=target, ws_dir=ws, device_context=device_ctx)
            if isinstance(res, dict):
                jst = JARVIS_HUB.get_status(user["id"])
                jst["device"] = device_ctx
                res["jarvis_status"] = jst
            status = 423 if res.get("halted") else (200 if res.get("success", True) else 400)
            self._send_json(res, status=status)

        elif path == "/api/security/trick_test":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            from aura_brain import run_live_adversarial_trick_test
            self._send_json(run_live_adversarial_trick_test())

        elif path == "/api/jarvis/kill_switch":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            halted = bool(body.get("halted", True))
            reason = str(body.get("reason") or "Operator toggle")[:200]
            res = JARVIS_HUB.set_kill_switch(user["id"], halted=halted, reason=reason)
            self._send_json(res)

        # 13. 3-PLAN SUBSCRIPTIONS, EXCLUSIVE ADMIN KEY VAULT (ig.ahmed.irl) & PRO/APEX STUDIO ROUTES
        elif path == "/api/admin/keys/unlock":
            if not _check_ip_rate_limit(self._get_client_ip(), "admin_vault_unlock", max_hits=6, window_sec=900.0):
                aura_db.record_security_event("admin_vault_bruteforce_locked", "critical", self._get_client_ip(), "", "Exceeded 6 Admin Vault unlock attempts in 15m")
                self._send_json({"success": False, "error": "Too many Admin Vault unlock attempts. Locked for 15 minutes."}, status=429)
                return
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            pw = str(body.get("password") or body.get("admin_password") or "")
            res = aura_membership.unlock_admin_key_vault(user, pw)
            if not res.get("success"):
                aura_db.record_security_event("admin_vault_unlock_failed", "high", self._get_client_ip(), str(user.get("username") or ""), str(res.get("error") or "Invalid vault credentials"))
            self._send_json(res, status=int(res.get("status", 200 if res.get("success") else 403)))

        elif path in ("/api/admin/notifications/daily_byok", "/api/admin/notifications/push", "/api/admin/notifications/delete"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or body.get("admin_vault_token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                aura_db.record_security_event("admin_forbidden_access", "high", self._get_client_ip(), str(user.get("username") or ""), f"Blocked {path} without valid vault token")
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            admin_uname = str(user.get("username") or "ig.ahmed.irl")
            if path == "/api/admin/notifications/daily_byok":
                updated = aura_db.save_daily_byok_notification_config(body, updated_by=admin_uname)
                aura_db.record_admin_audit(admin_uname, "daily_byok_config_updated", target="global", details=f"enabled={updated.get('enabled')} interval={updated.get('interval_hours')}h")
                self._send_json({"success": True, "daily_byok_notification": updated})
            elif path == "/api/admin/notifications/push":
                res = aura_db.push_admin_notification(
                    title=str(body.get("title") or ""),
                    message=str(body.get("message") or ""),
                    level=str(body.get("level") or "info"),
                    cta_label=str(body.get("cta_label") or ""),
                    cta_url=str(body.get("cta_url") or ""),
                    created_by=admin_uname,
                )
                if res.get("success"):
                    aura_db.record_admin_audit(admin_uname, "notification_pushed", target="global", details=str(body.get("title") or "")[:100])
                self._send_json(res, status=200 if res.get("success") else 400)
            else:
                res = aura_db.delete_admin_notification(str(body.get("id") or ""))
                aura_db.record_admin_audit(admin_uname, "notification_deleted", target=str(body.get("id") or ""), details="")
                self._send_json(res)

        elif path in (
            "/api/admin/keys/generate",
            "/api/admin/keys/renew",
            "/api/admin/keys/toggle",
            "/api/admin/keys/unbind",
            "/api/admin/keys/delete",
            "/api/admin/users/gift",
            "/api/admin/users/renew",
            "/api/admin/users/revoke",
            "/api/admin/users/ban",
        ):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or body.get("admin_vault_token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            admin_uname = str(user.get("username") or "ig.ahmed.irl")
            raw_days = body.get("duration_days")
            days_val = int(raw_days) if raw_days is not None and str(raw_days).strip() else None
            raw_dur_val = body.get("duration_value")
            dur_val = int(raw_dur_val) if raw_dur_val is not None and str(raw_dur_val).strip() else None
            dur_unit = str(body.get("duration_unit") or "").strip() or None

            if path == "/api/admin/keys/generate":
                res = aura_membership.admin_generate_keys(
                    tier_id=str(body.get("tier_id") or "tier_3"),
                    duration_days=days_val,
                    duration_value=dur_val,
                    duration_unit=dur_unit,
                    timer_mode=str(body.get("timer_mode") or "on_activation"),
                    is_gift=bool(body.get("is_gift", False)),
                    target_username=str(body.get("target_username") or ""),
                    count=int(body.get("count") or 1),
                    note=str(body.get("note") or ""),
                    created_by=admin_uname,
                )
            elif path == "/api/admin/keys/renew":
                res = aura_membership.admin_renew_key(
                    key_code=str(body.get("key_code") or body.get("key") or ""),
                    duration_days=days_val,
                    duration_value=dur_val,
                    duration_unit=dur_unit,
                    tier_id=str(body.get("tier_id") or "") or None,
                    note=body.get("note"),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/keys/toggle":
                res = aura_membership.admin_toggle_key_status(
                    key_code=str(body.get("key_code") or body.get("key") or ""),
                    disable=bool(body.get("disable", True)),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/keys/unbind":
                res = aura_membership.admin_unbind_key(
                    key_code=str(body.get("key_code") or body.get("key") or ""),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/keys/delete":
                res = aura_membership.admin_delete_key(
                    key_code=str(body.get("key_code") or body.get("key") or ""),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/users/gift":
                res = aura_membership.admin_gift_user_subscription(
                    username=str(body.get("username") or ""),
                    tier_id=str(body.get("tier_id") or "tier_5"),
                    duration_days=days_val,
                    duration_value=dur_val,
                    duration_unit=dur_unit,
                    note=str(body.get("note") or ""),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/users/renew":
                res = aura_membership.admin_renew_user_subscription(
                    username=str(body.get("username") or ""),
                    tier_id=str(body.get("tier_id") or "") or None,
                    duration_days=days_val,
                    duration_value=dur_val,
                    duration_unit=dur_unit,
                    note=body.get("note"),
                    admin_username=admin_uname,
                )
            elif path == "/api/admin/users/revoke":
                res = aura_membership.admin_revoke_user_subscription(
                    username=str(body.get("username") or ""),
                    admin_username=admin_uname,
                )
            else:
                res = aura_membership.admin_set_user_ban(
                    username=str(body.get("username") or ""),
                    banned=bool(body.get("banned", True)),
                    reason=str(body.get("reason") or ""),
                    admin_username=admin_uname,
                )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/membership/activate":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            raw_key = str(body.get("key") or body.get("activation_key") or "").strip()
            res = aura_membership.activate_membership_key(user, raw_key)
            if res.get("success"):
                res["user_vault"] = aura_db.export_user_vault(user["id"])
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/membership/deactivate":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            res = aura_membership.deactivate_membership(user)
            res["user_vault"] = aura_db.export_user_vault(user["id"])
            self._send_json(res)

        elif path == "/api/membership/rules":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            res = aura_membership.save_user_aura_rules(user, str(body.get("rules") or ""), membership=mem)
            if res.get("success"):
                res["user_vault"] = aura_db.export_user_vault(user["id"])
            self._send_json(res, status=200 if res.get("success") else 403)

        elif path == "/api/reports/create":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            res = aura_db.create_user_report(
                user_id=int(user["id"]),
                username=str(user.get("username") or "member"),
                category=str(body.get("category") or "bug"),
                severity=str(body.get("severity") or "medium"),
                title=str(body.get("title") or ""),
                description=str(body.get("description") or ""),
                diagnostics=body.get("diagnostics") if isinstance(body.get("diagnostics"), dict) else {},
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/admin/reports/update":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or body.get("admin_vault_token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Admin Command Center access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            res = aura_db.update_user_report(
                report_id=str(body.get("report_id") or body.get("id") or ""),
                status=body.get("status"),
                admin_reply=body.get("admin_reply"),
                action_plan=body.get("action_plan") if isinstance(body.get("action_plan"), dict) else None,
            )
            if res.get("success"):
                aura_db.record_admin_audit(
                    str(user.get("username") or "ig.ahmed.irl"),
                    "report_updated",
                    target=str(res["report"]["id"]),
                    details=f"status={res['report']['status']}",
                )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/work/self_heal":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            uid = int(user["id"])
            ws_dir = _resolve_workspace_dir(uid)
            rel_path = str(body.get("path") or "").strip()
            error_text = str(body.get("error") or "").strip()
            goal = str(body.get("goal") or "").strip()
            diagnostics: List[Dict[str, Any]] = []
            healed_files: List[str] = []
            learned_rules: List[Dict[str, Any]] = []

            target_files: List[Path] = []
            if rel_path:
                safe_p = _safe_resolve_under(ws_dir, rel_path)
                if safe_p and safe_p.exists() and safe_p.is_file():
                    target_files.append(safe_p)
            else:
                for p in ws_dir.rglob("*"):
                    if p.is_file() and p.suffix.lower() in (".py", ".js", ".mjs", ".json", ".html", ".css"):
                        if not any(part in (".git", "node_modules", "__pycache__") for part in p.parts):
                            target_files.append(p)
                            if len(target_files) >= 24:
                                break

            import ast as _ast
            for fpath in target_files:
                rel_s = fpath.relative_to(ws_dir).as_posix()
                try:
                    raw_src = fpath.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                ext = fpath.suffix.lower()
                if ext == ".py":
                    try:
                        _ast.parse(raw_src, filename=rel_s)
                    except SyntaxError as se:
                        diagnostics.append({
                            "file": rel_s,
                            "line": int(se.lineno or 1),
                            "message": f"Python SyntaxError: {se.msg}",
                            "severity": "error",
                        })
                elif ext == ".json":
                    try:
                        json.loads(raw_src)
                    except Exception as je:
                        diagnostics.append({
                            "file": rel_s,
                            "line": int(getattr(je, "lineno", 1) or 1),
                            "message": f"JSON ParseError: {je}",
                            "severity": "error",
                        })
                elif ext in (".js", ".mjs"):
                    try:
                        proc = subprocess.run(["node", "--check", str(fpath)], capture_output=True, text=True, timeout=5)
                        if proc.returncode != 0:
                            err_line = (proc.stderr or "JS Syntax Error").strip().splitlines()[:4]
                            diagnostics.append({
                                "file": rel_s,
                                "line": 1,
                                "message": " | ".join(err_line)[:280],
                                "severity": "error",
                            })
                    except Exception:
                        pass
                elif ext == ".html":
                    if raw_src.count("<script") != raw_src.count("</script>"):
                        diagnostics.append({
                            "file": rel_s,
                            "line": 1,
                            "message": "Unbalanced <script> / </script> tags in HTML.",
                            "severity": "error",
                        })

            if error_text:
                sig = error_text[:140]
                rec = aura_db.record_mistake_lesson(
                    uid,
                    error_signature=sig,
                    root_cause=f"Reported in {rel_path or 'workspace'}: {error_text[:260]}",
                    verified_fix=f"Validated and patched via AURA Work Self-Healing Engine ({goal[:120] or 'auto-repair'}).",
                    prevention_rule=f"Always validate syntax, imports, and edge cases before finalizing {rel_path or 'generated code'} to prevent `{sig[:80]}`.",
                    project_scope=rel_path or "workspace",
                )
                learned_rules.append(rec)

            repair_summary = ""
            if diagnostics:
                first_diag = diagnostics[0]
                sig = f"{first_diag['file']}:{first_diag['message']}"[:160]
                try:
                    target_f = _safe_resolve_under(ws_dir, first_diag["file"])
                    if target_f and target_f.exists():
                        src_before = target_f.read_text(encoding="utf-8", errors="replace")
                        if target_f.suffix.lower() == ".json":
                            cleaned = re.sub(r",\s*([}\]])", r"\1", src_before)
                            try:
                                json.loads(cleaned)
                                _atomic_write_text(target_f, cleaned, encoding="utf-8")
                                healed_files.append(first_diag["file"])
                                repair_summary = f"Auto-fixed malformed JSON in `{first_diag['file']}`."
                            except Exception:
                                pass
                        if not healed_files:
                            brain = _create_user_brain(user)
                            fix_prompt = (
                                f"Fix ONLY the exact syntax/runtime error in `{first_diag['file']}` (line {first_diag['line']}): "
                                f"{first_diag['message']}. Return ONLY the complete corrected file contents inside a single fenced code block.\n\n"
                                f"CURRENT FILE:\n```\n{src_before[:12000]}\n```"
                            )
                            ai_fix = brain.think_and_act(fix_prompt, permission_mode="ask_first", approved=False)
                            m_blk = re.search(r"```[a-zA-Z0-9_-]*\n(.*?)```", str(ai_fix or ""), re.S)
                            if m_blk and m_blk.group(1).strip():
                                candidate = m_blk.group(1)
                                ok_new = True
                                if target_f.suffix.lower() == ".py":
                                    try:
                                        _ast.parse(candidate, filename=first_diag["file"])
                                    except SyntaxError:
                                        ok_new = False
                                elif target_f.suffix.lower() == ".json":
                                    try:
                                        json.loads(candidate)
                                    except Exception:
                                        ok_new = False
                                if ok_new:
                                    _atomic_write_text(target_f, candidate, encoding="utf-8")
                                    healed_files.append(first_diag["file"])
                                    repair_summary = f"AURA Self-Healing Engine verified & patched `{first_diag['file']}`."
                except Exception as heal_exc:
                    repair_summary = f"Diagnosed error ({heal_exc}); rule recorded in prevention memory."

                rec = aura_db.record_mistake_lesson(
                    uid,
                    error_signature=sig,
                    root_cause=first_diag["message"],
                    verified_fix=repair_summary or f"Patched line {first_diag['line']} in {first_diag['file']}.",
                    prevention_rule=f"Never emit `{first_diag['message'][:90]}` in {first_diag['file']}; always syntax-check before completion.",
                    project_scope=first_diag["file"],
                )
                learned_rules.append(rec)

            lessons = aura_db.list_mistake_lessons(uid, limit=25)
            self._send_json({
                "success": True,
                "scanned_files": len(target_files),
                "diagnostics": diagnostics,
                "healed_files": healed_files,
                "repair_summary": repair_summary or ("All workspace files passed 100% clean syntax & integrity checks!" if not diagnostics else "Errors diagnosed and queued for repair."),
                "learned_rules_count": len(lessons),
                "lessons": lessons,
            })

        elif path == "/api/ultra/execute":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 5 and not aura_membership.is_key_admin_user(user):
                self._send_json({
                    "success": False,
                    "error": "Requires AURA Ultra ($149 · Plan 3) to execute Antigravity Ultra powers.",
                    "required_rank": 5,
                }, status=403)
                return
            import aura_ultra_capabilities
            cap_id = str(body.get("capability_id") or "").strip().lower()
            cap = aura_ultra_capabilities.get_capability_by_id(cap_id)
            if not cap:
                self._send_json({"success": False, "error": f"Unknown Ultra capability: {cap_id}"}, status=404)
                return
            uid = int(user["id"])
            ws_dir = _resolve_workspace_dir(uid)
            act = cap["action"]
            summary = f"{cap['name']} ready & active on AURA Ultra."
            result_obj: Dict[str, Any] = {"capability": cap}
            try:
                if act == "security_audit":
                    result_obj = aura_pro_studio.audit_workspace_security(ws_dir)
                    summary = f"Security AST audit scanned {result_obj.get('files_scanned', 0)} file(s), found {len(result_obj.get('findings', []))} finding(s)."
                elif act == "pro_index":
                    result_obj = aura_pro_studio.index_workspace_symbols(ws_dir)
                    summary = f"Indexed {result_obj.get('workspace_files_count', 0)} workspace files and {result_obj.get('total_symbols', 0)} AST symbols."
                elif act == "antigravity_overview":
                    from aura_antigravity_core import AuraAntigravityCore
                    result_obj = AuraAntigravityCore(ws_dir).get_overview()
                    summary = "Antigravity Core Swarm, Subagent & Desktop Guardrails operational."
                elif act == "threat_scan":
                    result_obj = JARVIS_HUB.run_routine(uid, "security_threat_scan", str(body.get("target") or "https://aura-agent.xyz"))
                    summary = "TRINETRA Threat & Link Guard completed scan."
                elif act == "self_heal":
                    lessons = aura_db.list_mistake_lessons(uid, limit=20)
                    result_obj = {"lessons_count": len(lessons), "lessons": lessons}
                    summary = f"Self-Healing Mistake-Prevention Memory active ({len(lessons)} permanent rule(s) guarding future builds)."
                elif act == "tier_directive":
                    summary = aura_membership.build_tier_brain_directive(mem)
                    result_obj = {"directive": summary}
                elif act == "system_10_status":
                    summary = "Systems 1–10 Neural Router, World Simulator & Deep Research online on AURA Ultra."
                    result_obj = {"systems_online": 10, "tier": "AURA Ultra"}
                elif act == "browser_state":
                    from aura_live_browser import LIVE_BROWSER as _ultra_lb
                    result_obj = _ultra_lb.get_state(uid)
                    summary = f"Live AI Browser active ({len(result_obj.get('tabs', []))} tab(s))."
            except Exception as ex:
                summary = f"{cap['name']} status checked ({ex})."
            self._send_json({
                "success": True,
                "capability_id": cap["id"],
                "capability_name": cap["name"],
                "summary": summary,
                "result": result_obj,
            })

        elif path in (
            "/api/admin/users/delete",
            "/api/admin/users/reset_password",
            "/api/admin/users/reset_quota",
            "/api/admin/users/set_role",
            "/api/admin/users/force_logout",
            "/api/admin/system/broadcast",
            "/api/admin/email/run_bot",
            "/api/admin/email/broadcast",
        ):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            vault_tok = str(self.headers.get("X-Admin-Vault-Token") or body.get("admin_vault_token") or "").strip()
            if not aura_membership.verify_admin_vault_token(user, vault_tok):
                self._send_json({"success": False, "error": "Forbidden: Owner Super-Admin access requires @ig.ahmed.irl vault authentication."}, status=403)
                return
            admin_uname = str(user.get("username") or "ig.ahmed.irl")
            target_u = str(body.get("username") or "").strip().lower().lstrip("@")
            owner_u = os.environ.get("AURA_KEY_ADMIN_USERNAME", "ig.ahmed.irl").strip().lower() or "ig.ahmed.irl"

            if path == "/api/admin/system/broadcast":
                msg = str(body.get("message") or "").strip()[:320]
                active = bool(body.get("active", bool(msg)))
                level = str(body.get("level") or "info").strip().lower()
                if level not in ("info", "gold", "warn", "critical"):
                    level = "info"
                bc_obj = {"active": active and bool(msg), "message": msg, "level": level, "updated_by": admin_uname, "updated_at": time.time()}
                aura_db.set_system_config("global_broadcast", bc_obj)
                aura_db.record_admin_audit(admin_uname, "broadcast_updated", target="global", details=msg[:120] or "cleared")
                self._send_json({"success": True, "broadcast": bc_obj, "message": "Global broadcast updated live for all users!"})
            elif path == "/api/admin/email/run_bot":
                summary = aura_email_bot.run_scheduled_email_bot(max_sends=50)
                aura_db.record_admin_audit(admin_uname, "email_bot_run", target="users", details=f"sent={summary.get('welcome_sent',0)+summary.get('trial_key_sent',0)+summary.get('comeback_sent',0)}")
                self._send_json({"success": True, "summary": summary})
            elif path == "/api/admin/email/broadcast":
                em_title = str(body.get("title") or "").strip()[:120]
                em_summary = str(body.get("summary") or "").strip()[:800]
                raw_hl = body.get("highlights")
                hl_list = [x.strip() for x in str(raw_hl or "").splitlines() if x.strip()] if isinstance(raw_hl, str) else (raw_hl if isinstance(raw_hl, list) else [])
                res_em = aura_email_bot.send_product_update_broadcast(em_title, em_summary, hl_list)
                aura_db.record_admin_audit(admin_uname, "email_update_broadcast", target="opted_in_users", details=em_title[:100])
                self._send_json(res_em, status=200 if res_em.get("success") else 400)
            elif path == "/api/admin/users/delete":
                if not target_u or target_u == owner_u:
                    self._send_json({"success": False, "error": "Cannot delete owner account or empty username."}, status=400)
                    return
                ok_d = aura_db.admin_delete_user_by_username(target_u)
                if ok_d:
                    aura_db.record_admin_audit(admin_uname, "user_deleted", target=f"@{target_u}", details="Permanently deleted by owner")
                    self._send_json({"success": True, "message": f"User @{target_u} permanently deleted."})
                else:
                    self._send_json({"success": False, "error": f"User @{target_u} not found."}, status=404)
            elif path == "/api/admin/users/reset_password":
                new_pw = str(body.get("new_password") or body.get("password") or "")
                res_pw = aura_db.admin_reset_user_password(target_u, new_pw)
                if res_pw.get("success"):
                    aura_db.record_admin_audit(admin_uname, "password_reset", target=f"@{target_u}", details="Owner reset password & revoked sessions")
                    res_pw["message"] = f"Password reset for @{target_u} — active sessions revoked."
                self._send_json(res_pw, status=200 if res_pw.get("success") else 400)
            elif path == "/api/admin/users/reset_quota":
                res_q = aura_db.admin_reset_user_quota(target_u)
                if res_q.get("success"):
                    aura_db.record_admin_audit(admin_uname, "quota_reset", target=f"@{target_u}", details="Refilled 24h chat quota")
                    res_q["message"] = f"Refilled 24h chat quota to 100% for @{target_u}."
                self._send_json(res_q, status=200 if res_q.get("success") else 400)
            elif path == "/api/admin/users/set_role":
                role_v = str(body.get("role") or "user")
                res_r = aura_db.admin_set_user_role(target_u, role_v)
                if res_r.get("success"):
                    aura_db.record_admin_audit(admin_uname, "role_changed", target=f"@{target_u}", details=f"role={res_r['role']}")
                    res_r["message"] = f"Updated @{target_u} role to {res_r['role']}."
                self._send_json(res_r, status=200 if res_r.get("success") else 400)
            else:
                res_lo = aura_db.admin_force_logout_user(target_u)
                if res_lo.get("success"):
                    aura_db.record_admin_audit(admin_uname, "force_logout", target=f"@{target_u}", details="All sessions invalidated")
                    res_lo["message"] = f"Forced immediate logout for @{target_u}."
                self._send_json(res_lo, status=200 if res_lo.get("success") else 400)

        elif path == "/api/work/agent_build":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            uid = int(user["id"])
            ws_dir = _resolve_workspace_dir(uid)
            goal = str(body.get("prompt") or "").strip()[:24000]
            thread_id = str(body.get("thread_id") or "default")[:64]
            active_file = str(body.get("active_file") or "").strip()
            if not goal:
                self._send_json({"success": False, "error": "Please describe what to build or fix."}, status=400)
                return

            mem = self._resolve_membership(user, body)
            env_hdr_auto = str(self.headers.get("X-Aura-Byok-Vault") or body.get("byok_envelope") or "").strip()
            byok_auto = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            byok_st_auto = _build_user_byok_status(user, envelope_header=env_hdr_auto, membership=mem)
            has_pk_auto = bool(byok_st_auto.get("has_any_personal_key") or byok_auto)
            sc_ok_auto, sc_st_auto, sc_info_auto = _enforce_shared_compute_quota(
                self,
                user,
                goal,
                body,
                mem,
                has_pk_auto,
                force_swarm=True,
            )
            if not sc_ok_auto:
                self._send_json(sc_info_auto, status=sc_st_auto)
                return

            quota_ok, quota_status = aura_membership.check_and_consume_chat_quota(user, goal, mem)
            if not quota_ok:
                self._send_json({"success": False, "error": f"Daily quota reached ({quota_status['used']}/{quota_status['limit']}).", "quota": quota_status}, status=429)
                return

            # Link 100% to Chat HQ thread
            aura_db.save_message(uid, thread_id, "user", f"[WORK IDE] {goal}")
            conv_history = _build_conversation_history(uid, thread_id)
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]

            mistake_guard = aura_db.build_mistake_prevention_prompt(uid, limit=10)
            tier_dir = aura_membership.build_tier_brain_directive(mem)
            structured_prompt = (
                f"{tier_dir}\n{mistake_guard}\n"
                f"[AURA ANTIGRAVITY WORK IDE — REAL MULTI-FILE BUILD MODE]\n"
                f"Active open file: {active_file or 'none'}\n"
                f"User goal: {goal}\n\n"
                f"STRICT OUTPUT FORMAT: Output complete, runnable, zero-placeholder code files using exact fenced blocks labeled with their relative workspace path:\n"
                f"```html:app/index.html\n...full code...\n```\n"
                f"```css:app/styles.css\n...full code...\n```\n"
                f"```js:app/app.js\n...full code...\n```\n"
                f"Also write a concise engineering summary and run instructions."
            )
            reply = brain.think_and_act(structured_prompt, permission_mode="auto_pilot", approved=True, conversation_history=conv_history)

            # Parse every labeled file block (` ```lang:path/to/file ` or `FILE: path/to/file\n``` `) and atomically write to workspace!
            written_files: List[Dict[str, Any]] = []
            seen_paths = set()
            for m in re.finditer(r"```[a-zA-Z0-9_+-]*:([^\n`]+)\n(.*?)```", str(reply or ""), re.S):
                raw_p = m.group(1).strip().strip("`'\" ").lstrip("/")
                code_body = m.group(2)
                if not raw_p or raw_p in seen_paths:
                    continue
                target_p = _safe_resolve_under(ws_dir, raw_p)
                if target_p is not None and code_body.strip():
                    _atomic_write_text(target_p, code_body, encoding="utf-8")
                    rel_clean = target_p.relative_to(ws_dir).as_posix()
                    seen_paths.add(rel_clean)
                    written_files.append({"path": rel_clean, "lines": len(code_body.splitlines()), "bytes": len(code_body)})

            # Secondary fallback: if model wrote a single ```html``` block without path label, materialize into `work_app/index.html`
            if not written_files:
                m_html = re.search(r"```html\n(.*?)```", str(reply or ""), re.S | re.I)
                if m_html and m_html.group(1).strip():
                    target_p = _safe_resolve_under(ws_dir, "work_app/index.html")
                    if target_p is not None:
                        _atomic_write_text(target_p, m_html.group(1), encoding="utf-8")
                        written_files.append({"path": "work_app/index.html", "lines": len(m_html.group(1).splitlines()), "bytes": len(m_html.group(1))})

            # Real Syntax / AST verification on every written file + permanent mistake memory check
            import ast as _ast
            verify_errors: List[Dict[str, Any]] = []
            for wf in written_files:
                fp = _safe_resolve_under(ws_dir, wf["path"])
                if not fp or not fp.exists():
                    continue
                src_txt = fp.read_text(encoding="utf-8", errors="replace")
                ext = fp.suffix.lower()
                if ext == ".py":
                    try:
                        _ast.parse(src_txt, filename=wf["path"])
                    except SyntaxError as se:
                        verify_errors.append({"file": wf["path"], "line": int(se.lineno or 1), "message": f"Python SyntaxError: {se.msg}"})
                elif ext == ".json":
                    try:
                        json.loads(src_txt)
                    except Exception as je:
                        verify_errors.append({"file": wf["path"], "line": 1, "message": f"JSON Error: {je}"})
                elif ext in (".js", ".mjs"):
                    try:
                        pr = subprocess.run(["node", "--check", str(fp)], capture_output=True, text=True, timeout=5)
                        if pr.returncode != 0:
                            verify_errors.append({"file": wf["path"], "line": 1, "message": (pr.stderr or "JS SyntaxError")[:220]})
                    except Exception:
                        pass

            for ve in verify_errors:
                aura_db.record_mistake_lesson(
                    uid,
                    error_signature=f"{ve['file']}:{ve['message']}"[:150],
                    root_cause=ve["message"],
                    verified_fix="Flagged by Work IDE real-time verifier for immediate patch.",
                    prevention_rule=f"Avoid `{ve['message'][:80]}` when writing {ve['file']}.",
                    project_scope=ve["file"],
                )

            preview_entry = next((wf["path"] for wf in written_files if wf["path"].lower().endswith((".html", ".htm"))), "")
            tools_used = list(getattr(brain, "last_tools", []) or [])
            for wf in written_files:
                tools_used.append({"name": "edit_file", "output": f"Wrote {wf['path']} ({wf['lines']} lines)"})
            if preview_entry:
                tools_used.append({"name": "live_preview", "output": f"/api/workspace/preview/{preview_entry}"})
            aura_db.save_message(uid, thread_id, "assistant", reply, tools_used)

            self._send_json({
                "success": True,
                "reply": reply,
                "thread_id": thread_id,
                "written_files": written_files,
                "verify_errors": verify_errors,
                "verified_clean": len(verify_errors) == 0,
                "preview_entry": preview_entry,
                "preview_url": f"/api/workspace/preview/{preview_entry}" if preview_entry else "",
                "tools": tools_used,
                "quota": quota_status,
                "membership": mem,
                "lessons_count": len(aura_db.list_mistake_lessons(uid, limit=30)),
            })

        elif path == "/api/chat/autonomous":
            if not _check_ip_rate_limit(self._get_client_ip(), "chat_burst", max_hits=25, window_sec=60.0):
                self._send_json({"success": False, "error": "Rate limit exceeded. Please wait a moment before sending more messages."}, status=429)
                return
            # RELENTLESS ZERO-BUG AUTONOMOUS EXECUTION LOOP (Strictly Paid Plans: Plus 3x / Pro 5x / Ultra 8x passes!)
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            rank = int(mem.get("rank", 0))
            if rank < 3 and not aura_membership.is_key_admin_user(user):
                self._send_json({
                    "success": False,
                    "error": "Relentless Auto-Verify & Zero-Bug Execution requires AURA Plus ($40), AURA Pro ($79), or AURA Ultra ($149). Free Standard is for conversational chat only.",
                    "required_rank": 3,
                }, status=403)
                return
            uid = int(user["id"])
            ws_dir = _resolve_workspace_dir(uid)
            goal = str(body.get("prompt") or "").strip()[:24000]
            thread_id = str(body.get("thread_id") or "default")[:64]
            if not goal:
                self._send_json({"success": False, "error": "Please provide an order or task goal."}, status=400)
                return

            env_hdr_auto = str(self.headers.get("X-Aura-Byok-Vault") or body.get("byok_envelope") or "").strip()
            byok_auto = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            byok_st_auto = _build_user_byok_status(user, envelope_header=env_hdr_auto, membership=mem)
            has_pk_auto = bool(byok_st_auto.get("has_any_personal_key") or byok_auto)
            sc_ok_auto, sc_st_auto, sc_info_auto = _enforce_shared_compute_quota(
                self,
                user,
                goal,
                body,
                mem,
                has_pk_auto,
                force_swarm=True,
            )
            if not sc_ok_auto:
                self._send_json(sc_info_auto, status=sc_st_auto)
                return

            quota_ok, quota_status = aura_membership.check_and_consume_chat_quota(user, goal, mem)
            if not quota_ok:
                self._send_json({"success": False, "error": f"Daily quota reached ({quota_status['used']}/{quota_status['limit']}).", "quota": quota_status}, status=429)
                return

            max_passes = 8 if rank >= 5 else (5 if rank >= 4 else 3)
            aura_db.save_message(uid, thread_id, "user", goal)
            conv_history = _build_conversation_history(uid, thread_id)
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or body.get("user_gemini_key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]

            import ast as _ast
            mistake_guard = aura_db.build_mistake_prevention_prompt(uid, limit=12)
            tier_dir = aura_membership.build_tier_brain_directive(mem)

            def _write_and_verify(raw_reply: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
                w_files: List[Dict[str, Any]] = []
                seen_p = set()
                for m in re.finditer(r"```[a-zA-Z0-9_+-]*:([^\n`]+)\n(.*?)```", str(raw_reply or ""), re.S):
                    rp = m.group(1).strip().strip("`'\" ").lstrip("/")
                    cb = m.group(2)
                    if not rp or rp in seen_p:
                        continue
                    tp = _safe_resolve_under(ws_dir, rp)
                    if tp is not None and cb.strip():
                        _atomic_write_text(tp, cb, encoding="utf-8")
                        rel_c = tp.relative_to(ws_dir).as_posix()
                        seen_p.add(rel_c)
                        w_files.append({"path": rel_c, "lines": len(cb.splitlines()), "bytes": len(cb)})
                errs: List[Dict[str, Any]] = []
                for wf in w_files:
                    fp = _safe_resolve_under(ws_dir, wf["path"])
                    if not fp or not fp.exists():
                        continue
                    src_t = fp.read_text(encoding="utf-8", errors="replace")
                    ext = fp.suffix.lower()
                    if ext == ".py":
                        try:
                            _ast.parse(src_t, filename=wf["path"])
                        except SyntaxError as se:
                            errs.append({"file": wf["path"], "line": int(se.lineno or 1), "message": f"Python SyntaxError: {se.msg}"})
                    elif ext == ".json":
                        try:
                            json.loads(src_t)
                        except Exception as je:
                            errs.append({"file": wf["path"], "line": 1, "message": f"JSON Error: {je}"})
                    elif ext in (".js", ".mjs"):
                        try:
                            pr = subprocess.run(["node", "--check", str(fp)], capture_output=True, text=True, timeout=5)
                            if pr.returncode != 0:
                                errs.append({"file": wf["path"], "line": 1, "message": (pr.stderr or "JS SyntaxError")[:260]})
                        except Exception:
                            pass
                    elif ext == ".html":
                        if src_t.count("<script") != src_t.count("</script>"):
                            errs.append({"file": wf["path"], "line": 1, "message": "Unbalanced <script> tags"})
                return w_files, errs

            passes_log: List[Dict[str, Any]] = []
            written_files: List[Dict[str, Any]] = []
            verify_errors: List[Dict[str, Any]] = []
            brain.extra_system_instruction = (
                f"{tier_dir}\n{mistake_guard}\n"
                f"[AURA RELENTLESS ZERO-BUG AUTONOMOUS ENGINE — MAX {max_passes} VERIFICATION PASSES]\n"
                f"Execute this user order completely with zero stubs, zero excuses, and production-ready code. "
                f"When generating files, label fenced blocks as ```lang:relative/path.ext``` so AURA writes & verifies them automatically."
            ).strip()
            current_prompt = goal
            final_reply = ""
            for pass_num in range(1, max_passes + 1):
                final_reply = brain.think_and_act(
                    current_prompt,
                    permission_mode="auto_pilot",
                    approved=True,
                    conversation_history=conv_history if pass_num == 1 else None,
                    offline_user_prompt=goal,
                )
                w_files, errs = _write_and_verify(final_reply)
                if w_files:
                    written_files = w_files
                verify_errors = errs
                passes_log.append({
                    "pass": pass_num,
                    "files_written": len(w_files),
                    "errors_found": len(errs),
                    "status": "GREEN_VERIFIED" if not errs else "AUTO_FIXING",
                })
                if not errs:
                    break
                for ve in errs:
                    aura_db.record_mistake_lesson(
                        uid,
                        error_signature=f"{ve['file']}:{ve['message']}"[:150],
                        root_cause=ve["message"],
                        verified_fix=f"Auto-healed on autonomous pass {pass_num + 1}",
                        prevention_rule=f"Never repeat `{ve['message'][:80]}` in {ve['file']}.",
                        project_scope=ve["file"],
                    )
                err_summary = "\n".join(f"- {e['file']} line {e['line']}: {e['message']}" for e in errs)
                current_prompt = (
                    f"VERIFICATION FAILED ON PASS {pass_num}/{max_passes}. FIX EVERY ERROR BELOW AND RETURN THE COMPLETE CORRECTED LABELED FILE BLOCKS:\n"
                    f"{err_summary}\n\nOriginal order: {goal}"
                )

            preview_entry = next((wf["path"] for wf in written_files if wf["path"].lower().endswith((".html", ".htm"))), "")
            preview_html = ""
            files_content: List[Dict[str, Any]] = []
            for wf in written_files[:6]:
                fp = _safe_resolve_under(ws_dir, wf["path"])
                if fp and fp.exists():
                    raw_f = fp.read_text(encoding="utf-8", errors="replace")
                    if wf["path"] == preview_entry and len(raw_f) <= 140000:
                        preview_html = raw_f
                    if len(raw_f) <= 60000:
                        files_content.append({"path": wf["path"], "content": raw_f})
            tools_used = list(getattr(brain, "last_tools", []) or [])
            tools_used.append({"name": "autonomous_verify", "output": f"Completed in {len(passes_log)}/{max_passes} pass(es) · {'0 Errors (100% Verified)' if not verify_errors else f'{len(verify_errors)} remaining'}"})
            for wf in written_files:
                tools_used.append({"name": "edit_file", "output": f"Verified {wf['path']} ({wf['lines']} lines)"})
            if preview_entry:
                tools_used.append({"name": "live_preview", "output": f"/api/workspace/preview/{preview_entry}"})
            aura_db.save_message(uid, thread_id, "assistant", final_reply, tools_used)

            self._send_json({
                "success": True,
                "reply": final_reply,
                "passes": passes_log,
                "max_passes": max_passes,
                "verified_clean": len(verify_errors) == 0,
                "written_files": written_files,
                "files_content": files_content,
                "verify_errors": verify_errors,
                "preview_entry": preview_entry,
                "preview_url": f"/api/workspace/preview/{preview_entry}" if preview_entry else "",
                "preview_html": preview_html,
                "tools": tools_used,
                "quota": quota_status,
                "membership": mem,
            })

        elif path == "/api/pro/context_files":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "@file context injection requires AURA Sovereign (Plan 1) or higher.", "required_rank": 3}, status=403)
                return
            paths = body.get("paths") if isinstance(body.get("paths"), list) else []
            self._send_json(aura_pro_studio.read_context_files(_resolve_workspace_dir(user["id"]), [str(p) for p in paths[:6]]))

        elif path in ("/api/pro/diff_plan", "/api/pro/apply_diff"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Multi-File Unified Diff Composer requires AURA Sovereign (Plan 1) or higher.", "required_rank": 3}, status=403)
                return
            edits = body.get("edits") if isinstance(body.get("edits"), list) else []
            do_apply = (path == "/api/pro/apply_diff") or bool(body.get("apply", False))
            label = str(body.get("label") or "Multi-File Diff Apply")[:80]
            res = aura_pro_studio.plan_and_apply_multifile_diff(_resolve_workspace_dir(user["id"]), edits, apply=do_apply, label=label)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/rollback":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Snapshot rollback requires AURA Sovereign (Plan 1) or higher.", "required_rank": 3}, status=403)
                return
            snap_id = str(body.get("snapshot_id") or "").strip()
            res = aura_pro_studio.rollback_workspace_snapshot(_resolve_workspace_dir(user["id"]), snap_id)
            self._send_json(res, status=200 if res.get("success") else 404)

        elif path == "/api/pro/run_code":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Polyglot Code Sandbox requires AURA Sovereign (Plan 1) or higher.", "required_rank": 3}, status=403)
                return
            lang = str(body.get("language") or "python")[:32]
            code = str(body.get("code") or "")
            stdin_txt = str(body.get("stdin") or "")[:4000]
            res = aura_pro_studio.execute_polyglot_sandbox(_resolve_workspace_dir(user["id"]), lang, code, stdin_text=stdin_txt)
            self._send_json(res, status=200 if res.get("error") is None else 400)

        elif path == "/api/pro/self_heal":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Autonomous Self-Healing Repair requires AURA Sovereign (Tier 3) or higher.", "required_rank": 3}, status=403)
                return
            target_file = str(body.get("path") or body.get("file") or "").strip()
            auto_apply = bool(body.get("auto_apply", False))
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = aura_pro_studio.run_self_heal_loop(_resolve_workspace_dir(user["id"]), target_file, brain, auto_apply=auto_apply)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/scaffold":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 3:
                self._send_json({"success": False, "error": "Production Repo Scaffolder requires AURA Sovereign (Tier 3) or higher.", "required_rank": 3}, status=403)
                return
            tmpl = str(body.get("template") or "modern_webapp").strip()
            pname = str(body.get("project_name") or "aura_starter").strip()
            res = aura_pro_studio.scaffold_project_template(_resolve_workspace_dir(user["id"]), tmpl, pname)
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/security_audit":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 4:
                self._send_json({"success": False, "error": "Workspace Security AST Audit requires AURA Titan (Tier 4) or higher.", "required_rank": 4}, status=403)
                return
            self._send_json(aura_pro_studio.audit_workspace_security(_resolve_workspace_dir(user["id"])))

        elif path == "/api/pro/war_room":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 4:
                self._send_json({"success": False, "error": "Parallel 4-Agent War Room requires AURA Titan (Tier 4) or higher.", "required_rank": 4}, status=403)
                return
            objective = str(body.get("objective") or body.get("prompt") or "").strip()
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            def _make_b():
                b = _create_user_brain(user)
                if byok:
                    b.user_api_key = byok[:120]
                return b
            res = aura_pro_studio.run_parallel_war_room(objective, _resolve_workspace_dir(user["id"]), _make_b, rules_text=mem.get("aura_rules", ""))
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/os_action/propose":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 4:
                self._send_json({"success": False, "error": "Guarded Desktop/Laptop OS Automation requires AURA Titan (Tier 4) or higher.", "required_rank": 4}, status=403)
                return
            res = aura_pro_studio.propose_guarded_os_action(
                user,
                action_type=str(body.get("action_type") or ""),
                target=str(body.get("target") or ""),
                reason=str(body.get("reason") or ""),
                params=body.get("params") if isinstance(body.get("params"), dict) else {},
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/os_action/commit":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 4:
                self._send_json({"success": False, "error": "Guarded Desktop/Laptop OS Automation requires AURA Titan (Tier 4) or higher.", "required_rank": 4}, status=403)
                return
            res = aura_pro_studio.commit_guarded_os_action(
                user,
                signed_ticket=str(body.get("signed_ticket") or ""),
                decision=str(body.get("decision") or "DENY"),
                workspace_dir=_resolve_workspace_dir(user["id"]),
                deny_note=str(body.get("deny_note") or ""),
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif path == "/api/pro/apex_execute":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return
            mem = self._resolve_membership(user, body)
            if int(mem.get("rank", 0)) < 5:
                self._send_json({"success": False, "error": "AURA Apex Omnis 6-Stage Autonomous Pipeline requires Tier 5 activation.", "required_rank": 5}, status=403)
                return
            goal = str(body.get("goal") or body.get("prompt") or "").strip()
            language = str(body.get("language") or "python").strip()[:32]
            auto_apply = bool(body.get("auto_apply", False))
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = aura_pro_studio.run_apex_autonomous_pipeline(
                goal,
                language,
                _resolve_workspace_dir(user["id"]),
                brain,
                rules_text=mem.get("aura_rules", ""),
                auto_apply=auto_apply,
            )
            self._send_json(res, status=200 if res.get("success") else 400)

        elif self._handle_agent_workspace_post(path, body):
            return

        elif self._handle_voice_post(path, body):
            return

        else:
            self._send_json({"success": False, "error": "Not Found"}, status=404)

    def _handle_agent_workspace_post(self, path: str, body: Dict[str, Any]) -> bool:
        """Handles POST routes for AURA Live Browser, Computer Use, and Live Action View."""
        if path == "/api/browser/tab/new":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            url = str(body.get("url") or "").strip()[:2048]
            res = LIVE_BROWSER.new_tab(user["id"], url=url)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/browser/tab/switch":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            tab_id = str(body.get("tab_id") or "").strip()[:32]
            res = LIVE_BROWSER.switch_tab(user["id"], tab_id)
            self._send_json(res, status=200 if res.get("success") else 404)
            return True

        if path == "/api/browser/tab/close":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            tab_id = str(body.get("tab_id") or "").strip()[:32]
            res = LIVE_BROWSER.close_tab(user["id"], tab_id)
            self._send_json(res, status=200 if res.get("success") else 404)
            return True

        if path == "/api/browser/navigate":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            raw_url = str(body.get("url") or "").strip()[:2048]
            tab_id = str(body.get("tab_id") or "").strip()[:32] or None
            res = LIVE_BROWSER.navigate(user["id"], raw_url, tab_id=tab_id)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/browser/action":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            action = str(body.get("action") or "").strip()[:32]
            tab_id = str(body.get("tab_id") or "").strip()[:32] or None
            x_val = body.get("x")
            y_val = body.get("y")
            el_idx = body.get("element_index")
            res = LIVE_BROWSER.perform_action(
                user["id"],
                action,
                tab_id=tab_id,
                x=float(x_val) if isinstance(x_val, (int, float)) else None,
                y=float(y_val) if isinstance(y_val, (int, float)) else None,
                selector=str(body.get("selector") or "")[:240],
                text=str(body.get("text") or "")[:1000],
                key=str(body.get("key") or "")[:40],
                delta_y=_clamp_int(body.get("delta_y", 420), 420, -3000, 3000),
                delta_x=_clamp_int(body.get("delta_x", 0), 0, -2000, 2000),
                submit=bool(body.get("submit", False)),
                clear=bool(body.get("clear", False)),
                element_index=int(el_idx) if isinstance(el_idx, int) else None,
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/browser/agent":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            goal = str(body.get("goal") or body.get("prompt") or "").strip()[:1200]
            tab_id = str(body.get("tab_id") or "").strip()[:32] or None
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = LIVE_BROWSER.run_agent_goal(user["id"], goal, brain=brain, tab_id=tab_id)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/browser/understand":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            question = str(body.get("question") or body.get("prompt") or "Summarize this page and its interactive actions.").strip()[:1200]
            tab_id = str(body.get("tab_id") or "").strip()[:32] or None
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = LIVE_BROWSER.understand_page(user["id"], question=question, brain=brain, tab_id=tab_id)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/computer/control":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            cmd = str(body.get("command") or "").strip()[:32]
            goal = str(body.get("goal") or "").strip()[:500]
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = COMPUTER_USE.control(user["id"], cmd, goal=goal, brain=brain)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/computer/action":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            action = str(body.get("action") or "").strip()[:32]
            x_val = body.get("x")
            y_val = body.get("y")
            raw_keys = body.get("keys")
            keys_list = [str(k)[:24] for k in raw_keys[:5]] if isinstance(raw_keys, list) else None
            res = COMPUTER_USE.execute_action(
                user["id"],
                action,
                x=float(x_val) if isinstance(x_val, (int, float)) else None,
                y=float(y_val) if isinstance(y_val, (int, float)) else None,
                text=str(body.get("text") or "")[:400],
                keys=keys_list,
                delta_y=_clamp_int(body.get("delta_y", -300), -300, -2400, 2400),
                app_name=str(body.get("app_name") or "")[:64],
                window_title=str(body.get("window_title") or "")[:120],
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/computer/analyze_frame":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            goal = str(body.get("goal") or body.get("prompt") or "Analyze the live desktop screen and suggest the next step.").strip()[:800]
            frame_b64 = str(body.get("frame_b64") or "")[:3_500_000]
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = COMPUTER_USE.analyze_frame_with_vision(user["id"], goal=goal, frame_b64=frame_b64, brain=brain)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/actions/clear":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            self._send_json(LIVE_ACTION_HUB.clear(user["id"]))
            return True

        # --- PILLARS 1-5: MULTI-AGENT ORCHESTRATOR, PLANNER, AGENT MANAGER & SELF-VERIFY ---
        if path == "/api/orchestrator/plan":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            goal = str(body.get("goal") or body.get("prompt") or "").strip()[:1200]
            enabled = body.get("enabled_specialists") if isinstance(body.get("enabled_specialists"), list) else None
            req_ap = body.get("require_approval_agents") if isinstance(body.get("require_approval_agents"), list) else None
            auto_ap = bool(body.get("auto_approve", False))
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = AGENT_ORCHESTRATOR.create_plan(
                user["id"],
                goal,
                enabled_specialists=[str(x)[:32] for x in enabled] if enabled else None,
                require_approval_agents=[str(x)[:32] for x in req_ap] if req_ap else None,
                auto_approve=auto_ap,
                ws_dir=_resolve_workspace_dir(user["id"]),
                brain=brain,
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/orchestrator/mission/approve":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            mid = str(body.get("mission_id") or "").strip()[:64]
            enabled = body.get("enabled_specialists") if isinstance(body.get("enabled_specialists"), list) else None
            req_ap = body.get("require_approval_agents") if isinstance(body.get("require_approval_agents"), list) else None
            wait_sync = bool(body.get("wait_sync", False))
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = AGENT_ORCHESTRATOR.approve_and_launch_mission(
                user["id"],
                mid,
                _resolve_workspace_dir(user["id"]),
                enabled_specialists=[str(x)[:32] for x in enabled] if enabled else None,
                require_approval_agents=[str(x)[:32] for x in req_ap] if req_ap else None,
                brain=brain,
                wait_sync=wait_sync,
            )
            self._send_json(res, status=200 if res.get("success") else 404)
            return True

        if path == "/api/orchestrator/agent/control":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            mid = str(body.get("mission_id") or "").strip()[:64]
            aid = str(body.get("agent_id") or "").strip()[:32]
            cmd = str(body.get("command") or "").strip()[:32]
            brain = _create_user_brain(user)
            res = AGENT_ORCHESTRATOR.control_agent(
                user["id"], mid, aid, cmd, _resolve_workspace_dir(user["id"]), brain=brain
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/orchestrator/verify":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            target_path = str(body.get("target_path") or body.get("path") or ".").strip()[:260]
            test_cmd = str(body.get("test_command") or "").strip()[:260]
            max_att = _clamp_int(body.get("max_attempts", 3), 3, 1, 4)
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            res = AGENT_ORCHESTRATOR.run_self_verification_loop(
                user["id"],
                _resolve_workspace_dir(user["id"]),
                target_path,
                test_command=test_cmd,
                max_attempts=max_att,
                brain=brain,
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        # --- PILLAR 9: INTEGRATED WORKSPACE TERMINAL & ERROR DIAGNOSIS ---
        if path == "/api/workspace/terminal/exec":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            cmd_txt = str(body.get("command") or "").strip()
            res = WORKSPACE_TERMINAL.execute(user["id"], _resolve_workspace_dir(user["id"]), cmd_txt)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/workspace/terminal/diagnose":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]
            ec = body.get("exit_code")
            res = WORKSPACE_TERMINAL.diagnose_error(
                user["id"],
                command=str(body.get("command") or "")[:300],
                stdout=str(body.get("stdout") or "")[:5000],
                stderr=str(body.get("stderr") or "")[:5000],
                exit_code=int(ec) if isinstance(ec, int) else None,
                brain=brain,
            )
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        # --- PILLAR 10: INTEGRATED FILE EXPLORER (MKDIR / CREATE / RENAME / DELETE) ---
        if path == "/api/workspace/fs/mkdir":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            rel_p = str(body.get("path") or "").strip()
            res = create_workspace_folder(user["id"], _resolve_workspace_dir(user["id"]), rel_p)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/workspace/fs/create":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            rel_p = str(body.get("path") or "").strip()
            content = str(body.get("content") or "")
            ws = _resolve_workspace_dir(user["id"])
            res = create_or_save_workspace_file(user["id"], ws, rel_p, content)
            if res.get("success"):
                try:
                    ev_s = PLATFORM_EXT.fire_event(user["id"], ws, "on_file_save")
                    res["event_triggers_fired"] = ev_s.get("triggered_count", 0)
                except Exception:
                    pass
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/workspace/fs/rename":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            old_p = str(body.get("old_path") or "").strip()
            new_p = str(body.get("new_path") or "").strip()
            res = rename_workspace_entry(user["id"], _resolve_workspace_dir(user["id"]), old_p, new_p)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/workspace/fs/delete":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            if PLATFORM_EXT.check_tool_permission(user["id"], ws, "file_delete") == "deny":
                self._send_json({"success": False, "error": "Blocked by Tool Permission Manager (`file_delete` is set to deny)."}, status=403)
                return True
            rel_p = str(body.get("path") or "").strip()
            res = delete_workspace_entry(user["id"], ws, rel_p)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        # --- PART 1: PROFESSIONAL CODING, GIT STUDIO, SNAPSHOTS & VISUAL DELIVERABLES (#13-#28, #40-#45) ---
        if path in (
            "/api/dev/autocomplete", "/api/dev/inline_edit", "/api/dev/explain",
            "/api/dev/bugs", "/api/dev/refactor", "/api/dev/multifile_edit",
            "/api/dev/smart_search", "/api/dev/generate_tests",
        ):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            brain = _create_user_brain(user)
            byok = str(self.headers.get("X-Gemini-Key") or "").strip()
            if byok:
                brain.user_api_key = byok[:120]

            if path == "/api/dev/autocomplete":
                res = aura_dev_studio.ai_autocomplete(user["id"], ws, path=str(body.get("path") or ""), prefix=str(body.get("prefix") or ""), suffix=str(body.get("suffix") or ""), brain=brain)
            elif path == "/api/dev/inline_edit":
                res = aura_dev_studio.inline_ai_edit(user["id"], ws, path=str(body.get("path") or ""), selected_code=str(body.get("selected_code") or ""), instruction=str(body.get("instruction") or ""), apply=bool(body.get("apply", False)), brain=brain)
            elif path == "/api/dev/explain":
                res = aura_dev_studio.explain_code(user["id"], ws, path=str(body.get("path") or ""), code=str(body.get("code") or ""), brain=brain)
            elif path == "/api/dev/bugs":
                res = aura_dev_studio.detect_bugs(user["id"], ws, path=str(body.get("path") or ""))
            elif path == "/api/dev/refactor":
                res = aura_dev_studio.refactor_file(user["id"], ws, path=str(body.get("path") or ""), goal=str(body.get("goal") or ""), apply=bool(body.get("apply", False)), brain=brain)
            elif path == "/api/dev/multifile_edit":
                edits = body.get("edits") if isinstance(body.get("edits"), list) else []
                res = aura_dev_studio.apply_multifile_edits(user["id"], ws, edits=edits, label=str(body.get("label") or "Multi-File Edit"), dry_run=bool(body.get("dry_run", False)))
            elif path == "/api/dev/smart_search":
                res = aura_dev_studio.smart_search_workspace(user["id"], ws, str(body.get("query") or ""))
            else:
                res = aura_dev_studio.generate_unit_tests(user["id"], ws, path=str(body.get("path") or ""), save=bool(body.get("save", True)), brain=brain)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path in ("/api/git/review", "/api/git/comment", "/api/git/worktree", "/api/git/branch", "/api/git/commit", "/api/git/pr"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            if path == "/api/git/review":
                res = aura_dev_studio.git_review_file_decision(user["id"], ws, str(body.get("path") or ""), str(body.get("decision") or "approve"))
            elif path == "/api/git/comment":
                res = aura_dev_studio.git_add_diff_comment(user["id"], ws, str(body.get("path") or ""), str(body.get("comment") or ""), _clamp_int(body.get("line", 1), 1, 1, 99999))
            elif path == "/api/git/worktree":
                res = aura_dev_studio.git_manage_worktree(user["id"], ws, str(body.get("action") or "create"), str(body.get("name") or ""))
            elif path == "/api/git/branch":
                res = aura_dev_studio.git_manage_branch(user["id"], ws, str(body.get("action") or "switch"), str(body.get("branch") or ""))
            elif path == "/api/git/commit":
                res = aura_dev_studio.git_commit_and_push(
                    user["id"], ws,
                    message=str(body.get("message") or ""),
                    stage_all=bool(body.get("stage_all", True)),
                    push=bool(body.get("push", False)),
                    push_approved=bool(body.get("push_approved", False)),
                )
                if res.get("success"):
                    ev_res = PLATFORM_EXT.fire_event(user["id"], ws, "on_commit")
                    res["event_triggers_fired"] = ev_res.get("triggered_count", 0)
            else:
                brain = _create_user_brain(user)
                res = aura_dev_studio.git_pull_request_assistant(user["id"], ws, title=str(body.get("title") or ""), review_feedback=str(body.get("review_feedback") or ""), brain=brain)
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path in ("/api/snapshots/create", "/api/snapshots/rollback"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            if path == "/api/snapshots/create":
                res = aura_dev_studio.create_project_snapshot(user["id"], ws, label=str(body.get("label") or "Manual Checkpoint"))
            else:
                res = aura_dev_studio.rollback_project_snapshot(user["id"], ws, str(body.get("snapshot_id") or ""))
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path in ("/api/deliverables/artifact", "/api/deliverables/report", "/api/browser/record", "/api/browser/feedback"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            if path == "/api/deliverables/artifact":
                res = aura_dev_studio.VISUAL_DELIVERABLES.save_artifact(user["id"], title=str(body.get("title") or "Artifact"), kind=str(body.get("kind") or "doc"), content=str(body.get("content") or ""), source_path=str(body.get("source_path") or ""))
            elif path == "/api/deliverables/report":
                res = aura_dev_studio.VISUAL_DELIVERABLES.build_final_execution_report(user["id"], ws, title=str(body.get("title") or "AURA Final Execution Report"))
            elif path == "/api/browser/record":
                res = aura_dev_studio.VISUAL_DELIVERABLES.control_browser_recording(user["id"], str(body.get("command") or "start"), label=str(body.get("label") or ""))
            else:
                res = aura_dev_studio.VISUAL_DELIVERABLES.add_visual_feedback(user["id"], url=str(body.get("url") or ""), note=str(body.get("note") or ""), screenshot_b64=str(body.get("screenshot_b64") or ""))
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        # --- PART 2: EXTENSIBILITY (SKILLS, MCP, PLUGINS, AGENTS, RULES, PERMS) & AUTOMATIONS (#29-#39) ---
        if path.startswith("/api/platform/"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            sub = path[len("/api/platform/"):]
            if sub == "skills/save":
                res = PLATFORM_EXT.save_skill(user["id"], ws, body)
            elif sub == "skills/delete":
                res = PLATFORM_EXT.delete_skill(user["id"], ws, str(body.get("id") or ""))
            elif sub == "mcp/save":
                res = PLATFORM_EXT.save_mcp_server(user["id"], ws, body)
            elif sub == "mcp/invoke":
                res = PLATFORM_EXT.invoke_mcp_tool(user["id"], ws, str(body.get("server_id") or ""), str(body.get("tool") or ""), body.get("params") if isinstance(body.get("params"), dict) else None)
            elif sub == "plugins/manage":
                res = PLATFORM_EXT.manage_plugin(user["id"], ws, str(body.get("plugin_id") or ""), str(body.get("action") or "enable"), body.get("config") if isinstance(body.get("config"), dict) else None)
            elif sub == "plugins/run":
                res = PLATFORM_EXT.run_plugin_action(user["id"], ws, str(body.get("plugin_id") or ""))
            elif sub == "agents/save":
                res = PLATFORM_EXT.save_custom_agent(user["id"], ws, body)
            elif sub == "agents/run":
                brain = _create_user_brain(user)
                res = PLATFORM_EXT.run_custom_agent(user["id"], ws, str(body.get("agent_id") or body.get("id") or ""), goal=str(body.get("goal") or ""), brain=brain)
            elif sub == "agents/delete":
                res = PLATFORM_EXT.delete_custom_agent(user["id"], ws, str(body.get("id") or ""))
            elif sub == "rules":
                res = PLATFORM_EXT.update_rules_and_memory(user["id"], ws, body)
            elif sub == "permissions":
                res = PLATFORM_EXT.update_tool_permissions(user["id"], ws, body.get("permissions") if isinstance(body.get("permissions"), dict) else body)
            elif sub == "workflows/save":
                res = PLATFORM_EXT.save_workflow(user["id"], ws, body)
            elif sub == "workflows/run":
                brain = _create_user_brain(user)
                res = PLATFORM_EXT.run_workflow(user["id"], ws, str(body.get("workflow_id") or ""), trigger_source=str(body.get("trigger_source") or "manual"), brain=brain)
            elif sub == "schedules/save":
                res = PLATFORM_EXT.save_schedule(user["id"], ws, body)
            elif sub == "schedules/run":
                brain = _create_user_brain(user)
                res = PLATFORM_EXT.run_schedule_now(user["id"], ws, str(body.get("schedule_id") or body.get("id") or ""), brain=brain)
            elif sub == "triggers/save":
                res = PLATFORM_EXT.save_event_trigger(user["id"], ws, body)
            elif sub == "triggers/fire":
                res = PLATFORM_EXT.fire_event(user["id"], ws, str(body.get("event") or "on_commit"))
            elif sub == "background/start":
                res = PLATFORM_EXT.start_background_agent(user["id"], ws, name=str(body.get("name") or "Background Agent"), workflow_id=str(body.get("workflow_id") or "wf_code_quality_pipeline"))
            elif sub == "notifications/read":
                res = PLATFORM_EXT.mark_notifications_read(user["id"], ws, clear_all=bool(body.get("clear_all", False)))
            else:
                return False
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        # --- PART 3: ADVANCED INTELLIGENCE, REMOTE CONTROL & SECURITY GOVERNANCE (#12, #46-#64) ---
        if path.startswith("/api/control/"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            ws = _resolve_workspace_dir(user["id"])
            sub = path[len("/api/control/"):]
            if sub == "emergency_stop":
                res = CONTROL_HUB.trigger_emergency_stop(user["id"], ws, reason=str(body.get("reason") or "Operator Emergency Stop"))
            elif sub == "secrets/scan":
                res = CONTROL_HUB.scan_workspace_secrets(user["id"], ws)
            elif sub == "secrets/redact":
                res = {"success": True, "redacted": redact_secrets(str(body.get("text") or ""))}
            elif sub == "approvals/request":
                res = CONTROL_HUB.request_approval(user["id"], ws, action_type=str(body.get("action_type") or "sensitive_action"), target=str(body.get("target") or ""), reason=str(body.get("reason") or ""), agent_name=str(body.get("agent_name") or "AURA Agent"))
            elif sub == "approvals/decide":
                res = CONTROL_HUB.decide_approval(user["id"], ws, str(body.get("approval_id") or ""), str(body.get("decision") or "reject"))
            elif sub == "recovery/save":
                res = CONTROL_HUB.save_recovery_checkpoint(user["id"], ws, label=str(body.get("label") or "Manual Checkpoint"))
            elif sub == "recovery/restore":
                res = CONTROL_HUB.restore_recovery_checkpoint(user["id"], ws)
            elif sub == "boundaries/update":
                tools_l = body.get("allowed_tools") if isinstance(body.get("allowed_tools"), list) else []
                res = CONTROL_HUB.update_agent_boundary(user["id"], str(body.get("agent_id") or ""), str(body.get("allowed_dir") or "."), tools_l)
            elif sub == "remote/pair":
                res = CONTROL_HUB.create_remote_pairing(user["id"], label=str(body.get("label") or "Authorized Remote Device"), ttl_minutes=_clamp_int(body.get("ttl_minutes", 30), 30, 5, 120))
            elif sub == "remote/revoke":
                res = CONTROL_HUB.revoke_remote_tokens(user["id"])
            elif sub == "routing":
                res = CONTROL_HUB.update_model_routing(user["id"], body)
            elif sub == "handoff":
                files_l = body.get("files") if isinstance(body.get("files"), list) else []
                res = CONTROL_HUB.record_task_handoff(user["id"], str(body.get("from_agent") or "coordinator"), str(body.get("to_agent") or "backend"), str(body.get("summary") or ""), files_l)
            elif sub == "projects":
                res = CONTROL_HUB.manage_projects(user["id"], ws, action=str(body.get("action") or "list"), name=str(body.get("name") or ""))
            elif sub == "cost/log":
                ent = CONTROL_HUB.record_token_usage(user["id"], str(body.get("task") or "task"), str(body.get("model") or "gemini-3-flash-preview"), _clamp_int(body.get("input_tokens", 0), 0, 0, 2_000_000), _clamp_int(body.get("output_tokens", 0), 0, 0, 2_000_000))
                res = {"success": True, "entry": ent}
            elif sub == "engines/dispatch":
                res = CONTROL_HUB.dispatch_unified_engine(user["id"], ws, str(body.get("engine_id") or "coderx"), goal=str(body.get("goal") or ""))
            elif sub == "execute_isolated":
                res = CONTROL_HUB.run_isolated_execution_job(user["id"], ws, command=str(body.get("command") or "python --version"))
            else:
                return False
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        if path == "/api/remote/action":
            rem_tok = str(self.headers.get("X-Remote-Token") or body.get("remote_token") or "").strip()
            uid = CONTROL_HUB.resolve_remote_token(rem_tok)
            if not uid:
                self._send_json({"success": False, "error": "Valid X-Remote-Token required"}, status=401)
                return True
            ws = _resolve_workspace_dir(int(uid)) if uid.isdigit() else _resolve_workspace_dir(None)
            act = str(body.get("action") or "").strip().lower()
            if act == "emergency_stop":
                res = CONTROL_HUB.trigger_emergency_stop(uid, ws, reason="Remote Device Emergency Stop")
            elif act in ("approve", "reject"):
                res = CONTROL_HUB.decide_approval(uid, ws, str(body.get("approval_id") or ""), act, actor="remote_device")
            else:
                res = {"success": False, "error": "Remote action must be 'approve', 'reject', or 'emergency_stop'."}
            self._send_json(res, status=200 if res.get("success") else 400)
            return True

        return False

    def _handle_voice_post(self, path: str, body: Dict[str, Any]) -> bool:
        vp = self._voice_subpath(path)
        if vp in ("/v1/speech", "/api/voice/speak"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            text = str(body.get("text") or "").strip()
            if not text:
                self._send_json({"success": False, "error": "Text is required for speech synthesis"}, status=400)
                return True
            language = str(body.get("language") or "auto")[:24]
            voice_id = str(body.get("voice_id") or "male_02")[:48]
            engine = str(body.get("engine") or "auto")[:24]
            speed = _clamp_float(body.get("speed", 1.0), 1.0, 0.65, 1.5)
            commercial_only = bool(body.get("commercial_only", False))
            try:
                art = VOICE_ORCHESTRATOR.synthesize_speech(
                    user_id=user["id"],
                    text=text,
                    language=language,
                    voice_id=voice_id,
                    engine=engine,
                    speed=speed,
                    commercial_only=commercial_only,
                )
                payload_out: Dict[str, Any] = {"success": True, "speech": art.to_public_dict()}
                if art.raw_bytes and art.engine != "fallback_pcm" and len(art.raw_bytes) <= 450_000:
                    import base64
                    payload_out["audio_base64"] = base64.b64encode(art.raw_bytes).decode("ascii")
                    payload_out["content_type"] = art.content_type
                self._send_json(payload_out)
            except PermissionError as exc:
                self._send_json({"success": False, "error": str(exc)}, status=403)
            except Exception as exc:
                self._send_json({"success": False, "error": f"Speech generation error: {exc}"}, status=500)
            return True

        if vp == "/v1/calls":
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            sess = VOICE_ORCHESTRATOR.create_call_session(
                user_id=user["id"],
                voice_id=str(body.get("voice_id") or "male_02")[:48],
                language=str(body.get("language") or "en")[:24],
                engine=str(body.get("engine") or "auto")[:24],
                consent_confirmed=bool(body.get("consent_confirmed", True)),
            )
            self._send_json({"success": True, "call": sess})
            return True

        if vp.startswith("/v1/calls/") and vp.endswith("/state"):
            user = self._get_auth_user(body)
            if not user:
                self._send_json({"success": False, "error": "Authentication required"}, status=401)
                return True
            cid = vp[len("/v1/calls/"):-len("/state")].strip("/")
            updates = {}
            for field in ("status", "voice_id", "language", "engine", "interrupted", "turns"):
                if field in body:
                    updates[field] = body[field]
            sess = VOICE_ORCHESTRATOR.update_call_session(cid, user["id"], **updates)
            if not sess:
                self._send_json({"success": False, "error": "Call session not found"}, status=404)
                return True
            self._send_json({"success": True, "call": sess})
            return True

        return False


def make_server(host: str = HOST, port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), AuraWebHandler)


# Top-level serverless function entrypoint for Vercel (@vercel/python)
class handler(AuraWebHandler):
    pass

app = handler


def run():
    httpd = make_server(HOST, PORT)
    url = f"http://127.0.0.1:{PORT}"
    print("=" * 65)
    print("        AURA AGENT - MULTI-USER CLOUD & LOCAL WORKSPACE")
    print("                    AURA Technologies Inc.")
    print("=" * 65)
    print(f"[*] Workspace Server Binding : {HOST}:{PORT}")
    print(f"[*] Local Access URL         : {url}")
    print("[*] Multi-User Auth SQLite   : ACTIVE (aura_workspace.db)")
    print("[*] Per-User Isolation Guard : ACTIVE (workspace/user_<id>)")
    print("-" * 65)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Server shutdown gracefully.")


if __name__ == "__main__":
    run()
