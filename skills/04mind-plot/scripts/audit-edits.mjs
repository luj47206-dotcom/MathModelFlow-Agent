#!/usr/bin/env node
import fs from "node:fs/promises";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { loadArtifactTool, parseArgs, rel } from "./runtime.mjs";

function frameChanged(a, b, tolerance = 1) {
  return ["left", "top", "width", "height"].some((key) => Math.abs(Number(a?.[key]) - Number(b?.[key])) > tolerance);
}

function normalizeSemanticText(value) {
  return String(value || "")
    .replaceAll("\r\n", "\n")
    .trim()
    .replace(/[；;]\s*(?=产物[｜|])/g, "；")
    .replace(/\n\s*(?=产物[｜|])/g, "；");
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args["project-root"] || !["planning", "outcome"].includes(args.mode)) {
    throw new Error("用法: node scripts/audit-edits.mjs --project-root <项目目录> --mode planning|outcome [--approve-content]");
  }
  const root = path.resolve(args["project-root"]);
  const outputDir = path.join(root, "Mind", args.mode);
  const deckPath = path.resolve(args.deck || path.join(outputDir, `${args.mode}_mind_diagrams.pptx`));
  const baseline = JSON.parse(await fs.readFile(path.join(outputDir, "edit_baseline.json"), "utf8"));
  const manifestPath = path.join(outputDir, "mind_manifest.json");
  const manifest = JSON.parse(await fs.readFile(manifestPath, "utf8"));
  const { PresentationFile, FileBlob } = await loadArtifactTool();
  const presentation = await PresentationFile.importPptx(await FileBlob.load(deckPath));
  const contentChanges = [];
  const layoutChanges = [];
  const missing = [];
  for (let i = 0; i < baseline.slides.length; i += 1) {
    const slide = presentation.slides.items[i];
    const expected = baseline.slides[i];
    if (!slide) { missing.push(`缺少第 ${i + 1} 页（${expected.diagram_id}）`); continue; }
    for (const node of expected.nodes) {
      const shape = slide.shapes.getItem(`NODE__${node.id}`);
      if (!shape) { missing.push(`${expected.diagram_id}: NODE__${node.id}`); continue; }
      const title = slide.shapes.getItem(`NODE_TITLE__${node.id}`);
      const detail = slide.shapes.getItem(`NODE_METHOD__${node.id}`);
      const output = slide.shapes.getItem(`NODE_PRODUCT__${node.id}`);
      if (!title || (node.detail && !detail) || (node.output && !output)) {
        missing.push(`${expected.diagram_id}: NODE_TITLE/NODE_DETAIL/NODE_OUTPUT__${node.id}`);
        continue;
      }
      const actualLabel = String(title.text).replaceAll("\r\n", "\n").trim();
      const actualDetail = detail ? String(detail.text).replaceAll("\r\n", "\n").trim() : "";
      const actualOutput = output ? String(output.text).replaceAll("\r\n", "\n").trim() : "";
      const expectedOutput = node.output || "";
      const beforeText = `${node.label}${node.detail ? `\n${node.detail}` : ""}${expectedOutput ? `\n${expectedOutput}` : ""}`;
      const afterText = `${actualLabel}${actualDetail ? `\n${actualDetail}` : ""}${actualOutput ? `\n${actualOutput}` : ""}`;
      if (
        normalizeSemanticText(actualLabel) !== normalizeSemanticText(node.label)
        || normalizeSemanticText(actualDetail) !== normalizeSemanticText(node.detail)
        || normalizeSemanticText(actualOutput) !== normalizeSemanticText(expectedOutput)
      ) {
        contentChanges.push({ diagram: expected.diagram_id, node: node.id, before: beforeText, after: afterText });
      }
      if (frameChanged(shape.frame, node.frame)) layoutChanges.push({ diagram: expected.diagram_id, node: node.id, before: node.frame, after: shape.frame });
    }
  }
  const needsReview = contentChanges.length > 0 || missing.length > 0;
  const approved = Boolean(args["approve-content"]);
  const state = needsReview ? (approved ? "content_approved" : "content_review_required") : (layoutChanges.length ? "layout_edited" : "generated");
  const reportPath = path.join(outputDir, "manual_edit_audit.md");
  const lines = [
    "# 04mind-plot 人工修改审计", "",
    `- 审计时间：${new Date().toISOString()}`,
    `- PPTX：${rel(root, deckPath)}`,
    `- 状态：\`${state}\``,
    `- 布局修改：${layoutChanges.length}`,
    `- 文本修改：${contentChanges.length}`,
    `- 缺失节点/页面：${missing.length}`, ""
  ];
  if (contentChanges.length) {
    lines.push("## 文本修改", "");
    for (const item of contentChanges) lines.push(`- ${item.diagram}/${item.node}: \`${item.before.replaceAll("\n", " / ")}\` → \`${item.after.replaceAll("\n", " / ")}\``);
    lines.push("");
  }
  if (missing.length) lines.push("## 缺失项", "", ...missing.map((item) => `- ${item}`), "");
  if (layoutChanges.length) lines.push("## 布局修改", "", ...layoutChanges.map((item) => `- ${item.diagram}/${item.node}`), "");
  if (needsReview && !approved) lines.push("> 检测到语义文本变化，PNG 未刷新。请人工确认后带 `--approve-content` 再运行。", "");
  await fs.writeFile(reportPath, `${lines.join("\n")}\n`, "utf8");
  manifest.generated_at = new Date().toISOString();
  manifest.manual_edit_state = state;
  manifest.audit_report = rel(root, reportPath);
  if (!needsReview || approved) {
    const exportResult = spawnSync("powershell.exe", [
      "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path.join(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "export-png.ps1"),
      "-Deck", deckPath, "-OutputDirectory", outputDir, "-Stems", manifest.diagrams.map((item) => item.diagram_id).join("|")
    ], { stdio: "inherit" });
    if (exportResult.status !== 0) throw new Error("PowerPoint PNG 刷新失败。");
  }
  await fs.writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, "utf8");
  console.log(JSON.stringify({ state, layout_changes: layoutChanges.length, content_changes: contentChanges.length, missing: missing.length, report: reportPath }, null, 2));
  if (needsReview && !approved) process.exitCode = 3;
}

main().then(() => process.exit(process.exitCode || 0)).catch((error) => { console.error(error.stack || error.message); process.exit(1); });
