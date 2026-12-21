const STORAGE_KEY = "aura_open_agentic_state_v1";

const DEFAULT_MISSIONS = [
  {
    id: "msn-01",
    title: "Run Open Agentic Web Stage-1 conformance verification",
    track: "security",
    createdAt: "2026-12-19T00:00:00Z",
  },
];

function safeLoadState() {
  const base = {
    siteName: "AURA Core",
    versionLabel: "v48.4",
    liveUrl: "https://www.aura-agent.xyz",
    engines: ["AURA Brain", "AURA 2.0 Offline", "AURA 2.3 Engineering", "AURA 2.6 Autonomous"],
    capabilities: [
      "Deterministic AST & Red-Team Security Scan",
      "Open Agentic Web Browser Runtime (BYOK)",
      "Workspace Engineering Mission Tracker",
      "Verified Release Snapshot Stamping",
    ],
    missions: [...DEFAULT_MISSIONS],
    lastAudit: null,
    lastSnapshot: null,
    version: 1,
  };
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object" && Array.isArray(parsed.missions)) {
          base.missions = parsed.missions;
          base.lastAudit = parsed.lastAudit || null;
          base.lastSnapshot = parsed.lastSnapshot || null;
          base.version = Number.isInteger(parsed.version) ? parsed.version : 1;
        }
      }
    }
  } catch {
    // Keep in-memory state when localStorage is unavailable.
  }
  return base;
}

const RUNTIME_STATE = safeLoadState();

function persistState() {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          missions: RUNTIME_STATE.missions,
          lastAudit: RUNTIME_STATE.lastAudit,
          lastSnapshot: RUNTIME_STATE.lastSnapshot,
          version: RUNTIME_STATE.version,
        })
      );
    }
  } catch {
    // Ignore storage quota or sandbox restrictions.
  }
}

function renderStatusBadge() {
  if (typeof document === "undefined") return;
  const el = document.querySelector("#aura-agentic-mission-meta");
  if (!el) return;
  const latest = RUNTIME_STATE.missions[RUNTIME_STATE.missions.length - 1];
  const snap = RUNTIME_STATE.lastSnapshot
    ? ` · Snapshot ${RUNTIME_STATE.lastSnapshot.stampId}`
    : "";
  el.textContent = `${RUNTIME_STATE.missions.length} mission(s) · v${RUNTIME_STATE.version}${
    latest ? ` · Latest: ${latest.title}` : ""
  }${snap}`;
}

function runStaticSecurityAudit(code, targetName) {
  const source = typeof code === "string" ? code : "";
  const label = typeof targetName === "string" && targetName.trim() ? targetName.trim() : "submitted-snippet";
  if (!source.trim()) {
    return {
      ok: false,
      reason: "Provide non-empty code or snippet text in 'code' to run the security audit.",
      field: "code",
    };
  }

  const rules = [
    {
      id: "EXEC_EVAL",
      severity: "high",
      pattern: /\b(eval|exec|Function)\s*\(/,
      message: "Dynamic code execution call detected (eval/exec/Function).",
    },
    {
      id: "DOM_XSS",
      severity: "high",
      pattern: /(\.innerHTML\s*=|dangerouslySetInnerHTML|document\.write\s*\()/,
      message: "Unsafe DOM HTML sink detected; sanitize or use textContent.",
    },
    {
      id: "SHELL_INJECTION",
      severity: "high",
      pattern: /shell\s*=\s*True|child_process\.exec\s*\(/,
      message: "Command execution with shell interpolation detected.",
    },
    {
      id: "SQL_INTERPOLATION",
      severity: "high",
      pattern: /(SELECT|INSERT|UPDATE|DELETE)\b[\s\S]{0,80}(\$\{|\+\s*[a-zA-Z_]|f["'])/i,
      message: "Potential SQL string interpolation; use parameterized queries.",
    },
    {
      id: "SECRET_EXPOSURE",
      severity: "critical",
      pattern: /\b(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,})\b/,
      message: "Hardcoded API key or personal access token pattern detected.",
    },
    {
      id: "INSECURE_HTTP",
      severity: "medium",
      pattern: /http:\/\/(?!localhost\b|127\.0\.0\.1\b|\[::1\])/i,
      message: "Non-HTTPS external endpoint detected; prefer HTTPS.",
    },
  ];

  const findings = [];
  let penalty = 0;
  for (const rule of rules) {
    if (rule.pattern.test(source)) {
      findings.push({
        id: rule.id,
        severity: rule.severity,
        message: rule.message,
      });
      penalty += rule.severity === "critical" ? 40 : rule.severity === "high" ? 25 : 10;
    }
  }

  const securityScore = Math.max(0, 100 - penalty);
  const verdict = findings.length === 0 ? "PASS" : securityScore >= 70 ? "WARN" : "BLOCK";
  const auditReport = {
    ok: true,
    targetName: label,
    verdict,
    securityScore,
    findingCount: findings.length,
    findings,
    scannedChars: source.length,
    auditedAt: new Date().toISOString(),
  };
  RUNTIME_STATE.lastAudit = auditReport;
  persistState();
  return auditReport;
}

export class AuraPublicApp {
  static page = {
    getState() {
      return {
        siteName: RUNTIME_STATE.siteName,
        versionLabel: RUNTIME_STATE.versionLabel,
        liveUrl: RUNTIME_STATE.liveUrl,
        engines: [...RUNTIME_STATE.engines],
        capabilities: [...RUNTIME_STATE.capabilities],
        missions: RUNTIME_STATE.missions.map((m) => ({ ...m })),
        lastAudit: RUNTIME_STATE.lastAudit ? { ...RUNTIME_STATE.lastAudit } : null,
        lastSnapshot: RUNTIME_STATE.lastSnapshot ? { ...RUNTIME_STATE.lastSnapshot } : null,
        version: RUNTIME_STATE.version,
      };
    },

    auditSnippet(args = {}) {
      return runStaticSecurityAudit(args.code, args.targetName);
    },

    saveMission(args = {}) {
      const title = typeof args.title === "string" ? args.title.trim() : "";
      if (!title || title.length > 120) {
        return {
          ok: false,
          reason: "Mission title must be between 1 and 120 characters.",
          field: "title",
        };
      }
      const allowedTracks = ["general", "security", "web", "research"];
      const track = allowedTracks.includes(args.track) ? args.track : "general";
      const mission = {
        id: `msn-${String(RUNTIME_STATE.missions.length + 1).padStart(2, "0")}`,
        title,
        track,
        createdAt: new Date().toISOString(),
      };
      RUNTIME_STATE.missions.push(mission);
      if (RUNTIME_STATE.missions.length > 25) {
        RUNTIME_STATE.missions = RUNTIME_STATE.missions.slice(-25);
      }
      RUNTIME_STATE.version += 1;
      persistState();
      renderStatusBadge();
      return {
        ok: true,
        mission,
        totalMissions: RUNTIME_STATE.missions.length,
        version: RUNTIME_STATE.version,
      };
    },

    checkSnapshotReady(args = {}) {
      const missionTitle = typeof args.missionTitle === "string" ? args.missionTitle.trim() : "";
      const reviewer = typeof args.reviewer === "string" ? args.reviewer.trim() : "";
      const expectedVersion = Number(args.expectedVersion);
      if (!missionTitle || missionTitle.length > 120) {
        return {
          ok: false,
          reason: "Provide a valid missionTitle (1 to 120 characters) to stamp.",
          field: "missionTitle",
        };
      }
      if (!reviewer || reviewer.length > 80) {
        return {
          ok: false,
          reason: "Provide a reviewer name (1 to 80 characters) before stamping.",
          field: "reviewer",
        };
      }
      if (!Number.isInteger(expectedVersion) || expectedVersion !== RUNTIME_STATE.version) {
        return {
          ok: false,
          reason: `State version mismatch (expected v${RUNTIME_STATE.version}). Call website_get_aura_state in this turn first.`,
          field: "expectedVersion",
        };
      }
      return {
        ok: true,
        missionTitle,
        reviewer,
        expectedVersion,
        missionCount: RUNTIME_STATE.missions.length,
        latestSecurityScore: RUNTIME_STATE.lastAudit ? RUNTIME_STATE.lastAudit.securityScore : 100,
      };
    },

    verifySnapshot(args = {}) {
      const check = AuraPublicApp.page.checkSnapshotReady(args);
      if (!check.ok) {
        return check;
      }
      RUNTIME_STATE.version += 1;
      const snapshot = {
        stampId: `AURA-STAMP-${RUNTIME_STATE.version}`,
        missionTitle: check.missionTitle,
        reviewer: check.reviewer,
        missionCount: check.missionCount,
        auditScore: check.latestSecurityScore,
        verifiedAt: new Date().toISOString(),
        version: RUNTIME_STATE.version,
      };
      RUNTIME_STATE.lastSnapshot = snapshot;
      persistState();
      renderStatusBadge();
      return {
        ok: true,
        snapshot,
        version: RUNTIME_STATE.version,
      };
    },
  };
}
