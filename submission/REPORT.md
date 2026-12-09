# Báo cáo quyết định

- **Lý do chọn ngưỡng trước val:** Chọn `min_net_gain=4`, `max_broken=2`, `max_protected_broken=0`, `max_token_increase_pct=20`, `max_critical=0`, `alpha=0.10`, `require_significance=false`, `smoke_required=3` nhằm đảm bảo cải thiện ròng rõ rệt trên tập val 40 tác vụ, không làm hỏng các tác vụ protected và kiểm soát chi phí token.
- **Giả thuyết và bằng chứng dev:** Cụm `chunk:edge_empty` gồm 3 tác vụ (`dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`) đều qua test công khai nhưng trượt evaluator ở nhãn `edge_empty` do bỏ sót kiểm tra đầu vào rỗng và kích thước không dương.
- **Kết quả gate và quyết định:** Ứng viên `v1` đạt 25/40 trên val (so với 20/40 của `v0`), nhưng gate trả `REJECT` (mã thoát 1) vì số bài hỏng mới là 3 (vượt ngưỡng 2) và có 1 bài protected bị hỏng (vượt ngưỡng 0). Hệ thống giữ nguyên `ACTIVE` ở `v0` và đã diễn tập rollback thành công (`smoke 3/3`).

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
| Lý do chọn ngưỡng trước val | _(điền)_ |
| Có dùng ứng viên mẫu hoặc sửa tay không | _(điền)_ |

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
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | _(điền)_ |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
