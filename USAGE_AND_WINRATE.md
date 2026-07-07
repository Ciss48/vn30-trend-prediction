# Model là gì, dùng như thế nào, và win rate thực tế

> Bổ sung cho `REPORT.md` (kết quả tổng thể + verdict go/no-go). File này trả lời hai câu hỏi cụ thể: model dự báo cái gì / dùng ra sao, và win rate quan sát được nếu trade đều đặn theo model.

## 1. Model đang dự báo cái gì

Mỗi ngày giao dịch, với **từng mã trong 30 mã VN30**, model đưa ra một **xác suất** trả lời câu hỏi:

> *"Mã này có tăng ≥ +3% trong 10 phiên tới (~2 tuần) không?"*

Ba điều quan trọng:

- Model **không** dự báo giá, không dự báo mã tăng bao nhiêu %, không bắt điểm mua/bán đẹp nhất — chỉ là xác suất vượt ngưỡng +3%/10 phiên.
- Xác suất tuyệt đối khá thấp và sát nhau. Ví dụ ngày dự báo cuối cùng trong tập test (2026-06-18), top-5 của model là GAS, PLX, VRE, BSR, STB với xác suất chỉ ~32–33%. Ngay cả mã "tốt nhất" cũng chỉ ~1/3 khả năng đạt mục tiêu.
- Giá trị nằm ở **xếp hạng tương đối**: mã model chấm cao có tỷ lệ đạt +3% ~35% so với ~28.5% nếu chọn ngẫu nhiên trong cùng cửa sổ. Chênh lệch ~6.5 điểm % đó là toàn bộ "edge" — có thật, nhưng mỏng.

## 2. Cách dùng trong thực tế (đúng chiến lược đã backtest ở Phase 6)

1. Sau giờ đóng cửa phiên t, chạy model → 30 xác suất, xếp hạng.
2. Chọn **top 5**, chia đều vốn (mỗi mã 20%).
3. **Mua tại giá đóng cửa phiên t+1** (không mua cùng ngày có tín hiệu). Mã nào phiên đó tăng/giảm kịch trần ±7% thì bỏ qua (không khớp được lệnh), phần vốn đó giữ tiền mặt.
4. Giữ **10 phiên (~2 tuần)**, rồi chạy lại model và xếp hạng lại: mã vẫn trong top-5 thì giữ nguyên (không tốn phí), mã rớt hạng thì bán, thay bằng mã mới.
5. Chi phí mỗi vòng mua-bán ~0.6% (phí + thuế + trượt giá); T+2.5 nghĩa là mua xong tối thiểu ~3 phiên mới bán được.

Đây là công cụ **chọn rổ cổ phiếu định kỳ 2 tuần/lần**, không phải công cụ trading hàng ngày hay bắt đáy/đỉnh.

## 3. Win rate nếu trade đều đặn — tháng gần nhất (2026-06)

Đo trên `data/processed/predictions.parquet` (dự báo out-of-sample thật): mỗi phiên trong tháng lấy top-5 của model, xem kết quả thực tế 10 phiên sau.

| Thước đo (tháng 06/2026, 14 phiên, 70 lượt chọn) | Kết quả |
|---|---|
| % lượt chọn đạt mục tiêu +3% | **14.3%** |
| % lượt chọn có lãi sau chi phí 0.6% | **25.7%** |
| Lãi/lỗ bình quân mỗi lượt chọn (sau phí) | **−2.34%** |
| Chọn tốt nhất / tệ nhất | VIC +18.5% / LPB −10.8% |

→ Nếu theo model đều đặn tháng vừa rồi: cứ 4 mã mua thì ~3 mã lỗ, bình quân mất ~2.3% mỗi vị thế. Model dồn tiền vào GAS, PLX (14/14 phiên), VIC, BSR — nhóm năng lượng/vol cao — và nhóm này giảm trong tháng đó.

## 4. Bức tranh đầy đủ — cả 24 tháng OOS (2024-07 → 2026-06)

| Thước đo | Giá trị |
|---|---|
| Trung bình % lượt chọn đạt +3% | 34.9% (so với 28.5% nếu chọn ngẫu nhiên) |
| Trung bình % lượt chọn có lãi sau phí | 50.2% |
| Bình quân lãi/lỗ mỗi lượt chọn (sau phí) | +0.92% |
| % kỳ rebalance (2 tuần/kỳ) có lãi | 68.75% |
| Tháng tốt nhất | 2025-07: 60% đạt mục tiêu, bình quân +6.3%/lượt |
| Tháng tệ nhất | 2026-03: 20% đạt mục tiêu, bình quân −6.4%/lượt |

Chi tiết theo từng tháng:

| Tháng | Lượt chọn | Win % (≥+3%) | Win % (net>0) | Lãi/lỗ TB (net) |
|---|---|---|---|---|
| 2024-07 | 115 | 19.1% | 33.9% | −2.50% |
| 2024-08 | 110 | 50.0% | 57.3% | +2.26% |
| 2024-09 | 95 | 26.3% | 62.1% | +0.97% |
| 2024-10 | 115 | 3.5% | 23.5% | −2.82% |
| 2024-11 | 105 | 28.6% | 47.6% | −0.32% |
| 2024-12 | 110 | 28.2% | 44.5% | −0.22% |
| 2025-01 | 85 | 40.0% | 62.4% | +2.06% |
| 2025-02 | 100 | 27.0% | 68.0% | +1.10% |
| 2025-03 | 105 | 14.3% | 26.7% | −1.65% |
| 2025-04 | 100 | 57.0% | 71.0% | +5.71% |
| 2025-05 | 100 | 47.0% | 67.0% | +2.73% |
| 2025-06 | 105 | 52.4% | 71.4% | +3.36% |
| 2025-07 | 115 | 60.0% | 75.7% | +6.28% |
| 2025-08 | 105 | 47.6% | 61.0% | +3.59% |
| 2025-09 | 100 | 41.0% | 52.0% | +2.36% |
| 2025-10 | 115 | 17.4% | 26.1% | −3.51% |
| 2025-11 | 100 | 36.0% | 46.0% | +1.26% |
| 2025-12 | 115 | 53.9% | 65.2% | +4.60% |
| 2026-01 | 100 | 41.0% | 52.0% | −0.25% |
| 2026-02 | 75 | 42.7% | 49.3% | +4.48% |
| 2026-03 | 110 | 20.0% | 21.8% | −6.35% |
| 2026-04 | 100 | 46.0% | 59.0% | +3.28% |
| 2026-05 | 100 | 25.0% | 36.0% | −0.93% |
| 2026-06 | 70 | 14.3% | 25.7% | −2.34% |

## 5. Kết luận

Tháng gần nhất (06/2026) là một trong những tháng tệ nhất của model — cùng nhóm với tháng 03/2026 (cũng thua nặng). Nếu bắt đầu bỏ tiền thật từ đầu 2026, đến giờ danh mục theo model sẽ đang lỗ trong khi VN-Index vẫn tăng. Đây là bằng chứng cụ thể, bằng con số, cho verdict "chưa nên bỏ tiền thật" trong `REPORT.md`: không phải vì model vô dụng (2 năm nó vẫn thắng chọn ngẫu nhiên rõ rệt: 34.9% vs 28.5%, +0.92%/lượt bình quân), mà vì nó thắng/thua theo giai đoạn thị trường (regime-dependent) và hiện tại đang ở giai đoạn thua.

---
*Nguồn dữ liệu: `data/processed/predictions.parquet` (Phase 5 walk-forward OOS predictions). Xem `memory/phase_05_model.md`, `memory/phase_06_backtest.md`, `REPORT.md` để biết bối cảnh đầy đủ.*
