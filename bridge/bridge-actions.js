import { AuraPublicApp } from "../aura-agentic-api.js";

class BridgeActions {
  static EVERY_SITE = ["*"];

  static registerActions(actions) {
    actions.register(BridgeActions.readStateAction());
    actions.register(BridgeActions.auditCodeAction());
  }

  static readStateAction() {
    return {
      name: "get_aura_state",
      description:
        "Read the public AURA Core workspace metadata, engines, and supported capabilities.",
      effect: "read",
      availability: "bridge",
      callerOrigins: BridgeActions.EVERY_SITE,
      inputSchema: {
        type: "object",
        properties: {},
        additionalProperties: false,
      },
      execute: BridgeActions.readState,
    };
  }

  static readState() {
    const s = AuraPublicApp.page.getState();
    return {
      siteName: s.siteName,
      versionLabel: s.versionLabel,
      liveUrl: s.liveUrl,
      engines: s.engines,
      capabilities: s.capabilities,
      version: s.version,
    };
  }

  static auditCodeAction() {
    return {
      name: "audit_code_security",
      description:
        "Run AURA's deterministic static security audit on a public code snippet.",
      effect: "read",
      availability: "bridge",
      callerOrigins: BridgeActions.EVERY_SITE,
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["code"],
        properties: {
          code: {
            type: "string",
            minLength: 1,
            maxLength: 20000,
            description: "The code snippet to scan for security issues.",
          },
          targetName: {
            type: "string",
            minLength: 1,
            maxLength: 80,
            description: "Optional label for the snippet.",
          },
        },
      },
      execute: BridgeActions.auditCode,
    };
  }

  static auditCode(args) {
    return AuraPublicApp.page.auditSnippet(args);
  }
}

export const registerActions = BridgeActions.registerActions;
