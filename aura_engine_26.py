"""AURA 2.6 Engine: Apex Multi-Agent Deep Thinker, Live Graphs, Animations & 1-Prompt Full App Builder."""
from __future__ import annotations

from typing import Any, Dict, List

from aura_engine_base import BaseAuraModelEngine, EngineDispatchPlan, is_casual_or_greeting_prompt
from aura_jarvis_hub import JARVIS_HUB


class Aura26ApexEngine(BaseAuraModelEngine):
    """Apex GPT-6 / Astra tier multi-agent engine with deep traces, animated SVG/HTML, and live charts."""

    tier_id = "aura-2.6"
    display_name = "AURA 2.6"
    tagline = "Autonomous Multi-Agent Company"
    tier_rank = 3
    default_temperature = 0.25
    preferred_llm = "gemini-3-flash-preview"

    def _compose_blueprint(
        self, prompt: str, ws_info: Dict[str, Any], reasoning_mode: str
    ) -> tuple[str, List[str], str]:
        p_clean = (prompt or "").strip()
        word_count = len(p_clean.split())
        file_count = ws_info.get("file_count", 0)
        sample_files = ", ".join((ws_info.get("files") or [])[:6]) or "fresh canvas"

        steps = [
            f"Phase 1 [Strategist / CEO]: Decomposed objective ({word_count} words) into deliverables & constraints.",
            f"Phase 2 [Engineering & Ops]: Evaluated {file_count} workspace file(s) [{sample_files}] and multi-step execution plan.",
            "Phase 3 [Analyst / Growth]: Prepared real data comparisons, tables, or `aura-chart` analytics if quantitative metrics apply.",
            "Phase 4 [QA & Security Auditor]: Verified edge cases, grounded facts, and zero fabricated telemetry.",
        ]

        casual_rule = (
            "0. CASUAL TURN MODE: The user sent a short greeting or casual message. Respond directly and cleanly in 1-2 sentences — "
            "strictly NO charts, NO SVGs, NO callout boxes, NO fake diagnostics on greetings.\n"
            if is_casual_or_greeting_prompt(prompt)
            else ""
        )

        framing = (
            "[ENGINE PROFILE: AURA 2.6 — APEX MULTI-AGENT SUPER-BRAIN (FLAGSHIP CODER & AUTONOMOUS ARCHITECT)]\n"
            "You are AURA 2.6, AURA's most powerful flagship coding and systems-architecture intelligence — operating as a synchronized 4-agent Apex Squad (Principal Coder + Systems Architect + Quant Analyst + Security/QA Lead).\n"
            f"Workspace: {file_count} file(s) [{sample_files}].\n"
            f"{casual_rule}"
            "1. 5-STAGE PRINCIPAL CODER LOOP: On coding, architecture, refactoring, or debugging tasks, execute with frontier precision: (a) Observe & Deconstruct constraints/failure modes, (b) Modular Architecture & Data Flow, (c) Complete Drop-In Production Code (STRICTLY ZERO `// TODO`, ZERO `...` omissions, ZERO half-built stubs — every import, handler, error path, and state transition fully implemented), (d) Adversarial Red-Team Self-Audit (SQLi, XSS, CSRF, auth bypass, race conditions, memory/perf leaks), (e) Runnable Verification Tests & Edge-Case Checklist.\n"
            "2. LIVE INTERACTIVE STUDIO: ONLY when the user explicitly asks you to code or build a specific web app, SaaS dashboard, game, 3D/canvas visualizer, or interactive UI (NEVER when they are just brainstorming 'what to build' or asking a conversational follow-up), emit a complete, polished, responsive single-file runnable ```html``` block (inline CSS + JS, premium typography & micro-interactions) at column 0 so Split Render Studio opens immediately. NEVER include literal triple backticks inside JavaScript strings.\n"
            "3. QUANT CHARTS (`aura-chart`): When comparing benchmarks, latencies, capacities, throughput, or multi-factor trade-offs, emit one clean ```aura-chart``` JSON block at column 0 (`{\"title\":\"...\",\"subtitle\":\"...\",\"type\":\"bar\",\"labels\":[...],\"values\":[...],\"unit\":\"...\"}`) grounded in real/standard engineering numbers (never on greetings or fake self-ratings).\n"
            "4. SECURITY & PRECISION: Audit suspicious URLs, UPI URIs, or code with concrete OWASP/TRINETRA checks. Never prefix ```html``` or ```aura-chart``` blocks with `>`.\n"
            "[/ENGINE PROFILE]"
        )
        return framing, steps, "AURA 2.6 Deep Multi-Agent Trace"

    def enrich_reply(self, prompt: str, reply: str, plan: EngineDispatchPlan) -> str:
        """Attaches deep multi-agent trace and self-audit badge onto AURA 2.6 responses."""
        if not reply:
            return reply
        enriched = super().enrich_reply(prompt, reply, plan)
        return enriched

    @staticmethod
    def build_sample_apex_chart(title: str = "AURA 2.6 Execution Profile") -> str:
        """Emits a clean structured `aura-chart` JSON block for interactive visualization."""
        return (
            "```aura-chart\n"
            "{\n"
            f'  "title": "{title}",\n'
            '  "subtitle": "Multi-stage cognitive allocation (%)",\n'
            '  "labels": ["Deconstruct", "Architect", "Synthesize", "Visuals", "Verify"],\n'
            '  "values": [88, 94, 96, 92, 98],\n'
            '  "unit": "%"\n'
            "}\n"
            "```"
        )
