"""Recompute the four questions from the official inputs and check the results."""
import argparse
import csv
import hashlib
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUPPORT = ROOT / "support"
REPLAY = SUPPORT / "replay"
TOL = 1e-5


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_inputs(folder):
    for line in (ROOT / "inputs.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        path = folder / name
        require(path.is_file(), f"缺少 {name}，请指定包含附件1.xlsx 的目录")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest,
                f"{name} 与案例原始附件版本不同，请核对下载文件或模板是否被保存过")


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def check_daily():
    paths = 0
    max_diff = 0.0
    for mode in ("main", "base"):
        for q, policies in enumerate((["Q1"], "A", "BCD", "ABCD"), 1):
            for policy in policies:
                filename = f"{mode}{q}{policy}.csv"
                ref = read_rows(SUPPORT / "reference" / filename)
                got = read_rows(REPLAY / filename)
                days = 1 if q == 1 else 334
                require(len(ref) == len(got) == days, f"{filename} 天数不符")
                for x, y in zip(ref, got):
                    day = x["plan_date"]
                    require(day == y["plan_date"], f"{filename} 日期不符 {day}")
                    diff = abs(float(x["total_yuan"]) - float(y["total_yuan"]))
                    require(diff < TOL, f"{filename} {day} 费用差 {diff} 元")
                    max_diff = max(max_diff, diff)
                paths += 1
    print(f"{paths} 条路径，逐日费用最大绝对差 {max_diff:.4g} 元")


def check_books():
    from openpyxl import load_workbook

    def cells(sheet):
        return {c.coordinate: c.value for row in sheet for c in row if c.value is not None}

    count = sheets = 0
    max_diff = 0.0
    for name in ("result1", "result2", "result3", "result4-2", "result4-3"):
        filename = name + ".xlsx"
        ref = load_workbook(SUPPORT / "results" / filename, read_only=True)
        got = load_workbook(REPLAY / filename, read_only=True)
        try:
            require(ref.sheetnames == got.sheetnames, f"{name} 工作表不同")
            for sheet in ref:
                sheets += 1
                x, y = cells(sheet), cells(got[sheet.title])
                require(x.keys() == y.keys(), f"{name} {sheet.title} 非空单元格位置不同")
                for pos, v in x.items():
                    location = f"{name} {sheet.title} {pos}"
                    if isinstance(v, (int, float)):
                        diff = abs(v - y[pos])
                        require(diff < TOL, f"{location} 数值差 {diff}")
                        count += 1
                        max_diff = max(max_diff, diff)
                    else:
                        require(v == y[pos], f"{location} 内容不同")
        finally:
            ref.close()
            got.close()
    require((sheets, count) == (16, 311264), "工作表或数值单元格数量不符")
    print(f"{sheets} 张表，{count} 个数值单元格，最大绝对差 {max_diff:.4g}")


def check_stress():
    expected = read_rows(SUPPORT / "checks/TS_23_stress_annual.csv")
    actual = read_rows(REPLAY / "stress.csv")
    require(len(expected) == len(actual) == 13, "扰动组数不符")
    for x, y in zip(expected, actual):
        for key in ("question", "policy", "variant", "window", "shift_pct"):
            require(x[key] == y[key], f"扰动参数 {key} 不一致")
        for key in ("total_yuan", "ctrl_saving", "tail_mean_yuan"):
            require(abs(float(x[key]) - float(y[key])) < TOL, f"扰动输出 {key} 不一致")
    print("13 组扰动费用、相对节费及高费用日均值均通过")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", type=Path, metavar="附件目录", help="重新求解并核验")
    mode.add_argument("--verify", action="store_true", help="核验已有的 support/replay")
    mode.add_argument("--summary", action="store_true", help="仅用公开月表核对账单")
    args = parser.parse_args()
    if args.summary:
        rows = read_rows(ROOT / "evidence/monthly.csv")
        def total(key):
            return math.fsum(float(row[key]) for row in rows)
        require(len(rows) == 11 and total("days") == 334, "月表缺少日期")
        for key, expected in [("q2_a_r4", 13859962.17), ("q3_d", 13376707.42),
                              ("q4_a", 14616144.08), ("q4_d", 14111430.64)]:
            require(round(total(key), 2) == expected, f"{key} 费用不符")
        require(total("q3_mae_lower_days") == 303 and
                total("q3_mae_lower_cost_higher_days") == 111, "反例计数不符")
        print(f"334 天，固定价新增预报节费 {total('q3_c') - total('q3_d'):,.2f} 元")
        print(f"波动价新增预报节费 {total('q4_c') - total('q4_d'):,.2f} 元")
        return
    if args.all:
        folder = args.all.resolve()
        check_inputs(folder)
        subprocess.run([sys.executable, "code/run.py", folder, "--base"], cwd=SUPPORT, check=True)
        subprocess.run([sys.executable, "code/stress.py"], cwd=SUPPORT, check=True)
    check_daily()
    check_books()
    check_stress()


if __name__ == "__main__":
    main()
