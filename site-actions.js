import { AuraPublicApp } from "./aura-agentic-api.js";

class SiteActions {
  static registerActions(actions) {
    actions.register(SiteActions.readStateAction());
    actions.register(SiteActions.auditCodeAction());
    actions.register(SiteActions.saveMissionAction());
    actions.register(SiteActions.verifySnapshotAction());
  }

  static readStateAction() {
    return {
      name: "get_aura_state",
      description:
        "Read the live AURA Core workspace state, supported engines, capabilities, current mission list, latest security audit summary, and current version integer. Call this before answering about AURA state or before stamping a release snapshot.",
      effect: "read",
      inputSchema: {
        type: "object",
        properties: {},
        additionalProperties: false,
      },
      execute: SiteActions.readState,
    };
  }

  static readState() {
    return AuraPublicApp.page.getState();
  }

  static auditCodeAction() {
    return {
      name: "audit_code_security",
      description:
        "Run AURA's deterministic static security audit on a code snippet to detect XSS, eval/exec, SQL interpolation, shell injection, insecure HTTP URLs, or exposed secret tokens. Returns risk findings and securityScore (0-100).",
      effect: "read",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["code"],
        properties: {
          code: {
            type: "string",
            minLength: 1,
            maxLength: 20000,
            description: "The source code or configuration snippet to audit.",
          },
          targetName: {
            type: "string",
            minLength: 1,
            maxLength: 80,
            description: "Optional module or file name for the report.",
          },
        },
      },
      execute: SiteActions.auditCode,
    };
  }

  static auditCode(args) {
    return AuraPublicApp.page.auditSnippet(args);
  }

  static saveMissionAction() {
    return {
      name: "save_workspace_mission",
      description:
        "Save an engineering goal or task to the AURA Core workspace mission queue. Returns the saved mission and updated state version integer.",
      effect: "write",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["title"],
        properties: {
          title: {
            type: "string",
            minLength: 1,
            maxLength: 120,
            description: "Short title of the engineering mission to queue.",
          },
          track: {
            type: "string",
            enum: ["general", "security", "web", "research"],
            description: "Track category for the mission.",
          },
        },
      },
      execute: SiteActions.saveMission,
    };
  }

  static saveMission(args) {
    return AuraPublicApp.page.saveMission(args);
  }

  static verifySnapshotAction() {
    return {
      name: "verify_release_snapshot",
      description:
        "Record an immutable release verification snapshot for the current workspace state. Always call website_get_aura_state in this turn first to obtain the current expectedVersion integer. The browser asks the visitor to confirm before executing.",
      effect: "irreversible",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["missionTitle", "reviewer", "expectedVersion"],
        properties: {
          missionTitle: {
            type: "string",
            minLength: 1,
            maxLength: 120,
            description: "Title of the verified mission or release checkpoint.",
          },
          reviewer: {
            type: "string",
            minLength: 1,
            maxLength: 80,
            description: "Name or identifier of the engineer approving the snapshot.",
          },
          expectedVersion: {
            type: "integer",
            minimum: 1,
            description: "Current state version integer returned by website_get_aura_state or website_save_workspace_mission in this turn.",
          },
        },
      },
      execute: SiteActions.verifySnapshot,
    };
  }

  static verifySnapshot(args) {
    return AuraPublicApp.page.verifySnapshot(args);
  }
}

export const registerActions = SiteActions.registerActions;
