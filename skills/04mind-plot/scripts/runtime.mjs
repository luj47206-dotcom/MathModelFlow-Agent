import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

export async function loadArtifactTool() {
  const candidates = [
    process.env.ARTIFACT_TOOL_MODULE,
    path.join(os.homedir(), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "node", "node_modules", "@oai", "artifact-tool", "dist", "artifact_tool.mjs")
  ].filter(Boolean);
  const modulePath = candidates.find((p) => fs.existsSync(p));
  if (!modulePath) {
    throw new Error("未找到 @oai/artifact-tool。请设置 ARTIFACT_TOOL_MODULE 指向 artifact_tool.mjs。");
  }
  return import(pathToFileURL(modulePath).href);
}

export function parseArgs(argv) {
  const out = {};
  for (let i = 2; i < argv.length; i += 1) {
    if (!argv[i].startsWith("--")) continue;
    const key = argv[i].slice(2);
    const next = argv[i + 1];
    if (!next || next.startsWith("--")) out[key] = true;
    else {
      out[key] = next;
      i += 1;
    }
  }
  return out;
}

export function rel(root, target) {
  return path.relative(root, target).replaceAll("\\", "/");
}
