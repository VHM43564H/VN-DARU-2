# Hướng dẫn vận hành VN-DARU hoàn toàn trên giao diện GitHub Web (1 trang)

Tài liệu này giúp tác giả (**Huỳnh Tấn Tới** và **Trần Thị Mỹ Hướng**) vận hành định kỳ toàn bộ hệ thống **VN-DARU** chỉ bằng trình duyệt web trên `github.com/VHM43564H/VN-DARU-2`, **không cần cài Python hay gõ lệnh trên máy tính**.

---

## 1. Lưu đồ xuất bản tự động & biên tập có chữ ký

```mermaid
flowchart TD
  A["Thứ Hai 08:00 ICT (và kiểm tra bù 10:17 ICT)"] --> B["GitHub Actions quét 10 XML Sitemap vào thư mục tạm"]
  B --> C{"Đủ 10/10 báo & qua kiểm định 3 bảng + SHA-256 v2.3.5?"}
  C -- "Không (mất nguồn / lỗi cấu trúc)" --> D["Chặn xuất bản · Giữ nguyên bản tốt gần nhất · Ghi báo cáo lỗi vào Actions Summary"]
  C -- "Đạt" --> E["Dựng Bản tin dữ liệu tự động (không ký tên), ảnh OG 1200x630, trang tĩnh /ban-tin/YYYY-MM-DD/, sitemap.xml & feed.xml"]
  E --> F["Chạy unittest + audit_vndaru.py + verify_site_build.py"]
  F --> G["Xuất bản lên GitHub Pages & tự kiểm tra lại URL công khai"]
  H["Tác giả viết Ghi chú thứ Hai trên GitHub Web (PR)"] --> I["Job pr-verify kiểm tra tự động & tạo bản xem trước (không deploy)"]
  I --> J["Tác giả đổi status: approved, điền ngày ký published_on & bấm Merge PR"]
  J --> E
```

---

## 2. Năm thao tác vận hành thường kỳ trên GitHub Web

### A. Kiểm tra bản tin sáng thứ Hai (2 phút mỗi tuần)
1. Mở thẻ **Actions** trên repo GitHub → chọn workflow **`VN-DARU Automated Monday Crawl, Report & GitHub Pages Deploy`**.
2. Bấm vào lần chạy sáng thứ Hai gần nhất để đọc bảng **`VN-DARU Pipeline Summary`**:
   - Nếu hiển thị **màu xanh (`PASS`)**: kiểm tra kỳ dữ liệu mới tại `https://vhm43564h.github.io/VN-DARU-2/` và đường dẫn kỳ `.../ban-tin/YYYY-MM-DD/`.
   - Nếu hiển thị **màu đỏ (`Crawl Gate Blocked`)**: trang công khai vẫn an toàn ở kỳ hợp lệ trước đó. Xem mục `failed_sources` trong Summary; khi báo điện tử khôi phục lại sitemap, bấm **`Run workflow`** → chọn `run_incremental_crawl = true` để chạy bù.

### B. Viết, xem trước và ký xuất bản "Ghi chú thứ Hai" (100–200 chữ)
1. Trên GitHub Web, mở thư mục [`content/notes/`](content/notes/) → mở tệp mẫu [`_TEMPLATE.vi.md`](content/notes/_TEMPLATE.vi.md) và sao chép nội dung.
2. Bấm **`Add file` → `Create new file`** → đặt tên **`content/notes/YYYY-MM-DD.vi.md`** (trong đó `YYYY-MM-DD` là ngày **thứ Hai đầu tuần dữ liệu**, ví dụ `2026-12-07.vi.md`).
3. **Bố cục gợi ý khi tác giả tự viết:** Mở bằng một câu hỏi đời thường (ví dụ: *"Nếu dùng tài sản mã hóa để bảo đảm khoản vay, đăng ký ở đâu?"*), dẫn điều khoản hoặc số liệu đã xem, nêu cách hiểu của mình rồi nói rõ điều cần kiểm tra thêm. Giữ `status: draft` khi đang soạn (lưu ý: kho GitHub công khai vẫn hiển thị lịch sử tệp, nên chỉ đưa bản thảo không chứa ghi chú nhạy cảm lên kho). Chọn **`Create a new branch for this commit and start a pull request`**.
4. Trong trang **Pull Request**, chờ mục kiểm tra **`Pull Request Offline Tests, Clean Build & Preview Artifact`** báo xanh. Bảng **Summary** của lần chạy PR tự động in sẵn hai mã nhận diện (`data_fingerprint_sha256` của kỳ dữ liệu và `note_fingerprint_sha256` của đúng nội dung ghi chú).
5. Khi quyết định ký xuất bản: bấm sửa tệp ngay trên nhánh PR, cập nhật đủ 5 trường bắt buộc:
   - `status: approved`
   - `published_on: "YYYY-MM-DD"` (ngày ký thực tế)
   - `approved_by: huynh-tan-toi` (hoặc `tran-thi-my-huong`)
   - `data_fingerprint_sha256: "..."` (mã nhận diện dữ liệu kỳ)
   - `note_fingerprint_sha256: "..."` (mã nhận diện ghi chú)
6. Bấm **`Merge pull request`**. GitHub Actions sẽ tự động dựng lại trang chủ, trang bản tin `/ban-tin/YYYY-MM-DD/`, trang cá nhân `/tac-gia/huynh-tan-toi/` và `feed.xml` (không quét lại báo chí). *Nếu thiếu mã nhận diện, sai tuần, lệch ngày rà soát pháp lý hoặc số liệu/nội dung thay đổi sau khi duyệt, hệ thống tự chuyển ghi chú sang trạng thái chờ duyệt lại (`needs_reapproval`) và không xuất bản.*

### C. Cập nhật rà soát 19 câu hỏi pháp lý khi có văn bản quy phạm mới
1. Tải hoặc sao chép tệp gần nhất trong [`content/legal_reviews/snapshots/`](content/legal_reviews/snapshots/), cập nhật cột `adjudicated_status` (`OPEN` / `RESOLVED`), điều khoản văn bản chính thức và ngày hiệu lực, rồi tải lên thành `content/legal_reviews/snapshots/YYYY-MM-DD.csv` qua **`Add file`**.
2. Sửa [`content/legal_reviews/review_registry.json`](content/legal_reviews/review_registry.json) trên cùng nhánh PR: thêm bản ghi mới (ngày rà soát, người rà soát, nguồn văn bản, mã SHA-256). Tạo PR để hệ thống tự kiểm tra mã trùng/lạ trước khi bấm **Merge**.

3. **Danh sách văn bản mới:** tệp [`content/legal_reviews/instrument_watch.json`](content/legal_reviews/instrument_watch.json) ghi các văn bản mà lần rà soát gần nhất chưa xét. Câu hỏi đang mở đã có văn bản trả lời sẽ hiện "Có quy định mới, chờ xác nhận" cho đến khi hai tác giả duyệt lần rà soát mới.
4. **Khi hai tác giả đã xác nhận:** bản ghi mới trong `review_registry.json` phải có đủ hai người trong `reviewers` và liệt kê mã các văn bản đã xét trong `instruments_considered` (ví dụ `["BLHS-36-2026-QH16", "LUAT-23-2026-QH16"]`). Thiếu một trong hai, hệ thống chặn xuất bản.
5. **Mỗi sáng thứ Hai:** xem cảnh báo màu vàng trong lần chạy Actions hoặc tệp `docs/data/legal_watch_queue.json`. Đó là các bài báo nhắc tới văn bản vừa ban hành. Nếu văn bản liên quan đến 19 câu hỏi, thêm vào `instrument_watch.json`; sau đó cập nhật `press_triaged_through` thành ngày đã xem đến.

### D. Dựng lại giao diện hoặc phục hồi nhanh mà không thu thập lại dữ liệu
- Vào thẻ **Actions** → chọn workflow → bấm **`Run workflow`** → đặt **`run_incremental_crawl = false`** → bấm nút chạy. Hệ thống dựng lại HTML/PDF/ảnh từ dữ liệu CSV hiện có và **giữ nguyên thời điểm thu thập cũng như ngày rà soát pháp lý**.

### E. Xác minh Google Search Console, chia sẻ liên kết & quay lui khi cần
1. **Lần đầu sau khi triển khai:** Mở `Settings → Pages`, xác nhận **Source = `GitHub Actions`**. Trong Google Search Console, thêm thuộc tính **URL-prefix** đúng địa chỉ `https://vhm43564h.github.io/VN-DARU-2/`. Điền mã thẻ xác minh vào trường `"google_site_verification"` trong [`models/site_config.json`](models/site_config.json) trên GitHub Web, đợi Actions dựng xong rồi bấm Verify và gửi `sitemap.xml`. Theo dõi hiệu quả tìm kiếm theo chu kỳ **28 ngày**.
2. **Chia sẻ từng kỳ:** Mở khu vực Bản tin trên trang chủ hoặc `/VN-DARU-2/ban-tin/YYYY-MM-DD/`, chọn kênh UTM tùy chọn (`LinkedIn`, `Facebook`, `Zalo`, `Email`) và bấm **Sao chép liên kết** hoặc **Sao chép nội dung nháp** để tự đăng (hệ thống không bao giờ tự đăng thay tác giả).
3. **Quay lui an toàn:** Mở danh sách **Pull Requests → Closed** trên GitHub Web, chọn PR cần hoàn tác và bấm nút **`Revert`** → Merge PR hoàn tác (tuyệt đối không xóa lịch sử hay sửa bản nghiên cứu cố định `v2.3.5`).
