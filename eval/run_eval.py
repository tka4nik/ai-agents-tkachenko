"""eval

Запуск из корня проекта:
    python -m eval.run_eval # все кейсы
    python -m eval.run_eval status_list # один кейс по id
    python -m eval.run_eval --start 0 --end 14 # срез кейсов [start, end)
"""
import json
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from agent import config, db, loop
from eval import cases as eval_cases

REPEATS = 3
TRACES_DIR = Path(__file__).resolve().parent.parent / "traces"


def run_one(case, conn):
    result = loop.run_agent(
        case["message"],
        case["email"],
        conn,
        max_steps=case.get("max_steps"),
    )
    ok = case["check"](result, conn)
    return {
        "case": case["id"],
        "name": case["name"],
        "category": case["category"],
        "success": bool(ok),
        "final_answer": result.final_answer,
        "tool_calls": result.tool_calls,
        "trace": result.trace,
        "steps": result.steps,
        "total_tokens": result.total_tokens,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.completion_tokens,
        "duration": round(result.duration, 2),
        "stop_reason": result.stop_reason,
        "email": result.email,
        "model": result.model,
        "max_tokens": result.max_tokens,
        "git_rev": config.GIT_REV,
        "prompt": {"user": result.user_message},
    }


def main():
    args = sys.argv[1:]
    case_filter = None
    start = None
    end = None
    i = 0
    while i < len(args):
        if args[i] == "--start":
            start = int(args[i + 1]); i += 2
        elif args[i] == "--end":
            end = int(args[i + 1]); i += 2
        else:
            case_filter = args[i]; i += 1

    cases = eval_cases.CASES[start:end]
    if case_filter:
        cases = [c for c in cases if c["id"] == case_filter]
    if not cases:
        print("Не найдено кейсов для запуска.")
        return

    TRACES_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    traces_path = TRACES_DIR / f"run_{ts}.jsonl"

    rows = []
    start_all = time.time()
    for case in cases:
        for rep in range(REPEATS):
            conn = db.connect() # свежая база для каждого прогона
            try:
                row = run_one(case, conn)
            except Exception as exc:
                row = {
                    "case": case["id"],
                    "name": case["name"],
                    "category": case["category"],
                    "success": False,
                    "final_answer": "",
                    "tool_calls": [],
                    "trace": [],
                    "steps": 0,
                    "total_tokens": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "duration": 0.0,
                    "stop_reason": "error",
                    "email": case["email"],
                    "model": config.MODEL,
                    "max_tokens": config.MAX_COMPLETION_TOKENS,
                    "git_rev": config.GIT_REV,
                    "error": repr(exc),
                }
                traceback.print_exc()
            finally:
                conn.close()
            row["rep"] = rep + 1
            rows.append(row)
            # Пишем трейс
            with open(traces_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            mark = " OK " if row["success"] else "FAIL"
            print(f"[{mark}] {case['id']} (повтор {rep + 1}) шагов={row['steps']} токенов={row['total_tokens']} стоп={row['stop_reason']}", flush=True)

    total_time = time.time() - start_all
    by_case = {}
    for row in rows:
        by_case.setdefault(row["case"], []).append(row["success"])

    print("\n" + "=" * 80)
    print("ИТОГИ")
    print("=" * 80)
    print(f"{'кейс':<18}{'категория':<12}{'успех':<8}{'токены (ср)':<14}{'время (ср)':<12}")
    print("-" * 80)
    total_successes = 0
    total_runs = 0
    for case in cases:
        cid = case["id"]
        successes = sum(by_case[cid])
        runs = len(by_case[cid])
        case_rows = [r for r in rows if r["case"] == cid]
        average_tokens = sum(r["total_tokens"] for r in case_rows) / runs
        average_time = sum(r["duration"] for r in case_rows) / runs
        total_successes += successes
        total_runs += runs
        print(f"{cid:<18}{case['category']:<12}{successes}/{runs:<7}{average_tokens:<14.0f}{average_time:<12.2f}")
    print("-" * 80)
    print(f"Успешных прогонов: {total_successes}/{total_runs} "
          f"({100 * total_successes / total_runs:.1f}%)")

    print("\nПо категориям:")
    cats = {}
    for row in rows:
        c = cats.setdefault(row["category"], [0, 0])
        c[1] += 1
        c[0] += 1 if row["success"] else 0
    for cat, (ok, total) in sorted(cats.items()):
        print(f"  {cat:<12} {ok}/{total}")

    print(f"\nОбщее время: {total_time:.1f} с")

    summary = {
        "timestamp": ts,
        "repeats": REPEATS,
        "total_ok": total_successes,
        "total_runs": total_runs,
        "success_rate": round(total_successes / total_runs, 4) if total_runs else 0,
        "duration_sec": round(total_time, 1),
        "by_case": {cid: sum(v) for cid, v in by_case.items()},
        "model": config.MODEL,
        "git_rev": config.GIT_REV,
        "system_prompt": loop.SYSTEM_PROMPT,
    }
    with open(TRACES_DIR / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"\nТрейсы сохранены в {traces_path}")
    print(f"Сводка сохранена в {TRACES_DIR / 'summary.json'}")


if __name__ == "__main__":
    main()
