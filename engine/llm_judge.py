import asyncio
import json
import os
import re
from typing import Dict, Any

class LLMJudge:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        # Define rubrics
        self.rubric = """
Cham diem cau tra loi tu 1 den 5 dua tren do chinh xac so voi Ground Truth:
5 = Chinh xac hoan toan, day du, chuyen nghiep
4 = Dung nhung thieu mot vai chi tiet nho
3 = Tra loi duoc nhung co loi nho hoac khong day du
2 = Co mot phan dung nhung chu yeu sai hoac hallucination nhe
1 = Sai hoan toan hoac hallucination nang, tra loi sai lech hoan toan Ground Truth

TRA VE DUY NHAT MOT SO NGUYEN (tu 1 den 5), khong giai thich gi them.
"""

    async def _call_judge(self, model_name: str, question: str, answer: str, ground_truth: str) -> int:
        if not self.api_key:
            return 4 # Mock fallback

        prompt = f"""{self.rubric}
Cau hoi: {question}
Ground Truth: {ground_truth}
Cau tra loi cua Agent: {answer}
Diem:"""
        
        def _call_gemini():
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(
                model_name=model_name,
                generation_config=genai.types.GenerationConfig(temperature=0.1)
            )
            response = model.generate_content(prompt)
            return response.text

        try:
            loop = asyncio.get_event_loop()
            raw_text = await loop.run_in_executor(None, _call_gemini)
            
            # Parse score from text
            match = re.search(r'\d+', raw_text)
            if match:
                score = int(match.group())
                return max(1, min(5, score))
            return 3
        except Exception as e:
            print(f"  [WARN] Judge with model {model_name} failed: {e}")
            return 3

    async def evaluate_multi_judge(self, question: str, answer: str, ground_truth: str) -> Dict[str, Any]:
        """
        Gọi 2 Judge khác nhau (gemini-2.5-flash và gemini-2.5-pro).
        Tính toán sự sai lệch và agreement.
        """
        # Goi 2 judge song song dung 2 model khac nhau
        score_a, score_b = await asyncio.gather(
            self._call_judge("gemini-2.5-flash", question, answer, ground_truth),
            self._call_judge("gemini-2.5-pro", question, answer, ground_truth)
        )
        
        avg_score = (score_a + score_b) / 2
        
        # Agreement logic: if diff <= 1 -> agree (1.0), else disagree (0.0)
        diff = abs(score_a - score_b)
        agreement = 1.0 if diff <= 1 else 0.0
        
        # Conflict resolution
        final_score = avg_score
        if diff > 1:
            # Nếu lệch > 1, có thể gọi judge thứ 3, nhưng ở đây dùng min để penalize
            final_score = min(score_a, score_b)
            
        return {
            "final_score": final_score,
            "agreement_rate": agreement,
            "individual_scores": {"judge_a": score_a, "judge_b": score_b}
        }

    def detect_bias(self, results: list[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Quét qua một batch kết quả để phát hiện bias:
        - Leniency/Severity Bias: Kiểm tra xem điểm trung bình có quá cao (>4.5) hoặc quá thấp (<2.0) hay không.
        - Position Bias: Kiểm tra xem có sự tương quan giữa thứ tự chạy câu hỏi trong batch với kết quả điểm số hay không.
        """
        if not results:
            return {"status": "no_data"}

        scores = []
        for r in results:
            judge_data = r.get("judge", {})
            if isinstance(judge_data, dict) and "final_score" in judge_data:
                scores.append(judge_data["final_score"])

        if not scores:
            return {"status": "no_scores"}

        avg_score = sum(scores) / len(scores)

        # 1. Phát hiện Leniency/Severity Bias
        bias_type = "normal"
        if avg_score > 4.5:
            bias_type = "leniency_bias (too lenient)"
        elif avg_score < 2.0:
            bias_type = "severity_bias (too severe)"

        # 2. Phát hiện Position Bias
        n = len(scores)
        position_bias_detected = False
        correlation = 0.0
        if n > 1:
            indices = list(range(n))
            mean_index = sum(indices) / n
            mean_score = avg_score
            num = sum((indices[i] - mean_index) * (scores[i] - mean_score) for i in range(n))
            den_idx = sum((indices[i] - mean_index) ** 2 for i in range(n))
            den_score = sum((scores[i] - mean_score) ** 2 for i in range(n))
            if den_idx > 0 and den_score > 0:
                correlation = num / ((den_idx * den_score) ** 0.5)
                if abs(correlation) > 0.5:
                    position_bias_detected = True

        return {
            "avg_score": avg_score,
            "leniency_severity_bias": bias_type,
            "correlation_index_score": correlation,
            "position_bias_detected": position_bias_detected
        }

