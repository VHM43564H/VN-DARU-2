# Thông báo đính chính kho lưu trữ báo cáo tuần / Dated Erratum for Archived Weekly Reports (`2026-12-20`)

- **Ngày ban hành đính chính / Erratum Date:** `2026-12-20` (`20/12/2026`)
- **Phạm vi áp dụng / Affected Archived Reports (6 files):**
  1. [`VN_DARU_Report_2026-11-23.md`](../VN_DARU_Report_2026-11-23.md) ([Bản gốc nguyên trạng / Verbatim Original](../originals/VN_DARU_Report_2026-11-23.orig.md))
  2. [`VN_DARU_Report_2026-11-23_EN.md`](../VN_DARU_Report_2026-11-23_EN.md) ([Verbatim Original](../originals/VN_DARU_Report_2026-11-23_EN.orig.md))
  3. [`VN_DARU_Report_2026-11-30.md`](../VN_DARU_Report_2026-11-30.md) ([Bản gốc nguyên trạng / Verbatim Original](../originals/VN_DARU_Report_2026-11-30.orig.md))
  4. [`VN_DARU_Report_2026-11-30_EN.md`](../VN_DARU_Report_2026-11-30_EN.md) ([Verbatim Original](../originals/VN_DARU_Report_2026-11-30_EN.orig.md))
  5. [`VN_DARU_Report_2026-12-07.md`](../VN_DARU_Report_2026-12-07.md) ([Bản gốc nguyên trạng / Verbatim Original](../originals/VN_DARU_Report_2026-12-07.orig.md) · [Bản kết xuất đã sửa mẫu câu / Corrected Revision](../VN_DARU_Report_2026-12-07_rev1.md))
  6. [`VN_DARU_Report_2026-12-07_EN.md`](../VN_DARU_Report_2026-12-07_EN.md) ([Verbatim Original](../originals/VN_DARU_Report_2026-12-07_EN.orig.md) · [Corrected Revision](../VN_DARU_Report_2026-12-07_EN_rev1.md))
- **Tình trạng bộ dữ liệu nghiên cứu cố định (`v2.3.5`):** **Không thay đổi** bất kỳ byte nào của tệp nghiên cứu cố định 308 tuần (`VN_DARU_v23_Weekly_308wks.csv`, SHA-256 `965a992bd63db0b654f8cb98d93dfcaad504c33908e7586a8f10561e7bb6bafd`, Zenodo DOI `10.5281/zenodo.24855725`). Các bản lưu trữ cũ được giữ nguyên văn lịch sử (không tái tạo lại bằng dữ liệu hôm nay) và gắn thông báo đính chính hai chiều.

---

## 1. Nội dung đính chính (Tiếng Việt)

Qua kiểm toán độc lập mã nguồn sinh báo cáo tự động (`scripts/generate_weekly_report.py` trước bản sửa ngày `20/12/2026`), hai lỗi tại tầng mẫu câu tự động đã được xác định và khắc phục tận nguồn:

1. **Danh sách mã câu hỏi pháp lý còn mở (`OPEN`) bị gán chuỗi cố định có mã `Q16` (thiếu `Q12`):**
   - Trong cả 6 tệp báo cáo lưu trữ của ba kỳ tuần bắt đầu `2026-11-23`, `2026-11-30` và `2026-12-07`, tổng số câu hỏi mở (`7 / 19`) và số câu hỏi đã quy định (`12 / 19`) là **đúng**, nhưng chuỗi liệt kê mã câu hỏi trong lời bình tự động bị viết cứng thành `Q03, Q07, Q10b, Q11, Q14b, Q14c, Q16`.
   - Đối chiếu với bảng 19 câu hỏi pháp lý tại mốc rà soát thủ công ngày `29/11/2026` (`tab_licensing_open_questions_ledger.csv`, SHA-256 `2606f742...`), bảng 19 câu hỏi không có mã `Q16`; **7 mã câu hỏi đang mở (`OPEN`) đúng là: `Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c`**.

2. **Câu so sánh trung bình 4 tuần với khoảng hậu nghiệm Jeffreys 95% gộp 13 tuần tại nhánh `else`:**
   - Mẫu câu cũ so sánh bình quân điểm tuần 4 tuần (`ma4_daru`) với khoảng hậu nghiệm Jeffreys 95% của tỷ suất gộp 13 tuần (`[ci13_lo; ci13_hi]`) — hai đại lượng khác công thức gộp và hai cửa sổ chồng lấn. Nghiêm trọng hơn, khi tổng số bài DARU trong 4 tuần nhỏ hơn 4 (`n_daru_4w < 4`), nhánh `else` tự động in rằng bình quân 4 tuần *"nằm trong khoảng Jeffreys 95% gộp 13 tuần"* mà không kiểm tra vị trí số học thực tế:
     - **Kỳ tuần `2026-11-23` (`23–29/11/2026`):** `ma4_daru = 43,26` (`n_4w = 3`), khoảng gộp 13 tuần `[37,04; 105,54]` (số học nằm giữa hai cận, nhưng trộn hai đại lượng khác cách tính).
     - **Kỳ tuần `2026-11-30` (`30/11–06/12/2026`, bản lưu ngày `11/12/2026`):** `ma4_daru = 57,30` (`n_4w = 4` trước khi sửa bộ trích xuất thân bài `v2.4.3`), khoảng gộp 13 tuần `[29,61; 91,72]` (trộn hai đại lượng khác cách tính).
     - **Kỳ tuần `2026-12-07` (`07–13/12/2026`, bản lưu ngày `19/12/2026`):** `ma4_daru = 14,92` (`n_4w = 1`) **thấp hơn cận dưới** của khoảng hậu nghiệm Jeffreys 95% cho tỷ suất gộp 13 tuần (`40,36`, khoảng `[19,97; 73,66]`; bình quân điểm tuần 13 tuần là `41,01`), nên câu *"trung bình 4 tuần (14.92) nằm trong khoảng Jeffreys 95% gộp 13 tuần ([19.97; 73.66])"* là **sai số học**.
   - **Biện pháp khắc phục từ ngày `20/12/2026`:** Đã loại bỏ hoàn toàn phép so sánh 4 tuần với khoảng 13 tuần khỏi lời bình tự động; tách bạch rõ **bình quân điểm tuần 13 tuần (`ma13_daru`)** và **chỉ số tỷ suất gộp 13 tuần (`pooled13_daru`)** đi kèm khoảng hậu nghiệm Jeffreys 95%; đọc động danh sách `open_question_ids` và ngày rà soát từ sổ đăng ký rà soát pháp lý đã duyệt.

---

## 2. English Summary of Erratum

An independent code audit of `scripts/generate_weekly_report.py` on `2026-12-20` identified and fixed two template-generation bugs affecting the six archived Markdown reports for ISO weeks starting `2026-11-23`, `2026-11-30`, and `2026-12-07`:

1. **Hardcoded Open-Question ID List (`Q16` printed instead of `Q12`):** While the counts (`7 / 19 OPEN`, `12 / 19 RESOLVED` as of the `2026-11-29` manual legal review) were accurate, the prose template printed a hardcoded ID string containing non-existent `Q16` and omitting `Q12`. The actual `7` `OPEN` question IDs in `tab_licensing_open_questions_ledger.csv` as of `2026-11-29` are **`Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c`**.
2. **Flawed `else`-Branch Statement Comparing 4-Week Average to 13-Week Pooled Interval:** In the prior template, whenever `n_daru_4w < 4`, execution fell through to an `else` clause asserting that the 4-week average *"lies within the 13-week pooled Jeffreys 95% interval"*. For ISO week `2026-12-07` (`2026-12-07` to `2026-12-13`), `ma4_daru = 14.92` (`n_4w = 1`) actually lay **below** `[19.97, 73.66]` (the 95% Jeffreys posterior interval for the 13-week pooled rate index `40.36`, alongside the 13-week weekly mean `41.01`). Across all three archived weeks, comparing an unweighted 4-week mean against an overlapping 13-week pooled rate interval also conflated two distinct estimators. Starting `2026-12-20`, this comparison has been removed from automated prose, `ma13_daru` and `pooled13_daru` are reported distinctly, and all original archived reports remain preserved verbatim in [`originals/`](../originals/).

---

<a id="policy-brief-issue01-en"></a>
## 3. Đính chính mã `Q16` thành `Q12` tại Trang 2 bản tiếng Anh Policy Brief số 01 (`VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf`)

- **Tệp áp dụng:** [`downloads/VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf`](../../../downloads/VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf) (Trang 2, Mục `4. OPEN REGULATORY QUESTIONS, CLASSIFIER LIMITS & GUIDANCE FOR READERS`, khoản 1). Bản tiếng Việt [`VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](../../../downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf) không bị lỗi này.
- **Nội dung đính chính (Tiếng Việt):** Tại Trang 2, Mục 4 khoản 1 của bản PDF tiếng Anh `Policy Brief Issue 01 (2026H2)`, danh sách 7 mã câu hỏi còn mở tại mốc `2026-11-29` in nhầm mã `Q16` (`Q03, Q07, Q10b, Q11, Q14b, Q14c, Q16`). Đối chiếu với tệp gốc đóng băng `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv` (`SHA-256: 2606f74205654e5d5afb61365682afb80ba9dd15b7583dc33b65bc36e191ef88`), danh sách đúng gồm **7 mã: `Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c`** (thay `Q16` bằng `Q12`). Tệp PDF nhị phân trong `docs/downloads/` được giữ nguyên từng byte để bảo toàn mã kiểm tra SHA-256 khớp với bản lưu trữ Zenodo `v2.3.5` (`DOI: 10.5281/zenodo.24855725`).
- **English Erratum Note (Policy Brief Issue 01 EN, Page 2, Section 4.1):** On Page 2, Section 4, Item 1 of `VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf`, the parenthetical list of seven open questions as of `2026-11-29` contains a typographical code `Q16` (`Q03, Q07, Q10b, Q11, Q14b, Q14c, Q16`). Cross-checked against the frozen statutory ledger `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv`, the exact seven `OPEN` question codes are **`Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c`** (`Q12` in place of `Q16`). The archived PDF binary is kept byte-for-byte unchanged so its SHA-256 digest matches Zenodo Release `v2.3.5` (`10.5281/zenodo.24855725`).
