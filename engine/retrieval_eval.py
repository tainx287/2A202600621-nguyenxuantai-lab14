from typing import List, Dict

class RetrievalEvaluator:
    def __init__(self):
        pass

    def calculate_hit_rate(self, expected_ids: List[str], retrieved_ids: List[str], top_k: int = 3) -> float:
        """
        TODO: Tính toán xem ít nhất 1 trong expected_ids có nằm trong top_k của retrieved_ids không.
        """
        top_retrieved = retrieved_ids[:top_k]
        hit = any(doc_id in top_retrieved for doc_id in expected_ids)
        return 1.0 if hit else 0.0

    def calculate_mrr(self, expected_ids: List[str], retrieved_ids: List[str]) -> float:
        """
        TODO: Tính Mean Reciprocal Rank.
        Tìm vị trí đầu tiên của một expected_id trong retrieved_ids.
        MRR = 1 / position (vị trí 1-indexed). Nếu không thấy thì là 0.
        """
        for i, doc_id in enumerate(retrieved_ids):
            if doc_id in expected_ids:
                return 1.0 / (i + 1)
        return 0.0

    async def score(self, test_case: Dict, response: Dict) -> Dict:
        """
        Đánh giá chất lượng Retrieval.
        Lấy expected_retrieval_ids từ test_case.
        Lấy retrieved_ids từ response của Agent.
        """
        expected_ids = test_case.get("expected_retrieval_ids", [])
        retrieved_ids = response.get("retrieved_ids", [])

        # Nếu case không có expected_ids (out of context), agent không nên retrieve gì.
        # Nếu agent retrieve được gì đó -> fail. Nếu agent không retrieve -> pass (hit = 1, mrr = 1)
        if not expected_ids:
            if not retrieved_ids:
                return {"retrieval": {"hit_rate": 1.0, "mrr": 1.0}}
            else:
                return {"retrieval": {"hit_rate": 0.0, "mrr": 0.0}}

        hit_rate = self.calculate_hit_rate(expected_ids, retrieved_ids, top_k=3)
        mrr = self.calculate_mrr(expected_ids, retrieved_ids)

        return {
            "retrieval": {
                "hit_rate": hit_rate,
                "mrr": mrr
            }
        }
