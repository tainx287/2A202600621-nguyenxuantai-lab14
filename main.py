import os
import sys
import asyncio
import json
import time
from dotenv import load_dotenv

# Ensure local path is used
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')
load_dotenv(override=True)

from agent.main_agent import MainAgent
from engine.retrieval_eval import RetrievalEvaluator
from engine.llm_judge import LLMJudge
from engine.runner import BenchmarkRunner

async def run_benchmark_with_results(agent_version: str):
    print(f"\n🚀 Khởi động Benchmark cho {agent_version}...")

    if not os.path.exists("data/golden_set.jsonl"):
        print("❌ Thiếu data/golden_set.jsonl. Hãy chạy 'python data/synthetic_gen.py' trước.")
        return None, None

    with open("data/golden_set.jsonl", "r", encoding="utf-8") as f:
        dataset = [json.loads(line) for line in f if line.strip()]

    if not dataset:
        print("❌ File data/golden_set.jsonl rỗng. Hãy tạo ít nhất 1 test case.")
        return None, None

    # V1 runs with mock model logic, V2 runs with Gemini LLM logic
    model_name = "mock" if agent_version == "Agent_V1_Base" else "gemini-2.5-flash"
    agent = MainAgent(model=model_name)
    evaluator = RetrievalEvaluator()
    judge = LLMJudge()
    runner = BenchmarkRunner(agent, evaluator, judge)
    
    # We use a batch size of 5 to run concurrently and fast
    results = await runner.run_all(dataset, batch_size=5)

    total = len(results)
    
    # Detect bias on the batch
    bias_report = judge.detect_bias(results)

    summary = {
        "metadata": {
            "version": agent_version, 
            "total": total, 
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        },
        "metrics": {
            "avg_score": sum(r["judge"]["final_score"] for r in results) / total,
            "hit_rate": sum(r["ragas"]["retrieval"]["hit_rate"] for r in results) / total,
            "mrr": sum(r["ragas"]["retrieval"]["mrr"] for r in results) / total,
            "agreement_rate": sum(r["judge"]["agreement_rate"] for r in results) / total,
            "avg_latency_sec": sum(r["latency"] for r in results) / total,
            "total_tokens_used": sum(r.get("metadata", {}).get("tokens_used", 0) for r in results),
            "total_cost_usd": sum(r.get("metadata", {}).get("cost_usd", 0.0) for r in results)
        },
        "bias_analysis": bias_report
    }
    return results, summary

async def main():
    v1_results, v1_summary = await run_benchmark_with_results("Agent_V1_Base")
    v2_results, v2_summary = await run_benchmark_with_results("Agent_V2_Optimized")
    
    if not v1_summary or not v2_summary:
        print("❌ Không thể chạy Benchmark. Kiểm tra lại data/golden_set.jsonl.")
        return

    print("\n📊 --- KẾT QUẢ SO SÁNH (REGRESSION) ---")
    v1_score = v1_summary["metrics"]["avg_score"]
    v2_score = v2_summary["metrics"]["avg_score"]
    delta = v2_score - v1_score
    print(f"V1 Base Avg Score      : {v1_score:.2f}")
    print(f"V2 Optimized Avg Score : {v2_score:.2f}")
    print(f"Delta                  : {'+' if delta >= 0 else ''}{delta:.2f}")
    print(f"V2 Hit Rate            : {v2_summary['metrics']['hit_rate'] * 100:.1f}%")
    print(f"V2 MRR                 : {v2_summary['metrics']['mrr']:.2f}")
    print(f"V2 Agreement Rate      : {v2_summary['metrics']['agreement_rate'] * 100:.1f}%")
    print(f"V2 Avg Latency (sec)   : {v2_summary['metrics']['avg_latency_sec']:.2f}s")
    print(f"V2 Total Tokens Used   : {v2_summary['metrics']['total_tokens_used']}")
    print(f"V2 Total Cost (USD)    : ${v2_summary['metrics']['total_cost_usd']:.5f}")
    print(f"V2 Bias Analysis       : {v2_summary['bias_analysis']}")

    # Regression Gate rule:
    # 1. Delta must not drop by more than 0.05 (delta >= -0.05)
    # 2. V2 score must be a decent level (e.g. >= 3.0 out of 5.0)
    # 3. Hit Rate must be acceptable (e.g. >= 0.7)
    
    is_regression = delta < -0.05
    meets_quality = v2_score >= 3.0 and v2_summary["metrics"]["hit_rate"] >= 0.7
    
    approved = meets_quality and not is_regression

    # Put regression results into v2_summary to be saved to summary.json
    v2_summary["regression"] = {
        "v1_avg_score": v1_score,
        "v2_avg_score": v2_score,
        "delta": delta,
        "is_regression": is_regression,
        "meets_quality": meets_quality,
        "decision": "APPROVE" if approved else "BLOCK RELEASE (ROLLBACK)"
    }

    os.makedirs("reports", exist_ok=True)
    with open("reports/summary.json", "w", encoding="utf-8") as f:
        json.dump(v2_summary, f, ensure_ascii=False, indent=2)
    with open("reports/benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(v2_results, f, ensure_ascii=False, indent=2)

    if approved:
        print("\n✅ QUYẾT ĐỊNH: CHẤP NHẬN BẢN CẬP NHẬT (APPROVE)")
    else:
        print("\n❌ QUYẾT ĐỊNH: TỪ CHỐI / HOÀN TÁC (BLOCK RELEASE / ROLLBACK)")

if __name__ == "__main__":
    asyncio.run(main())
