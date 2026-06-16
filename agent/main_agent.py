"""
agent/main_agent.py
===================
Agent mô phỏng kiến trúc RAG đơn giản.

SCHEMA BẮT BUỘC (Bước 2 - Chốt chặn cấu trúc):
Hàm query() PHẢI trả về đúng format sau để toàn bộ
engine (RetrievalEval, LLMJudge, Runner) không bị KeyError:

{
    "answer": str,
    "retrieved_ids": List[str],    ← BẮT BUỘC cho Hit Rate & MRR
    "contexts": List[str],         ← BẮT BUỘC cho Judge evaluation
    "metadata": {
        "model": str,
        "tokens_used": int,
        "cost_usd": float,
        "sources": List[str]
    }
}

Sinh viên thay thế phần _retrieve() và _generate() bằng
Agent thực tế (vector search + LLM call) ở các bước sau.
"""

import asyncio
import random
from typing import List, Dict

# Knowledge Base giả lập (phải khớp với doc IDs trong golden_set.jsonl)
MOCK_KNOWLEDGE_BASE = {
    "doc_001": "Khách hàng có thể đổi trả hàng trong vòng 30 ngày kể từ ngày mua. Sản phẩm phải còn nguyên tem, nhãn và chưa qua sử dụng. Hoàn tiền sẽ được xử lý trong 5-7 ngày làm việc.",
    "doc_002": "Để đặt lại mật khẩu: vào trang đăng nhập, chọn 'Quên mật khẩu', nhập email và kiểm tra hộp thư. Link đặt lại có hiệu lực 15 phút.",
    "doc_003": "Giao hàng tiêu chuẩn: 3-5 ngày làm việc, miễn phí cho đơn hàng trên 500.000 VND. Giao hàng nhanh: 1-2 ngày, phí 50.000 VND.",
    "doc_004": "Thành viên VIP Gold: chi tiêu tích lũy từ 10 triệu VND/năm. Quyền lợi: giảm 10% mọi đơn hàng, giao hàng miễn phí không giới hạn.",
    "doc_005": "Bảo hành tiêu chuẩn 12 tháng cho tất cả sản phẩm điện tử. Bảo hành mở rộng 24 tháng có thể đăng ký trong 30 ngày, phí 5% giá trị sản phẩm.",
    "doc_006": "Chấp nhận: Thẻ tín dụng (Visa, Mastercard, JCB), Ví điện tử (MoMo, ZaloPay, VNPay), COD tối đa 5 triệu VND. Trả góp 0% cho đơn từ 3 triệu VND.",
    "doc_007": "Đơn hàng có thể hủy miễn phí trong 2 giờ sau khi đặt. Sau 2 giờ nếu chưa xử lý: phí hủy 50.000 VND. Đơn đang vận chuyển không thể hủy.",
    "doc_008": "Hotline: 1800-1234 (miễn phí, 8:00-22:00). Email: support@company.com. Live Chat 8:00-20:00. VIP: đường dây 1800-5678, hỗ trợ 24/7.",
    "doc_009": "Gửi khiếu nại qua email complaints@company.com. Xử lý trong 2-3 ngày, tranh chấp phức tạp 7 ngày. Cam kết giải quyết 100% khiếu nại trong 14 ngày.",
    "doc_010": "Thông tin cá nhân mã hóa SSL 256-bit. Kích hoạt 2FA tại Cài đặt > Bảo mật. Báo cáo xâm phạm: security@company.com.",
}

# Giá token GPT-4o-mini (USD per 1K tokens - tham khảo OpenAI pricing)
PRICE_PER_1K_INPUT_TOKENS = 0.00015
PRICE_PER_1K_OUTPUT_TOKENS = 0.00060


class MainAgent:
    """
    Agent mô phỏng RAG pipeline với schema chuẩn.
    
    Để nâng cấp lên Agent thực tế:
    1. Thay _retrieve() bằng vector search (FAISS, Chroma, Pinecone...)
    2. Thay _generate() bằng LLM API call (OpenAI, Anthropic...)
    3. Giữ nguyên schema output của query() — KHÔNG ĐỔI FORMAT
    """

    def __init__(self, model: str = "gpt-4o-mini"):
        self.name = "SupportAgent-v1"
        self.model = model

    def _retrieve(self, question: str) -> tuple[List[str], List[str]]:
        """
        Mock retrieval: giả lập vector search bằng keyword matching đơn giản.
        
        Returns:
            - retrieved_ids: danh sách doc ID theo thứ tự relevance (quan trọng cho MRR)
            - contexts: nội dung tương ứng của từng doc
        
        TODO (nâng cao): thay bằng vector similarity search thật.
        """
        question_lower = question.lower()

        # Keyword mapping đơn giản để simulate retrieval có chủ đích
        keyword_map = {
            "đổi": ["doc_001"], "trả hàng": ["doc_001"], "hoàn tiền": ["doc_001", "doc_007"],
            "mật khẩu": ["doc_002"], "đăng nhập": ["doc_002", "doc_010"],
            "giao hàng": ["doc_003"], "vận chuyển": ["doc_003"],
            "vip": ["doc_004"], "thành viên": ["doc_004"],
            "bảo hành": ["doc_005"],
            "thanh toán": ["doc_006"], "thẻ": ["doc_006"], "momo": ["doc_006"],
            "hủy": ["doc_007"], "hủy đơn": ["doc_007"],
            "hotline": ["doc_008"], "liên hệ": ["doc_008"], "hỗ trợ": ["doc_008"],
            "khiếu nại": ["doc_009"],
            "bảo mật": ["doc_010"], "2fa": ["doc_010"], "xác thực": ["doc_010"],
        }

        matched_ids = []
        for keyword, doc_ids in keyword_map.items():
            if keyword in question_lower:
                for doc_id in doc_ids:
                    if doc_id not in matched_ids:
                        matched_ids.append(doc_id)

        # Nếu không match keyword nào → không tìm thấy tài liệu liên quan
        if not matched_ids:
            return [], []

        # Lấy context tương ứng
        contexts = [MOCK_KNOWLEDGE_BASE[doc_id] for doc_id in matched_ids]
        return matched_ids, contexts

    async def _generate(self, question: str, contexts: List[str]) -> tuple[str, int]:
        """
        Sinh câu trả lời từ context sử dụng Gemini API.
        """
        import os
        from dotenv import load_dotenv
        load_dotenv(override=True)
        api_key = os.getenv("GEMINI_API_KEY")
        
        if not api_key or self.model == "mock":
            # Fallback to mock generation if api_key is missing or model is mock
            if not contexts:
                return "Xin lỗi, tôi không tìm thấy thông tin liên quan đến câu hỏi của bạn trong tài liệu hiện tại.", 20
            context_summary = " | ".join(contexts[:2])
            return f"Dựa trên tài liệu hỗ trợ: {context_summary[:300]}...", 100

        # Nếu không có context (out-of-context), từ chối trả lời lịch sự
        if not contexts:
            answer = "Xin lỗi, tôi không tìm thấy thông tin liên quan đến câu hỏi của bạn trong tài liệu hiện tại. Vui lòng liên hệ hotline 1800-1234 để được hỗ trợ trực tiếp."
            tokens_used = len(question.split()) + len(answer.split())
            return answer, tokens_used

        # RAG prompt
        context_str = "\n\n".join(contexts)
        prompt = f"""Bạn là một nhân viên hỗ trợ khách hàng (IT Support Helpdesk) vô cùng chuyên nghiệp và lịch sự.
Hãy trả lời câu hỏi của khách hàng một cách chi tiết, chính xác dựa trên thông tin hỗ trợ dưới đây.
Nếu thông tin hỗ trợ không đủ hoặc không liên quan, hãy từ chối một cách khéo léo.
Câu trả lời phải tự nhiên bằng tiếng Việt.

Thông tin hỗ trợ:
{context_str}

Câu hỏi của khách hàng: {question}
Trả lời:"""

        def _call_gemini():
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(
                model_name="gemini-2.5-flash",
                generation_config=genai.types.GenerationConfig(temperature=0.2)
            )
            response = model.generate_content(prompt)
            # Trích xuất số token
            try:
                tokens = model.count_tokens(prompt + response.text).total_tokens
            except:
                tokens = len(prompt.split()) + len(response.text.split())
            return response.text, tokens

        try:
            loop = asyncio.get_event_loop()
            answer, tokens_used = await loop.run_in_executor(None, _call_gemini)
            return answer.strip(), tokens_used
        except Exception as e:
            print(f"  [WARN] Agent LLM generation failed: {e}")
            # Fallback
            context_summary = " | ".join(contexts[:2])
            return f"Dựa trên tài liệu hỗ trợ của chúng tôi: {context_summary[:300]}...", 100

    async def query(self, question: str) -> Dict:
        """
        Entry point chính — SCHEMA NÀY KHÔNG ĐƯỢC THAY ĐỔI.
        
        Args:
            question: câu hỏi của người dùng
            
        Returns:
            Dict với các trường BẮT BUỘC:
            - answer (str)
            - retrieved_ids (List[str])  ← Runner dùng cho RetrievalEval
            - contexts (List[str])       ← Runner dùng cho LLMJudge
            - metadata (Dict)            ← Runner dùng cho Cost Tracker
        """
        # Giả lập độ trễ mạng/LLM (0.1 - 0.5s)
        await asyncio.sleep(random.uniform(0.1, 0.5))

        # 1. Retrieval
        retrieved_ids, contexts = self._retrieve(question)

        # 2. Generation
        answer, tokens_used = await self._generate(question, contexts)

        # 3. Tính chi phí ước tính
        cost_usd = round(
            (tokens_used * 0.7 / 1000) * PRICE_PER_1K_INPUT_TOKENS
            + (tokens_used * 0.3 / 1000) * PRICE_PER_1K_OUTPUT_TOKENS,
            8,
        )

        # ─── SCHEMA BẮT BUỘC ── KHÔNG THAY ĐỔI CẤU TRÚC NÀY ───────────────
        return {
            "answer": answer,
            "retrieved_ids": retrieved_ids,          # List[str] — cho Hit Rate/MRR
            "contexts": contexts,                     # List[str] — cho Judge eval
            "metadata": {
                "model": self.model,
                "tokens_used": tokens_used,
                "cost_usd": cost_usd,
                "sources": [f"{rid}.pdf" for rid in retrieved_ids],
            },
        }
        # ────────────────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────────────────────────
# Test nhanh schema (chạy: python agent/main_agent.py)
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import json

    agent = MainAgent()

    test_questions = [
        "Làm thế nào để đổi trả hàng?",
        "Tôi quên mật khẩu phải làm sao?",
        "Thủ đô của Pháp là gì?",  # Out-of-context test
    ]

    async def test():
        print("🧪 Test Agent Schema...\n")
        for q in test_questions:
            resp = await agent.query(q)
            print(f"❓ Q: {q}")
            print(f"✅ answer        : {resp['answer'][:80]}...")
            print(f"📂 retrieved_ids : {resp['retrieved_ids']}")
            print(f"📄 contexts count: {len(resp['contexts'])}")
            print(f"💰 cost_usd      : ${resp['metadata']['cost_usd']}")
            print(f"🔢 tokens_used   : {resp['metadata']['tokens_used']}")
            print("-" * 60)

        print("\n✅ Schema validation:")
        resp = await agent.query("Test câu hỏi bảo hành")
        required_keys = ["answer", "retrieved_ids", "contexts", "metadata"]
        for key in required_keys:
            status = "✅" if key in resp else "❌"
            print(f"  {status} '{key}' present")

        meta_keys = ["model", "tokens_used", "cost_usd", "sources"]
        for key in meta_keys:
            status = "✅" if key in resp.get("metadata", {}) else "❌"
            print(f"  {status} metadata.'{key}' present")

    asyncio.run(test())
