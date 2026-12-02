# VN-DARU 2 (Big Data Edition) — Chỉ Số Bất Định Pháp Lý Tài Sản Số Việt Nam

[![Live Observatory](https://img.shields.io/badge/Live_Web_Portal-VN--DARU_2-0b2545?style=for-the-badge&logo=github)](https://vhm43564h.github.io/VN-DARU-2/)
[![Weekly Auto-Update](https://github.com/VHM43564H/VN-DARU-2/actions/workflows/weekly_update.yml/badge.svg)](https://github.com/VHM43564H/VN-DARU-2/actions/workflows/weekly_update.yml)
[![Latest PDF Brief](https://img.shields.io/badge/PDF_Report-Bilingual_VI%2FEN-0f766e)](https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_2_Policy_Brief_Latest.pdf)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-1d4ed8.svg)](https://creativecommons.org/licenses/by/4.0/)

> **Cổng dữ liệu mở & Biểu đồ tương tác trực tuyến:** **[https://vhm43564h.github.io/VN-DARU-2/](https://vhm43564h.github.io/VN-DARU-2/)**
> **Bản tin Báo cáo Song ngữ mới nhất (PDF 2 trang, tự động cập nhật mỗi Thứ Hai):** **[VN_DARU_2_Policy_Brief_Latest.pdf](docs/downloads/VN_DARU_2_Policy_Brief_Latest.pdf)** | **[Bản chuẩn Issue 01 — H2/2026](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)**

**VN-DARU 2 (Big Data Edition)** là hệ thống chỉ số tần suất tuần đo lường **Bất định Pháp lý Tài sản số tại Việt Nam** xuyên suốt giai đoạn chuyển đổi lập pháp và thí điểm thị trường tài sản mã hóa (`2021–2026+` hướng tới chu kỳ `2025–2030`), được tự động cập nhật **08:00 sáng Thứ Hai hàng tuần (`01:00 UTC`)** qua GitHub Actions.

- **Nhóm tác giả sáng lập & quản trị:**
  1. **Huynh Tan Toi** — *Agribank, Ho Chi Minh City, Vietnam* (`Huynhtantoi.law@gmail.com`)
  2. **Tran Thi My Huong** *(Corresponding Author)* — *Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam* (`Huongttm@hub.edu.vn`)

---

## Vì Sao Xây Dựng `VN-DARU 2`? — Kiến Trúc Big Data Khắc Phục Triệt Để Hạn Chế Của Version 1

Các chỉ số thế hệ đầu (*Version 1*) dựa đơn thuần vào siêu dữ liệu GDELT và lọc URL slug gặp 4 sai lệch đo lường nghiêm trọng tại thị trường mới nổi phi Anh ngữ. **`VN-DARU 2` giải quyết tận gốc bằng hạ tầng Big Data đa kho lưu trữ kết hợp Học máy Toàn văn:**

| Hạn chế của Version 1 (Metadata đơn nguồn) | Giải pháp Big Data trong `VN-DARU 2` | Kết quả kiểm chứng định lượng |
|---|---|---|
| **1. Đứt gãy dữ liệu & Trôi dạt Crawler:** GDELT sập hệ thống 5 tuần tháng 6/2025 (đúng kỳ Quốc hội thông qua Luật 71 & NQ 222) và sụt `-12,5%` số tên miền `.vn` sau T7/2025, làm méo hoàn toàn đếm bài thô. | Quét **100% XML Sitemap lịch sử của 10 báo quốc gia chủ lực (`3.578.216` bài báo)** kết hợp truy vấn **BigQuery GDELT toàn quốc (`14.257.610` bài trên `165` tên miền)**, chuẩn hóa mẫu số từng đầu báo theo chuẩn Baker, Bloom & Davis (2016). | **309+ tuần liên tục, 0 tuần khuyết (`0` NaN)**; kiểm định Jackknife bỏ từng báo đạt `r = 0,985 – 0,991`. |
| **2. Nhiễu bảng giá thanh bên (`Sidebar Widget`):** Bảng *"Giá Bitcoin hôm nay"* gắn cố định ở cột bên báo điện tử làm trình thu thập gắn nhầm nhãn `BITCOIN + EPU` cho tin kinh tế/bất động sản không liên quan. | Tải HTML trực tiếp và **tách riêng khối nội dung `<article>` sạch** (loại bỏ toàn bộ `aside`, `nav`, `footer`, widget giá) trên `38.099` URL ứng viên. | Loại bỏ hoàn toàn nhiễu thanh bên (vốn làm dữ liệu thô `.vn` chỉ tương quan `r = 0,249` với tin thật). |
| **3. Rò rỉ tin pháp lý nước ngoài (`Foreign Leakage`):** URL tiếng Việt (`tai-san-so`, `tien-ma-hoa`) trộn lẫn bài dịch về Mỹ (`SEC`, `ETF`), Châu Âu (`MiCA`), Trung Quốc. | Huấn luyện **Tổ hợp Học máy Toàn văn TF-IDF (từ + ký tự) & Từ điển Pháp lý** kiểm định mù trên `N = 240` bài chuẩn vàng. | Đạt **`ROC-AUC = 0,9354`** (`Cohen's κ = 0,644`), lọc sạch **`36,4%` nhiễu tin quốc tế**. |
| **4. Chỉ có 1 chuỗi gộp duy nhất:** Không phân biệt được tin hình sự bắt lừa đảo lẻ với tin làm luật, không tách được các trụ cột chính sách chuyên biệt. | Phân rã thành **`VN_DARU_PolicyPure`** (loại tin lừa đảo lẻ), **`VN_DAAI`** (mức độ chú ý), chiều hướng **`Tạo / Giải tỏa bất định`**, và **4 chỉ số thành phần luật định**: `Thí điểm & Cấp phép`, `Thuế & Kế toán`, `AML/FATF & KYC`, `Tài sản & Thanh toán`. | Phát hiện bước nhảy chế độ hậu Luật 71 (`BF₁₀ = 214,0`) và kênh truyền dẫn vào CTCK – Ngân hàng đủ chuẩn NQ 05 (`BF₁₀ = 287,1`). |

---

## Tải Nhanh Bộ Dữ Liệu Mở (`0` Giá Trị Khuyết, Kèm Mã Băm SHA-256)

| Tệp dữ liệu / Báo cáo | Quy mô | Mô tả nội dung |
|---|---|---|
| [`docs/downloads/VN_DARU_Weekly_Index.csv`](docs/downloads/VN_DARU_Weekly_Index.csv) | `309+ tuần × 29 cột` | Chuỗi tuần chuẩn hóa `VN_DARU_BBD` (`Mean = 100`), `VN_DARU_PolicyPure`, `VN_DARU_Nationwide` (165 báo), `VN_DAAI`, và 4 chỉ số thành phần luật định. |
| [`docs/downloads/VN_DARU_10Papers_Panel.csv`](docs/downloads/VN_DARU_10Papers_Panel.csv) | `309+ tuần × 22 cột` | Bảng dữ liệu cấp đầu báo của 10 báo chủ lực (*Báo Chính phủ, Nhân Dân, CafeF, VnEconomy, Tin Nhanh Chứng Khoán, Tuổi Trẻ, Thanh Niên, Dân Trí, VietNamNet, VTV*). |
| [`docs/downloads/VN_DARU_Article_Manifest_Public.csv`](docs/downloads/VN_DARU_Article_Manifest_Public.csv) | `38.099 URL × 20 cột` | Danh mục URL an toàn bản quyền kèm xác suất học máy (`ml_prob_vn_reg`), nhãn 4 trụ cột & mã băm tiêu đề SHA-256 (không phát tán văn bản báo gốc). |
| [`docs/downloads/VN_DARU_2_Policy_Brief_Latest.pdf`](docs/downloads/VN_DARU_2_Policy_Brief_Latest.pdf) | `PDF 2 trang (VI–EN)` | **Báo cáo điều hành song ngữ cập nhật tự động mỗi Thứ Hai** từ dữ liệu tuần mới nhất. |
| [`docs/downloads/VN_DARU_Metadata.json`](docs/downloads/VN_DARU_Metadata.json) | `JSON` | Siêu dữ liệu hệ thống, tham số chuẩn hóa BBD và mã kiểm chứng toàn vẹn `SHA-256`. |

---

## Cơ Chế Vận Hành Tự Động Mỗi Sáng Thứ Hai (`08:00 ICT`)

Workflow [`.github/workflows/weekly_update.yml`](.github/workflows/weekly_update.yml) tự động kích hoạt vào `01:00 UTC` (`08:00` sáng Thứ Hai giờ Việt Nam):
1. `scripts/weekly_incremental_update.py`: Quét XML Sitemap mới nhất của 10 đầu báo quốc gia cho tuần ISO (Thứ Hai – Chủ Nhật) vừa kết thúc, đếm chính xác tổng bài xuất bản, bóc tách `<article>` toàn văn, chấm điểm phân loại và chuẩn hóa bằng hằng số BBD đóng băng (`models/bbd_scaling_and_lexicon.json`).
2. `scripts/build_portal_bundle.py`: Tái tạo gói dữ liệu biểu đồ Web (`docs/data/vndaru_portal_data.json`) và cập nhật mã băm `SHA-256`.
3. `scripts/generate_weekly_pdf_brief.py`: Tự động vẽ mới biểu đồ 300 DPI và xuất **Báo cáo PDF Song ngữ 2 trang (`VN_DARU_2_Policy_Brief_Latest.pdf`)**.
4. Tự động `git commit` dữ liệu mới vào nhánh `main` và triển khai lên **GitHub Pages**.

---

## Trích Dẫn Chuẩn (How to Cite `VN-DARU 2`)

**APA 7th:**
> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU 2 (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices* [Open dataset & automated pipeline]. GitHub. https://github.com/VHM43564H/VN-DARU-2

**BibTeX:**
```bibtex
@misc{HuynhTran2026_VNDARU2,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {{VN-DARU 2} (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices},
  year         = {2026},
  howpublished = {Open Dataset and Automated Weekly Observatory},
  url          = {https://github.com/VHM43564H/VN-DARU-2},
  note         = {Live portal: https://vhm43564h.github.io/VN-DARU-2/}
}
```
