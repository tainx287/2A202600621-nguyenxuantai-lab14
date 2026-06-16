# Báo cáo Thu hoạch Cá nhân (Individual Reflection Report)

*   **Học viên:** Nguyễn Xuân Tài
*   **Mã số sinh viên:** 2A202600621
*   **Học phần:** AI Evaluation & Benchmarking (Day 14 Lab)

---

## 1. Đóng góp Kỹ thuật (Technical Contributions)
Trong bài lab này, tôi đã phụ trách thiết kế và triển khai các thành phần cốt lõi của **AI Evaluation Engine**:
*   **Retrieval Evaluator:** Triển khai các thuật toán đo lường hiệu năng của Vector DB thông qua **Hit Rate** (Top-3) và **MRR** (Mean Reciprocal Rank). Thiết lập cơ chế kiểm định an toàn cho các câu hỏi ngoài phạm vi (out-of-context).
*   **Multi-Judge Consensus Engine:** Triển khai cơ chế đồng thuận bằng cách gọi song song hai model thực tế: **gemini-2.5-flash** (tốc độ nhanh, chi phí thấp) và **gemini-2.5-pro** (khả năng suy luận logic sâu sắc hơn) để chấm điểm chéo độc lập từ 1-5, tính hệ số đồng thuận và tự động giải quyết xung đột bằng phương pháp phạt điểm sàn (Penalty Min).
*   **Bias Detection System:** Viết hàm quét phân phối điểm số để phát hiện *Leniency/Severity Bias* (Judge quá dễ hay quá khó) và *Position Bias* (sự tương quan tuyến tính giữa thứ tự gọi API và điểm số).

---

## 2. Chi tiết về các Khái niệm Đánh giá (Technical Depth)

### a. Hit Rate và MRR (Retrieval Metrics)
*   **Hit Rate (Tỉ lệ trúng):** Đo lường xem tài liệu Ground Truth có xuất hiện trong Top-K tài liệu được tìm kiếm hay không. Hit Rate được tính bằng công thức nhị phân ($1.0$ nếu xuất hiện, $0.0$ nếu không). Chỉ số Hit Rate $96.4\%$ của hệ thống chứng tỏ Vector DB hoạt động rất tốt trong việc khoanh vùng tài liệu.
*   **MRR (Mean Reciprocal Rank):** Đo lường thứ hạng của tài liệu Ground Truth đầu tiên được tìm thấy. Công thức tính cho một test case là:
    $$MRR = \frac{1}{\text{Position}}$$
    Trong đó $\text{Position}$ là vị trí (1-indexed) của tài liệu đúng trong danh sách tìm kiếm. Nếu tài liệu đúng nằm ở vị trí số 1, điểm là $1.0$, nếu nằm ở vị trí số 2, điểm giảm còn $0.5$. Chỉ số MRR đạt **0.96** chứng tỏ hệ thống hầu như luôn trả về tài liệu chính xác nhất ở ngay vị trí đầu tiên.

### b. Agreement Rate và Position Bias (Consensus Metrics)
*   **Agreement Rate (Tỉ lệ Đồng thuận):** Tỉ lệ phần trăm các trường hợp mà hai model Judge cho điểm lệch nhau không quá $1.0$ đơn vị. Chỉ số này của chúng tôi đạt **90.9%**, chứng tỏ tính nhất quán cực kỳ cao giữa hai thế hệ model Flash và Pro khi cùng chấm điểm dựa trên một Rubric chuẩn hóa.
*   **Position Bias (Bias Vị trí):** Hiện tượng điểm số bị ảnh hưởng bởi thứ tự đưa dữ liệu vào LLM (ví dụ: LLM có xu hướng chấm điểm cao hơn cho câu trả lời xuất hiện đầu tiên, hoặc điểm số thay đổi tùy theo vị trí chạy batch). Bằng cách triển khai phân tích hệ số tương quan Pearson giữa số thứ tự câu hỏi và điểm số, tôi đã chứng minh hệ thống không bị ảnh hưởng bởi position bias (Correlation $\approx 0.09$, không đáng kể).

---

## 3. Phân tích Trade-off giữa Chi phí & Chất lượng (Cost vs. Quality)
*   **Chi phí cực thấp:** Việc sử dụng các model thuộc họ Gemini 2.5 mang lại hiệu quả kinh tế vượt trội. Toàn bộ 55 cases chạy qua cả quá trình sinh câu trả lời của Agent và chấm điểm chéo bởi 2 Judge (tổng cộng hơn 165 API calls) chỉ tiêu tốn **$0.00688 USD** (khoảng 170 VNĐ).
*   **Giải pháp tối ưu hóa chi phí:** Trong môi trường sản phẩm thực tế lớn (hàng triệu lượt gọi), chúng ta có thể tối ưu thêm bằng cách:
    1.  Chỉ kích hoạt **gemini-2.5-pro** (Judge thứ hai) khi điểm số của **gemini-2.5-flash** (Judge thứ nhất) rơi vào vùng nhạy cảm (ví dụ: điểm 2.0 hoặc 3.0). Nếu Judge 1 chấm 5.0 tuyệt đối, ta có thể bỏ qua Judge 2 để tiết kiệm 50% chi phí.
    2.  Caching kết quả các câu trả lời trùng lặp để tránh gọi LLM nhiều lần.
