import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.stdout.reconfigure(encoding='utf-8')

import asyncio
import json
from dotenv import load_dotenv
load_dotenv(override=True)


from agent.main_agent import MainAgent
from engine.retrieval_eval import RetrievalEvaluator
from engine.llm_judge import LLMJudge
from engine.runner import BenchmarkRunner


async def test_3_cases():
    print("🧪 Test 3 cases dau tien...")
    with open('data/golden_set.jsonl', encoding='utf-8') as f:
        dataset = [json.loads(l) for l in f][:3]
        
    agent = MainAgent()
    evaluator = RetrievalEvaluator()
    judge = LLMJudge()
    runner = BenchmarkRunner(agent, evaluator, judge)
    
    results = await runner.run_all(dataset, batch_size=3)
    
    for r in results:
        print(f"\n❓ Q: {r['test_case']}")
        print(f"✅ A: {r['agent_response'][:80]}...")
        print(f"📊 RAGAS (Retrieval): {r['ragas']}")
        print(f"⚖️  Judge (Final Score): {r['judge']['final_score']}")
        print(f"🤝 Judge (Agreement): {r['judge']['agreement_rate']}")
        print(f"📝 Individual Scores: {r['judge']['individual_scores']}")
        print("-" * 50)

if __name__ == "__main__":
    asyncio.run(test_3_cases())
