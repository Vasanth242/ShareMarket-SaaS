# Phase 5 — Plugin Threat Model & Security Report

**Not a VAPT assessment.** This documents the plugin system's trust model and controls.

## Trust model
Plugins are **trusted, explicitly registered Python code** running in the same process as the core.
The contract restricts what a plugin is *given*, but it is **not a security sandbox**: a malicious
in-process Python plugin could import modules directly. Therefore only reviewed code is registered.

## Assets / threats / mitigations
| Threat | Mitigation |
|---|---|
| Arbitrary/untrusted plugin execution | Explicit code-level registration; no ZIP/marketplace/dynamic import |
| Secret/credential exposure to plugins | Context exposes no env, secrets, broker credentials or DB |
| Unrestricted DB/ORM access | Context has no models/connection/queryset |
| Filesystem/shell access via contract | Contract provides no fs/shell capability |
| Malicious config | JSON-Schema validation before apply; `additionalProperties: false` in dummies |
| Incompatible plugin | Contract-version compatibility check at registration |
| Duplicate/conflicting plugin | Duplicate `plugin_id` rejected |
| Crash from plugin failure | Lifecycle failures → ERROR state; health errors caught; startup bootstrap guarded |
| Sensitive data in metadata/logs | Metadata has no secrets; errors return safe messages; no secrets logged |
| Strategy/instance misuse | No instance/execution APIs; `on_start` does no trading |

## Controls implemented (and tested)
- Registration rejects invalid metadata, bad semver, incompatible contract, unknown capabilities.
- Config validation: required/type/min/max/enum/length/additionalProperties.
- Lifecycle transition validation; invalid transitions and failures → ERROR.
- Health failures handled without crashing.
- APIs require authentication; no internal paths/secrets in responses.
- No broker, market-data, order or trading code paths exist.

## Residual risks
- **Same-process trust**: no sandbox. A compromised/trusted-but-buggy plugin has process-level
  access. Future isolation (separate worker processes/containers, least-privilege) is documented but
  not implemented.
- Config validation proves shape, not intent.
- No plugin signing/approval workflow yet (registration is by deployment).
- No resource limits (CPU/memory/time) per plugin.

## Future isolation (design only, not implemented)
Run plugins in dedicated worker processes with a restricted RPC context, per-plugin OS user/container,
resource limits, no network by default, and mediated broker/execution access via the platform.
