# Phản tư

1. **Điều gì hiệu quả:** Quy trình khóa `PREREG.json` và `lock.json` trước khi chạy `val` giúp ngăn việc nới ngưỡng sau khi thấy kết quả.
2. **Điều gì chưa hiệu quả:** Chỉ dẫn thêm vào `system_prompt.md` cho cụm `chunk:edge_empty` giúp tăng tổng số bài đạt từ 20/40 lên 25/40, nhưng gây hồi quy 3 bài mới (trong đó có 1 bài protected), dẫn đến bị gate từ chối (`REJECT`).
3. **Bước tiếp theo:** Thu hẹp phạm vi chỉ dẫn để tránh ảnh hưởng các nhóm tác vụ khác, kiểm tra lại trên dev trước khi đề xuất ứng viên mới.
4. **Khai báo công cụ AI:** Có sử dụng trợ lý AI để hỗ trợ viết mã các hàm trong `starter/` theo đúng contract và chạy kiểm thử tự động; toàn bộ kết quả đã được tự chạy kiểm tra lại bằng `pytest` và `run.py`.
