"""Small retrieval regression set, run from this folder or the repository root."""
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
bundle = here if (here / "vault_search.py").is_file() else here.parent / "skills/_references/vault"
sys.path.insert(0, str(bundle))
from vault_search import Vault

queries = [
    ("如何检验光伏预报误差对下游购电调度费用的影响", "预测误差传导驱动的下游调度鲁棒评估"),
    ("库存递推有哪些失效条件", "安全库存-服务水平约束的预测驱动库存递推"),
    ("如何测算补货延迟下的满足率", "提前期参数化的库存-服务可行域扫描"),
    ("怎样检查调度方案对参数扰动是否敏感", "参数敏感度排序驱动的调参优先级"),
    ("如何用同样的条件比较基线与改进方案", "递进方案的基线-变更项-增量收益-新增代价表达"),
    ("图书馆的门朝哪边开", None),
    ("abcxyz12345", None),
]


def main():
    vault = Vault(bundle / "knowledge")
    failures = []
    for query, expected in queries:
        result = vault.recommend(query)
        candidates = result["results"]
        names = [r["name"] for r in candidates]
        print(query, "→", names)
        if result["adopted"] or result["can_change_route"] or any(
            item["decision"] != "pending_human_review" for item in candidates
        ):
            raise RuntimeError("候选越过了人工确认步骤")
        if (expected is None and names) or (expected is not None and expected not in names[:3]):
            failures.append(query)
    if failures:
        raise SystemExit(f"检查失败 {failures}")
    print("PASS", len(queries))


if __name__ == "__main__":
    main()
