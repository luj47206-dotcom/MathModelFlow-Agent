#!/usr/bin/env node
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

const [rootArg, mode] = process.argv.slice(2);
if (!rootArg || !["planning", "outcome"].includes(mode)) fail("Usage: node scripts/register.mjs <project-root> planning|outcome");
const root = path.resolve(rootArg);
const statusPath = path.join(root, "solve", "workflow_status.json");
const artifactsPath = path.join(root, "solve", "artifacts_manifest.json");
const manifestPath = path.join(root, "Mind", mode, "mind_manifest.json");
const before = hash(statusPath);
const status = readJson(statusPath);
assertStage(status.stage, mode);
const artifacts = readJson(artifactsPath);
const mind = readJson(manifestPath);
const currentByPath = new Map(artifacts.artifacts.filter((item) => item.status === "current").map((item) => [item.path, item]));
for (const item of artifacts.artifacts) {
  if (item.status !== "current") continue;
  if (item.path.startsWith(`Mind/${mode}/`) || item.path.startsWith(`Mind/source/${mode}/`)) item.status = "stale";
}
const registeredSpecs = [];

for (const diagram of mind.diagrams || []) {
  const spec = readJson(path.join(root, ...diagram.source_json.split("/")));
  const sourceIds = (spec.source_files || []).map((sourcePath) => {
    const artifact = currentByPath.get(sourcePath);
    if (!artifact) fail(`No current source artifact is registered for ${sourcePath}`);
    return artifact.artifact_id;
  });
  registeredSpecs.push(register(artifacts, diagram.source_json, "code", "GLOBAL", sourceIds));
}
const deckId = register(artifacts, mind.deck, "report", "GLOBAL", registeredSpecs);
const generatedIds = [deckId];
for (const diagram of mind.diagrams || []) {
  const specId = registeredSpecs.find((id) => id.includes(hash(path.join(root, ...diagram.source_json.split("/"))).slice(0, 12)));
  generatedIds.push(register(artifacts, diagram.png, "png", "GLOBAL", [deckId, ...(specId ? [specId] : [])]));
}
if (mind.audit_report) generatedIds.push(register(artifacts, mind.audit_report, "report", "GLOBAL", [deckId]));
if (mind.visual_qa) generatedIds.push(register(artifacts, mind.visual_qa, "report", "GLOBAL", [deckId]));
register(artifacts, relative(manifestPath), "manifest", "GLOBAL", generatedIds);
artifacts.generated_at = new Date().toISOString();
writeJson(artifactsPath, artifacts);
if (hash(statusPath) !== before) fail("workflow_status.json changed during mind registration.");
console.log(`MIND_REGISTER_PASS mode=${mode} ${artifactsPath}`);

function register(manifest, relativePath, kind, problem, sourceArtifacts) {
  const relative = relativePath.replaceAll("\\", "/");
  const absolute = path.join(root, ...relative.split("/"));
  if (!fs.existsSync(absolute)) fail(`Missing generated mind artifact: ${relative}`);
  const digest = hash(absolute);
  for (const item of manifest.artifacts) if (item.path === relative && item.status === "current") item.status = "stale";
  const artifactId = `MIND_${mode.toUpperCase()}_${kind.toUpperCase()}_${digest.slice(0, 12)}`;
  const existing = manifest.artifacts.find((item) => item.artifact_id === artifactId);
  const value = {
    artifact_id: artifactId, kind, phase: "plot", problem, path: relative, sha256: digest,
    producer: "04mind-plot/scripts/register.mjs", source_artifacts: [...new Set(sourceArtifacts)],
    created_at: new Date().toISOString(), status: "current"
  };
  if (existing) Object.assign(existing, value); else manifest.artifacts.push(value);
  return artifactId;
}
function assertStage(stage, selectedMode) {
  const allowed = selectedMode === "planning" ? ["baseline_review"] : ["main_review", "solve_complete"];
  if (!allowed.includes(stage)) fail(`Mind ${selectedMode} mode cannot run while solve stage is ${stage}.`);
}
function relative(file) { return path.relative(root, file).replaceAll("\\", "/"); }
function readJson(file) { try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch (error) { fail(`Cannot read ${file}: ${error.message}`); } }
function writeJson(file, value) { fs.writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`, "utf8"); }
function hash(file) { if (!fs.existsSync(file)) fail(`Missing file: ${file}`); return crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex"); }
function fail(message) { console.error(message); process.exit(1); }
