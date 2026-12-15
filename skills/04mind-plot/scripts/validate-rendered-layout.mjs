#!/usr/bin/env node
import fs from "node:fs/promises";
import path from "node:path";
import { parseArgs } from "./runtime.mjs";

function intersects(a, b, padding = 2) {
  return !(a[0] + a[2] + padding <= b[0] || b[0] + b[2] + padding <= a[0]
    || a[1] + a[3] + padding <= b[1] || b[1] + b[3] + padding <= a[1]);
}

function contains(outer, inner, padding = 0) {
  return inner[0] >= outer[0] + padding && inner[1] >= outer[1] + padding
    && inner[0] + inner[2] <= outer[0] + outer[2] - padding
    && inner[1] + inner[3] <= outer[1] + outer[3] - padding;
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args["project-root"] || !["planning", "outcome"].includes(args.mode)) {
    throw new Error("用法: node validate-rendered-layout.mjs --project-root <项目目录> --mode planning|outcome");
  }
  const root = path.resolve(args["project-root"]);
  const sourceDir = path.join(root, "Mind", "source", args.mode);
  const outputDir = path.join(root, "Mind", args.mode);
  const specFiles = (await fs.readdir(sourceDir)).filter((name) => name.endsWith(".mind.json")).sort();
  const reports = [];
  let failed = false;
  for (const file of specFiles) {
    const spec = JSON.parse(await fs.readFile(path.join(sourceDir, file), "utf8"));
    const layoutPath = path.join(outputDir, `${spec.diagram_id}.layout.json`);
    const layout = JSON.parse(await fs.readFile(layoutPath, "utf8"));
    const byName = new Map((layout.elements || []).map((element) => [element.name, element]));
    const errors = [];
    const forbidden = (layout.elements || []).filter((element) =>
      /^(TITLE|SUBTITLE|NOTE|FOOTER|MODE_LABEL)__/.test(element.name || ""));
    if (forbidden.length) errors.push(`存在页内标题/注释对象: ${forbidden.map((item) => item.name).join(", ")}`);
    for (const element of layout.elements || []) {
      if (!element.bbox) continue;
      if (!contains([0, 0, 1280, 720], element.bbox)) errors.push(`${element.name || element.id} 超出画布`);
    }
    for (const region of spec.regions) {
      const frame = byName.get(`REGION__${region.id}`);
      const tab = byName.get(`REGION_TAB__${region.id}`);
      if (!frame || !tab) {
        errors.push(`模块 ${region.id} 缺少边界或标签`);
        continue;
      }
      if (tab.bbox?.[2] > 142.01) errors.push(`模块 ${region.id} 标签色块宽度超过 142px`);
      const members = spec.nodes.filter((node) => node.region === region.id);
      if (!members.length) errors.push(`模块 ${region.id} 为空`);
      for (const node of members) {
        const nodeShape = byName.get(`NODE__${node.id}`);
        if (!nodeShape || !contains(frame.bbox, nodeShape.bbox, 8)) errors.push(`节点 ${node.id} 未完整位于模块 ${region.id}`);
      }
    }
    const nodeBboxes = [];
    for (const node of spec.nodes) {
      const nodeShape = byName.get(`NODE__${node.id}`);
      if (nodeShape?.bbox) nodeBboxes.push(nodeShape.bbox);
      for (const part of ["TITLE", "METHOD", "PRODUCT"]) {
        const element = byName.get(`NODE_${part}__${node.id}`);
        if (!element) {
          errors.push(`节点 ${node.id} 缺少 ${part.toLowerCase()} 文本对象`);
          continue;
        }
        const fontSize = Number(element.resolvedFontSize || element.resolvedTextStyle?.fontSize || 0);
        const scale = Number(element.resolvedTextStyle?.autoFitScale ?? 1);
        const color = String(element.resolvedTextStyle?.color || "").toUpperCase();
        if (fontSize < 15.99 || scale < 0.999) errors.push(`节点 ${node.id}/${part} 字号低于 16pt 或发生缩放`);
        if (!["#000000", "#000"].includes(color)) errors.push(`节点 ${node.id}/${part} 未使用黑色字体`);
      }
    }
    for (const element of layout.elements || []) {
      if (!String(element.name || "").startsWith("EDGE_LABEL__") || !element.bbox) continue;
      const fontSize = Number(element.resolvedFontSize || element.resolvedTextStyle?.fontSize || 0);
      if (fontSize < 13.99) errors.push(`${element.name} 字号低于 14pt`);
      if (nodeBboxes.some((bbox) => intersects(element.bbox, bbox))) errors.push(`${element.name} 与正文节点重叠`);
    }
    reports.push({ diagram_id: spec.diagram_id, passed: errors.length === 0, errors });
    if (errors.length) failed = true;
  }
  const report = {
    schema_version: "1.0",
    generated_at: new Date().toISOString(),
    mode: args.mode,
    visual_profile: "paper_modules_v1",
    passed: !failed,
    diagrams: reports
  };
  const reportPath = path.join(outputDir, "visual_qa.json");
  await fs.writeFile(reportPath, `${JSON.stringify(report, null, 2)}\n`, "utf8");
  if (failed) {
    for (const item of reports.filter((entry) => !entry.passed)) {
      for (const error of item.errors) console.error(`ERROR: ${item.diagram_id}: ${error}`);
    }
    process.exitCode = 1;
  } else {
    console.log(`MIND_VISUAL_QA_PASS diagrams=${reports.length}`);
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});
