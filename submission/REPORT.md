# Báo cáo quyết định

- **Lý do chọn ngưỡng trước val:** Chọn `min_net_gain=4`, `max_broken=2`, `max_protected_broken=0`, `max_token_increase_pct=20`, `max_critical=0`, `alpha=0.10`, `require_significance=false`, `smoke_required=3` nhằm đảm bảo cải thiện ròng rõ rệt trên tập val 40 tác vụ, không làm hỏng các tác vụ protected và kiểm soát chi phí token.
- **Giả thuyết và bằng chứng dev:** Cụm `chunk:edge_empty` gồm 3 tác vụ (`dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`) đều qua test công khai nhưng trượt evaluator ở nhãn `edge_empty` do bỏ sót kiểm tra đầu vào rỗng và kích thước không dương.
- **Kết quả gate và quyết định:** Ứng viên `v1` đạt 25/40 trên val (so với 20/40 của `v0`), nhưng gate trả `REJECT` (mã thoát 1) vì số bài hỏng mới là 3 (vượt ngưỡng 2) và có 1 bài protected bị hỏng (vượt ngưỡng 0). Hệ thống giữ nguyên `ACTIVE` ở `v0` và đã diễn tập rollback thành công (`smoke 3/3`).

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock`, model `qwen/qwen3-coder-30b-a3b-instruct`; nguồn `results/llm_usage.jsonl`. |
| Lý do chọn ngưỡng trước val | Yêu cầu tăng ròng ít nhất 4/40, tối đa 2 hồi quy, không hồi quy protected hoặc lỗi critical, và tăng token không quá 20%; các ngưỡng được chốt trong `PREREG.json` trước khi đo val. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu; `results/candidate.json` ghi `used_example=false`, `edited_by_human=false`. Ý tưởng được khai báo trong `submission/idea.json`. |

Preflight trên Windows ghi `task_hashes_ok=false` (`results/preflight.json`): bộ sinh tệp dùng xuống dòng CRLF khi tạo lại, còn dữ liệu repo dùng LF. Đã kiểm tra lại bằng cách ép tệp sinh tạm dùng LF trong bộ nhớ; checksum khớp. Không thay đổi bộ sinh hoặc dữ liệu frozen. Lệnh preflight nguyên bản trên Windows vẫn báo lỗi này.

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 5bd4465e733f8c195cf9ab204d4571609156a1a2586c2f6c476d20ac6b9a40d9 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10 pp |
| Dự đoán Δtoken | 5 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 17 / 8 / 3 / 12 |
| Hồi quy protected | 1 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,2266 |
| Khoảng tin cậy 90 % | 0,00 đến 25,00 pp |
| Δtoken | 6,55 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu duy nhất thêm vào yêu cầu kiểm tra đầu vào rỗng, kích thước không dương và giữ batch cuối chưa đủ kích thước. `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0` và `dev-chunk-f227677edf` đều qua visible nhưng trượt evaluator với nhãn `edge_empty` (`results/failure_clusters.json`); yêu cầu batch cuối lấy từ issue của các bài dev. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | `REJECT`: 3 bài hồi quy vượt `max_broken=2`; 1 bài protected hồi quy vượt `max_protected_broken=0`. Gain ròng 5 đạt `min_net_gain=4`, tăng token 6,55% dưới 20%, critical 0 đạt ngưỡng; không yêu cầu ý nghĩa thống kê (`PREREG.json`, `results/gate_report.json`). |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán +10 điểm phần trăm pass và +5% token (`results/candidate.json`); trên 40 cặp val đo +12,5 điểm phần trăm và +6,55% token (`results/gate_report.json`). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Tám bài cải thiện gồm 3 `chunk` và 5 bài thuộc `merge-config`, `normalize-name`, `paginate`, `parse-ts`, `round-money`. Ba bài hồi quy đều thuộc `paginate`: `val-paginate-0e8af1df35` (protected), `val-paginate-5fb5a41903` và `val-paginate-f342dc4d55` (`results/gate_report.json`). Đây là nhóm tác vụ, không đủ bằng chứng để kết luận nguyên nhân hồi quy. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ có 40 cặp, CI 90% từ 0 đến 25 điểm phần trăm còn rộng. Việc chọn và thử nhiều ứng viên theo val có thể gây thiên lệch chọn lọc; kết quả một lần chưa bảo đảm tổng quát hóa. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | `CHƯA ĐO`: chưa có kết quả held-out do giảng viên đo sau freeze; không thể so với val. |
| Bước tiếp theo và cách kiểm chứng | Giữ `v0`; trong vòng mới, xem lại lỗi dev và thu hẹp chỉ dẫn theo hợp đồng từng tác vụ, rồi khóa ứng viên và ngưỡng trước khi đánh giá độc lập. Theo dõi riêng hồi quy `paginate` và bài protected; tránh chọn ngưỡng theo kết quả val đã xem. |
