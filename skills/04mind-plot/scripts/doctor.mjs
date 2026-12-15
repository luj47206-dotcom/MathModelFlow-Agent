#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { loadArtifactTool } from "./runtime.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const required = [
  "assets/paper-theme.json", "references/mind-spec.schema.json",
  "references/mind-manifest.schema.json", "scripts/build.mjs",
  "scripts/audit-edits.mjs", "scripts/register.mjs"
];
const checks = [{ name: "node >= 20", ok: Number(process.versions.node.split(".")[0]) >= 20, detail: process.versions.node }];
for (const relative of required) checks.push({ name: relative, ok: fs.existsSync(path.join(root, relative)) });
try {
  const tool = await loadArtifactTool();
  checks.push({ name: "@oai/artifact-tool", ok: Boolean(tool.Presentation && tool.PresentationFile) });
} catch (error) {
  checks.push({ name: "@oai/artifact-tool", ok: false, detail: error.message });
}
if (process.platform === "win32") {
  const probe = spawnSync("powershell.exe", ["-NoProfile", "-Command",
    "if (-not [type]::GetTypeFromProgID('PowerPoint.Application')) { exit 1 }"],
    { timeout: 10000 });
  checks.push({ name: "PowerPoint COM registration", ok: probe.status === 0 });
} else {
  checks.push({ name: "Windows PowerPoint COM for PNG export", ok: false });
}
for (const check of checks) console.log(`[${check.ok ? "ok" : "missing"}] ${check.name}${check.detail ? `: ${check.detail}` : ""}`);
if (!checks.every((item) => item.ok)) process.exit(1);
