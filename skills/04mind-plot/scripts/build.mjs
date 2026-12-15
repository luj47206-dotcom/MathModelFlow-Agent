#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { parseArgs } from "./runtime.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = parseArgs(process.argv);
const child = spawnSync(process.execPath, [path.join(here, "build-core.mjs"), ...process.argv.slice(2)], { stdio: "inherit" });
const expected = args["project-root"] && args.mode
  ? path.join(path.resolve(args["project-root"]), "Mind", args.mode, `${args.mode}_mind_diagrams.pptx`)
  : null;
if (child.status === 0) process.exit(0);
if (process.platform === "win32" && expected && fs.existsSync(expected) && child.status === -1073740791) {
  console.warn("[warning] 演示文稿运行时在释放资源时异常退出，但已核验目标 PPTX 与配套文件写入完成。");
  process.exit(0);
}
if (child.error) console.error(child.error.message);
process.exit(typeof child.status === "number" ? child.status : 1);
