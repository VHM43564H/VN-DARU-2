# VN-DARU v2.3.5 — Từ điển dữ liệu & Nguồn dữ liệu bên thứ ba / Column Data Dictionary & Provenance

- **Tên bộ dữ liệu / Dataset Title:** *VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026*
- **Phiên bản phát hành đóng băng / Frozen Release Version:** `2.3.5` (`308` tuần ISO đầy đủ, tuần đầu bắt đầu `2021-01-04`, tuần cuối `2026-11-23` đến `2026-11-29`)
- **DOI bản phát hành (`v2.3.5`) / Version DOI:** `https://doi.org/10.5281/zenodo.24855725`
- **DOI khái niệm (luôn trỏ bản mới nhất) / Concept DOI:** `https://doi.org/10.5281/zenodo.24855724`
- **Tác giả / Authors:** Huỳnh Tấn Tới (ORCID: `0009-0008-2542-6645`) & Trần Thị Mỹ Hướng (ORCID: `0009-0000-8579-680X`)

---

## 0. `VN_DARU_Weekly_Simple.csv` (tệp rút gọn)
Mỗi tuần một dòng, có một cột điểm duy nhất và không có ô điểm trống. Trung bình cộng 13 dòng cuối của `diem_vn_daru` bằng số trên trang chủ.

| Cột | Ý nghĩa |
|---|---|
| `tuan_bat_dau`, `tuan_ket_thuc` | Thứ Hai và Chủ nhật của tuần |
| `diem_vn_daru` | Điểm tuần (mốc 100 là trung bình 308 tuần gốc). Tuần gốc lấy từ `VN_DARU`, tuần bổ sung lấy từ `VN_DARU_Realtime_OneSided` |
| `trung_binh_13_tuan` | Trung bình cộng của 13 tuần gần nhất; trống ở 12 tuần đầu |
| `so_bai_chinh_sach`, `so_bai_neu_diem_chua_ro` | Số bài theo phân loại của mô hình |
| `tam_tinh` | 1 nếu số liệu còn tạm tính |

## 1. `VN_DARU_Weekly_Index.csv` (Bản sao định danh: `VN_DARU_v23_Weekly_308wks.csv`)
Chuỗi chỉ số theo tuần ISO (Thứ Hai đến Chủ Nhật), gồm `308` tuần đóng băng và các dòng nối tiếp tạm tính (nếu có). Giá trị thiếu được ký hiệu là `NaN` (chuỗi rỗng trong CSV).

| Tên cột / Column | Đơn vị / Unit | Định nghĩa & Cách tính / Definition & Formula | Giá trị thiếu / Missing |
|---|---|---|---|
| `week` | `YYYY-MM-DD` | Ngày Thứ Hai đầu tuần ISO (ví dụ `2026-11-23` tương ứng tuần `23–29/11/2026`). | Không |
| `VN_DARU` | Chỉ số (`Mean = 100`) | **Chuỗi chính (quan sát):** Tỷ lệ bài được phân loại bất định pháp lý nội địa (`n_daru_stories / tot_10papers_stab`), chuẩn hóa để trung bình 308 tuần đóng băng bằng `100,00`. | `NaN` ở các tuần nối tiếp sau tuần thứ 308 |
| `VN_DARU_ci95_lo`, `VN_DARU_ci95_hi` | Chỉ số (`Mean = 100`) | Cận dưới và cận trên của **khoảng hậu nghiệm Jeffreys 95%** (phân phối hậu nghiệm `Gamma(Y + 0,5; scale = 1)` xuất phát từ tiên nghiệm Jeffreys `Gamma(0,5; 0)` trên số đếm Poisson quan sát từng tuần; quy ước đặt cận dưới `= 0,00` khi `Y = 0`). | `NaN` ở tuần nối tiếp |
| `VN_DARU_Realtime_OneSided` | Chỉ số (`Mean = 100` lịch sử) | Chuỗi quan sát tính trên mẫu số trung vị trượt 13 tuần một phía (`tot_10papers_onesided`), dùng cho các tuần cập nhật tự động tạm tính sáng Thứ Hai. | Không |
| `VN_DARA` | Chỉ số (`Mean = 100`) | Chỉ số chú ý pháp lý tài sản số nội địa (tỷ lệ bài báo thảo luận chính sách/pháp lý nội địa `n_dara_stories`, bất kể có bất định hay không, chuẩn hóa `Mean = 100,00`). | `NaN` ở tuần nối tiếp |
| `n_daru_stories` | Số bài (`n`) | Số câu chuyện báo chí đã khử trùng lặp trong tuần trên 10 báo quốc gia được bộ phân loại gán nhãn bất định pháp lý nội địa (`DARU`). | Không |
| `n_dara_stories` | Số bài (`n`) | Số câu chuyện báo chí đã khử trùng lặp trong tuần trên 10 báo quốc gia được bộ phân loại gán nhãn chú ý pháp lý nội địa (`DARA`). | Không |
| `n_foreign_stories` | Số bài (`n`) | Số bài viết đề cập pháp lý/thị trường tài sản số nước ngoài trên 10 báo quốc gia (đã tách khỏi `VN_DARU`). | Không |
| `tot_10papers_stab` | Số bài | Mẫu số chuẩn hóa hai phía: tổng của trung vị trượt 13 tuần hai phía (`±6` tuần) của tổng mục sitemap trên 10 đầu báo. | `NaN` ở tuần nối tiếp |
| `tot_10papers_onesided` | Số bài | Mẫu số chuẩn hóa một phía: tổng trung vị trượt 13 tuần về phía trước của 10 đầu báo. | Không |
| `SUB_licensing_Exo` | Chỉ số (`Mean = 100`) | Chỉ số thành phần về cấp phép & cơ chế thử nghiệm (`Lic-Excl`), đã loại trừ các bài có nêu tên 85 doanh nghiệp niêm yết trong mẫu nghiên cứu. | Không |
| `SUB_aml_fatf` | Chỉ số (`Mean = 100`) | Chỉ số thành phần về phòng chống rửa tiền (AML/FATF) và giám sát thực thi. | Không |
| `SUB_tax_accounting` | Chỉ số (`Mean = 100`) | Chỉ số thành phần về chính sách thuế và kế toán tài sản số (khuyến nghị gộp theo tháng/quý do số đếm tuần thưa). | Không |
| `SUB_property_payment` | Chỉ số (`Mean = 100`) | Chỉ số thành phần về địa vị pháp lý tài sản dân sự và quy định thanh toán (khuyến nghị gộp theo tháng/quý). | Không |
| `GDELT_Excl10_DARU` | Chỉ số (`Mean = 100`) | Chuỗi đối chiếu trên 47 miền báo chí Việt Nam trong GDELT ngoài 10 đầu báo chính, chấm bằng **cùng bộ phân loại văn bản** (kiểm tra độ phủ nguồn tin, không phải đánh giá bộ phân loại bằng bộ nhãn riêng). | `NaN` ở 7 tuần GDELT thiếu dữ liệu |
| `open_questions_total` | Số câu hỏi (`0–19`) | Tổng số câu hỏi pháp lý đang ở trạng thái cần làm rõ (`OPEN`) trong tuần theo bảng 19 câu hỏi (`tab_licensing_open_questions_ledger.csv`). | Không |
| `VN_DARU_ME_experimental` | Chỉ số | Chuỗi thử nghiệm hiệu chỉnh sai số đo lường (chỉ định danh yếu qua dạng hàm của tỷ lệ dương tính giả `g`; **không dùng làm chuỗi chính**). | `NaN` ở tuần nối tiếp |
| `is_provisional` | Cờ `0/1` | `0` = tuần có đủ cửa sổ mẫu số trung vị hai phía `±6` tuần (`304` tuần từ `2021-01-04` đến `2026-10-26`); `1` = 4 tuần cuối còn tạm tính của mẫu 308 tuần (tháng 11/2026) hoặc tuần nối tiếp tạm tính sáng Thứ Hai. | Không |

---

## 2. `VN_DARU_10Papers_Panel.csv`
Bảng số đếm cấp đầu báo (`308` tuần × `10` đầu báo quốc gia: `BaoChinhPhu`, `NhanDan`, `CafeF`, `VnEconomy`, `TinNhanhCK`, `TuoiTre`, `ThanhNien`, `DanTri`, `VietNamNet`, `VTV`):
- `tot_raw_<Code>`: Tổng số URL bài viết trong XML Sitemap của đầu báo trong tuần ISO.
- `dara_<Code>`: Số bài được phân loại là tin chú ý pháp lý nội địa (`VN-DARA`).
- `daru_<Code>`: Số bài được phân loại là tin bất định pháp lý nội địa (`VN-DARU`).

---

## 3. `VN_DARU_Article_Manifest_Public.csv`
Danh sách đường dẫn bài báo đưa vào phân loại (`38.089` dòng dữ liệu ở bản cố định `VN_DARU_v23_Article_Manifest_Public.csv`; `38.189` dòng dữ liệu ở bản cập nhật `VN_DARU_Article_Manifest_Public.csv` tính đến kỳ `14/12/2026`, `26` cột), **không chứa bất kỳ cột văn bản bài báo có bản quyền nào** (`title`, `lead`, `body` bị loại bỏ hoàn toàn). Lưu ý: số dòng đường dẫn đưa vào phân loại không phải là số bài được tính vào `VN-DARU`:
- `pub_date`, `week`, `in_sitemap_10`, `sitemap_paper`, `domain`, `url`, `content_tier` (`full_body` hoặc `title_lead`), `is_unique_paper_story_week`, `mentions_sample_firm`.
- `prob_1_is_reg` .. `pred_6_crime_only`: Xác suất hiệu chuẩn Platt (`0–1`) và nhãn nhị phân (`0/1`) của 10 đầu ra phân loại.

---

## 4. `tab_licensing_open_questions_ledger.csv` & `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv`
Bảng theo dõi `19` câu hỏi pháp lý cần theo dõi qua `16` văn bản quy phạm pháp luật Việt Nam (2021–2026). Bản cố định gắn với DOI `v2.3.5` được bảo toàn tại `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv` (mốc rà soát `29/11/2026`), tách biệt với tệp theo dõi hiện hành `tab_licensing_open_questions_ledger.csv` được cập nhật theo sổ đăng ký rà soát đã duyệt:
- `question_id`, `sub_question`, `pillar`, `affected_actor`, `open_date`, `open_source`, `resolved_date`, `resolved_doc_clause`, `effective_date`, `scope_note`, `adjudicated_status` (`RESOLVED` = 12 mục; `OPEN` = 7 mục tính đến ngày `29/11/2026`).

---

## 5. Các bảng phục vụ nghiên cứu đang thực hiện (Không thuộc chỉ số `VN-DARU` cốt lõi)
1. **`tab_b3_v22_firm_consortium_dossiers_85.csv`** (Dữ liệu doanh nghiệp niêm yết — nghiên cứu đang thực hiện):
   - Chứa chỉ tiêu tóm tắt báo cáo tài chính quý 3/2024 chuẩn VAS (`eq_2024q3_bn`, `charter_2024q3_bn`, `assets_2024q3_bn`, `trailing_profit_2024q3_bn`, đơn vị: tỷ VND; kèm ngày công bố `public_date_2024q3`) và ghi chú công bố công khai có dẫn nguồn, ngày (`verified_pilot_consortium_note`).
   - **Nguồn & Điều khoản bản quyền dữ liệu bên thứ ba:** Số liệu tài chính tóm tắt quý 3/2024 được truy xuất từ báo cáo tài chính công bố công khai của 85 doanh nghiệp niêm yết thông qua giao diện dữ liệu công khai của *Vietcap IQ-Insight* và *Simplize* vào ngày `01/12/2026`. Nhóm tác giả chỉ tổng hợp các chỉ tiêu tóm tắt phục vụ tái lập nghiên cứu học thuật và **không cấp giấy phép CC-BY 4.0** đối với dữ liệu tài chính gốc thuộc quyền sở hữu của bên thứ ba.
2. **`tab_asean_eu_capital_and_custody_comparison.csv`, `tab_asean_daru_harmonized_ledger_36.csv`, `tab_asean_verified_enforcement_events.csv`, `asean_daru_weekly_backlog_308w.csv`** (Bảng đối chiếu quy định pháp lý ASEAN và EU MiCA — thí điểm):
   - Nhập liệu thủ công bởi Huỳnh Tấn Tới & Trần Thị Mỹ Hướng từ văn bản pháp luật và phán quyết công khai của 6 nước ASEAN và quy định của EU về thị trường tài sản mã hóa (MiCA); kiểm tra gốc ngày `05/12/2026` (đính chính dòng thuế Indonesia PMK 50/2025 ngày `11/12/2026`). Đây là bảng đối chiếu văn bản pháp lý, **không phải** chỉ số tin tức báo chí.
3. **`VN_DARU_b3_cleaned_licensing_308wks.csv` & `tab_b3_v23_pre_analysis_deviations.csv`** (Chuỗi cấp phép hiệu chỉnh từ điển & Nhật ký sai lệch phân tích nhánh vi mô `v2.3.6`):
   - `VN_DARU_b3_cleaned_licensing_308wks.csv`: Chuỗi tin tức cấp phép 308 tuần đã tách biệt địa danh `TP.HCM`/HOSE khỏi mã chứng khoán `HCM` và lọc toàn văn tên 85 doanh nghiệp niêm yết cùng các pháp nhân sàn liên kết (`588` bài giữ lại; `r = 0,991` với `SUB_licensing_Exo`).
   - `tab_b3_v23_pre_analysis_deviations.csv`: Nhật ký minh bạch các điểm điều chỉnh sau kế hoạch phân tích Bayes tiền MCMC (`c37f078`) của nghiên cứu nhánh 85 định chế niêm yết (mã nguồn tái lập tại `src_reproduce/branch3_micro/`).

---

## 6. Trích dẫn nguồn GDELT Project
Các biến đối chiếu GDELT (`GDELT_Excl10_DARU`) sử dụng siêu dữ liệu URL từ **The GDELT Project** (*Global Knowledge Graph*, bảng BigQuery `gdelt-bq.gdeltv2.gkg_partitioned`, truy vấn các miền báo chí Việt Nam từ `2021-01-04` đến `2026-11-29`, ngày truy xuất cuối `02/12/2026`):
> Leetaru, K., & Schrodt, P. A. (2013). GDELT: Global data on events, location, and tone, 1979–2012. *ISA Annual Convention*, 2(4), 1–49. https://www.gdeltproject.org/

---

## 7. Miễn trừ trách nhiệm / Disclaimer
Quan điểm trên trang này là của các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý và không khuyến nghị mua, bán bất kỳ cổ phiếu nào. Dữ liệu và báo cáo tự động được cung cấp nguyên trạng và có thể có sai sót. Thông tin về doanh nghiệp lấy từ công bố công khai tại ngày ghi kèm.
