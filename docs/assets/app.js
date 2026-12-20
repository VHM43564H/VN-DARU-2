/* VN-DARU Open Data Portal Interactive Script (Dataset v2.3.5 — Neutral Academic Register) */
(function () {
  let STATE = {
    lang: "vi",
    theme: localStorage.getItem("vndaru_theme") || "light",
    mode: "headline",
    range: "all",
    citeFmt: "apa",
    hoverMonthIdx: null,
    simRegimeIdx: 5, // Default: Vietnam Res. 05 Art. 8 10,000B VND illustrative benchmark
    simSector: "ALL",
    ledFilter: "ALL",
    aseanTab: "comp",
    hoverIdx: null,
    pbi: {
      year: "ALL",
      regime: "ALL",
      gran: "quarter",
      outlet: null,
      pillar: null,
      lockedPeriod: null,
      matTab: "ledger",
    },
    ver: {
      startIdx: 0,
      endIdx: 307,
      preset: "frozen308",
      initialized: false,
    },
    data: window.VNDARU_DATA || null,
    report: window.VNDARU_WEEKLY_REPORT || null,
  };

  // Illustrative hypothetical comparison rules (parent-firm 2024Q3 charter capital vs. exchange statutory minimums)
  const SIM_REGIMES = [
    { code: "EU_MiCA", vi: "Giả định sàn MiCA Class 3 (mức sàn €150k ≈ 4,05 tỷ VND*)", en: "Hypothetical MiCA Class 3 floor (€150k ≈ 4.05B VND*)", vndBn: 4.05, vnRule: false },
    { code: "SG_PSA", vi: "Giả định sàn Singapore MPI (S$250k ≈ 4,65 tỷ VND)", en: "Hypothetical Singapore MPI floor (S$250k ≈ 4.65B VND)", vndBn: 4.65, vnRule: false },
    { code: "PH_BSP", vi: "Giả định sàn Philippines VASP (₱50M ≈ 21,5 tỷ VND)", en: "Hypothetical Philippines VASP floor (₱50M ≈ 21.5B VND)", vndBn: 21.5, vnRule: false },
    { code: "TH_SEC", vi: "Giả định sàn Thái Lan DAX (฿100M ≈ 72,5 tỷ VND)", en: "Hypothetical Thailand DAX floor (฿100M ≈ 72.5B VND)", vndBn: 72.5, vnRule: false },
    { code: "ID_OJK", vi: "Giả định sàn Indonesia PAKD (Rp100B ≈ 157,5 tỷ VND)", en: "Hypothetical Indonesia PAKD floor (Rp100B ≈ 157.5B VND)", vndBn: 157.5, vnRule: false },
    { code: "VN_10T", vi: "Minh họa vốn điều lệ ≥ 10.000 tỷ VND & có lãi (NQ 05 Điều 8)", en: "Illustrative ≥ 10,000B VND charter & profitable (Res. 05 Art. 8)", vndBn: 10000.0, vnRule: true },
  ];

  const I18N = {
    vi: {
      brand_open_tag: "DỮ LIỆU MỞ",
      nav_menu_btn: "Danh mục",
      nav_notes: "Ghi chú",
      nav_primer: "Cách đọc",
      nav_method: "Phương pháp",
      nav_chart: "Biểu đồ",
      nav_verify: "Kiểm chứng",
      nav_data: "Tải dữ liệu",
      nav_cite: "❝ Trích dẫn",
      nav_ledger: "19 câu hỏi pháp lý",
      nav_ongoing: "Nghiên cứu mở rộng",
      nav_report: "Bản tin số",
      nav_author_profile: "Huỳnh Tấn Tới",
      site_title: "Chỉ số bất định pháp lý về tài sản số tại Việt Nam — VN-DARU",
      site_sub: "Dự kiến cập nhật sáng thứ Hai • Kỳ 14/12/2026 (310 tuần: 04/01/2021 – 13/12/2026) • Rà soát pháp lý: 29/11/2026",
      hero_h1: "Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
      hero_desc: "VN-DARU theo dõi mức độ báo chí trong nước đề cập đến những điểm còn chưa rõ trong quy định về tài sản số.",
      auth_coauthors_prefix: "Đồng tác giả bộ dữ liệu:",
      author_1_display: "Huỳnh Tấn Tới",
      auth_and: "và",
      author_2_display: "Trần Thị Mỹ Hướng",
      doi_rel_lbl: "Bản nghiên cứu cố định v2.3.5:",
      doi_con_lbl: "DOI khái niệm:",
      doi_cov_lbl: "310 tuần ISO, tuần đầu 04/01/2021, tuần cuối 07–13/12/2026",
      hero_legal_rev_lbl: "Rà soát pháp lý:",
      hero_sched_strip: "<span class=\"sched-pill-ok\">✓ Kỳ 14/12/2026</span> Tuần dữ liệu <strong>07–13/12/2026</strong> (Tuần #310, có dữ liệu tạm tính) • <span class=\"sched-pill-next\">Dự kiến cập nhật sáng thứ Hai 21/12/2026</span> (khi tuần 14–20/12/2026 kết thúc đủ 7 ngày)",
      hero_pts_unit: "điểm (so với mức gốc 100)",
      hero_inline_caveat: "Lưu ý ngay cạnh số liệu: Điểm chỉ số là tỷ suất chuẩn hóa (trung bình 308 tuần gốc = 100), không phải thang điểm rủi ro; số bài tuần lẻ rất thưa (152/308 tuần gốc bằng 0) và bộ phân loại có sai số (precision 0,555; độ nhạy 0,213 trên mẫu đối chứng N = 150).",
      btn_dl_v235: "↓ Bản nghiên cứu cố định v2.3.5 (308 tuần)",
      btn_dl_live_csv: "↓ CSV cập nhật (310 tuần · có dữ liệu tạm tính)",
      btn_open_period_page: "Trang tĩnh kỳ này ↗",
      btn_jump_cite: "❝ Trích dẫn & DOI",
      btn_open_dict: "Từ điển dữ liệu (Markdown)",
      btn_dl_brief: "Policy Brief số 01 (PDF)",
      cite_title_inline: "❝ Cách trích dẫn bộ dữ liệu mở (Zenodo v2.3.5 • DOI: 10.5281/zenodo.24855725 • CC BY 4.0)",
      btn_repo: "Kho mã nguồn GitHub ↗",
      auth_heading: "Đồng tác giả bộ dữ liệu",
      corr_badge: "Tác giả liên hệ",
      hero_disclaimer_short: "Quan điểm học thuật trên trang này là của các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý.",
      kpi1_lbl: "VN-DARU / Trung bình 13 tuần (14/09–13/12/2026)",
      kpi2_lbl: "Đỉnh lịch sử chuỗi quan sát (2021–2026)",
      kpi3_lbl: "19 câu hỏi pháp lý cần theo dõi (rà soát: 29/11/2026)",
      hero_13w_chart_title: "Số bài được gắn nhãn nêu bất định mỗi tuần (13 tuần)",
      hero_13w_tbl_toggle: "Bảng số liệu 13 tuần tương ứng biểu đồ",
      th_policy_n: "Bài viết về chính sách",
      th_labeled_u_n: "Bài gắn nhãn bất định",
      mn_eyebrow: "Ghi chú thứ Hai • Nhận định có chữ ký tác giả",
      mn_empty_title: "Chưa có ghi chú ký tên riêng cho kỳ này",
      mn_empty_body: "VN-DARU tách bạch hoàn toàn giữa <strong>bản tin dữ liệu tự động</strong> (do máy tính xuất từ số đếm đã kiểm định) và <strong>Ghi chú thứ Hai</strong> (nhận định ngắn 100–200 chữ do tác giả trực tiếp đối chiếu văn bản quy phạm, ký duyệt và hợp nhất qua GitHub). Khi chưa có ghi chú đã duyệt cho kỳ hiện tại, hệ thống chỉ xuất bản bản tin số tự động bên dưới và tuyệt đối không gắn chữ ký tác giả vào lời bình tự động.",
      mn_btn_author: "Hồ sơ & ghi chú của Huỳnh Tấn Tới →",
      mn_btn_archive: "Kho lưu trữ bản tin theo kỳ ↗",
      aside_eyebrow: "Từ bảng theo dõi pháp lý",
      aside_open_heading: "7 trong 19 câu hỏi còn mở",
      aside_open_p2: "Việc báo chí ít đề cập đến một vấn đề trong vài tuần lẻ chưa đủ để kết luận vấn đề pháp lý đó đã được giải quyết.",
      aside_open_link: "Xem đầy đủ 19 câu hỏi pháp lý cần theo dõi ↓",
      rep_eyebrow: "Bản tin dữ liệu tự động • Mẫu câu định sẵn có kiểm thử",
      rep_btn_permalink: "Đường dẫn tĩnh kỳ này ↗",
      share_bar_lbl: "Chia sẻ đường dẫn ổn định kỳ này:",
      share_utm_lbl: "Kênh UTM tùy chọn",
      utm_none: "Không gắn UTM",
      btn_copy_period_url: "🔗 Sao chép liên kết kỳ",
      btn_copy_share_draft: "📝 Sao chép nội dung nháp",
      primer_title: "Cách đọc VN-DARU và VN-DARA qua hai tuần năm 2025 và xu hướng theo tháng",
      primer_sub: "Phân biệt bài viết về chính sách (DARA) với bài được gắn nhãn nêu bất định (DARU), kèm xu hướng gộp theo tháng (2021–2026).",
      primer_r1: "<strong>Về số đếm bài báo (<code>n</code>):</strong> <strong>DARA</strong> là số bài viết về chính sách tài sản số trong nước; <strong>DARU</strong> là tập con số bài được bộ phân loại gắn nhãn nêu bất định pháp lý (đang dự thảo, chưa rõ điều kiện cấp phép, thuế, lưu ký...; luôn có <code>0 ≤ n_DARU ≤ n_DARA</code>).",
      primer_r2: "<strong>Về điểm chỉ số (<code>VN-DARA</code>, <code>VN-DARU</code>):</strong> Điểm chỉ số là <strong>tỷ suất bài viết đã chuẩn hóa</strong> trên tổng lượng bài của 10 báo (mức trung bình giai đoạn gốc 308 tuần <code>= 100,00</code>) — không phải số bài tuyệt đối và không phải thang điểm rủi ro 0–100.",
      primer_ex_h: "Đối chiếu hai tuần tiêu biểu năm 2025 từ dữ liệu gốc",
      primer_ex_1: "<strong>• Tuần 03–09/03/2025 (Chỉ thị 05/CT-TTg giao soạn khung pháp lý — chưa có quy định chi tiết):</strong> Hệ thống ghi nhận <strong>39 bài viết về chính sách</strong> (<code>VN-DARA = 417,83</code>), trong đó có <strong>14 bài được gắn nhãn nêu bất định</strong> trên mẫu số <code>11.822</code> bài → <code>VN-DARU = 950,48</code>.",
      primer_ex_2: "<strong>• Tuần 08–14/09/2025 (ban hành Nghị quyết 05/2025/NQ-CP thiết lập khung thí điểm):</strong> Số bài viết về chính sách tăng lên <strong>72 bài</strong> (<code>VN-DARA = 724,15</code>), nhưng phần lớn thông tin quy định vừa ban hành; chỉ <strong>6 bài nêu điểm còn chưa rõ</strong> → <code>VN-DARU = 382,41</code>.",
      primer_chart_h: "Biểu đồ xu hướng theo tháng: VN-DARU và VN-DARA (01/2021 – nay)",
      primer_chart_note: "Hỗ trợ di chuột hoặc chạm • Trung bình gốc = 100",
      primer_leg_u: "VN-DARU tháng (bài gắn nhãn nêu bất định)",
      primer_leg_a: "VN-DARA tháng (bài viết về chính sách)",
      primer_leg_m: "Mức gốc = 100 (* tháng có dữ liệu tạm tính)",
      monthly_tbl_toggle: "Bảng số liệu theo tháng tương ứng (12 tháng gần nhất)",
      th_month_ym: "Tháng",
      meth_title: "Phương pháp xây dựng, giới hạn đo lường và chính sách phiên bản",
      meth_sub: "Người sử dụng dữ liệu cần xem rõ định nghĩa đại lượng, sai số phân loại và độ thưa theo tuần trước khi diễn giải biểu đồ hoặc ước lượng mô hình định lượng.",
      meth_btn_static_page: "Trang phương pháp tĩnh ↗",
      vsep_web_lbl: "Phiên bản website:",
      vsep_data_lbl: "Phiên bản dữ liệu cố định:",
      vsep_legal_lbl: "Ngày rà soát pháp lý thủ công:",
      m_b1_h: "Định nghĩa chỉ số và phân biệt tiên nghiệm – hậu nghiệm Jeffreys",
      m_b1_p: "<strong>VN-DARU</strong> đo tỷ suất bài được gắn nhãn nêu bất định pháp lý về tài sản số trên mẫu số trung vị trượt 13 tuần của 10 báo trong nước (<em>Báo Chính phủ, Nhân Dân, CafeF, VnEconomy, Tin Nhanh Chứng Khoán, Tuổi Trẻ, Thanh Niên, Dân Trí, VietNamNet, VTV News</em>), quy chuẩn để trung bình 308 tuần gốc bằng <code>100,00</code>. <strong>VN-DARA</strong> đo tỷ suất bài viết về chính sách tài sản số trong nước. <strong>Khoảng hậu nghiệm Jeffreys 95%</strong> được suy ra từ tiên nghiệm không thông tin Jeffreys <code>Gamma(0,5; 0)</code> trên cường độ Poisson, dẫn đến phân phối hậu nghiệm <code>Gamma(Y + 0,5; scale = 1)</code> trên số đếm quan sát <code>Y</code> (với quy ước đặt cận dưới bằng <code>0</code> khi <code>Y = 0</code>). <strong>Lic-Excl</strong> (<code>SUB_licensing_Exo</code>) là chỉ số con về cấp phép đã loại trừ bài nêu tên 85 doanh nghiệp mẫu. <strong>ROPE</strong> (<code>±0,10 SD</code>) chỉ dùng cho hệ số hồi quy, không áp dụng cho mức điểm chỉ số.",
      m_b2_h: "Khai báo sử dụng AI và sai số bộ phân loại trên mẫu đối chứng",
      m_b2_p: "Bộ phân loại vận hành hàng tuần là mô hình hồi quy logistic đa nhiệm hiệu chuẩn xác suất chạy cục bộ (không gọi LLM đám mây khi cập nhật tự động). Tập huấn luyện <code>N = 400</code> bài được gán nhãn theo codebook bằng <em>Gemini 4</em>; đối chiếu ngoài mẫu thực hiện trên mẫu phân tầng hai pha <code>N = 150</code> bài có gợi ý AI và được hai đồng tác giả trực tiếp chấm, phân xử. Trên mẫu <code>N = 150</code> này, ước lượng precision đối với nhãn DARU đạt <code>0,555</code> và độ nhạy (recall) đạt <code>0,213</code> (khoảng hậu nghiệm 95% <code>[0,09; 0,43]</code>; tỷ lệ dương tính giả <code>g = 0,070</code>). Không suy rộng con số này thành độ chính xác của toàn bộ báo chí ngoài khung từ khóa hay suy ra số bài thật bị bỏ sót mỗi tuần.",
      m_b3_h: "Độ thưa theo tuần, điểm gãy năm 2024 và đối chiếu GDELT",
      m_b3_p: "<strong>Độ thưa cao theo tuần:</strong> Có <code>152/308</code> tuần gốc nhận giá trị <code>0</code>; một bài đơn lẻ trong tuần có thể tạo mức điểm khoảng <code>50–70</code> kèm khoảng hậu nghiệm rộng. Người đọc nên ưu tiên bình quân 13 tuần, tháng hoặc quý.<br /><strong>Điểm gãy năm 2024:</strong> Trên số đếm quan sát, tỷ suất bài được gắn nhãn sau điểm gãy gấp <code>3,61</code> lần trước gãy (khoảng hậu nghiệm 95% <code>[2,68; 4,89]</code>, ngày gãy <code>15/07–25/11/2024</code>); khi ước lượng tự do <code>g</code> từ số đếm gộp, tỷ số còn <code>0,91</code> (<code>[0,14; 7,08]</code>).<br /><strong>Đối chiếu GDELT:</strong> Tương quan theo tháng với 47 miền báo chí GDELT ngoài 10 báo chính đạt <code>r = 0,885</code> (theo tuần <code>r = 0,702</code> trên <code>301</code> tuần). Vì được chấm bằng cùng bộ phân loại, đây là kiểm tra độ phủ nguồn tin chứ không phải kiểm định sai số phân loại độc lập.",
      m_b4_h: "Tách biệt bản nghiên cứu cố định và dữ liệu tạm tính nối tiếp",
      m_b4_p: "Dữ liệu tách thành hai lớp: <strong>(1) Bản nghiên cứu cố định <code>v2.3.5</code></strong> (<code>308</code> tuần ISO từ <code>04/01/2021</code> đến <code>29/11/2026</code>, lưu trữ bất biến trên Zenodo tại DOI <code>10.5281/zenodo.24855725</code>) và <strong>(2) Dữ liệu tạm tính nối tiếp sau ngày <code>29/11/2026</code></strong> dự kiến cập nhật sáng thứ Hai hàng tuần vào cột một phía <code>VN_DARU_Realtime_OneSided</code>.",
      rev_log_toggle: "Xem nhật ký kiểm tra mã băm SHA-256 và lịch sử đính chính học thuật",
      rl_th_cyc: "Kỳ lịch Thứ Hai",
      rl_th_dt: "Ngày tạo bản ghi",
      rl_th_ver: "Phiên bản dữ liệu",
      rl_th_frz: "Tổng tuần v2.3.5",
      rl_th_prv: "Tổng tuần tạm tính (is_provisional=1)",
      rl_th_app: "Tuần nối tiếp mới",
      rl_th_rng: "Tuần ISO đã khóa sổ",
      rl_th_sha: "Mã băm SHA-256 (VN_DARU_Weekly_Index.csv)",
      chart_title: "Biểu đồ chuỗi thời gian theo tuần (2021–2026)",
      chart_sub: "Di chuột hoặc chạm trên biểu đồ để xem điểm tuần ISO, số bài được gắn nhãn và khoảng hậu nghiệm Jeffreys 95%. Các đường gióng đánh dấu ngày ký ban hành (hoặc ngày Quốc hội thông qua) của văn bản quy phạm.",
      rng_pilot: "2025–2026",
      rng_custom: "Khoảng tự chọn",
      rng_all: "Toàn bộ 310 tuần (2021–2026)",
      ver_title: "Công cụ kiểm chứng số liệu theo khoảng thời gian tùy chọn (Từ ngày / tuần → Đến ngày / tuần)",
      ver_sub: "Chọn bất kỳ ngày dương lịch hoặc tuần ISO nào để tính trực tiếp từ dữ liệu gốc: trung bình điểm tuần, độ lệch chuẩn, trung vị, khoảng hậu nghiệm Jeffreys 95% cho tỷ suất gộp toàn kỳ, độ thưa, tương quan GDELT, phân rã 10 báo và xuất tệp CSV.",
      ver_btn_static_page: "Bảng kiểm chứng tĩnh ↗",
      ver_lbl_start_date: "Từ ngày (tự quy về tuần ISO):",
      ver_lbl_start_week: "Tuần ISO bắt đầu (Thứ Hai):",
      ver_lbl_end_date: "Đến ngày (tự quy về tuần ISO):",
      ver_lbl_end_week: "Tuần ISO kết thúc (Chủ Nhật):",
      ver_preset_lbl: "Mốc kiểm chứng nhanh:",
      ver_p_308: "Bản nghiên cứu cố định v2.3.5 (308 tuần)",
      ver_p_all: "Toàn bộ chuỗi",
      ver_p_pre: "Trước điểm gãy (01/2021–07/2024)",
      ver_p_post: "Từ điểm gãy (07/2024–11/2026)",
      ver_p_law71: "Sau Luật 71 & NQ 05 (06/2025–nay)",
      ver_p_13w: "13 tuần gần nhất",
      ver_p_4w: "4 tuần gần nhất",
      ver_btn_zoom: "🔍 Thu phóng biểu đồ theo kỳ này",
      ver_btn_copy: "📋 Sao chép thống kê",
      ver_btn_csv: "↓ Tải CSV kỳ đã chọn",
      ver_tbl_series_title: "Bảng A. Thống kê mô tả đầy đủ của 7 chuỗi chỉ số trong khoảng thời gian đã chọn",
      ver_tbl_outlets_title: "Bảng B. Phân rã số đếm trên 10 báo trong nước trong khoảng đã chọn",
      ver_th_ser: "Chuỗi chỉ số",
      ver_th_n: "Tuần hợp lệ",
      ver_th_mean: "Trung bình",
      ver_th_sd: "Độ lệch chuẩn",
      ver_th_med: "Trung vị",
      ver_th_pos: "Tuần > 0",
      ver_th_share: "Tỷ trọng DARU",
      ver_weekly_toggle: "Xem bảng dữ liệu chi tiết từng tuần ISO trong khoảng đã chọn (bấm vào từng tuần để xem phân rã 10 báo)",
      ver_th_wk_mon: "Tuần ISO (T2 – CN)",
      ver_th_jeff: "Jeffreys 95%",
      btn_export_png: "↓ Xuất ảnh PNG",
      tab_head: "1. VN-DARU & khoảng Jeffreys 95%",
      tab_cmp: "2. VN-DARU, VN-DARA & GDELT",
      tab_sub: "3. Bốn chỉ số thành phần",
      tab_open_q: "4. Câu hỏi pháp lý còn mở (0–19)",
      tab_spill: "5. Hệ số hồi quy hậu nghiệm",
      lbl_ma13: "Làm mượt trung bình trượt 13 tuần (13W-MA)",
      eq_table_toggle: "Bảng số liệu tương đương theo quý (2025Q1–2026Q4*, phục vụ tra cứu và khả năng truy cập)",
      th_q: "Quý",
      th_lic: "Lic-Excl",
      th_tax: "Thuế/KT*",
      dash_badge: "Bảng lọc chéo tương tác",
      pbi_title: "Lọc chéo số đếm bài viết theo năm, giai đoạn pháp lý, 10 báo trong nước và 4 nhóm chủ đề",
      pbi_reset: "↺ Đặt lại bộ lọc",
      pbi_sl_yr: "Năm:",
      pbi_sl_gran: "Đơn vị gộp:",
      pbi_gr_q: "Theo quý",
      pbi_gr_w: "Theo tuần",
      pbi_sl_reg: "Giai đoạn:",
      pbi_v1_sub: "Di chuột, chạm hoặc chọn cột để lọc chéo bảng 10 báo và xem phân rã số bài.",
      pbi_v2_title: "2. Số bài được gắn nhãn theo 10 báo trong nước",
      pbi_v2_sub: "Chọn một đầu báo để lọc riêng chuỗi thời gian của tờ báo đó.",
      pbi_v3_title: "3. Cơ cấu tương đối 4 chỉ số thành phần",
      pbi_v3_sub: "Chọn một nhóm chủ đề để lọc bảng câu hỏi pháp lý bên phải.",
      pbi_v4_title: "4. Bảng tham chiếu chi tiết (chọn dòng để xem chi tiết)",
      pbi_v4_sub: "Tra cứu nhanh 19 câu hỏi pháp lý cần theo dõi hoặc danh mục URL ứng viên gần nhất.",
      pbi_mt_led: "19 câu hỏi pháp lý",
      pbi_mt_news: "URL ứng viên gần nhất",
      dl_title: "Tải dữ liệu mở, từ điển biến số và cách trích dẫn",
      dl_sub: "Tất cả tệp CSV mã hóa UTF-8 (dòng kết thúc LF), kiểm tra bất biến mã băm SHA-256 tự động qua GitHub Actions.",
      dl_btn_catalog_page: "Danh mục dữ liệu tĩnh ↗",
      btn_full_dict: "Từ điển dữ liệu (DATA_DICTIONARY.md) ↗",
      dl1_desc: "310 tuần ISO (04/01/2021 – 13/12/2026): chuỗi quan sát chính VN-DARU (Gốc = 100), khoảng hậu nghiệm Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và 19 câu hỏi pháp lý.",
      dl2_desc: "Bảng số đếm cấp đầu báo (10 báo trong nước × 310 tuần): tổng mục XML Sitemap, mẫu số trung vị 13 tuần hai phía & một phía, số bài viết về chính sách và bài được gắn nhãn nêu bất định.",
      dl3_desc: "38.089 URL ứng viên (26 cột) kèm cờ phân tầng văn bản và xác suất hiệu chuẩn; không chứa bất kỳ tiêu đề hay nội dung văn bản bài báo có bản quyền nào.",
      dl4_led_title: "4. Bảng 19 câu hỏi pháp lý (Bản theo dõi & Bản cố định v2.3.5)",
      dl4_led_desc: "Tách riêng bảng theo dõi đang cập nhật theo các đợt rà soát có ngày xác nhận với bản cố định gắn DOI v2.3.5 ngày 29/11/2026.",
      dl6_title: "5. Bảng doanh nghiệp niêm yết (nghiên cứu mở rộng)",
      dl6_desc: "Chỉ tiêu tóm tắt BCTC quý 3/2024 (Vietcap IQ-Insight & Simplize, truy xuất 01/12/2026) và ghi chú công bố công khai có ngày; không cấp lại CC BY cho số liệu BCTC bên thứ ba.",
      dl5_title: "6. Bảng đối chiếu pháp lý ASEAN – EU MiCA (thí điểm)",
      dl5_desc: "Bảng mô tả điều khoản vốn, lưu ký, thuế, chế tài của 6 nước ASEAN và EU MiCA (kiểm tra gốc 05/12/2026, đính chính mục thuế Indonesia theo PMK 50/2025 ngày 11/12/2026).",
      dl_btn_zen308: "↓ Bản cố định v2.3.5 (Zenodo)",
      dl_btn_csv: "↓ CSV cập nhật",
      dl_btn_panel: "↓ Tải bảng 10 báo CSV",
      dl_btn_man: "↓ Tải Manifest CSV",
      dl_btn_led19: "↓ Bản theo dõi CSV",
      dl_btn_led19_frozen: "↓ Bản cố định v2.3.5",
      dl_btn_firms: "↓ Tải bảng 85 DN CSV",
      dl_btn_asean: "↓ Tải bảng so sánh CSV",
      lbl_col_dict: "Từ điển cột",
      dict_inline_toggle: "Tra cứu nhanh từ điển cột chính của VN_DARU_Weekly_Index.csv và trích dẫn nguồn bên thứ ba",
      dict_th_col: "Tên cột",
      dict_th_unit: "Đơn vị",
      dict_th_def: "Định nghĩa & cách tính",
      dict_th_miss: "Giá trị thiếu",
      dict_r1_d: "Ngày Thứ Hai đầu tuần ISO (ví dụ <code>2026-11-23</code> là tuần <code>23–29/11/2026</code>).",
      dict_r2_d: "Chuỗi chính (bản nghiên cứu cố định): tỷ suất bài được gắn nhãn nêu bất định trên mẫu số trung vị 13 tuần hai phía, chuẩn hóa trung bình 308 tuần = 100,00.",
      dict_r3_d: "Khoảng hậu nghiệm Jeffreys 95% theo phân phối hậu nghiệm <code>Gamma(Y + 0,5; 1)</code> suy từ tiên nghiệm Jeffreys <code>Gamma(0,5; 0)</code> trên số đếm quan sát từng tuần.",
      dict_r4_d: "Chuỗi quan sát tính trên mẫu số trung vị 13 tuần một phía, dùng cho dữ liệu tạm tính cập nhật sáng thứ Hai.",
      dict_r5_d: "Chỉ số bài viết về chính sách tài sản số trong nước (chuẩn hóa mức gốc = 100,00).",
      dict_r6_d: "Số bài báo đã khử trùng lặp trên 10 báo trong nước được gắn nhãn nêu bất định (DARU) và viết về chính sách (DARA).",
      dict_r7_d: "Chỉ số thành phần về cấp phép & cơ chế thí điểm (<code>Lic-Excl</code>), đã loại trừ bài viết nêu tên 85 doanh nghiệp mẫu.",
      dict_r8_d: "Chuỗi đối chiếu trên 47 miền báo chí Việt Nam trong GDELT ngoài 10 báo chính, chấm bằng cùng bộ phân loại văn bản.",
      dict_r9_d: "Số câu hỏi pháp lý còn mở (<code>OPEN</code>) kế thừa từ đợt rà soát pháp lý đã xác nhận gần nhất.",
      dict_r10_d: "Chuỗi thử nghiệm hiệu chỉnh sai số đo lường (chỉ định danh yếu qua dạng hàm của <code>g</code>; không dùng làm chuỗi chính).",
      dict_m_none: "Không",
      dict_m_prov: "<code>NaN</code> ở tuần nối tiếp",
      dict_m_gdelt: "<code>NaN</code> ở 7 tuần thiếu GDELT",
      dict_u_cnt: "Số bài (n)",
      dict_u_aux: "Chỉ số phụ",
      third_party_note: "<strong>Nguồn bên thứ ba & điều khoản bản quyền:</strong> (1) <em>GDELT Project:</em> Leetaru, K., & Schrodt, P. A. (2013), truy vấn bảng BigQuery <code>gdelt-bq.gdeltv2.gkg_partitioned</code> giai đoạn <code>2021-01-04</code> – <code>2026-11-29</code> (truy xuất cuối <code>02/12/2026</code>). (2) <em>Số liệu BCTC quý 3/2024 của 85 doanh nghiệp:</em> tổng hợp từ công bố công khai qua <em>Vietcap IQ-Insight</em> và <em>Simplize</em> ngày <code>01/12/2026</code>; không cấp lại giấy phép CC BY 4.0 cho dữ liệu bên thứ ba. (3) <em>Báo chí trong nước:</em> tuyệt đối không phân phối lại tiêu đề hay nội dung văn bản bài báo.",
      btn_copy: "Sao chép trích dẫn",
      btn_dl_bib: "↓ .bib",
      btn_dl_ris: "↓ .ris",
      btn_dl_cff: "↓ CITATION.cff",
      cite_tab_press: "Ghi nguồn ngắn",
      led_sec_title: "19 câu hỏi pháp lý cần theo dõi",
      led_sec_sub: "Theo dõi thủ công các câu hỏi pháp lý cụ thể độc lập với tần suất báo chí qua 16 văn bản quy phạm pháp luật chính thức của Việt Nam.",
      led_date_legal_badge: "Ngày rà soát pháp lý thủ công: 29/11/2026",
      led_date_news_badge: "Tuần dữ liệu tin tức mới nhất: 07–13/12/2026 (Tuần #310 • kỳ 14/12/2026)",
      led_date_note: "Bảng câu hỏi pháp lý chỉ cập nhật khi nhóm tác giả đối chiếu văn bản quy phạm chính thức mới ban hành, không tự cập nhật theo tin báo chí.",
      lf_all: "Tất cả (19)",
      lf_open: "Còn mở — OPEN (7)",
      lf_res: "Đã có quy định — RESOLVED (12)",
      l19_th_id: "Mã",
      l19_th_q: "Câu hỏi pháp lý & chủ thể chịu tác động",
      l19_th_pil: "Nhóm chủ đề",
      l19_th_open: "Mốc phát sinh",
      l19_th_res: "Văn bản giải quyết / ghi chú phạm vi",
      l19_th_st: "Trạng thái",
      badge_ongoing_1: "Nghiên cứu mở rộng — bảng dữ liệu phụ trợ",
      ext_sec_title: "Nghiên cứu mở rộng: Minh họa vốn điều lệ 85 doanh nghiệp niêm yết & Đối chiếu pháp lý ASEAN – EU MiCA",
      ext_sec_sub: "Phần dữ liệu phụ trợ này đã được tách thêm trang riêng để trang chủ gọn nhẹ, đồng thời giữ nguyên toàn bộ bộ lọc tương tác và đường dẫn neo cũ ngay bên dưới.",
      ext_btn_page: "Mở trang Nghiên cứu mở rộng ↗",
      ext_toggle_lbl: "Ẩn / hiện bảng tương tác 85 doanh nghiệp niêm yết và bảng so sánh pháp lý ASEAN – EU MiCA",
      sim_title: "1. Dữ liệu doanh nghiệp niêm yết: minh họa giả định về quy mô vốn điều lệ quý 3/2024",
      sim_sub: "Phép minh họa giả định dưới đây đối chiếu vốn điều lệ công ty mẹ niêm yết trên báo cáo tài chính quý 3/2024 với mức vốn pháp định của pháp nhân vận hành sàn (lưu ý: Điều 8 Nghị quyết 05/2025/NQ-CP yêu cầu thành lập pháp nhân độc lập đáp ứng cơ cấu cổ đông tổ chức). Trong phép đối chiếu này, 24/67 doanh nghiệp thuộc ba ngành ngân hàng, chứng khoán và công nghệ (35,8%) có vốn điều lệ từ 10.000 tỷ đồng trở lên, trong đó có 3/28 công ty chứng khoán (10,7%).",
      btn_dl_85firms: "↓ Tải bảng 85 DN CSV",
      firm_disclaimer_box: "<strong>Miễn trừ trách nhiệm:</strong> Quan điểm trên trang này là của các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý và không khuyến nghị mua, bán bất kỳ cổ phiếu nào.",
      sec_all: "Tất cả (85)",
      sec_bank: "Ngân hàng (27)",
      sec_brok: "Chứng khoán (28)",
      sec_tech: "Công nghệ (12)",
      sec_ctrl: "Nhóm đối chứng phi tài chính (18)",
      sim_search_ph: "Tìm mã cổ phiếu hoặc tên đơn vị (ví dụ: SSI, TCB, VPB, MBB, VCI...)",
      f_th_ticker: "Mã CK (sàn)",
      f_th_sector: "Nhóm ngành",
      f_th_pub: "Ngày công bố BCTC 24Q3",
      f_th_eq: "Vốn CSH 24Q3 (tỷ VND)",
      f_th_ch: "Vốn điều lệ 24Q3 (tỷ VND)",
      f_th_prof: "LNST 4 quý (tỷ VND)",
      f_th_note: "Thông tin công bố công khai có dẫn nguồn & ngày (đến 29/11/2026)",
      f_th_pass: "Đối chiếu giả định vốn 24Q3",
      firm_source_foot: "Nguồn số liệu BCTC quý 3/2024: báo cáo tài chính chuẩn VAS do doanh nghiệp công bố công khai, truy xuất qua Vietcap IQ-Insight và Simplize ngày 01/12/2026 (không áp dụng giấy phép CC BY 4.0 cho dữ liệu BCTC bên thứ ba).",
      badge_ongoing_2: "Bảng đối chiếu pháp lý thí điểm — nhập liệu thủ công",
      asean_sec_title: "2. Bảng đối chiếu quy định pháp lý ASEAN và tham chiếu EU MiCA (thí điểm)",
      asean_sec_sub: "Tổng hợp thủ công bởi Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (kiểm tra gốc ngày 05/12/2026; đính chính có ngày 11/12/2026 tại dòng Indonesia theo PMK 50/2025 hiệu lực 01/08/2025: PPh 22 mức 0,21% trên nền tảng nội địa, chuyển nhượng tài sản mã hóa không chịu VAT). Sáu quốc gia ASEAN ngoài Việt Nam hiện chỉ có bảng văn bản pháp lý và vụ việc thực thi công khai, chưa có chỉ số tin tức báo chí.",
      btn_dl_asean_mat: "↓ Tải bảng so sánh 7 khu vực CSV",
      btn_dl_asean_led: "↓ Tải bảng 36 mục CSV",
      atab_comp: "1. Bảng đối chiếu quy định vốn, lưu ký, thuế & chế tài",
      atab_enf: "2. Nhật ký 11 văn bản / vụ việc thực thi công khai",
      atab_nodes: "3. Phạm vi & phương pháp cập nhật theo nước",
      ac_th_jur: "Vùng tài phán & cơ quan quản lý",
      ac_th_cap: "Quy định vốn tối thiểu & cơ cấu sở hữu",
      ac_th_cust: "Cơ chế tách biệt tài sản khách hàng",
      ac_th_tax: "Thuế, Travel Rule & chế tài",
      ac_th_src: "Nguồn (điều, khoản, liên kết)",
      ac_th_chk: "Trạng thái kiểm chứng & ngày kiểm tra",
      ef_th_dt: "Ngày văn bản",
      ef_th_cty: "Quốc gia & mã hồ sơ",
      ef_th_cat: "Loại biện pháp",
      ef_th_sum: "Tóm tắt nội dung",
      ef_th_lnk: "Liên kết & trạng thái kiểm chứng (kiểm tra 05/12/2026)",
      th_country: "Quốc gia / khu vực",
      th_regime: "Văn bản pháp lý chính được mã hóa",
      th_status: "Loại dữ liệu & phương thức cập nhật",
      rep_title: "Bản tin dữ liệu tuần tự động và tài liệu tóm tắt chính sách",
      rep_btn_pb01: "Policy Brief số 01 (PDF) ↗",
      rep_btn_html: "Bản HTML đầy đủ ↗",
      rep_btn_pdf: "↓ Bản tin PDF",
      rep_disclosure_static: "<strong>Khai báo bản tin dữ liệu tự động:</strong> Số liệu và câu mô tả dưới đây được tạo tự động bằng mẫu câu định sẵn đã kiểm thử từ tệp dữ liệu và bộ phân loại văn bản, <strong>không gắn chữ ký tác giả</strong>. Do số bài theo tuần lẻ rất thưa (152/308 tuần gốc bằng 0), người đọc nên ưu tiên bình quân 13 tuần hoặc số liệu gộp theo tháng, quý.",
      rep_outlets_toggle: "Xem bảng số đếm trên 10 báo trong nước trong tuần cuối",
      rep_th_outlet: "Đầu báo trong nước",
      rep_th_raw: "Tổng mục XML Sitemap",
      rep_th_dara: "Bài viết về chính sách (n)",
      rep_th_daru: "Bài gắn nhãn nêu bất định (n)",
      ft_lnk_bulletins: "Kho bản tin theo kỳ",
      ft_lnk_toi: "Hồ sơ Huỳnh Tấn Tới (ORCID)",
      ft_lnk_authors: "Nhóm tác giả",
      ft_lnk_method: "Phương pháp & giới hạn",
      ft_lnk_verify: "Kiểm chứng số liệu",
      ft_lnk_data: "Danh mục dữ liệu & DOI",
      ft_lnk_ext: "Nghiên cứu mở rộng",
      ft_authors_names: "Huỳnh Tấn Tới & Trần Thị Mỹ Hướng",
      footer_disclaimer: "<strong>Miễn trừ trách nhiệm:</strong> Quan điểm học thuật trên trang này là của cá nhân các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP. Hồ Chí Minh. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý và không khuyến nghị mua, bán bất kỳ cổ phiếu nào. Dữ liệu và bản tin tự động được cung cấp nguyên trạng và có thể có sai sót phân loại.",
      footer_lic: "Bộ dữ liệu chỉ số chính và bảng 19 câu hỏi pháp lý phát hành theo giấy phép Creative Commons Attribution 4.0 International (CC BY 4.0).",
      footer_contact_lbl: "Liên hệ:",
    },
    en: {
      brand_open_tag: "OPEN DATA",
      nav_menu_btn: "Menu",
      nav_notes: "Notes",
      nav_primer: "How to read",
      nav_method: "Methodology",
      nav_chart: "Charts",
      nav_verify: "Verifier",
      nav_data: "Data",
      nav_cite: "❝ Cite",
      nav_ledger: "19 legal questions",
      nav_ongoing: "Extended research",
      nav_report: "Data bulletin",
      nav_author_profile: "Huynh Tan Toi",
      site_title: "Digital-Asset Regulatory Uncertainty Index for Vietnam — VN-DARU",
      site_sub: "Expected update: Monday mornings • 2026-12-14 cycle (310 weeks: 2021-01-04 to 2026-12-13) • Legal review: 2026-11-29",
      hero_h1: "Digital-Asset Regulatory Uncertainty Index for Vietnam",
      hero_desc: "VN-DARU tracks how domestic newspapers cover unresolved points in Vietnam's digital-asset regulations.",
      auth_coauthors_prefix: "Dataset co-authors:",
      author_1_display: "Huynh Tan Toi",
      auth_and: "and",
      author_2_display: "Tran Thi My Huong",
      doi_rel_lbl: "Fixed research release v2.3.5:",
      doi_con_lbl: "Concept DOI:",
      doi_cov_lbl: "310 ISO weeks, first week starting 2021-01-04, final week 2026-12-07 to 2026-12-13",
      hero_legal_rev_lbl: "Legal review:",
      hero_sched_strip: "<span class=\"sched-pill-ok\">✓ Cycle 2026-12-14</span> Data week <strong>2026-12-07 to 2026-12-13</strong> (Week #310, provisional data) • <span class=\"sched-pill-next\">Expected Monday update: 2026-12-21</span> (after ongoing 7-day week closes)",
      hero_pts_unit: "points (baseline = 100)",
      hero_inline_caveat: "Key reading note: Index points are normalized coverage rates (308-week baseline mean = 100), not a risk scale; single-week counts are sparse (152/308 baseline weeks equal zero) and the classifier has bounded error (precision 0.555; recall 0.213 on the N = 150 reviewed sample).",
      btn_dl_v235: "↓ Fixed research release v2.3.5 (308w)",
      btn_dl_live_csv: "↓ Rolling CSV (310w · incl. provisional)",
      btn_open_period_page: "Period permalink ↗",
      btn_jump_cite: "❝ Cite & DOI",
      btn_open_dict: "Data dictionary (EN Markdown)",
      btn_dl_brief: "Policy Brief No. 01 (PDF, EN)",
      cite_title_inline: "❝ How to cite this open dataset (Zenodo v2.3.5 • DOI: 10.5281/zenodo.24855725 • CC BY 4.0)",
      btn_repo: "GitHub repository ↗",
      auth_heading: "Dataset co-authors",
      corr_badge: "Corresponding author",
      hero_disclaimer_short: "Academic views on this site belong solely to the individual authors and do not represent Agribank or the Banking University of Ho Chi Minh City. Nothing herein constitutes investment or legal advice.",
      kpi1_lbl: "VN-DARU / 13-week average (2026-09-14 to 2026-12-13)",
      kpi2_lbl: "Historical peak in observed series (2021–2026)",
      kpi3_lbl: "19 tracked legal questions (reviewed: 2026-11-29)",
      hero_13w_chart_title: "Weekly articles labeled as mentioning uncertainty (13 weeks)",
      hero_13w_tbl_toggle: "Companion 13-week data table",
      th_policy_n: "Policy articles",
      th_labeled_u_n: "Labeled uncertainty",
      mn_eyebrow: "Monday Notes • Signed author commentary",
      mn_empty_title: "No separate signed author note for this period",
      mn_empty_body: "VN-DARU strictly separates the <strong>automated data bulletin</strong> (computed deterministically from audited counts) from <strong>Monday Notes</strong> (short 100–200-word notes manually verified against statutory texts, signed, and merged via GitHub by an author). When no signed note is published for a period, only the unsigned automated data bulletin below appears.",
      mn_btn_author: "Huynh Tan Toi profile & signed notes →",
      mn_btn_archive: "Period bulletin archive ↗",
      aside_eyebrow: "From the legal tracker",
      aside_open_heading: "7 of 19 legal questions remain open",
      aside_open_p2: "Low newspaper coverage over a few weeks does not imply that an underlying legal question has been resolved.",
      aside_open_link: "View all 19 tracked legal questions ↓",
      rep_eyebrow: "Automated data bulletin • Tested deterministic templates",
      rep_btn_permalink: "Period permalink ↗",
      share_bar_lbl: "Share stable permalink for this period:",
      share_utm_lbl: "Optional UTM channel",
      utm_none: "No UTM",
      btn_copy_period_url: "🔗 Copy period link",
      btn_copy_share_draft: "📝 Copy draft share text",
      primer_title: "Reading VN-DARU and VN-DARA via two 2025 weeks and monthly trends",
      primer_sub: "Distinguishing policy articles (DARA) from articles labeled as mentioning uncertainty (DARU), alongside monthly aggregates (2021–2026).",
      primer_r1: "<strong>On article counts (<code>n</code>):</strong> <strong>DARA</strong> counts domestic policy articles on digital assets; <strong>DARU</strong> is the subset labeled as mentioning regulatory uncertainty (pending drafts, unclear licensing, tax, or custody rules; always <code>0 ≤ n_DARU ≤ n_DARA</code>).",
      primer_r2: "<strong>On index points (<code>VN-DARA</code>, <code>VN-DARU</code>):</strong> Index scores are <strong>normalized coverage rates</strong> over 10-newspaper stabilized output (308-week baseline mean <code>= 100.00</code>) — not raw counts and not a 0–100 risk score.",
      primer_ex_h: "Two contrasting weeks in 2025 from the baseline dataset",
      primer_ex_1: "<strong>• Week of 3–9 Mar 2025 (Directive 05/CT-TTg orders draft framework — rules unwritten):</strong> The system recorded <strong>39 policy articles</strong> (<code>VN-DARA = 417.83</code>), including <strong>14 articles labeled as mentioning uncertainty</strong> over <code>11,822</code> standardized articles → <code>VN-DARU = 950.48</code>.",
      primer_ex_2: "<strong>• Week of 8–14 Sep 2025 (Resolution 05/2025/NQ-CP enacted, establishing pilot rules):</strong> Policy articles rose to <strong>72 stories</strong> (<code>VN-DARA = 724.15</code>), mostly reporting enacted rules; only <strong>6 stories mentioned unresolved points</strong> → <code>VN-DARU = 382.41</code>.",
      primer_chart_h: "Monthly Trend: VN-DARU and VN-DARA (2021-01 to present)",
      primer_chart_note: "Hover or tap • Baseline mean = 100",
      primer_leg_u: "Monthly VN-DARU (articles labeled as mentioning uncertainty)",
      primer_leg_a: "Monthly VN-DARA (policy articles)",
      primer_leg_m: "Baseline = 100 (* month includes provisional data)",
      monthly_tbl_toggle: "Companion monthly data table (trailing 12 months)",
      th_month_ym: "Month",
      meth_title: "Methodology, measurement limits, and versioning policy",
      meth_sub: "Users should review estimator definitions, classifier error bounds, and weekly sparsity before interpreting charts or estimating models.",
      meth_btn_static_page: "Static methodology page ↗",
      vsep_web_lbl: "Website version:",
      vsep_data_lbl: "Fixed dataset version:",
      vsep_legal_lbl: "Manual legal review date:",
      m_b1_h: "Estimator definitions and Jeffreys prior vs. posterior",
      m_b1_p: "<strong>VN-DARU</strong> measures the rate of domestic articles labeled as mentioning digital-asset regulatory uncertainty over the 13-week rolling median denominator of 10 national newspapers, normalized so the 308-week baseline mean equals <code>100.00</code>. <strong>VN-DARA</strong> tracks domestic digital-asset policy articles. The <strong>95% Jeffreys posterior interval</strong> derives from the non-informative Jeffreys prior <code>Gamma(0.5, 0)</code> on the Poisson intensity, yielding a <code>Gamma(Y + 0.5, scale = 1)</code> posterior distribution on observed counts <code>Y</code> (with the lower bound clipped to <code>0</code> when <code>Y = 0</code>). <strong>Lic-Excl</strong> (<code>SUB_licensing_Exo</code>) excludes articles naming any of the 85 sample firms. <strong>ROPE</strong> (<code>±0.10 SD</code>) applies solely to regression slopes, never to index levels.",
      m_b2_h: "AI disclosure and classifier error bounds on reviewed sample",
      m_b2_p: "Weekly classification runs a local calibrated multi-task logistic regression (zero cloud LLM calls during scheduled runs). The <code>N = 400</code> training pool was coded using <em>Gemini 4</em>; out-of-sample evaluation uses a two-phase stratified <code>N = 150</code> AI-assisted sample reviewed and adjudicated by both co-authors. On this <code>N = 150</code> sample, estimated DARU precision is <code>0.555</code> and sensitivity (recall) is <code>0.213</code> (95% posterior interval <code>[0.09, 0.43]</code>; false-positive rate <code>g = 0.070</code>). Do not extrapolate these figures to overall press accuracy outside the keyword frame or infer exact missed counts per week.",
      m_b3_h: "Weekly sparsity, 2024 break model, and GDELT comparison",
      m_b3_p: "<strong>High weekly sparsity:</strong> Exactly <code>152/308</code> baseline weeks equal <code>0</code>; a single article yields ~<code>50–70</code> points with a wide interval. Prefer 13-week, monthly, or quarterly aggregates.<br /><strong>2024 break model:</strong> On observed counts, post-break rates are <code>3.61</code>× pre-break rates (95% interval <code>[2.68, 4.89]</code>, break date <code>15 July – 25 November 2024</code>); when <code>g</code> is estimated freely from aggregate counts, the ratio becomes <code>0.91</code> (<code>[0.14, 7.08]</code>).<br /><strong>GDELT comparison:</strong> Monthly correlation across 47 non-panel GDELT domains is <code>r = 0.885</code> (weekly <code>r = 0.702</code> across <code>301</code> weeks); scored with the same classifier, testing source coverage rather than independent label accuracy.",
      m_b4_h: "Separating fixed research release from provisional extensions",
      m_b4_p: "We separate two layers: <strong>(1) Fixed research release <code>v2.3.5</code></strong> (<code>308</code> ISO weeks from <code>2021-01-04</code> to <code>2026-11-29</code>, immutable on Zenodo at DOI <code>10.5281/zenodo.24855725</code>) and <strong>(2) Post-<code>2026-11-29</code> provisional data</strong> expected on Monday mornings in <code>VN_DARU_Realtime_OneSided</code>.",
      rev_log_toggle: "View SHA-256 verification log and academic errata / changelog",
      rl_th_cyc: "Monday schedule cycle",
      rl_th_dt: "Build date",
      rl_th_ver: "Dataset version",
      rl_th_frz: "Total v2.3.5 weeks",
      rl_th_prv: "Total provisional weeks (is_provisional=1)",
      rl_th_app: "Appended new weeks",
      rl_th_rng: "Closed ISO week window",
      rl_th_sha: "SHA-256 (VN_DARU_Weekly_Index.csv)",
      chart_title: "Weekly time-series chart (2021–2026)",
      chart_sub: "Hover or tap on the chart to inspect weekly ISO scores, labeled article counts, and 95% Jeffreys posterior intervals. Vertical lines mark official signing or National Assembly passage dates.",
      rng_pilot: "2025–2026",
      rng_custom: "Custom slice",
      rng_all: "All 310 weeks (2021–2026)",
      ver_title: "Custom Date & ISO-Week Statistical Verifier (From Date / Week → To Date / Week)",
      ver_sub: "Select any calendar dates or ISO weeks to compute directly from source CSV data: weekly mean, SD, median, pooled full-window 95% Jeffreys posterior interval, sparsity, GDELT correlation, 10-newspaper breakdown, and CSV slice export.",
      ver_btn_static_page: "Static verification table ↗",
      ver_lbl_start_date: "From date (maps to ISO week):",
      ver_lbl_start_week: "Start ISO week (Monday):",
      ver_lbl_end_date: "To date (maps to ISO week):",
      ver_lbl_end_week: "End ISO week (Sunday):",
      ver_preset_lbl: "Quick audit presets:",
      ver_p_308: "Fixed research release v2.3.5 (308w)",
      ver_p_all: "Full series",
      ver_p_pre: "Pre-break (2021-01 to 2024-07)",
      ver_p_post: "Post-break (2024-07 to 2026-11)",
      ver_p_law71: "Law 71 & Res. 05 (2025-06 to now)",
      ver_p_13w: "Trailing 13 weeks",
      ver_p_4w: "Trailing 4 weeks",
      ver_btn_zoom: "🔍 Zoom main chart to range",
      ver_btn_copy: "📋 Copy summary stats",
      ver_btn_csv: "↓ Export range CSV",
      ver_tbl_series_title: "Table A. Complete descriptive statistics across 7 index series in selected range",
      ver_tbl_outlets_title: "Table B. 10-newspaper article count breakdown in selected range",
      ver_th_ser: "Index series",
      ver_th_n: "Valid weeks",
      ver_th_mean: "Mean",
      ver_th_sd: "Std. Dev.",
      ver_th_med: "Median",
      ver_th_pos: "Weeks > 0",
      ver_th_share: "DARU share",
      ver_weekly_toggle: "View week-by-week ISO records in selected range (click any week for 10-newspaper details)",
      ver_th_wk_mon: "ISO Week (Mon – Sun)",
      ver_th_jeff: "Jeffreys 95%",
      btn_export_png: "↓ Export PNG",
      tab_head: "1. VN-DARU & Jeffreys 95% interval",
      tab_cmp: "2. VN-DARU, VN-DARA & GDELT",
      tab_sub: "3. Four topic sub-indices",
      tab_open_q: "4. Open legal questions (0–19)",
      tab_spill: "5. Posterior regression slopes",
      lbl_ma13: "Show 13-week moving average (13W-MA)",
      eq_table_toggle: "Equivalent quarterly data table (2025Q1–2026Q4*, for accessibility and lookup)",
      th_q: "Quarter",
      th_lic: "Lic-Excl",
      th_tax: "Tax/Acct*",
      dash_badge: "Interactive cross-filter",
      pbi_title: "Cross-filter article counts by year, legal period, 10 national newspapers, and 4 topic pillars",
      pbi_reset: "↺ Reset filters",
      pbi_sl_yr: "Year:",
      pbi_sl_gran: "Aggregation:",
      pbi_gr_q: "Quarterly",
      pbi_gr_w: "Weekly",
      pbi_sl_reg: "Period:",
      pbi_v1_sub: "Hover, tap, or select a bar to cross-filter the 10-newspaper breakdown.",
      pbi_v2_title: "2. Labeled article counts across 10 national newspapers",
      pbi_v2_sub: "Select a newspaper bar to filter the chart to that outlet's stream.",
      pbi_v3_title: "3. Relative composition of 4 topic sub-indices",
      pbi_v3_sub: "Select a topic slice to filter the legal questions table on the right.",
      pbi_v4_title: "4. Reference table (select any row for details)",
      pbi_v4_sub: "Browse the 19 tracked legal questions or recent candidate URLs.",
      pbi_mt_led: "19 legal questions",
      pbi_mt_news: "Recent candidate URLs",
      dl_title: "Open data downloads, variable dictionary, and citation",
      dl_sub: "UTF-8 LF CSV files with immutable SHA-256 checksums verified automatically via GitHub Actions.",
      dl_btn_catalog_page: "Static data catalog ↗",
      btn_full_dict: "Data dictionary (DATA_DICTIONARY_EN.md) ↗",
      dl1_desc: "310 ISO weeks (2021-01-04 to 2026-12-13): primary observed VN-DARU (Baseline = 100), 95% Jeffreys posterior intervals, VN-DARA, sub-indices, GDELT, and 19 tracked legal questions.",
      dl2_desc: "Newspaper-level weekly counts (10 outlets × 310 weeks): raw sitemap counts, centered & one-sided 13-week medians, policy articles, and uncertainty-labeled articles.",
      dl3_desc: "38,089 candidate URLs (26 columns) with content-tier flags and calibrated probabilities; zero copyrighted newspaper titles or article text.",
      dl4_led_title: "4. 19 Tracked Legal Questions (Active Tracker & Fixed v2.3.5 Copy)",
      dl4_led_desc: "Separates the versioned active legal tracker from the immutable DOI-linked v2.3.5 release snapshot (2026-11-29).",
      dl6_title: "5. Listed-firm data table (extended research)",
      dl6_desc: "Summary 2024Q3 VAS balance-sheet items (via Vietcap IQ-Insight & Simplize, accessed 2026-12-01) and dated public disclosures; third-party financial data not relicensed under CC BY.",
      dl5_title: "6. Comparative ASEAN – EU MiCA legal table (pilot)",
      dl5_desc: "Descriptive statutory rules on capital, custody, tax, and sanctions across 6 ASEAN jurisdictions and EU MiCA (checked 2026-12-05; dated erratum on Indonesia PMK 50/2025 on 2026-12-11).",
      dl_btn_zen308: "↓ Fixed v2.3.5 (Zenodo)",
      dl_btn_csv: "↓ Rolling CSV",
      dl_btn_panel: "↓ Download 10-outlet CSV",
      dl_btn_man: "↓ Download Manifest CSV",
      dl_btn_led19: "↓ Active tracker CSV",
      dl_btn_led19_frozen: "↓ Fixed v2.3.5 CSV",
      dl_btn_firms: "↓ Download 85-firm CSV (EN)",
      dl_btn_asean: "↓ Download comparative CSV",
      lbl_col_dict: "Column dictionary",
      dict_inline_toggle: "Quick column dictionary for VN_DARU_Weekly_Index.csv and third-party data provenance",
      dict_th_col: "Column name",
      dict_th_unit: "Unit / scale",
      dict_th_def: "Definition & formula",
      dict_th_miss: "Missing values",
      dict_r1_d: "ISO week start date (Monday; e.g., <code>2026-11-23</code> covers <code>2026-11-23</code> to <code>2026-11-29</code>).",
      dict_r2_d: "Primary series (fixed research release): rate of uncertainty-labeled articles over centered 13-week rolling median, normalized so 308-week mean = 100.00.",
      dict_r3_d: "95% Jeffreys posterior interval from the <code>Gamma(Y + 0.5, scale = 1)</code> posterior derived under the Jeffreys prior <code>Gamma(0.5, 0)</code> on observed weekly counts.",
      dict_r4_d: "Observed series over backward-looking one-sided 13-week rolling median, used for provisional Monday updates.",
      dict_r5_d: "Domestic digital-asset policy-article index (normalized to baseline mean = 100.00).",
      dict_r6_d: "Weekly deduplicated story counts across 10 national newspapers labeled as mentioning uncertainty (DARU) and policy coverage (DARA).",
      dict_r7_d: "Licensing & sandbox sub-index (<code>Lic-Excl</code>), excluding articles naming any of the 85 sample listed firms.",
      dict_r8_d: "Domain-matched series across 47 non-panel Vietnamese news domains in GDELT, scored with the same text classifier.",
      dict_r9_d: "Count of unresolved (<code>OPEN</code>) statutory questions inherited from the latest confirmed legal review.",
      dict_r10_d: "Experimental measurement-error-adjusted series under weakly identified free-<code>g</code> priors (not used as primary series).",
      dict_m_none: "None",
      dict_m_prov: "<code>NaN</code> on appended weeks",
      dict_m_gdelt: "<code>NaN</code> in 7 GDELT drop weeks",
      dict_u_cnt: "Story count (n)",
      dict_u_aux: "Auxiliary index",
      third_party_note: "<strong>Third-party sources & licensing boundaries:</strong> (1) <em>GDELT Project:</em> Leetaru, K., & Schrodt, P. A. (2013), queried from BigQuery <code>gdelt-bq.gdeltv2.gkg_partitioned</code> covering <code>2021-01-04</code> to <code>2026-11-29</code> (retrieved <code>2026-12-02</code>). (2) <em>85-firm 2024Q3 VAS summary items:</em> retrieved from public filings via <em>Vietcap IQ-Insight</em> and <em>Simplize</em> on <code>2026-12-01</code>; excluded from CC BY 4.0 relicensing. (3) <em>Domestic newspapers:</em> zero article titles or body text redistributed.",
      btn_copy: "Copy citation",
      btn_dl_bib: "↓ .bib",
      btn_dl_ris: "↓ .ris",
      btn_dl_cff: "↓ CITATION.cff",
      cite_tab_press: "Short credit",
      led_sec_title: "19 legal questions to track",
      led_sec_sub: "Manual tracking of concrete legal questions independent of media volume across 16 official Vietnamese statutory instruments.",
      led_date_legal_badge: "Manual legal review date: 2026-11-29",
      led_date_news_badge: "Latest news data week: 2026-12-07 to 2026-12-13 (Week #310 • 2026-12-14 cycle)",
      led_date_note: "The legal questions table updates only when the authors review newly promulgated statutory instruments, never automatically from press coverage.",
      lf_all: "All (19)",
      lf_open: "Open — OPEN (7)",
      lf_res: "Codified — RESOLVED (12)",
      l19_th_id: "Code",
      l19_th_q: "Legal question & affected actor",
      l19_th_pil: "Topic pillar",
      l19_th_open: "Opened by",
      l19_th_res: "Resolving instrument / scope note",
      l19_th_st: "Status",
      badge_ongoing_1: "Extended research — auxiliary tables",
      ext_sec_title: "Extended research: 85 listed firms 2024Q3 charter capital & comparative ASEAN – EU MiCA rules",
      ext_sec_sub: "These auxiliary tables are also available on a dedicated subpage while keeping all interactive filters and legacy anchor links active below.",
      ext_btn_page: "Open Extended Research page ↗",
      ext_toggle_lbl: "Show / hide interactive 85-firm capital table and ASEAN – EU MiCA statutory comparison",
      sim_title: "1. Listed-firm data: hypothetical illustration of 2024Q3 charter capital scale",
      sim_sub: "This hypothetical illustration compares parent-company charter capital reported in 2024Q3 VAS financial statements against statutory minimums for exchange operators (note: Article 8 of Resolution 05/2025/NQ-CP requires establishing a separate legal entity meeting institutional shareholding rules). Here, 24/67 banking, brokerage, and tech firms (35.8%) reported charter capital of at least VND 10,000 billion, including 3/28 brokerages (10.7%).",
      btn_dl_85firms: "↓ Download 85-firm CSV (EN)",
      firm_disclaimer_box: "<strong>Disclaimer:</strong> Views belong solely to the authors and do not represent Agribank or the Banking University of Ho Chi Minh City. Not investment or legal advice or a security recommendation.",
      sec_all: "All (85)",
      sec_bank: "Banks (27)",
      sec_brok: "Brokerages (28)",
      sec_tech: "Tech (12)",
      sec_ctrl: "Non-financial controls (18)",
      sim_search_ph: "Search ticker or company name (e.g., SSI, TCB, VPB, MBB, VCI...)",
      f_th_ticker: "Ticker (exchange)",
      f_th_sector: "Sector",
      f_th_pub: "24Q3 filing date",
      f_th_eq: "24Q3 equity (B VND)",
      f_th_ch: "24Q3 charter (B VND)",
      f_th_prof: "4Q net profit (B VND)",
      f_th_note: "Publicly disclosed information with source & date (as of 2026-11-29)",
      f_th_pass: "Hypothetical 24Q3 comparison",
      firm_source_foot: "2024Q3 VAS financial summary source: public corporate filings retrieved via Vietcap IQ-Insight and Simplize on 2026-12-01 (excluded from CC BY 4.0 relicensing).",
      badge_ongoing_2: "Pilot legal table — manual coding",
      asean_sec_title: "2. Comparative ASEAN legal rules and EU MiCA reference (pilot)",
      asean_sec_sub: "Manually compiled by Huynh Tan Toi and Tran Thi My Huong (checked 2026-12-05; dated erratum 2026-12-11 updating Indonesia's tax entry to MoF Reg. PMK 50/2025 effective 2025-08-01: 0.21% final PPh 22 on domestic platforms, crypto-asset transfers VAT-exempt). Non-Vietnam ASEAN entries cover statutory rules and public enforcement actions only.",
      btn_dl_asean_mat: "↓ Download 7-jurisdiction CSV",
      btn_dl_asean_led: "↓ Download 36-item CSV",
      atab_comp: "1. Statutory capital, custody, tax & sanctions table",
      atab_enf: "2. Log of 11 public supervisory / judicial actions",
      atab_nodes: "3. Coverage scope & update method by jurisdiction",
      ac_th_jur: "Jurisdiction & regulator",
      ac_th_cap: "Minimum capital & ownership rule",
      ac_th_cust: "Client-asset segregation rule",
      ac_th_tax: "Tax, Travel Rule & sanctions",
      ac_th_src: "Source (articles, sections, link)",
      ac_th_chk: "Verification status & check date",
      ef_th_dt: "Instrument date",
      ef_th_cty: "Jurisdiction & ID",
      ef_th_cat: "Action type",
      ef_th_sum: "Summary",
      ef_th_lnk: "Link & verification status (checked 2026-12-05)",
      th_country: "Jurisdiction",
      th_regime: "Core statutory instruments coded",
      th_status: "Data type & update method",
      rep_title: "Automated weekly data bulletin and policy brief",
      rep_btn_pb01: "Policy Brief No. 01 (PDF, EN) ↗",
      rep_btn_html: "Full English HTML ↗",
      rep_btn_pdf: "↓ Bulletin PDF (EN)",
      rep_disclosure_static: "<strong>Automated data bulletin disclosure:</strong> The figures and descriptive sentences below are generated deterministically from the dataset and text classifier via tested templates, <strong>without an author signature</strong>. Because single-week counts are sparse (152/308 baseline weeks equal zero), readers should rely on 13-week, monthly, or quarterly aggregates.",
      rep_outlets_toggle: "View 10-newspaper article counts for the latest week",
      rep_th_outlet: "National newspaper",
      rep_th_raw: "Raw sitemap URLs",
      rep_th_dara: "Policy articles (n)",
      rep_th_daru: "Labeled uncertainty (n)",
      ft_lnk_bulletins: "Bulletin archive",
      ft_lnk_toi: "Huynh Tan Toi profile (ORCID)",
      ft_lnk_authors: "Co-authors",
      ft_lnk_method: "Methodology & limits",
      ft_lnk_verify: "Data verifier",
      ft_lnk_data: "Data catalog & DOI",
      ft_lnk_ext: "Extended research",
      ft_authors_names: "Huynh Tan Toi & Tran Thi My Huong",
      footer_disclaimer: "<strong>Disclaimer:</strong> Academic views on this site belong solely to the individual authors and do not represent Agribank or the Banking University of Ho Chi Minh City. Nothing herein constitutes investment or legal advice or a recommendation to buy or sell any security. Data and automated bulletins are provided as is and may contain classification errors.",
      footer_lic: "Primary index series and the 19-question statutory tracker are licensed under Creative Commons Attribution 4.0 International (CC BY 4.0).",
      footer_contact_lbl: "Contact:",
    },
  };

  const CITATIONS = {
    bibtex: `@dataset{HuynhTran2026_VNDARU_Dataset,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {{VN-DARU} and {VN-DARA}: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021--2026},
  year         = {2026},
  publisher    = {Zenodo},
  version      = {2.3.5},
  doi          = {10.5281/zenodo.24855725},
  note         = {Concept DOI (latest version): 10.5281/zenodo.24855724},
  url          = {https://doi.org/10.5281/zenodo.24855725}
}`,
    apa: `Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Version 2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724)`,
    chicago: `Huynh, Tan Toi, and Thi My Huong Tran. 2026. "VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026." Version 2.3.5. Zenodo. https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724).`,
    ris: `TY  - DATA
TI  - VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021-2026 (Release v2.3.5)
AU  - Huynh, Tan Toi
AU  - Tran, Thi My Huong
PY  - 2026
PB  - Zenodo
ET  - 2.3.5
DO  - 10.5281/zenodo.24855725
N1  - Concept DOI (latest version): 10.5281/zenodo.24855724
UR  - https://doi.org/10.5281/zenodo.24855725
ER  - `,
    policy_vi: `Nguồn dữ liệu: Bộ dữ liệu mở Chỉ số bất định pháp lý tài sản số Việt Nam (VN-DARU, phiên bản 2.3.5), Huỳnh Tấn Tới & Trần Thị Mỹ Hướng (2026), DOI bản phát hành: https://doi.org/10.5281/zenodo.24855725 (DOI khái niệm: https://doi.org/10.5281/zenodo.24855724).`,
    policy_en: `Source: Vietnam Digital-Asset Regulatory Uncertainty Index Open Dataset (VN-DARU, Release v2.3.5), Huynh Tan Toi & Tran Thi My Huong (2026), Release DOI: https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724).`,
  };

  function getCitationText(fmt) {
    if (fmt === "policy") {
      return STATE.lang === "vi" ? CITATIONS.policy_vi : CITATIONS.policy_en;
    }
    return CITATIONS[fmt] || CITATIONS.bibtex;
  }

  function syncLocalizedFileLinks() {
    const isEn = STATE.lang === "en";
    const dictHref = isEn ? "downloads/DATA_DICTIONARY_EN.md" : "downloads/DATA_DICTIONARY.md";
    const briefHref = isEn
      ? "downloads/VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf"
      : "downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf";
    const firmsHref = isEn
      ? "downloads/tab_b3_v22_firm_consortium_dossiers_85_EN.csv"
      : "downloads/tab_b3_v22_firm_consortium_dossiers_85.csv";
    const repHtmlHref = isEn
      ? "reports/VN_DARU_Weekly_Report_Latest_EN.html"
      : "reports/VN_DARU_Weekly_Report_Latest.html";
    const repPdfHref = isEn
      ? "reports/VN_DARU_Weekly_Report_Latest_EN.pdf"
      : "reports/VN_DARU_Weekly_Report_Latest.pdf";

    ["btnHeroDict", "btnFullDict"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.setAttribute("href", dictHref);
    });
    document.querySelectorAll(".dict-file-link").forEach((el) => el.setAttribute("href", dictHref));

    ["btnHeroBrief", "btnRepBrief"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.setAttribute("href", briefHref);
    });

    ["btnDlFirmsCard", "btnDl85Firms"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.setAttribute("href", firmsHref);
    });

    const elRepHtml = document.getElementById("btnRepHtml");
    if (elRepHtml) elRepHtml.setAttribute("href", repHtmlHref);
    const elRepPdf = document.getElementById("btnRepPdf");
    if (elRepPdf) elRepPdf.setAttribute("href", repPdfHref);

    const shaMap = STATE.data?.meta?.sha256_checksums;
    const hashFirmsEl = document.getElementById("hashFirms");
    const firmsFn = isEn
      ? "tab_b3_v22_firm_consortium_dossiers_85_EN.csv"
      : "tab_b3_v22_firm_consortium_dossiers_85.csv";
    if (hashFirmsEl && shaMap && shaMap[firmsFn]) {
      hashFirmsEl.textContent = `SHA-256: ${shaMap[firmsFn]}`;
    }
  }

  function escHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function applyTheme() {
    document.documentElement.setAttribute("data-theme", STATE.theme);
    const btn = document.getElementById("btnTheme");
    if (btn) btn.textContent = STATE.theme === "dark" ? "☀️" : "🌙";
  }

  window.toggleTheme = function () {
    STATE.theme = STATE.theme === "dark" ? "light" : "dark";
    localStorage.setItem("vndaru_theme", STATE.theme);
    applyTheme();
    renderMonthlyPrimerChart();
    renderPbiStudio();
    renderChart();
  };

  function rollingMeanNullable(arr, win) {
    if (!Array.isArray(arr)) return [];
    const out = new Array(arr.length);
    for (let i = 0; i < arr.length; i++) {
      if (arr[i] === null || arr[i] === undefined) {
        out[i] = null;
        continue;
      }
      let s = 0, c = 0;
      for (let j = Math.max(0, i - win + 1); j <= i; j++) {
        if (arr[j] !== null && arr[j] !== undefined) {
          s += arr[j];
          c++;
        }
      }
      out[i] = c > 0 ? +(s / c).toFixed(2) : null;
    }
    return out;
  }

  window.setLang = function (lang) {
    STATE.lang = lang === "en" ? "en" : "vi";
    try { localStorage.setItem("vndaru_lang", STATE.lang); } catch (_) {}
    document.documentElement.lang = STATE.lang;
    document.getElementById("btnVi")?.classList.toggle("active", STATE.lang === "vi");
    document.getElementById("btnEn")?.classList.toggle("active", STATE.lang === "en");
    const dict = I18N[STATE.lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.innerHTML = dict[k];
    });
    const srch = document.getElementById("simSearchInput");
    if (srch && dict.sim_search_ph) srch.placeholder = dict.sim_search_ph;
    document.title = STATE.lang === "vi"
      ? "Chỉ số bất định pháp lý về tài sản số tại Việt Nam — VN-DARU Dữ liệu mở"
      : "Digital-Asset Regulatory Uncertainty Index for Vietnam — VN-DARU Open Data";
    updateHeaderScrollOffset();
    syncLocalizedFileLinks();
    populateMetaAndTables();
    renderMonthlyPrimerChart();
    initVerifierControls();
    renderRangeVerifier();
    renderPbiStudio();
    renderAseanSection();
    renderSimRegimeButtons();
    renderFirmSimulator();
    renderLedgerExplorer();
    renderChart();
  };

  window.setChartMode = function (mode, btn) {
    STATE.mode = mode;
    STATE.hoverIdx = null;
    document.querySelectorAll("#explorer .controls-row .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    const maWrap = document.getElementById("maToggleWrap");
    if (maWrap) maWrap.style.visibility = mode === "spillover" || mode === "open_ledger" ? "hidden" : "visible";
    renderChart();
  };

  window.setRange = function (rng, btn) {
    STATE.range = rng;
    STATE.hoverIdx = null;
    document.querySelectorAll(".range-btn").forEach((b) => b.classList.remove("active"));
    const customBtn = document.getElementById("btnRngCustom");
    if (rng === "custom") {
      if (customBtn) {
        customBtn.style.display = "inline-flex";
        customBtn.classList.add("active");
      }
    } else if (btn) {
      btn.classList.add("active");
    }
    renderChart();
  };

  window.setCiteFmt = function (fmt, btn) {
    STATE.citeFmt = fmt;
    document.querySelectorAll(".cite-tabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    const cb = document.getElementById("citeBox");
    if (cb) cb.textContent = getCitationText(fmt);
  };

  window.copyCitation = function () {
    const txt = getCitationText(STATE.citeFmt);
    window.trackPortalEvent("copy_or_dl_citation", { fmt: STATE.citeFmt, note: "clipboard_copy_not_academic_citation" });
    navigator.clipboard.writeText(txt).then(() => {
      const b = document.getElementById("btnCopyCite");
      if (!b) return;
      const orig = b.innerHTML;
      b.innerHTML = STATE.lang === "vi" ? "✓ Đã sao chép" : "✓ Copied";
      setTimeout(() => { b.innerHTML = orig; }, 1600);
    });
  };

  /* Opt-in privacy-preserving event hook (strictly disabled by default; zero PII, zero network calls) */
  window.trackPortalEvent = function (eventName, props) {
    if (!STATE.data?.meta?.analytics_enabled) return;
    if (typeof window.vndaruCustomAnalyticsSink === "function") {
      try {
        window.vndaruCustomAnalyticsSink(String(eventName), props || {});
      } catch (_) {}
    }
  };

  function updateHeaderScrollOffset() {
    const hdr = document.getElementById("siteHeader");
    if (!hdr) return;
    const isSticky = window.getComputedStyle(hdr).position === "sticky";
    const px = isSticky ? Math.ceil(hdr.getBoundingClientRect().height + 14) : 16;
    document.documentElement.style.setProperty("--header-offset", px + "px");
  }

  window.toggleMobileMenu = function () {
    const nav = document.getElementById("mainNav");
    const btn = document.getElementById("btnMobileMenu");
    if (!nav || !btn) return;
    const open = !nav.classList.contains("open");
    nav.classList.toggle("open", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      const firstLink = nav.querySelector("a, button");
      if (firstLink) firstLink.focus();
    }
  };

  window.closeMobileMenu = function (returnFocus) {
    const nav = document.getElementById("mainNav");
    const btn = document.getElementById("btnMobileMenu");
    if (!nav || !btn) return;
    if (nav.classList.contains("open")) {
      nav.classList.remove("open");
      btn.setAttribute("aria-expanded", "false");
      if (returnFocus) btn.focus();
    }
  };

  function fmtScoreLocale(val, digits = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const num = Number(val);
    return num.toLocaleString(STATE.lang === "vi" ? "vi-VN" : "en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtIntLocale(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Math.round(Number(val)).toLocaleString(STATE.lang === "vi" ? "vi-VN" : "en-US");
  }

  function getCurrentPeriodPermalinkWithUtm() {
    const d = STATE.data;
    const endMon = d?.meta?.period_end_monday || "2026-12-07";
    const base = (d?.meta?.portal_url || "https://vhm43564h.github.io/VN-DARU-2/").replace(/\/?$/, "/") + "ban-tin/" + endMon + "/";
    const ch = document.getElementById("shareUtmChannel")?.value || "";
    if (!ch) return base;
    return `${base}?utm_source=${encodeURIComponent(ch)}&utm_medium=academic_share&utm_campaign=vndaru_weekly`;
  }

  window.copyCurrentPeriodLink = function () {
    const u = getCurrentPeriodPermalinkWithUtm();
    window.trackPortalEvent("copy_period_link", { url: u });
    navigator.clipboard.writeText(u).then(() => {
      const btn = document.getElementById("btnCopyPeriodUrl");
      if (!btn) return;
      const orig = btn.textContent;
      btn.textContent = STATE.lang === "vi" ? "✓ Đã sao chép liên kết" : "✓ Link copied";
      setTimeout(() => { btn.textContent = orig; }, 1700);
    });
  };

  window.copyCurrentPeriodDraft = function () {
    const d = STATE.data;
    if (!d) return;
    const m = d.meta;
    const isVi = STATE.lang === "vi";
    const u = getCurrentPeriodPermalinkWithUtm();
    const closeMonIso = m.closing_monday_cycle || addDaysIso(m.period_end_sunday, 1);
    const draft = isVi
      ? `[VN-DARU Kỳ ${fmtDmyVi(closeMonIso)} · Tuần ${fmtWinVi(m.period_end_monday, m.period_end_sunday)}] VN-DARU bình quân 13 tuần: ${fmtScoreLocale(m.latest_13w_mean)} điểm (gốc 308 tuần = 100); tuần cuối ghi nhận ${m.latest_n_dara} bài viết về chính sách, ${m.latest_n_daru} bài gắn nhãn nêu bất định. ${m.open_questions_now}/${m.total_questions_now} câu hỏi pháp lý cần theo dõi còn mở.\n${u}`
      : `[VN-DARU Cycle ${closeMonIso} · Week ${m.period_end_monday} to ${m.period_end_sunday}] 13-week VN-DARU average: ${fmtScoreLocale(m.latest_13w_mean)} points (308-week baseline = 100); latest week recorded ${m.latest_n_dara} policy articles and ${m.latest_n_daru} uncertainty-labeled articles. ${m.open_questions_now}/${m.total_questions_now} tracked legal questions remain open.\n${u}`;
    window.trackPortalEvent("copy_period_share_draft", { period: m.period_end_monday });
    navigator.clipboard.writeText(draft).then(() => {
      const btn = document.getElementById("btnCopyShareDraft");
      if (!btn) return;
      const orig = btn.textContent;
      btn.textContent = isVi ? "✓ Đã sao chép nội dung nháp" : "✓ Draft copied";
      setTimeout(() => { btn.textContent = orig; }, 1700);
    });
  };

  window.exportChartPNG = function () {
    const srcCanvas = document.getElementById("mainChart");
    if (!srcCanvas) return;
    const out = document.createElement("canvas");
    const padTop = 58;
    const padBot = 32;
    const dpr = window.devicePixelRatio || 1;
    out.width = srcCanvas.width;
    out.height = srcCanvas.height + (padTop + padBot) * dpr;
    const octx = out.getContext("2d");
    const isDark = STATE.theme === "dark";
    octx.fillStyle = isDark ? "#0f172a" : "#ffffff";
    octx.fillRect(0, 0, out.width, out.height);

    octx.save();
    octx.scale(dpr, dpr);
    const hCss = out.height / dpr;
    octx.fillStyle = isDark ? "#f1f5f9" : "#0b2545";
    octx.font = "bold 14.5px sans-serif";
    const modeNames = {
      headline: "VN-DARU (v2.3.5): Observed Weekly Index, 13-Week Mean & Jeffreys 95% Interval",
      compare: "VN-DARU vs. VN-DARA Regulatory Attention vs. Same-Classifier GDELT",
      subindices: "VN-DARU Topic Sub-Indices (Lic-Excl, AML/FATF, Tax/Accounting, Property/Payment)",
      open_ledger: "Vietnam 19-Question Statutory Ledger: Count of Open Legal Questions (2021–2026)",
      spillover: "Observed-Series Bayesian Posterior Slopes & 95% Posterior Intervals (±0.10 SD ROPE)",
    };
    octx.fillText(modeNames[STATE.mode] || "VN-DARU Dataset v2.3.5", 18, 26);
    octx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    octx.font = "12px sans-serif";
    octx.fillText("Huynh Tan Toi & Tran Thi My Huong (2026) • DOI: 10.5281/zenodo.24855725 • CC-BY 4.0", 18, 45);
    octx.restore();

    octx.drawImage(srcCanvas, 0, padTop * dpr);

    octx.save();
    octx.scale(dpr, dpr);
    octx.fillStyle = isDark ? "#64748b" : "#94a3b8";
    octx.font = "11px sans-serif";
    octx.fillText("https://vhm43564h.github.io/VN-DARU-2/ • Views are the authors' own; not investment or legal advice.", 18, hCss - 11);
    octx.restore();

    const a = document.createElement("a");
    a.download = `VN_DARU_v235_${STATE.mode}_${STATE.range}.png`;
    a.href = out.toDataURL("image/png");
    a.click();
  };

  function fmtDmyVi(isoStr) {
    const p = String(isoStr || "").split("-");
    return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : String(isoStr || "");
  }

  function fmtWinVi(monIso, sunIso) {
    const p1 = String(monIso || "").split("-");
    const p2 = String(sunIso || "").split("-");
    if (p1.length !== 3 || p2.length !== 3) return `${monIso} – ${sunIso}`;
    if (p1[0] === p2[0] && p1[1] === p2[1]) return `${p1[2]}–${p2[2]}/${p2[1]}/${p2[0]}`;
    return `${p1[2]}/${p1[1]}–${p2[2]}/${p2[1]}/${p2[0]}`;
  }

  function populateMetaAndTables() {
    const d = STATE.data;
    if (!d) return;
    const m = d.meta;
    const isVi = STATE.lang === "vi";

    // Dynamically synchronize live week count, provisional counts from is_provisional flag, and separate legal review date
    const nWeeks = Number(m.n_weeks || (d.weekly?.week?.length || 308));
    const nApp = Math.max(0, Number(m.n_appended_realtime_weeks ?? (nWeeks - 308)));
    const provArr = Array.isArray(d.weekly?.is_provisional) ? d.weekly.is_provisional : [];
    const frzCap = Math.min(308, provArr.length);
    let nFrzProv = 0, nTotProv = 0;
    for (let i = 0; i < provArr.length; i++) {
      if (Number(provArr[i]) === 1) {
        nTotProv++;
        if (i < frzCap) nFrzProv++;
      }
    }
    if (!provArr.length) {
      nFrzProv = Number(m.n_right_edge_provisional_weeks ?? 4);
      nTotProv = Number(m.n_provisional_weeks ?? (nFrzProv + nApp));
    }
    const nFrzNonProv = Math.max(0, 308 - nFrzProv);
    const legalVerified = m.legal_ledger_vn_verified !== false && Boolean(m.legal_ledger_vn_reviewed_date);
    const legalRevIso = legalVerified ? m.legal_ledger_vn_reviewed_date : "unverified";
    const legalRevVi = legalVerified ? fmtDmyVi(legalRevIso) : "chưa xác minh";
    const totQ = Number(m.total_questions_now || (d.ledger_19?.length || 19));
    const openQ = Number(m.open_questions_now ?? 7);
    const resQ = Number(m.resolved_questions_now ?? (totQ - openQ));
    const openIds = Array.isArray(m.open_question_ids_now) ? m.open_question_ids_now : [];
    const portalVer = m.portal_version || "2.5.0-web";

    const endMon = m.period_end_monday || d.weekly?.week?.[nWeeks - 1] || "2026-11-23";
    const endSun = m.period_end_sunday || "2026-11-29";
    const w13Mon = m.period_13w_start_monday || d.weekly?.week?.[Math.max(0, nWeeks - 13)] || "2026-08-31";
    const endSunVi = fmtDmyVi(endSun);
    const wkWinVi = fmtWinVi(endMon, endSun);
    const w13WinVi = fmtWinVi(w13Mon, endSun);
    const closeMonIso = m.closing_monday_cycle || addDaysIso(endSun, 1);
    const ongoingSunIso = m.ongoing_week_sunday || addDaysIso(closeMonIso, 6);
    const nextCronIso = m.next_scheduled_monday || addDaysIso(closeMonIso, 7);
    const closeMonVi = fmtDmyVi(closeMonIso);
    const nextCronVi = fmtDmyVi(nextCronIso);
    const ongoingWinVi = fmtWinVi(closeMonIso, ongoingSunIso);

    const heroLegalEl = document.getElementById("heroLegalRevDate");
    if (heroLegalEl) heroLegalEl.textContent = isVi ? legalRevVi : legalRevIso;
    const vsepVerEl = document.getElementById("vsepPortalVer");
    if (vsepVerEl) vsepVerEl.textContent = portalVer;
    const ftVerEl = document.getElementById("footerPortalVer");
    if (ftVerEl) ftVerEl.textContent = portalVer;
    const vsepLegEl = document.getElementById("vsepLegalDate");
    if (vsepLegEl) vsepLegEl.textContent = isVi ? legalRevVi : legalRevIso;

    ["btnHeroPeriodLink", "btnRepPermalink"].forEach((id) => {
      const a = document.getElementById(id);
      if (a) a.setAttribute("href", `ban-tin/${endMon}/`);
    });
    const shareUrlTxt = document.getElementById("sharePeriodUrlText");
    if (shareUrlTxt) shareUrlTxt.textContent = getCurrentPeriodPermalinkWithUtm();

    const setI18nDynamic = (key, viHtml, enHtml) => {
      document.querySelectorAll(`[data-i18n="${key}"]`).forEach((el) => {
        el.innerHTML = isVi ? viHtml : enHtml;
      });
    };

    setI18nDynamic(
      "site_sub",
      `Dự kiến cập nhật sáng thứ Hai • Kỳ ${closeMonVi} (${nWeeks} tuần: 04/01/2021 – ${endSunVi}) • Rà soát pháp lý: ${legalRevVi}`,
      `Expected Monday morning update • Cycle ${closeMonIso} (${nWeeks} weeks: 2021-01-04 to ${endSun}) • Legal review: ${legalRevIso}`
    );
    setI18nDynamic(
      "hero_sched_strip",
      `<span class="sched-pill-ok">✓ Kỳ ${closeMonVi}</span> Tuần dữ liệu <strong>${wkWinVi}</strong> (Tuần #${nWeeks}, ${nTotProv > 0 ? "có dữ liệu tạm tính" : "bản cố định"}) • <span class="sched-pill-next">Dự kiến cập nhật sáng thứ Hai ${nextCronVi}</span> (khi tuần ${ongoingWinVi} kết thúc đủ 7 ngày)`,
      `<span class="sched-pill-ok">✓ Cycle ${closeMonIso}</span> Data week <strong>${endMon} to ${endSun}</strong> (Week #${nWeeks}, ${nTotProv > 0 ? "provisional data" : "fixed release"}) • <span class="sched-pill-next">Expected Monday morning update: ${nextCronIso}</span> (after ongoing week ${closeMonIso}–${ongoingSunIso} completes 7 days)`
    );

    // Overdue update warning (never claims updated automatically just because schedule passed!)
    const overdueEl = document.getElementById("overdueUpdateBanner");
    if (overdueEl) {
      const dueMs = Date.parse(`${nextCronIso}T08:00:00+07:00`);
      if (Number.isFinite(dueMs) && Date.now() > dueMs + 7 * 3600 * 1000) {
        overdueEl.style.display = "block";
        overdueEl.innerHTML = isVi
          ? `<strong>⚠ Cảnh báo chậm lịch dự kiến:</strong> Đã qua khung giờ dự kiến sáng thứ Hai <code>${nextCronVi}</code> nhưng kỳ mới chưa được xuất bản (có thể nguồn báo chí đang lỗi kiểm định hoặc chờ chạy bù). Trang đang phục vụ kỳ hợp lệ gần nhất: <strong>tuần ${wkWinVi}</strong>.`
          : `<strong>⚠ Scheduled update overdue:</strong> Past the expected Monday morning window (<code>${nextCronIso}</code>) without a newly published week (one or more feeds may have failed health checks). Serving the latest verified data week: <strong>${endMon} to ${endSun}</strong>.`;
      } else {
        overdueEl.style.display = "none";
      }
    }

    setI18nDynamic(
      "doi_cov_lbl",
      m.period_human_vi || `${nWeeks} tuần ISO, tuần đầu 04/01/2021, tuần cuối ${wkWinVi}`,
      m.period_human_en || `${nWeeks} ISO weeks, first week starting 2021-01-04, final week ${endMon} to ${endSun}`
    );
    setI18nDynamic(
      "kpi1_lbl",
      `VN-DARU / Trung bình 13 tuần (${w13WinVi})`,
      `VN-DARU / 13-week average (${w13Mon} to ${endSun})`
    );
    setI18nDynamic(
      "kpi3_lbl",
      `${totQ} câu hỏi pháp lý cần theo dõi (rà soát: ${legalRevVi})`,
      `${totQ} tracked legal questions (reviewed: ${legalRevIso})`
    );
    setI18nDynamic(
      "nav_ledger",
      `${totQ} câu hỏi pháp lý`,
      `${totQ} legal questions`
    );
    setI18nDynamic(
      "led_sec_title",
      `${totQ} câu hỏi pháp lý cần theo dõi`,
      `${totQ} legal questions to track`
    );
    setI18nDynamic(
      "lf_all",
      `Tất cả (${totQ})`,
      `All (${totQ})`
    );
    setI18nDynamic(
      "lf_open",
      `Còn mở — OPEN (${openQ})`,
      `Open — OPEN (${openQ})`
    );
    setI18nDynamic(
      "lf_res",
      `Đã có quy định — RESOLVED (${resQ})`,
      `Codified — RESOLVED (${resQ})`
    );
    setI18nDynamic(
      "rng_all",
      `Toàn bộ ${nWeeks} tuần (2021–2026)`,
      `All ${nWeeks} weeks (2021–2026)`
    );
    setI18nDynamic(
      "ver_p_all",
      `Toàn bộ chuỗi (${nWeeks} tuần)`,
      `Full series (${nWeeks}w)`
    );
    setI18nDynamic(
      "btn_dl_live_csv",
      nTotProv > 0
        ? `↓ CSV cập nhật (${nWeeks} tuần · có dữ liệu tạm tính)`
        : `↓ CSV cập nhật (${nWeeks} tuần)`,
      nTotProv > 0
        ? `↓ Rolling CSV (${nWeeks}w · incl. provisional)`
        : `↓ Rolling CSV (${nWeeks}w)`
    );
    setI18nDynamic(
      "m_b4_p",
      `Dữ liệu tách thành hai lớp: <strong>(1) Bản nghiên cứu cố định <code>v2.3.5</code></strong> (<code>308</code> tuần ISO từ <code>04/01/2021</code> đến <code>29/11/2026</code>, lưu trữ bất biến trên Zenodo tại DOI <code>10.5281/zenodo.24855725</code>; gồm <code>${nFrzNonProv}</code> tuần có đủ cửa sổ mẫu số trung vị hai phía <code>±6</code> tuần và <code>${nFrzProv}</code> tuần biên phải mang cờ <code>is_provisional = 1</code>) và <strong>(2) Dữ liệu tạm tính nối tiếp sau ngày <code>29/11/2026</code></strong> dự kiến cập nhật sáng thứ Hai hàng tuần cho các tuần ISO đã hoàn tất đủ 7 ngày vào cột một phía <code>VN_DARU_Realtime_OneSided</code> (hiện có <code>${nApp}</code> tuần nối tiếp đến hết Chủ Nhật <code>${endSunVi}</code>, tổng <code>${nTotProv}</code> dòng mang cờ <code>is_provisional = 1</code> trong tệp <code>${nWeeks}</code> tuần). Phiên bản website hiện tại: <code>${escHtml(portalVer)}</code> • Phiên bản dữ liệu gốc: <code>v2.3.5</code> • Ngày rà soát pháp lý: <code>${escHtml(legalRevVi)}</code>.`,
      `We separate two layers: <strong>(1) Fixed research release <code>v2.3.5</code></strong> (<code>308</code> ISO weeks from <code>2021-01-04</code> to <code>2026-11-29</code>, immutable on Zenodo at DOI <code>10.5281/zenodo.24855725</code>; comprising <code>${nFrzNonProv}</code> symmetric <code>±6</code>-week centered weeks and <code>${nFrzProv}</code> right-edge boundary rows carrying <code>is_provisional = 1</code>) and <strong>(2) Post-<code>2026-11-29</code> provisional extensions</strong> expected on Monday mornings for completed 7-day ISO weeks in <code>VN_DARU_Realtime_OneSided</code> (currently <code>${nApp}</code> appended week${nApp === 1 ? "" : "s"} through <code>${endSun}</code>, <code>${nTotProv}</code> total <code>is_provisional = 1</code> rows across <code>${nWeeks}</code> weeks). Website version: <code>${escHtml(portalVer)}</code> • Fixed dataset version: <code>v2.3.5</code> • Legal review date: <code>${escHtml(legalRevIso)}</code>.`
    );
    setI18nDynamic(
      "led_date_legal_badge",
      `Ngày rà soát pháp lý thủ công: ${legalRevVi}`,
      `Manual legal review date: ${legalRevIso}`
    );
    setI18nDynamic(
      "led_date_news_badge",
      `Tuần dữ liệu tin tức mới nhất: ${wkWinVi} (Tuần #${nWeeks} • kỳ ${closeMonVi})`,
      `Latest news data week: ${endMon} to ${endSun} (Week #${nWeeks} • ${closeMonIso} cycle)`
    );
    setI18nDynamic(
      "dl1_desc",
      nApp > 0
        ? `${nWeeks} tuần ISO (04/01/2021 – ${endSunVi}; gồm 308 tuần bản nghiên cứu cố định v2.3.5 + ${nApp} tuần dữ liệu tạm tính nối tiếp, tổng ${nTotProv} dòng có is_provisional = 1): chuỗi quan sát chính VN-DARU (Gốc = 100), khoảng hậu nghiệm Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và ${totQ} câu hỏi pháp lý.`
        : `308 tuần ISO đầy đủ (04/01/2021 – 29/11/2026; ${nFrzProv} tuần biên phải có is_provisional = 1): chuỗi quan sát chính VN-DARU (Gốc = 100), khoảng hậu nghiệm Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và ${totQ} câu hỏi pháp lý.`,
      nApp > 0
        ? `${nWeeks} ISO weeks (2021-01-04 to ${endSun}; 308 fixed v2.3.5 weeks + ${nApp} provisional extension${nApp > 1 ? "s" : ""}, ${nTotProv} total rows with is_provisional = 1): primary observed VN-DARU (Baseline = 100), 95% Jeffreys posterior intervals, VN-DARA, sub-indices, GDELT, and ${totQ} tracked legal questions.`
        : `308 complete ISO weeks (2021-01-04 to 2026-11-29; ${nFrzProv} right-edge rows with is_provisional = 1): primary observed VN-DARU (Baseline = 100), 95% Jeffreys posterior intervals, VN-DARA, sub-indices, GDELT, and ${totQ} tracked legal questions.`
    );
    setI18nDynamic(
      "dl2_desc",
      `Bảng số đếm cấp đầu báo (10 báo trong nước × ${nWeeks} tuần): tổng mục XML Sitemap, mẫu số trung vị 13 tuần hai phía &amp; một phía, số bài viết về chính sách (DARA) và bài được gắn nhãn nêu bất định (DARU).`,
      `Newspaper-level weekly counts (10 outlets × ${nWeeks} weeks): raw sitemap counts, centered &amp; one-sided 13-week medians, policy articles (DARA), and uncertainty-labeled articles (DARU).`
    );
    setI18nDynamic(
      "rep_outlets_toggle",
      `Xem bảng số đếm trên 10 báo trong nước trong tuần ${wkWinVi}`,
      `View 10-newspaper article counts for week ${endMon} to ${endSun}`
    );

    // Primary 13-Week Score (separate 13w weekly mean vs 13w pooled rate + Jeffreys 95%)
    const el13 = document.getElementById("kpi13wMean");
    const sub13 = document.getElementById("kpi13wSub");
    if (el13 && m.latest_13w_mean !== undefined) {
      el13.textContent = fmtScoreLocale(m.latest_13w_mean);
      const pooledVal = m.latest_13w_pooled !== undefined ? m.latest_13w_pooled : m.latest_13w_mean;
      const n13A = m.latest_13w_n_dara !== undefined ? m.latest_13w_n_dara : "";
      if (sub13) {
        sub13.textContent = isVi
          ? `${m.latest_13w_mean < 100 ? "Thấp hơn" : "So với"} mức gốc 100 điểm • Chỉ số tỷ suất gộp 13 tuần: ${fmtScoreLocale(pooledVal)} điểm (n = ${m.latest_13w_n_daru} bài được gắn nhãn nêu bất định${n13A !== "" ? ` / ${n13A} bài viết về chính sách` : ""}; khoảng hậu nghiệm Jeffreys 95%: [${fmtScoreLocale(m.latest_13w_ci_lo)}; ${fmtScoreLocale(m.latest_13w_ci_hi)}])`
          : `${m.latest_13w_mean < 100 ? "Below" : "Compared with"} the 100-point baseline • 13-week pooled rate index: ${fmtScoreLocale(pooledVal)} points (n = ${m.latest_13w_n_daru} uncertainty-labeled articles${n13A !== "" ? ` / ${n13A} policy articles` : ""}; 95% Jeffreys posterior interval: [${fmtScoreLocale(m.latest_13w_ci_lo)}, ${fmtScoreLocale(m.latest_13w_ci_hi)}])`;
      }
    }

    const wkReadoutEl = document.getElementById("heroWeekReadout");
    if (wkReadoutEl && STATE.report?.narrative) {
      const narCur = isVi ? STATE.report.narrative.vi : STATE.report.narrative.en;
      if (narCur?.lead_brief) wkReadoutEl.textContent = narCur.lead_brief;
    }

    // Historical Peak Card — dynamically attach peak event ONLY when peak_week matches a sourced event!
    const elPk = document.getElementById("kpiPeak");
    const subPk = document.getElementById("kpiPeakSub");
    if (elPk && m.peak_bbd !== undefined) {
      const pkEnd = addDaysIso(m.peak_week, 6);
      const evVi = m.peak_event_vi ? ` (${m.peak_event_vi})` : "";
      const evEn = m.peak_event_en ? ` (${m.peak_event_en})` : "";
      elPk.textContent = fmtScoreLocale(m.peak_bbd);
      if (subPk) {
        subPk.textContent = isVi
          ? `Tuần ${fmtWinVi(m.peak_week, pkEnd)}${evVi} • n = ${m.peak_n_daru} bài • Khoảng Jeffreys 95%: [${fmtScoreLocale(m.peak_ci_lo)}; ${fmtScoreLocale(m.peak_ci_hi)}]`
          : `Week ${m.peak_week} to ${pkEnd}${evEn} • n = ${m.peak_n_daru} articles • Jeffreys 95% interval: [${fmtScoreLocale(m.peak_ci_lo)}, ${fmtScoreLocale(m.peak_ci_hi)}]`;
      }
    }

    const elOq = document.getElementById("kpiOpenQ");
    const subOq = document.getElementById("kpiOpenQSub");
    if (elOq && m.open_questions_now !== undefined) {
      elOq.textContent = `${openQ} / ${totQ}`;
      if (subOq) {
        subOq.textContent = isVi
          ? `${resQ}/${totQ} câu hỏi đã có quy định (Luật 71, NQ 05, TT 15/32/41, NĐ 284) • Rà soát pháp lý thủ công (${legalRevVi}) tách riêng với tuần dữ liệu tin tức (${endSunVi})`
          : `${resQ}/${totQ} questions codified (Law 71, Res. 05, Circ. 15/32/41, Dec. 284) • Manual legal review (${legalRevIso}) separate from latest news week (${endSun})`;
      }
    }

    // Hero 13-week interactive bar chart & companion table
    const bars13 = Array.isArray(d.bars_13w) ? d.bars_13w : [];
    const hbarsEl = document.getElementById("hero13wBars");
    const hbarsAct = document.getElementById("hero13wActiveReadout");
    if (hbarsEl && bars13.length > 0) {
      const maxBar = Math.max(1, ...bars13.map((b) => Number(b.n_daru || 0)));
      hbarsEl.innerHTML = bars13
        .map((b, idx) => {
          const cnt = Number(b.n_daru || 0);
          const hPx = Math.max(3, Math.round((96 * cnt) / maxBar));
          const isPk = cnt === maxBar && cnt > 0;
          const rngLbl = isVi ? fmtWinVi(b.week_start, b.week_end) : `${b.week_start} → ${b.week_end}`;
          const tipStr = isVi
            ? `${rngLbl} · ${cnt} bài gắn nhãn bất định / ${b.n_dara} bài chính sách (VN-DARU: ${fmtScoreLocale(b.vn_daru)})`
            : `${rngLbl} · ${cnt} uncertainty-labeled / ${b.n_dara} policy articles (VN-DARU: ${fmtScoreLocale(b.vn_daru)})`;
          return `<div class="hbar" tabindex="0" role="listitem" data-bidx="${idx}" title="${escHtml(tipStr)}" aria-label="${escHtml(tipStr)}"><b>${cnt}</b><i class="${isPk ? "hbar-peak" : ""}" style="height:${hPx}px"></i></div>`;
        })
        .join("");

      const showBarReadout = (idx) => {
        const b = bars13[idx];
        if (!b || !hbarsAct) return;
        hbarsEl.querySelectorAll(".hbar").forEach((el, j) => el.classList.toggle("active", j === idx));
        const rngLbl = isVi ? fmtWinVi(b.week_start, b.week_end) : `${b.week_start}–${b.week_end}`;
        hbarsAct.textContent = isVi
          ? `${rngLbl}: ${b.n_daru} bài bất định / ${b.n_dara} bài chính sách (${fmtScoreLocale(b.vn_daru)} điểm)`
          : `${rngLbl}: ${b.n_daru} uncertainty / ${b.n_dara} policy (${fmtScoreLocale(b.vn_daru)} pts)`;
      };
      if (hbarsAct) {
        hbarsAct.textContent = isVi ? "Chạm hoặc chọn cột để xem chi tiết tuần" : "Hover, tap, or focus a bar for week details";
      }
      hbarsEl.querySelectorAll(".hbar").forEach((barNode) => {
        const idx = Number(barNode.getAttribute("data-bidx"));
        barNode.addEventListener("mouseenter", () => showBarReadout(idx));
        barNode.addEventListener("focus", () => showBarReadout(idx));
        barNode.addEventListener("touchstart", () => showBarReadout(idx), { passive: true });
        barNode.addEventListener("click", () => openWeekDrawer(bars13[idx].week_start));
        barNode.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            openWeekDrawer(bars13[idx].week_start);
          }
        });
      });

      setI18nDynamic("hero_13w_legend_start", fmtDmyVi(bars13[0].week_start), bars13[0].week_start);
      setI18nDynamic("hero_13w_legend_mid", `13 tuần · ${m.latest_13w_n_daru} bài`, `13 weeks · ${m.latest_13w_n_daru} articles`);
      setI18nDynamic("hero_13w_legend_end", fmtDmyVi(bars13[bars13.length - 1].week_end), bars13[bars13.length - 1].week_end);

      const h13Body = document.querySelector("#hero13wTable tbody");
      if (h13Body) {
        h13Body.innerHTML = bars13
          .slice()
          .reverse()
          .map((b) => {
            const wLbl = isVi ? fmtWinVi(b.week_start, b.week_end) : `${b.week_start} → ${b.week_end}`;
            return `<tr class="pbi-click-row" onclick="openWeekDrawer('${b.week_start}')">
              <td><strong>${escHtml(wLbl)}</strong>${b.is_provisional ? ' <span class="badge-neutral">prov</span>' : ""}</td>
              <td class="num">${b.n_dara}</td>
              <td class="num"><strong>${b.n_daru}</strong></td>
              <td class="num">${fmtScoreLocale(b.vn_daru)}</td>
            </tr>`;
          })
          .join("");
      }
    }

    // Signed Monday Notes (`Ghi chú thứ Hai`) & Open Legal Questions Aside
    const mnBox = document.getElementById("mondayNoteContainer");
    const appNotes = Array.isArray(d.approved_notes) ? d.approved_notes : [];
    const curNote =
      appNotes.find((n) => n.week_start === endMon && n.language === STATE.lang) ||
      appNotes.find((n) => n.language === STATE.lang) ||
      null;
    if (mnBox) {
      if (curNote) {
        const authNm = isVi ? curNote.author.name_vi : curNote.author.name_en;
        const pubLbl = isVi ? fmtDmyVi(curNote.published_on) : curNote.published_on;
        const wkNoteLbl = isVi ? fmtWinVi(curNote.week_start, curNote.week_end) : `${curNote.week_start} to ${curNote.week_end}`;
        const srcLinks = (curNote.sources || [])
          .map((su, si) => `<a href="${escHtml(su)}" target="_blank" rel="noopener">${isVi ? `Nguồn #${si + 1}` : `Source #${si + 1}`}</a>`)
          .join(" • ");
        mnBox.setAttribute("data-signed-note", "true");
        mnBox.innerHTML = `
          <h2 class="editorial-h2">${escHtml(curNote.title)}</h2>
          <div class="editorial-note-body">${curNote.body_html}</div>
          <div class="monday-byline">
            <span class="monday-avatar">${escHtml(curNote.author.initials || "TT")}</span>
            <div>
              <a href="${escHtml(curNote.author.profile_path)}" class="author-link">${escHtml(authNm)}</a>
              <span style="font-weight:400;color:var(--ink-muted);font-size:12.8px;">
                • ${isVi ? `Ký ngày ${pubLbl} (kỳ tuần ${wkNoteLbl})` : `Signed ${pubLbl} (week ${wkNoteLbl})`}
                ${srcLinks ? ` • ${srcLinks}` : ""}
              </span>
            </div>
          </div>`;
      } else {
        mnBox.removeAttribute("data-signed-note");
        mnBox.innerHTML = `
          <h2 class="editorial-h2">${I18N[STATE.lang].mn_empty_title}</h2>
          <p class="editorial-p">${I18N[STATE.lang].mn_empty_body}</p>
          <div class="monday-note-links">
            <a href="tac-gia/huynh-tan-toi/" class="btn btn-outline btn-sm" onclick="trackPortalEvent('view_author_profile',{source:'monday_notes'})">${escHtml(I18N[STATE.lang].mn_btn_author)}</a>
            <a href="ban-tin/" class="btn btn-outline btn-sm">${escHtml(I18N[STATE.lang].mn_btn_archive)}</a>
          </div>`;
      }
    }

    setI18nDynamic(
      "aside_open_heading",
      `${openQ} trong ${totQ} câu hỏi còn mở`,
      `${openQ} of ${totQ} legal questions remain open`
    );
    const firstOpenRow = (d.ledger_19 || []).find((r) => r.adjudicated_status === "OPEN");
    const exOpenHtmlVi = firstOpenRow
      ? ` Ví dụ ở <strong>${escHtml(firstOpenRow.question_id)}</strong>: ${escHtml(firstOpenRow.sub_question)}`
      : "";
    const exOpenHtmlEn = firstOpenRow
      ? ` Example (<strong>${escHtml(firstOpenRow.question_id)}</strong>): ${escHtml(firstOpenRow.sub_question)}`
      : "";
    setI18nDynamic(
      "aside_open_p1",
      `Theo đợt rà soát văn bản quy phạm ngày <strong>${escHtml(legalRevVi)}</strong>, ${openQ} mã câu hỏi vẫn ở trạng thái <code>OPEN</code> (<code>${escHtml(openIds.join(", "))}</code>).${exOpenHtmlVi}`,
      `As of the <strong>${escHtml(legalRevIso)}</strong> statutory review, ${openQ} questions remain <code>OPEN</code> (<code>${escHtml(openIds.join(", "))}</code>).${exOpenHtmlEn}`
    );
    setI18nDynamic(
      "aside_open_link",
      `Xem đầy đủ ${totQ} câu hỏi pháp lý cần theo dõi ↓`,
      `View all ${totQ} tracked legal questions ↓`
    );

    // Companion monthly table (trailing 12 months)
    const mCompBody = document.querySelector("#monthlyCompanionTable tbody");
    const mRowsAll = getMonthlySeriesFromData(d);
    if (mCompBody && mRowsAll.length > 0) {
      mCompBody.innerHTML = mRowsAll
        .slice(-12)
        .reverse()
        .map(
          (rm) => `<tr>
            <td><strong>${escHtml(rm.ym)}${rm.is_provisional ? "*" : ""}</strong></td>
            <td class="num"><strong>${fmtScoreLocale(rm.daru)}</strong></td>
            <td class="num">${rm.n_daru}</td>
            <td class="num">${fmtScoreLocale(rm.dara)}</td>
            <td class="num">${rm.n_dara}</td>
          </tr>`
        )
        .join("");
    }

    const qBody = document.querySelector("#quarterlyTable tbody");
    if (qBody && Array.isArray(d.quarterly)) {
      const qRows = d.quarterly.filter((r) => r.yq >= "2025Q1");
      qBody.innerHTML = qRows
        .map(
          (r) => `<tr>
            <td><strong>${escHtml(r.yq)}${r.yq === "2026Q4" ? "*" : ""}</strong></td>
            <td class="num"><strong>${fmtScoreLocale(r.bbd, 1)}</strong></td>
            <td class="num">${fmtScoreLocale(r.dara, 1)}</td>
            <td class="num">${fmtScoreLocale(r.sub_lic, 1)}</td>
            <td class="num">${fmtScoreLocale(r.sub_tax, 1)}</td>
            <td class="num">${fmtScoreLocale(r.sub_aml, 1)}</td>
          </tr>`
        )
        .join("");
    }

    const revBody = document.querySelector("#revisionLogTable tbody");
    if (revBody && Array.isArray(d.revision_log)) {
      revBody.innerHTML = d.revision_log
        .map((r) => {
          const rngParts = String(r.latest_week_range || "").split("to");
          const cycIso = r.monday_cycle || (rngParts.length === 2 ? addDaysIso(rngParts[1].trim(), 1) : r.run_date);
          return `<tr>
            <td><strong>${escHtml(cycIso)}</strong></td>
            <td>${escHtml(r.run_date)}</td>
            <td><strong>v${escHtml(r.dataset_version)}</strong></td>
            <td class="num">${r.n_frozen_weeks}</td>
            <td class="num">${r.n_provisional_weeks}</td>
            <td class="num">${r.n_appended_weeks || 0}</td>
            <td>${escHtml(r.latest_week_range)}</td>
            <td><code>${escHtml(r.weekly_csv_sha256)}</code></td>
          </tr>`;
        })
        .join("");
    }

    const clBox = document.getElementById("portalChangelogList");
    if (clBox && Array.isArray(d.changelog)) {
      clBox.innerHTML = d.changelog
        .map((c) => {
          const t = isVi ? c.title_vi : c.title_en;
          const b = isVi ? c.details_vi : c.details_en;
          return `<div class="cl-item">
            <div class="cl-head">${escHtml(c.version)} — ${escHtml(t)} <span class="cl-date">(${escHtml(c.date)})</span></div>
            <div class="cl-body">${escHtml(b)}</div>
          </div>`;
        })
        .join("");
    }

    const aBody = document.querySelector("#aseanTable tbody");
    if (aBody && Array.isArray(d.asean_daru)) {
      aBody.innerHTML = d.asean_daru
        .map((a) => {
          const nm = isVi ? a.name_vi : a.name_en;
          const regTxt = isVi ? a.regime : (a.regime_en || a.regime);
          const stTxt = isVi ? a.status : (a.status_en || a.status);
          return `<tr>
            <td><strong>${escHtml(nm)}</strong></td>
            <td>${escHtml(regTxt)}</td>
            <td><span class="badge-neutral">${escHtml(stTxt)}</span></td>
          </tr>`;
        })
        .join("");
    }

    const cb = document.getElementById("citeBox");
    if (cb) cb.textContent = getCitationText(STATE.citeFmt);
    syncLocalizedFileLinks();
    renderWeeklyReport();
  }

  /* --- Section 6.2: Pilot Comparative ASEAN Legal Ledger (Descriptive Only, Zero Risk Scores) --- */
  window.setAseanTab = function (tab, btn) {
    STATE.aseanTab = tab;
    ["Comp", "Enf", "Nodes"].forEach((k) => {
      const m = { Comp: "comp", Enf: "enf", Nodes: "nodes" }[k];
      document.getElementById("btnAsean" + k)?.classList.toggle("active", m === tab);
      const pane = document.getElementById("asean" + k + "Pane");
      if (pane) pane.style.display = m === tab ? "block" : "none";
    });
  };

  function renderAseanSection() {
    const d = STATE.data;
    if (!d) return;
    const isVi = STATE.lang === "vi";

    const tbody = document.querySelector("#aseanCompareTable tbody");
    if (tbody && Array.isArray(d.asean_capital_7)) {
      tbody.innerHTML = d.asean_capital_7
        .map((r) => {
          const lnkMain = r.primary_source_url
            ? `<a href="${escHtml(r.primary_source_url)}" target="_blank" rel="noopener">${isVi ? "Văn bản chính ↗" : "Primary text ↗"}</a>`
            : `<span>${isVi ? "Chưa có liên kết trực tiếp" : "Direct link unverified"}</span>`;
          const secLbl = r.jurisdiction_code === "ID"
            ? (isVi ? "Thuế PMK 50/2025 ↗" : "PMK 50/2025 Tax ↗")
            : (isVi ? "Lưu ký/Án lệ ↗" : "Custody/Case law ↗");
          const lnkCust = r.custody_source_url
            ? ` • <a href="${escHtml(r.custody_source_url)}" target="_blank" rel="noopener">${secLbl}</a>`
            : "";
          return `<tr class="pbi-click-row" onclick="openJurDrawer('${escHtml(r.jurisdiction_code)}')">
            <td><strong>${escHtml(r.jurisdiction_name)}</strong><br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.primary_regulator)}</span></td>
            <td><strong>${escHtml(r.min_capital_rule)}</strong><br/><span style="font-size:11.5px;color:var(--ink-secondary);">${escHtml(r.ownership_and_prudential_rule)}</span></td>
            <td>${escHtml(r.client_custody_segregation)}</td>
            <td>${escHtml(r.tax_and_travel_rule)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${isVi ? "Chế tài" : "Sanctions"}: ${escHtml(r.unlicensed_sanctions)}</span></td>
            <td>${escHtml(r.source_clause_citation)}<br/><span style="font-size:11.5px;">${lnkMain}${lnkCust}</span></td>
            <td><span style="font-size:11.5px;">${escHtml(r.verification_status)}</span><br/><span class="badge-neutral">${isVi ? "Kiểm tra" : "Checked"}: ${escHtml(r.last_checked_date)}</span></td>
          </tr>`;
        })
        .join("");
    }

    const tbEnf = document.querySelector("#enfEventsTable tbody");
    if (tbEnf && Array.isArray(d.asean_enforcement)) {
      const enfSorted = d.asean_enforcement.slice().sort((a, b) => String(b.event_date).localeCompare(String(a.event_date)));
      tbEnf.innerHTML = enfSorted
        .map((e) => {
          const lnk = e.verified_url
            ? `<a href="${escHtml(e.verified_url)}" target="_blank" rel="noopener">${isVi ? "Liên kết nguồn ↗" : "Source link ↗"}</a><br/><span style="font-size:11px;color:var(--ink-muted);">${escHtml(e.source_verification_status)}</span>`
            : `<span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(e.source_verification_status || (isVi ? "Chưa kiểm chứng liên kết trực tiếp" : "Direct permalink unverified"))}</span>`;
          return `<tr>
            <td><strong>${escHtml(e.event_date)}</strong></td>
            <td><strong>${escHtml(e.country)}</strong> • <code>${escHtml(e.source_id)}</code></td>
            <td><span class="badge-phase">${escHtml(e.action_category)}</span></td>
            <td>${escHtml(e.summary)}</td>
            <td>${lnk}</td>
          </tr>`;
        })
        .join("");
    }
  }

  /* --- Section 6.1: Ongoing Research — Hypothetical 2024Q3 Firm Capital Comparison --- */
  function firmMeetsHypotheticalRule(firm, reg) {
    const isFinTech = firm.sector_group === "BANK" || firm.sector_group === "BROKERAGE" || firm.sector_group === "TECH";
    if (!isFinTech) return false;
    const ch = Number(firm.charter_2024q3_bn) || 0;
    const eq = Number(firm.eq_2024q3_bn) || 0;
    const prof = Number(firm.trailing_profit_2024q3_bn) || 0;
    if (reg.vnRule) {
      return ch >= reg.vndBn && prof > 0;
    }
    return ch >= reg.vndBn && eq >= reg.vndBn;
  }

  function renderSimRegimeButtons() {
    const wrap = document.getElementById("simRegimeBtns");
    if (!wrap) return;
    wrap.innerHTML = SIM_REGIMES.map((r, idx) => {
      const lbl = STATE.lang === "vi" ? r.vi : r.en;
      const cls = `sim-pill ${idx === STATE.simRegimeIdx ? "active" : ""}`;
      return `<button class="${cls}" onclick="setSimRegime(${idx})">${escHtml(lbl)}</button>`;
    }).join("");
  }

  window.setSimRegime = function (idx) {
    STATE.simRegimeIdx = idx;
    renderSimRegimeButtons();
    renderFirmSimulator();
  };

  window.setSimSector = function (sec, btn) {
    STATE.simSector = sec;
    document.querySelectorAll("#simSectorTabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderFirmSimulator();
  };

  window.renderFirmSimulator = function () {
    const d = STATE.data;
    if (!d || !Array.isArray(d.firms_85)) return;
    const reg = SIM_REGIMES[STATE.simRegimeIdx] || SIM_REGIMES[5];
    const allFirms = d.firms_85;
    const isVi = STATE.lang === "vi";

    let passBank = 0, passBrok = 0, passTech = 0;
    allFirms.forEach((f) => {
      if (firmMeetsHypotheticalRule(f, reg)) {
        if (f.sector_group === "BANK") passBank++;
        else if (f.sector_group === "BROKERAGE") passBrok++;
        else if (f.sector_group === "TECH") passTech++;
      }
    });
    const passTot = passBank + passBrok + passTech;

    const statsEl = document.getElementById("simStatsStrip");
    if (statsEl) {
      statsEl.innerHTML = `
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Ngân hàng trong mẫu (trên 27)" : "Sample commercial banks (of 27)"}</div>
          <div class="sim-stat-val">${passBank}/27 <span style="font-size:13px;color:var(--ink-muted);">(${((100 * passBank) / 27).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Công ty chứng khoán trong mẫu (trên 28)" : "Sample securities brokerages (of 28)"}</div>
          <div class="sim-stat-val">${passBrok}/28 <span style="font-size:13px;color:var(--ink-muted);">(${((100 * passBrok) / 28).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Doanh nghiệp công nghệ trong mẫu (trên 12)" : "Sample tech firms (of 12)"}</div>
          <div class="sim-stat-val">${passTech}/12 <span style="font-size:13px;color:var(--ink-muted);">(${((100 * passTech) / 12).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Tổng ba ngành ngân hàng, chứng khoán, công nghệ (trên 67)" : "Combined three sectors (of 67 firms)"}</div>
          <div class="sim-stat-val">${passTot}/67 <span style="font-size:13px;color:var(--ink-muted);">(${((100 * passTot) / 67).toFixed(1)}%)</span></div>
        </div>`;
    }

    const q = (document.getElementById("simSearchInput")?.value || "").trim().toLowerCase();
    const filtered = allFirms
      .filter((f) => STATE.simSector === "ALL" || f.sector_group === STATE.simSector)
      .filter((f) => !q || String(f.ticker).toLowerCase().includes(q) || String(f.name_en).toLowerCase().includes(q) || String(f.verified_pilot_consortium_note || "").toLowerCase().includes(q) || String(f.verified_pilot_consortium_note_en || "").toLowerCase().includes(q))
      .sort((a, b) => Number(b.charter_2024q3_bn) - Number(a.charter_2024q3_bn));

    const tbody = document.querySelector("#firms85Table tbody");
    if (!tbody) return;
    tbody.innerHTML = filtered
      .map((f) => {
        const isControl = f.sector_group === "CONTROL";
        const ok = firmMeetsHypotheticalRule(f, reg);
        let statusHtml = "";
        if (isControl) {
          statusHtml = `<span class="badge-neutral">${isVi ? "Nhóm đối chứng" : "Control group"}</span>`;
        } else if (ok) {
          statusHtml = `<span class="badge-neutral">${isVi ? "Trên mức minh họa" : "Above illustrative level"}</span>`;
        } else {
          statusHtml = `<span class="badge-neutral">${isVi ? "Dưới mức minh họa" : "Below illustrative level"}</span>`;
        }
        const eq = Number(f.eq_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const ch = Number(f.charter_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const pf = Number(f.trailing_profit_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const rawNote = isVi ? f.verified_pilot_consortium_note : (f.verified_pilot_consortium_note_en || f.verified_pilot_consortium_note);
        const note = rawNote
          ? `<span>${escHtml(rawNote)}</span>`
          : `<span style="color:var(--ink-muted);">${isVi ? "Không ghi nhận công bố dự án sàn riêng đến 29/11/2026" : "No separate exchange filing recorded through 2026-11-29"}</span>`;
        return `<tr class="pbi-click-row" onclick="openFirmDrawer('${escHtml(f.ticker)}')">
          <td><strong>${escHtml(f.ticker)}</strong> <span style="font-size:11px;color:var(--ink-muted);">(${escHtml(f.exchange)})</span><br/><span style="font-size:11px;color:var(--ink-muted);">${escHtml(f.name_en)}</span></td>
          <td><span class="badge-phase">${escHtml(f.sector_group)}</span></td>
          <td>${escHtml(f.public_date_2024q3 || "")}</td>
          <td class="num">${eq}</td>
          <td class="num"><strong>${ch}</strong></td>
          <td class="num">${pf}</td>
          <td>${note}</td>
          <td class="num">${statusHtml}</td>
        </tr>`;
      })
      .join("");
  };

  /* --- Section 5: 19-Question Statutory Ledger --- */
  window.setLedFilter = function (flt, btn) {
    STATE.ledFilter = flt;
    document.querySelectorAll("#ledFilterTabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderLedgerExplorer();
  };

  function renderLedgerExplorer() {
    const d = STATE.data;
    if (!d) return;
    const l19 = (d.ledger_19 || []).filter((r) => {
      if (STATE.ledFilter === "ALL") return true;
      if (STATE.ledFilter === "OPEN" || STATE.ledFilter === "RESOLVED") return r.adjudicated_status === STATE.ledFilter;
      return r.pillar === STATE.ledFilter;
    });

    const tb19 = document.querySelector("#ledger19Table tbody");
    if (tb19) {
      tb19.innerHTML = l19
        .map((r) => {
          const isOpen = r.adjudicated_status === "OPEN";
          const stBadge = isOpen ? `<span class="badge-orange">OPEN</span>` : `<span class="badge-pass">RESOLVED</span>`;
          const resInfo = r.resolved_doc_clause
            ? `<strong>${escHtml(r.resolved_doc_clause)}</strong> (${escHtml(r.resolved_date)})<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.scope_note)}</span>`
            : `<span style="color:var(--ink-muted);">${escHtml(r.scope_note)}</span>`;
          return `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
            <td><strong>${escHtml(r.question_id)}</strong></td>
            <td><strong>${escHtml(r.sub_question)}</strong><br/><span style="font-size:11.5px;color:var(--ink-muted);">${STATE.lang === "vi" ? "Chủ thể" : "Actor"}: ${escHtml(r.affected_actor)}</span></td>
            <td><span class="badge-phase">${escHtml(r.pillar)}</span></td>
            <td>${escHtml(r.open_date)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.open_source)}</span></td>
            <td>${resInfo}</td>
            <td class="num">${stBadge}</td>
          </tr>`;
        })
        .join("");
    }
  }

  /* --- Section 7: Automated Descriptive Weekly Statistical Summary --- */
  function renderWeeklyReport() {
    const rep = STATE.report;
    const grid = document.getElementById("repNarrativeGrid");
    if (!rep || !grid) return;

    const isVi = STATE.lang === "vi";
    const nar = isVi ? rep.narrative.vi : rep.narrative.en;
    const subEl = document.getElementById("repSubtitle");
    if (subEl) {
      const cycMon = rep.closing_monday_cycle || addDaysIso(rep.week_end, 1);
      const nextMon = rep.next_scheduled_monday || addDaysIso(rep.week_end, 8);
      const ongSun = rep.ongoing_week_end || addDaysIso(cycMon, 6);
      subEl.textContent = isVi
        ? `Kỳ lịch Thứ Hai ${fmtDmyVi(cycMon)}: đã chốt tuần hoàn tất ${rep.week_start} đến ${rep.week_end} (tổng N = ${rep.n_total_weeks} tuần ISO) • Tuần đang diễn ra (${fmtWinVi(cycMon, ongSun)}) tự động chốt lúc 08:00 Thứ Hai ${fmtDmyVi(nextMon)} • Tạo tệp: ${rep.generated_at_ict} (${rep.run_origin})`
        : `Monday ${cycMon} schedule cycle: closed completed ISO week ${rep.week_start} to ${rep.week_end} (total N = ${rep.n_total_weeks} ISO weeks) • Ongoing week (${cycMon} to ${ongSun}) closes automatically on Monday ${nextMon} at 08:00 ICT • File built: ${rep.generated_at_ict} (${rep.run_origin})`;
    }
    const hlEl = document.getElementById("repHeadline");
    if (hlEl) hlEl.textContent = nar.headline;

    const cards = isVi
      ? [
          { tag: "1. Số liệu chỉ số chính & kiểm tra ngưỡng nhận định", body: nar.p1_exec },
          { tag: "2. Số liệu các chỉ số thành phần (tham khảo)", body: nar.p2_sub_and_ledger },
          { tag: "3. Số đếm bài quốc tế & trạng thái sổ cái 19 câu hỏi", body: nar.p3_regime_context },
          { tag: "4. Giới hạn sai số phân loại & trạng thái phiên bản", body: nar.p4_method_guard },
        ]
      : [
          { tag: "1. Primary index readout & threshold check", body: nar.p1_exec },
          { tag: "2. Component sub-index readings", body: nar.p2_sub_and_ledger },
          { tag: "3. Foreign article counts & 19-question ledger", body: nar.p3_regime_context },
          { tag: "4. Classifier error bounds & version status", body: nar.p4_method_guard },
        ];

    grid.innerHTML = cards
      .map((c) => `<div class="rep-card"><div class="rep-card-tag">${escHtml(c.tag)}</div><p>${escHtml(c.body)}</p></div>`)
      .join("");

    const sigBox = document.getElementById("repSignalsBox");
    const wkSigs = Array.isArray(rep.week_signals) ? rep.week_signals.slice(0, 6) : [];
    if (sigBox) {
      if (wkSigs.length > 0) {
        sigBox.style.display = "block";
        sigBox.innerHTML = `
          <div class="rep-sig-head">
            <span>${isVi ? `Danh mục URL ứng viên trong tuần (${rep.week_start} – ${rep.week_end})` : `Recorded candidate URLs during week (${rep.week_start} – ${rep.week_end})`}</span>
            <span style="font-weight:600;color:var(--ink-muted);">${isVi ? "Tóm tắt chủ đề do hệ thống sinh tự động từ URL — không phải tiêu đề nguyên văn của báo" : "Automated topic summary from URL slug — not verbatim newspaper headline"}</span>
          </div>
          <div class="rep-sig-grid">
            ${wkSigs
              .map((s) => {
                const catTxt = isVi ? s.category_vi : s.category_en;
                const sumTxt = isVi ? `Tóm tắt: ${s.headline_vi}` : `Summary: ${s.theme_en}`;
                const outTxt = isVi ? s.outlet_vi : s.outlet_en;
                return `<div class="rep-sig-pill">
                  <div class="rep-sig-meta">
                    <span><strong>${escHtml(outTxt)}</strong> • ${escHtml(s.pub_date)}</span>
                    <span class="badge-neutral">${escHtml(catTxt)}</span>
                  </div>
                  <a class="rep-sig-link" href="${escHtml(s.url)}" target="_blank" rel="noopener">${escHtml(sumTxt)} ↗</a>
                </div>`;
              })
              .join("")}
          </div>`;
      } else {
        sigBox.style.display = "none";
      }
    }

    const outBody = document.querySelector("#repOutletsTable tbody");
    if (outBody && Array.isArray(rep.outlets)) {
      outBody.innerHTML = rep.outlets
        .map(
          (o) => `<tr>
            <td><strong>${escHtml(isVi ? o.name_vi : o.name_en)}</strong> <span style="color:var(--ink-muted);font-size:12px;">(${escHtml(o.code)})</span></td>
            <td class="num">${o.tot_raw.toLocaleString()}</td>
            <td class="num">${o.dara}</td>
            <td class="num"><strong>${o.daru}</strong></td>
          </tr>`
        )
        .join("");
    }
  }

  /* --- Main Time-Series & Posterior Regression Canvas Engine --- */
  let CHART_GEOM = null;

  window.renderChart = function () {
    const d = STATE.data;
    if (!d) return;
    const canvas = document.getElementById("mainChart");
    if (!canvas) return;
    const wrap = canvas.parentElement;
    const dpr = window.devicePixelRatio || 1;
    const W = wrap.clientWidth - 16;
    const H = wrap.clientHeight - 16;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const isDark = STATE.theme === "dark";
    const gridCol = isDark ? "#1e293b" : "#e2e8f0";
    const axisTxtCol = isDark ? "#94a3b8" : "#64748b";

    if (STATE.mode === "spillover") {
      renderSpilloverBars(ctx, W, H, d.spillovers || [], isDark);
      return;
    }

    const wk = d.weekly;
    let startIdx = 0;
    let endExcl = wk.week.length;
    if (STATE.range === "pilot") {
      startIdx = Math.max(0, wk.week.findIndex((w) => w >= "2025-01-06"));
    } else if (STATE.range === "3y") {
      startIdx = Math.max(0, wk.week.findIndex((w) => w >= "2024-01-01"));
    } else if (STATE.range === "custom" && STATE.ver.initialized) {
      startIdx = Math.max(0, Math.min(wk.week.length - 1, STATE.ver.startIdx));
      endExcl = Math.max(startIdx + 1, Math.min(wk.week.length, STATE.ver.endIdx + 1));
    }

    const weeks = wk.week.slice(startIdx, endExcl);
    const useMA = document.getElementById("chkMA")?.checked;
    const win = useMA ? 13 : 1;

    let series = [];
    let bandLo = null, bandHi = null;
    const isLedgerMode = STATE.mode === "open_ledger";
    const activeDaru = wk.active_daru || wk.bbd;
    const hasRealtimeTail = Array.isArray(wk.realtime_onesided) && wk.bbd.some((v, idx) => v === null && wk.realtime_onesided[idx] !== null);

    if (STATE.mode === "headline") {
      bandLo = rollingMeanNullable(wk.ci_lo, win).slice(startIdx, endExcl);
      bandHi = rollingMeanNullable(wk.ci_hi, win).slice(startIdx, endExcl);
      series = [
        {
          label: STATE.lang === "vi" ? "VN-DARU từng tuần (quan sát)" : "Weekly observed VN-DARU",
          color: isDark ? "#64748b" : "#94a3b8",
          width: 1.0,
          values: activeDaru.slice(startIdx, endExcl),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU (trung bình trượt 13 tuần)" : "VN-DARU (13-week moving mean)",
          color: isDark ? "#38bdf8" : "#0b2545",
          width: 2.35,
          values: rollingMeanNullable(activeDaru, 13).slice(startIdx, endExcl),
        },
      ];
      if (hasRealtimeTail) {
        const firstRtIdx = wk.bbd.findIndex((v, idx) => v === null && wk.realtime_onesided[idx] !== null);
        const joinFromIdx = Math.max(0, firstRtIdx - 1);
        const baseTailSource = useMA ? rollingMeanNullable(activeDaru, 13) : activeDaru;
        const rtConnected = baseTailSource.map((v, idx) => (idx >= joinFromIdx && firstRtIdx >= 0 ? v : null));
        series.push({
          label: STATE.lang === "vi" ? "Dòng nối tiếp tạm tính (một phía)" : "Provisional one-sided extension",
          color: "#14b8a6",
          width: 2.35,
          values: rtConnected.slice(startIdx, endExcl),
        });
      }
    } else if (STATE.mode === "compare") {
      series = [
        { label: STATE.lang === "vi" ? "VN-DARU (10 báo quốc gia)" : "VN-DARU (10 national newspapers)", color: isDark ? "#38bdf8" : "#0b2545", width: 2.2, values: rollingMeanNullable(activeDaru, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "VN-DARA (chú ý pháp lý nội địa)" : "VN-DARA (domestic regulatory attention)", color: "#f59e0b", width: 1.85, values: rollingMeanNullable(wk.dara, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "GDELT 47 miền (cùng bộ phân loại)" : "GDELT 47 domains (same classifier)", color: "#14b8a6", width: 1.75, values: rollingMeanNullable(wk.gdelt_excl10, win).slice(startIdx, endExcl) },
      ];
    } else if (STATE.mode === "subindices") {
      series = [
        { label: STATE.lang === "vi" ? "Cấp phép loại trừ tên DN (Lic-Excl)" : "Firm-excluded licensing (Lic-Excl)", color: "#3b82f6", width: 2.2, values: rollingMeanNullable(wk.sub_lic, win).slice(startIdx, endExcl) },
        { label: "AML / FATF", color: "#a78bfa", width: 1.85, values: rollingMeanNullable(wk.sub_aml, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "Thuế & kế toán*" : "Tax & accounting*", color: "#f59e0b", width: 1.55, values: rollingMeanNullable(wk.sub_tax, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "Tài sản & thanh toán*" : "Property & payment*", color: "#14b8a6", width: 1.55, values: rollingMeanNullable(wk.sub_prop, win).slice(startIdx, endExcl) },
      ];
    } else if (isLedgerMode) {
      series = [
        {
          label: STATE.lang === "vi" ? "Số câu hỏi pháp lý còn mở (trên tổng 19 mục)" : "Open statutory questions (out of 19 items)",
          color: "#dc2626",
          width: 2.5,
          values: (wk.open_q || []).slice(startIdx, endExcl),
        },
      ];
    }

    const pad = { l: 54, r: 22, t: 32, b: 34 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    let yMin = 0, yMax = isLedgerMode ? 19.5 : 120;
    if (!isLedgerMode) {
      series.forEach((s) => {
        s.values.forEach((v) => {
          if (v !== null && v > yMax) yMax = v;
        });
      });
      if (bandHi) {
        bandHi.forEach((v) => {
          if (v !== null && v > yMax) yMax = v;
        });
      }
      yMax = yMax * 1.10;
    }

    const xOf = (i) => pad.l + (i / Math.max(1, weeks.length - 1)) * pw;
    const yOf = (v) => pad.t + ph - ((v - yMin) / Math.max(1e-6, yMax - yMin)) * ph;

    ctx.strokeStyle = gridCol;
    ctx.lineWidth = 1;
    ctx.fillStyle = axisTxtCol;
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    const nTicks = 5;
    for (let g = 0; g <= nTicks; g++) {
      const val = yMin + (g / nTicks) * (yMax - yMin);
      const yy = yOf(val);
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(W - pad.r, yy);
      ctx.stroke();
      ctx.fillText(val.toFixed(0), pad.l - 7, yy + 4);
    }

    if (bandLo && bandHi) {
      ctx.beginPath();
      bandHi.forEach((v, i) => {
        if (i === 0) ctx.moveTo(xOf(i), yOf(v || 0));
        else ctx.lineTo(xOf(i), yOf(v || 0));
      });
      for (let i = bandLo.length - 1; i >= 0; i--) {
        ctx.lineTo(xOf(i), yOf(bandLo[i] || 0));
      }
      ctx.closePath();
      ctx.fillStyle = isDark ? "rgba(56, 189, 248, 0.16)" : "rgba(147, 197, 253, 0.32)";
      ctx.fill();
    }

    if (!isLedgerMode) {
      const y100 = yOf(100);
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "#dc2626";
      ctx.beginPath();
      ctx.moveTo(pad.l, y100);
      ctx.lineTo(W - pad.r, y100);
      ctx.stroke();
      ctx.restore();
    }

    const evMap = {};
    const evRowRight = [-Infinity, -Infinity];
    (d.events || []).forEach((ev) => {
      const idx = weeks.indexOf(ev.week);
      if (idx >= 0) {
        evMap[idx] = ev;
        const xx = xOf(idx);
        const evLbl = STATE.lang === "vi" ? ev.code : (ev.code_en || ev.code);
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = isDark ? "rgba(248, 113, 113, 0.45)" : "rgba(185, 28, 28, 0.45)";
        ctx.beginPath();
        ctx.moveTo(xx, pad.t);
        ctx.lineTo(xx, pad.t + ph);
        ctx.stroke();
        ctx.fillStyle = isDark ? "#fca5a5" : "#991b1b";
        ctx.font = "bold 9.8px sans-serif";
        const hw = ctx.measureText(evLbl).width / 2;
        let rowSlot = 0;
        if (xx - hw < evRowRight[0] + 6) {
          rowSlot = xx - hw >= evRowRight[1] + 6 ? 1 : -1;
        }
        if (rowSlot >= 0) {
          ctx.textAlign = "center";
          ctx.fillText(evLbl, xx, rowSlot === 0 ? pad.t - 15 : pad.t - 4);
          evRowRight[rowSlot] = xx + hw;
        }
        ctx.restore();
      }
    });

    series.forEach((s) => {
      ctx.beginPath();
      let started = false;
      s.values.forEach((v, i) => {
        if (v === null || v === undefined) {
          started = false;
          return;
        }
        if (!started) {
          ctx.moveTo(xOf(i), yOf(v));
          started = true;
        } else {
          ctx.lineTo(xOf(i), yOf(v));
        }
      });
      ctx.strokeStyle = s.color;
      ctx.lineWidth = s.width;
      ctx.stroke();
    });

    // Draw visible dot markers on provisional one-sided extension points so 0.00 readings on the baseline remain clearly visible
    if (hasRealtimeTail && STATE.mode === "headline") {
      const rtSeries = series[series.length - 1];
      if (rtSeries && Array.isArray(rtSeries.values)) {
        rtSeries.values.forEach((rv, i) => {
          const globalIdx = startIdx + i;
          if (rv !== null && rv !== undefined && wk.bbd[globalIdx] === null) {
            ctx.beginPath();
            ctx.arc(xOf(i), yOf(rv), 3.3, 0, Math.PI * 2);
            ctx.fillStyle = "#14b8a6";
            ctx.fill();
            ctx.strokeStyle = isDark ? "#0f172a" : "#ffffff";
            ctx.lineWidth = 1.2;
            ctx.stroke();
          }
        });
      }
    }

    if (STATE.hoverIdx !== null && STATE.hoverIdx >= 0 && STATE.hoverIdx < weeks.length) {
      const hx = xOf(STATE.hoverIdx);
      ctx.save();
      ctx.strokeStyle = isDark ? "rgba(226, 232, 240, 0.45)" : "rgba(15, 23, 42, 0.35)";
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 2]);
      ctx.beginPath();
      ctx.moveTo(hx, pad.t);
      ctx.lineTo(hx, pad.t + ph);
      ctx.stroke();
      ctx.restore();

      series.forEach((s) => {
        const hv = s.values[STATE.hoverIdx];
        if (hv !== null && hv !== undefined) {
          ctx.beginPath();
          ctx.arc(hx, yOf(hv), 4, 0, Math.PI * 2);
          ctx.fillStyle = s.color;
          ctx.fill();
          ctx.strokeStyle = isDark ? "#0f172a" : "#ffffff";
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
      });
    }

    ctx.fillStyle = axisTxtCol;
    ctx.font = "11px sans-serif";
    const isViAxis = STATE.lang === "vi";
    const lastWIdx = weeks.length - 1;
    const xRightEdge = xOf(lastWIdx);
    const fmtCloseMonShort = (monIso) => {
      const closeIso = addDaysIso(monIso, 7);
      const p = closeIso.split("-");
      return isViAxis ? `T2 ${p[2]}/${p[1]}` : `Mon ${p[1]}-${p[2]}`;
    };
    let lastTickLeft = Infinity;
    if (lastWIdx >= 0) {
      const closeMonLast = addDaysIso(weeks[lastWIdx], 7);
      const lastTickLbl = isViAxis ? `Kỳ T2 ${fmtDmyVi(closeMonLast)}` : `Mon ${closeMonLast}`;
      ctx.textAlign = "right";
      ctx.fillText(lastTickLbl, xRightEdge, H - 10);
      lastTickLeft = xRightEdge - ctx.measureText(lastTickLbl).width - 14;
    }
    const step = Math.max(1, Math.floor(weeks.length / 7));
    ctx.textAlign = "center";
    let prevTickRight = -Infinity;
    for (let i = 0; i < lastWIdx; i += step) {
      const tickLbl = weeks.length <= 26 ? fmtCloseMonShort(weeks[i]) : addDaysIso(weeks[i], 7).slice(0, 7);
      const cx = xOf(i);
      const hw = ctx.measureText(tickLbl).width / 2;
      if (cx + hw > lastTickLeft || cx - hw < prevTickRight + 10) continue;
      ctx.fillText(tickLbl, cx, H - 10);
      prevTickRight = cx + hw;
    }

    let legHtml = "";
    if (bandLo) {
      legHtml += `<span class="legend-item"><span class="legend-swatch" style="background:#38bdf8"></span>${STATE.lang === "vi" ? "Khoảng Jeffreys 95%" : "Jeffreys 95% interval"}</span>`;
    }
    legHtml += series
      .map((s) => `<span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${escHtml(s.label)}</span>`)
      .join("");
    document.getElementById("chartLegend").innerHTML = legHtml;

    CHART_GEOM = {
      pad, pw, ph, weeks, startIdx, series, evMap,
      openQ: wk.open_q.slice(startIdx, endExcl),
      ciLo: wk.ci_lo.slice(startIdx, endExcl),
      ciHi: wk.ci_hi.slice(startIdx, endExcl),
      nDaru: (wk.n_daru || []).slice(startIdx, endExcl),
      nDara: (wk.n_dara || []).slice(startIdx, endExcl),
      isLedgerMode,
    };
  };

  function renderSpilloverBars(ctx, W, H, rows, isDark) {
    if (!rows.length) return;
    const pad = { l: 335, r: 150, t: 28, b: 36 };
    const pw = Math.max(120, W - pad.l - pad.r);
    const ph = H - pad.t - pad.b;
    const xMin = -0.25, xMax = 0.65;
    const xOf = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * pw;
    const rowH = ph / rows.length;

    const rx0 = xOf(-0.10);
    const rx1 = xOf(0.10);
    ctx.fillStyle = isDark ? "rgba(20, 184, 166, 0.14)" : "rgba(16, 185, 129, 0.11)";
    ctx.fillRect(rx0, pad.t, rx1 - rx0, ph);
    ctx.fillStyle = isDark ? "#5eead4" : "#0f766e";
    ctx.font = "bold 10.5px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("ROPE [−0.10, +0.10 SD]", (rx0 + rx1) / 2, pad.t - 8);

    ctx.strokeStyle = isDark ? "#1e293b" : "#e2e8f0";
    ctx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    ctx.font = "11px sans-serif";
    [-0.2, 0, 0.2, 0.4, 0.6].forEach((v) => {
      const xx = xOf(v);
      ctx.beginPath();
      ctx.moveTo(xx, pad.t);
      ctx.lineTo(xx, pad.t + ph);
      ctx.stroke();
      ctx.fillText(v.toFixed(1), xx, H - 10);
    });

    ctx.strokeStyle = isDark ? "#cbd5e1" : "#0f172a";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(xOf(0), pad.t);
    ctx.lineTo(xOf(0), pad.t + ph);
    ctx.stroke();

    rows.forEach((r, idx) => {
      const cy = pad.t + idx * rowH + rowH * 0.5;
      const lbl = STATE.lang === "vi" ? r.tier_vi : r.tier_en;
      const pDir = r.p_dir !== undefined ? r.p_dir : 0.5;
      ctx.fillStyle = isDark ? "#f1f5f9" : "#0f172a";
      ctx.font = "11.1px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(lbl, pad.l - 12, cy + 4);

      const col = pDir >= 0.975 ? "#1d4ed8" : "#64748b";
      const x0 = xOf(0);
      const x1 = xOf(r.beta);
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.85;
      ctx.fillRect(Math.min(x0, x1), cy - 7, Math.max(2, Math.abs(x1 - x0)), 14);
      ctx.globalAlpha = 1;

      const psd = r.posterior_sd || 0;
      const ciL = xOf(r.eti_lo !== undefined ? r.eti_lo : r.beta - 1.96 * psd);
      const ciR = xOf(r.eti_hi !== undefined ? r.eti_hi : r.beta + 1.96 * psd);
      ctx.strokeStyle = isDark ? "#e2e8f0" : "#0f172a";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(ciL, cy);
      ctx.lineTo(ciR, cy);
      ctx.stroke();

      ctx.fillStyle = col;
      ctx.font = "bold 10.6px sans-serif";
      ctx.textAlign = "left";
      const loS = (r.eti_lo !== undefined ? r.eti_lo : r.beta - 1.96 * psd).toFixed(3);
      const hiS = (r.eti_hi !== undefined ? r.eti_hi : r.beta + 1.96 * psd).toFixed(3);
      ctx.fillText(`${r.beta.toFixed(3)} [${loS}, ${hiS}]`, Math.max(ciR, x1) + 6, cy + 4);
    });

    document.getElementById("chartLegend").innerHTML =
      STATE.lang === "vi"
        ? `<span><strong>Ghi chú:</strong> Thanh ngang biểu thị trung vị hậu nghiệm và khoảng hậu nghiệm 95% trên thang độ lệch chuẩn (SD); vùng màu xanh là vùng tương đương thực tiễn ROPE ±0,10 SD cho tham số hồi quy.</span>`
        : `<span><strong>Note:</strong> Bars and whiskers display posterior medians and 95% posterior intervals in SD units; the shaded band marks the ±0.10 SD ROPE for regression slopes.</span>`;
    CHART_GEOM = null;
  }

  function setupHover() {
    const canvas = document.getElementById("mainChart");
    const tip = document.getElementById("chartTooltip");
    if (!canvas || !tip) return;
    const handleMainPointer = (clientX, clientY) => {
      if (!CHART_GEOM) {
        tip.style.display = "none";
        return;
      }
      const rect = canvas.getBoundingClientRect();
      const mx = clientX - rect.left;
      const my = clientY - rect.top;
      const { pad, pw, weeks, startIdx, series, evMap, openQ, ciLo, ciHi, nDaru, nDara, isLedgerMode } = CHART_GEOM;
      if (mx < pad.l || mx > pad.l + pw) {
        STATE.hoverIdx = null;
        tip.style.display = "none";
        renderChart();
        return;
      }
      const idx = Math.round(((mx - pad.l) / pw) * (weeks.length - 1));
      if (idx < 0 || idx >= weeks.length) return;
      if (STATE.hoverIdx !== idx) {
        STATE.hoverIdx = idx;
        renderChart();
      }
      const isViTip = STATE.lang === "vi";
      const monIso = weeks[idx];
      const sunIso = addDaysIso(monIso, 6);
      const closeMonIso = addDaysIso(monIso, 7);
      const wkNo = (startIdx || 0) + idx + 1;
      const totQNow = STATE.data?.meta?.total_questions_now || 19;
      let html = `<div style="font-weight:700;margin-bottom:2px;color:#38bdf8;">${isViTip ? `Kỳ chốt T2 ${fmtDmyVi(closeMonIso)} (Tuần ISO #${wkNo})` : `Mon ${closeMonIso} Cycle (ISO Week #${wkNo})`}</div>`;
      html += `<div style="color:#94a3b8;font-size:11px;margin-bottom:4px;">${isViTip ? `Tuần dữ liệu (7 ngày): ${fmtWinVi(monIso, sunIso)}` : `7-day ISO window: ${monIso} – ${sunIso}`}</div>`;
      series.forEach((s) => {
        const val = s.values[idx];
        const vStr = val === null || val === undefined ? "NaN" : isLedgerMode ? `${val} / ${totQNow}` : fmtScoreLocale(val);
        html += `<div>${escHtml(s.label)}: <strong>${vStr}</strong></div>`;
      });
      if (!isLedgerMode && Array.isArray(nDaru) && nDaru[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;margin-top:2px;">${isViTip ? "Số bài tuần (DARU / DARA)" : "Weekly articles (DARU / DARA)"}: <strong>${nDaru[idx]} / ${nDara?.[idx] ?? 0}</strong></div>`;
      }
      if (!isLedgerMode && ciLo && ciLo[idx] !== null) {
        const sep = isViTip ? "; " : ", ";
        html += `<div style="color:#cbd5e1;font-size:11px;">${isViTip ? "Khoảng Jeffreys 95% tuần" : "Weekly Jeffreys 95% interval"}: <strong>[${fmtScoreLocale(ciLo[idx])}${sep}${fmtScoreLocale(ciHi[idx])}]</strong></div>`;
      }
      if (!isLedgerMode && openQ && openQ[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;">${isViTip ? "Câu hỏi pháp lý còn mở" : "Open legal questions"}: <strong>${openQ[idx]} / ${totQNow}</strong></div>`;
      }
      if (evMap[idx]) {
        const evTxt = STATE.lang === "vi" ? evMap[idx].vi : evMap[idx].en;
        html += `<div style="margin-top:5px;padding-top:4px;border-top:1px solid #334155;color:#fde68a;">${escHtml(evTxt)}</div>`;
      }
      tip.innerHTML = html;
      tip.style.display = "block";
      const leftPos = mx + 18 + 285 > rect.width ? mx - 290 : mx + 16;
      tip.style.left = Math.max(8, leftPos) + "px";
      tip.style.top = Math.max(8, Math.min(rect.height - 140, my - 20)) + "px";
    };
    canvas.addEventListener("mousemove", (e) => handleMainPointer(e.clientX, e.clientY));
    canvas.addEventListener("touchstart", (e) => {
      if (e.touches && e.touches[0]) handleMainPointer(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
    canvas.addEventListener("touchmove", (e) => {
      if (e.touches && e.touches[0]) handleMainPointer(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
    canvas.addEventListener("mouseleave", () => {
      STATE.hoverIdx = null;
      tip.style.display = "none";
      renderChart();
    });
    window.addEventListener("resize", () => { updateHeaderScrollOffset(); renderMonthlyPrimerChart(); renderChart(); renderPbiTrendVisual(); });
  }

  /* =========================================================================
     INTERACTIVE CROSS-FILTERING DASHBOARD (NEUTRAL ACADEMIC TERMINOLOGY)
     ========================================================================= */
  const OUTLET_NAMES = {
    BaoChinhPhu: { vi: "Báo Chính phủ", en: "Bao Chinh phu", col: "#ef4444" },
    CafeF: { vi: "CafeF", en: "CafeF", col: "#2563eb" },
    VnEconomy: { vi: "VnEconomy", en: "VnEconomy", col: "#0ea5e9" },
    TinNhanhCK: { vi: "Tin Nhanh CK", en: "Tin Nhanh CK", col: "#6366f1" },
    TuoiTre: { vi: "Tuổi Trẻ", en: "Tuoi Tre", col: "#14b8a6" },
    ThanhNien: { vi: "Thanh Niên", en: "Thanh Nien", col: "#10b981" },
    DanTri: { vi: "Dân Trí", en: "Dan Tri", col: "#f59e0b" },
    VietNamNet: { vi: "VietNamNet", en: "VietNamNet", col: "#d97706" },
    NhanDan: { vi: "Nhân Dân", en: "Nhan Dan", col: "#dc2626" },
    VTV: { vi: "VTV News", en: "VTV News", col: "#8b5cf6" },
  };

  const PILLAR_SPECS = [
    { key: "Licensing_Sandbox", wkCol: "sub_lic", vi: "Cấp phép (Lic-Excl)", en: "Licensing (Lic-Excl)", col: "#2563eb" },
    { key: "AML_FATF", wkCol: "sub_aml", vi: "AML / FATF", en: "AML / FATF", col: "#7c3aed" },
    { key: "Tax_Accounting", wkCol: "sub_tax", vi: "Thuế & kế toán", en: "Tax & accounting", col: "#f59e0b" },
    { key: "Property_Payment", wkCol: "sub_prop", vi: "Tài sản & thanh toán", en: "Property & payment", col: "#14b8a6" },
  ];

  const PBI_REGIMES = [
    { code: "ALL", vi: "Tất cả", en: "All", fn: () => true },
    { code: "PRE24", vi: "2021–2023", en: "2021–2023", fn: (w) => w < "2024-01-01" },
    { code: "DRAFT24", vi: "2024", en: "2024", fn: (w) => w >= "2024-01-01" && w < "2025-01-01" },
    { code: "PILOT25", vi: "2025", en: "2025", fn: (w) => w >= "2025-01-01" && w < "2026-01-01" },
    { code: "CLAR26", vi: "2026", en: "2026", fn: (w) => w >= "2026-01-01" },
  ];

  let PBI_TREND_GEOM = null;

  function weekToQuarter(w) {
    const y = w.slice(0, 4);
    const m = parseInt(w.slice(5, 7), 10);
    const q = Math.floor((m - 1) / 3) + 1;
    return `${y}Q${q}`;
  }

  function getFilteredWeekIndices() {
    const d = STATE.data;
    if (!d) return [];
    const weeks = d.weekly.week;
    const regObj = PBI_REGIMES.find((r) => r.code === STATE.pbi.regime) || PBI_REGIMES[0];
    const out = [];
    for (let i = 0; i < weeks.length; i++) {
      const w = weeks[i];
      if (STATE.pbi.year !== "ALL" && !w.startsWith(STATE.pbi.year)) continue;
      if (!regObj.fn(w)) continue;
      if (STATE.pbi.lockedPeriod) {
        if (STATE.pbi.gran === "week" && w !== STATE.pbi.lockedPeriod) continue;
        if (STATE.pbi.gran === "quarter" && weekToQuarter(w) !== STATE.pbi.lockedPeriod) continue;
      }
      out.push(i);
    }
    return out;
  }

  function getTimelineWeekIndices() {
    const d = STATE.data;
    if (!d) return [];
    const weeks = d.weekly.week;
    const regObj = PBI_REGIMES.find((r) => r.code === STATE.pbi.regime) || PBI_REGIMES[0];
    const out = [];
    for (let i = 0; i < weeks.length; i++) {
      const w = weeks[i];
      if (STATE.pbi.year !== "ALL" && !w.startsWith(STATE.pbi.year)) continue;
      if (!regObj.fn(w)) continue;
      out.push(i);
    }
    return out;
  }

  window.resetPbiFilters = function () {
    STATE.pbi = { year: "ALL", regime: "ALL", gran: STATE.pbi.gran, outlet: null, pillar: null, lockedPeriod: null, matTab: STATE.pbi.matTab };
    renderPbiStudio();
  };

  window.setPbiYear = function (yr) {
    STATE.pbi.year = STATE.pbi.year === yr && yr !== "ALL" ? "ALL" : yr;
    STATE.pbi.regime = "ALL";
    STATE.pbi.lockedPeriod = null;
    renderPbiStudio();
  };

  window.setPbiRegime = function (rc) {
    STATE.pbi.regime = STATE.pbi.regime === rc && rc !== "ALL" ? "ALL" : rc;
    STATE.pbi.year = "ALL";
    STATE.pbi.lockedPeriod = null;
    renderPbiStudio();
  };

  window.setPbiGran = function (gr) {
    STATE.pbi.gran = gr;
    STATE.pbi.lockedPeriod = null;
    document.getElementById("pbiGranQ")?.classList.toggle("active", gr === "quarter");
    document.getElementById("pbiGranW")?.classList.toggle("active", gr === "week");
    renderPbiStudio();
  };

  window.togglePbiOutlet = function (code) {
    STATE.pbi.outlet = STATE.pbi.outlet === code ? null : code;
    renderPbiStudio();
    if (STATE.pbi.outlet) openOutletDrawer(code);
  };

  window.togglePbiPillar = function (pkey) {
    STATE.pbi.pillar = STATE.pbi.pillar === pkey ? null : pkey;
    if (STATE.pbi.pillar) STATE.pbi.matTab = "ledger";
    renderPbiStudio();
  };

  window.setPbiMatrixTab = function (tab) {
    STATE.pbi.matTab = tab;
    document.getElementById("pbiMatTabLed")?.classList.toggle("active", tab === "ledger");
    document.getElementById("pbiMatTabNews")?.classList.toggle("active", tab === "news");
    renderPbiMatrix();
  };

  window.clearPbiDim = function (dim) {
    if (dim === "year") STATE.pbi.year = "ALL";
    if (dim === "regime") STATE.pbi.regime = "ALL";
    if (dim === "outlet") STATE.pbi.outlet = null;
    if (dim === "pillar") STATE.pbi.pillar = null;
    if (dim === "period") STATE.pbi.lockedPeriod = null;
    renderPbiStudio();
  };

  function renderPbiStudio() {
    const d = STATE.data;
    if (!d) return;
    const isVi = STATE.lang === "vi";

    const yrEl = document.getElementById("pbiYearSlicers");
    if (yrEl) {
      const yrs = ["ALL", "2021", "2022", "2023", "2024", "2025", "2026"];
      yrEl.innerHTML = yrs
        .map((y) => {
          const lbl = y === "ALL" ? (isVi ? "Tất cả" : "All") : y;
          return `<button class="pbi-chiclet ${STATE.pbi.year === y ? "active" : ""}" onclick="setPbiYear('${y}')">${lbl}</button>`;
        })
        .join("");
    }
    const rgEl = document.getElementById("pbiRegimeSlicers");
    if (rgEl) {
      rgEl.innerHTML = PBI_REGIMES.map(
        (r) => `<button class="pbi-chiclet ${STATE.pbi.regime === r.code ? "active" : ""}" onclick="setPbiRegime('${r.code}')">${isVi ? r.vi : r.en}</button>`
      ).join("");
    }

    const chips = [];
    if (STATE.pbi.year !== "ALL") chips.push(`<span class="pbi-chip" onclick="clearPbiDim('year')">${isVi ? "Năm" : "Year"}: ${STATE.pbi.year} ✕</span>`);
    if (STATE.pbi.regime !== "ALL") chips.push(`<span class="pbi-chip" onclick="clearPbiDim('regime')">${STATE.pbi.regime} ✕</span>`);
    if (STATE.pbi.lockedPeriod) chips.push(`<span class="pbi-chip" onclick="clearPbiDim('period')">${STATE.pbi.lockedPeriod} ✕</span>`);
    if (STATE.pbi.outlet) {
      const onm = OUTLET_NAMES[STATE.pbi.outlet]?.[isVi ? "vi" : "en"] || STATE.pbi.outlet;
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('outlet')">${escHtml(onm)} ✕</span>`);
    }
    if (STATE.pbi.pillar) {
      const po = PILLAR_SPECS.find((x) => x.key === STATE.pbi.pillar);
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('pillar')">${escHtml(po ? (isVi ? po.vi : po.en) : STATE.pbi.pillar)} ✕</span>`);
    }
    const chipWrap = document.getElementById("pbiActiveChips");
    if (chipWrap) chipWrap.innerHTML = chips.join("");

    const idxs = getFilteredWeekIndices();
    const wk = d.weekly;
    const cube = d.outlets_10_cube || {};
    const activeSeries = STATE.pbi.pillar
      ? wk[PILLAR_SPECS.find((p) => p.key === STATE.pbi.pillar).wkCol]
      : wk.active_daru || wk.bbd;

    let sumVal = 0, cntVal = 0, peakVal = -1, peakWk = "--", nZero = 0;
    let sumDaruStories = 0, sumDaraStories = 0, sumRawUrls = 0;

    idxs.forEach((i) => {
      let v = activeSeries[i];
      if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
        const cU = cube[STATE.pbi.outlet].daru[i] || 0;
        const cTot = Math.max(cube[STATE.pbi.outlet].tot[i] || 1, 1);
        v = +((10000 * cU) / cTot * 98.4).toFixed(2);
      }
      if (v !== null && v !== undefined) {
        sumVal += v;
        cntVal++;
        if (v === 0) nZero++;
        if (v > peakVal) {
          peakVal = v;
          peakWk = wk.week[i];
        }
      }
      if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
        sumDaruStories += cube[STATE.pbi.outlet].daru[i] || 0;
        sumDaraStories += cube[STATE.pbi.outlet].dara[i] || 0;
        sumRawUrls += cube[STATE.pbi.outlet].tot[i] || 0;
      } else {
        Object.keys(cube).forEach((k) => {
          sumDaruStories += cube[k].daru[i] || 0;
          sumDaraStories += cube[k].dara[i] || 0;
          sumRawUrls += cube[k].tot[i] || 0;
        });
      }
    });

    const meanVal = cntVal > 0 ? sumVal / cntVal : 0;
    const ledPool = (d.ledger_19 || []).filter((r) => !STATE.pbi.pillar || r.pillar === STATE.pbi.pillar);
    const nOpen = ledPool.filter((r) => r.adjudicated_status === "OPEN").length;
    const nRes = ledPool.length - nOpen;

    const kpiRow = document.getElementById("pbiKpiRow");
    if (kpiRow) {
      kpiRow.innerHTML = `
        <div class="pbi-kpi-tile">
          <div class="pbi-kpi-t-lbl">${isVi ? "Trung bình kỳ đang lọc" : "Filtered period mean"}</div>
          <div class="pbi-kpi-t-val">${meanVal.toFixed(1)}</div>
          <div class="pbi-kpi-t-sub">${idxs.length} ${isVi ? "tuần ISO" : "ISO weeks"} (${nZero} ${isVi ? "tuần = 0" : "zero weeks"})</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#dc2626;">
          <div class="pbi-kpi-t-lbl">${isVi ? "Tổng bài VN-DARU (n)" : "Classified DARU count (n)"}</div>
          <div class="pbi-kpi-t-val">${sumDaruStories.toLocaleString()}</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Trên tổng" : "Out of"} ${sumDaraStories.toLocaleString()} ${isVi ? "bài VN-DARA" : "DARA stories"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#f59e0b;" onclick="openWeekDrawer('${peakWk}')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Tuần cao nhất trong bộ lọc" : "Highest week in slice"}</div>
          <div class="pbi-kpi-t-val">${peakVal >= 0 ? peakVal.toFixed(1) : "--"}</div>
          <div class="pbi-kpi-t-sub">${peakWk !== "--" ? (isVi ? `Tuần ${fmtWinVi(peakWk, addDaysIso(peakWk, 6))}` : `${peakWk} → ${addDaysIso(peakWk, 6)}`) : "--"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#14b8a6;" onclick="setPbiMatrixTab('ledger')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Sổ cái câu hỏi pháp lý" : "Statutory ledger items"}</div>
          <div class="pbi-kpi-t-val">${nOpen} Open / ${nRes} Res</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Trên nhóm chủ đề đang chọn" : "Within active pillar filter"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#475569;">
          <div class="pbi-kpi-t-lbl">${isVi ? "Tổng mục XML Sitemap" : "Total sitemap entries"}</div>
          <div class="pbi-kpi-t-val">${(sumRawUrls / 1000).toFixed(0)}k</div>
          <div class="pbi-kpi-t-sub">${sumRawUrls.toLocaleString()} URLs</div>
        </div>`;
    }

    renderPbiTrendVisual();
    renderPbiOutletVisual(idxs);
    renderPbiDonutVisual(idxs);
    renderPbiMatrix();
  }

  function renderPbiTrendVisual() {
    const d = STATE.data;
    const canvas = document.getElementById("pbiTrendCanvas");
    if (!d || !canvas) return;
    const isVi = STATE.lang === "vi";
    const isDark = STATE.theme === "dark";
    const wrap = canvas.parentElement;
    const dpr = window.devicePixelRatio || 1;
    const W = wrap.clientWidth;
    const H = wrap.clientHeight;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    const wk = d.weekly;
    const cube = d.outlets_10_cube || {};
    const timeIdxs = getTimelineWeekIndices();
    if (!timeIdxs.length) return;

    const pilObj = STATE.pbi.pillar ? PILLAR_SPECS.find((p) => p.key === STATE.pbi.pillar) : null;
    const outObj = STATE.pbi.outlet ? OUTLET_NAMES[STATE.pbi.outlet] : null;

    const tTitle = document.getElementById("pbiVis1Title");
    if (tTitle) {
      let suffix = "";
      if (outObj) suffix += ` • ${outObj[isVi ? "vi" : "en"]}`;
      if (pilObj) suffix += ` • ${pilObj[isVi ? "vi" : "en"]}`;
      tTitle.textContent = (isVi ? "1. Trung bình chỉ số theo kỳ đang lọc" : "1. Period mean index") + suffix;
    }

    let buckets = [];
    if (STATE.pbi.gran === "quarter") {
      const qMap = new Map();
      timeIdxs.forEach((i) => {
        const q = weekToQuarter(wk.week[i]);
        if (!qMap.has(q)) qMap.set(q, []);
        qMap.get(q).push(i);
      });
      qMap.forEach((arr, q) => {
        let vals = arr.map((i) => {
          if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
            const cU = cube[STATE.pbi.outlet].daru[i] || 0;
            const cT = Math.max(cube[STATE.pbi.outlet].tot[i] || 1, 1);
            return (10000 * cU) / cT * 98.4;
          }
          const src = pilObj ? wk[pilObj.wkCol] : wk.active_daru || wk.bbd;
          return src[i] || 0;
        });
        let daraVals = arr.map((i) => {
          if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
            const cA = cube[STATE.pbi.outlet].dara[i] || 0;
            const cT = Math.max(cube[STATE.pbi.outlet].tot[i] || 1, 1);
            return (10000 * cA) / cT * 15.2;
          }
          return wk.dara[i] || 0;
        });
        const meanV = vals.reduce((a, b) => a + b, 0) / vals.length;
        const meanA = daraVals.reduce((a, b) => a + b, 0) / daraVals.length;
        buckets.push({ key: q, val: +meanV.toFixed(1), line: +meanA.toFixed(1), repWeek: wk.week[arr[arr.length - 1]] });
      });
    } else {
      buckets = timeIdxs.map((i) => {
        let v = 0, a = 0;
        if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
          const cU = cube[STATE.pbi.outlet].daru[i] || 0;
          const cA = cube[STATE.pbi.outlet].dara[i] || 0;
          const cT = Math.max(cube[STATE.pbi.outlet].tot[i] || 1, 1);
          v = (10000 * cU) / cT * 98.4;
          a = (10000 * cA) / cT * 15.2;
        } else {
          const src = pilObj ? wk[pilObj.wkCol] : wk.active_daru || wk.bbd;
          v = src[i] || 0;
          a = wk.dara[i] || 0;
        }
        return { key: wk.week[i], sunKey: addDaysIso(wk.week[i], 6), wkNo: i + 1, val: +v.toFixed(1), line: +a.toFixed(1), repWeek: wk.week[i] };
      });
    }

    const pad = { l: 44, r: 16, t: 16, b: 28 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    let yMax = 120;
    buckets.forEach((b) => {
      if (b.val > yMax) yMax = b.val;
      if (b.line > yMax) yMax = b.line;
    });
    yMax *= 1.12;

    const yOf = (v) => pad.t + ph - (v / Math.max(1, yMax)) * ph;
    ctx.strokeStyle = isDark ? "#1e293b" : "#e2e8f0";
    ctx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    ctx.font = "10.5px sans-serif";
    ctx.textAlign = "right";
    for (let g = 0; g <= 4; g++) {
      const gv = (g / 4) * yMax;
      const yy = yOf(gv);
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(W - pad.r, yy);
      ctx.stroke();
      ctx.fillText(gv.toFixed(0), pad.l - 6, yy + 3.5);
    }

    const slotW = pw / Math.max(1, buckets.length);
    const barW = Math.max(2, Math.min(26, slotW * 0.72));
    const baseCol = pilObj ? pilObj.col : outObj ? outObj.col : "#2563eb";

    buckets.forEach((b, idx) => {
      const cx = pad.l + idx * slotW + slotW * 0.5;
      const bh = Math.max(1.5, ((b.val || 0) / yMax) * ph);
      const isSel = !STATE.pbi.lockedPeriod || STATE.pbi.lockedPeriod === b.key;
      ctx.fillStyle = STATE.pbi.lockedPeriod === b.key ? "#f59e0b" : baseCol;
      ctx.globalAlpha = isSel ? 0.88 : 0.25;
      ctx.fillRect(cx - barW / 2, pad.t + ph - bh, barW, bh);
      ctx.globalAlpha = 1.0;
    });

    ctx.beginPath();
    buckets.forEach((b, idx) => {
      const cx = pad.l + idx * slotW + slotW * 0.5;
      const yy = yOf(b.line || 0);
      if (idx === 0) ctx.moveTo(cx, yy);
      else ctx.lineTo(cx, yy);
    });
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 1.8;
    ctx.stroke();

    if (100 < yMax) {
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "#ef4444";
      ctx.beginPath();
      ctx.moveTo(pad.l, yOf(100));
      ctx.lineTo(W - pad.r, yOf(100));
      ctx.stroke();
      ctx.restore();
    }

    ctx.fillStyle = isDark ? "#94a3b8" : "#475569";
    ctx.font = "10.5px sans-serif";
    const lastBIdx = buckets.length - 1;
    let pbiLastLeft = Infinity;
    if (lastBIdx >= 0) {
      const bLast = buckets[lastBIdx];
      let lastLbl = bLast.key === "2026Q4" ? "2026Q4*" : bLast.key;
      if (STATE.pbi.gran !== "quarter") {
        const closeLast = addDaysIso(bLast.key, 7);
        lastLbl = isVi ? `Kỳ T2 ${fmtDmyVi(closeLast)}` : `Mon ${closeLast}`;
      }
      ctx.textAlign = "right";
      ctx.fillText(lastLbl, pad.l + pw, H - 8);
      pbiLastLeft = pad.l + pw - ctx.measureText(lastLbl).width - 14;
    }
    const step = Math.max(1, Math.ceil(buckets.length / 6));
    ctx.textAlign = "center";
    let pbiPrevRight = -Infinity;
    for (let i = 0; i < lastBIdx; i += step) {
      const cx = pad.l + i * slotW + slotW * 0.5;
      let lbl = buckets[i].key;
      if (STATE.pbi.gran !== "quarter") {
        const closeK = addDaysIso(buckets[i].key, 7);
        const pk = closeK.split("-");
        lbl = buckets.length <= 26 ? (isVi ? `T2 ${pk[2]}/${pk[1]}` : `Mon ${pk[1]}-${pk[2]}`) : closeK.slice(0, 7);
      }
      const hw = ctx.measureText(lbl).width / 2;
      if (cx + hw > pbiLastLeft || cx - hw < pbiPrevRight + 10) continue;
      ctx.fillText(lbl, cx, H - 8);
      pbiPrevRight = cx + hw;
    }

    PBI_TREND_GEOM = { pad, pw, slotW, buckets };
  }

  function setupPbiTrendEvents() {
    const canvas = document.getElementById("pbiTrendCanvas");
    const tip = document.getElementById("pbiTrendTip");
    if (!canvas || !tip) return;

    canvas.addEventListener("mousemove", (e) => {
      if (!PBI_TREND_GEOM) return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { pad, pw, slotW, buckets } = PBI_TREND_GEOM;
      if (mx < pad.l || mx > pad.l + pw || !buckets.length) {
        tip.style.display = "none";
        return;
      }
      const idx = Math.min(buckets.length - 1, Math.max(0, Math.floor((mx - pad.l) / slotW)));
      const b = buckets[idx];
      const isVi = STATE.lang === "vi";
      const closeMonMeta = STATE.data?.meta?.closing_monday_cycle || "";
      const bCloseIso = STATE.pbi.gran !== "quarter" ? addDaysIso(b.key, 7) : "";
      const bSunIso = STATE.pbi.gran !== "quarter" ? (b.sunKey || addDaysIso(b.key, 6)) : "";
      const headLbl = STATE.pbi.gran === "quarter"
        ? (b.key === "2026Q4" && closeMonMeta
            ? (isVi ? `2026Q4* (kỳ chốt T2 ${fmtDmyVi(closeMonMeta)})` : `2026Q4* (Mon ${closeMonMeta} cycle)`)
            : b.key)
        : (isVi
            ? `Kỳ chốt T2 ${fmtDmyVi(bCloseIso)} (Tuần #${b.wkNo || ""})`
            : `Mon ${bCloseIso} Cycle (Week #${b.wkNo || ""})`);
      const subWinHtml = STATE.pbi.gran !== "quarter"
        ? `<div style="font-size:11px;color:#cbd5e1;margin-bottom:2px;">${isVi ? `Chuẩn 7 ngày: ${fmtWinVi(b.key, bSunIso)}` : `7-day ISO: ${b.key} → ${bSunIso}`}</div>`
        : "";
      tip.innerHTML = `
        <div style="font-weight:700;color:#fde047;">${escHtml(headLbl)}</div>
        ${subWinHtml}
        <div>VN-DARU: <strong>${b.val.toFixed(1)}</strong></div>
        <div>VN-DARA: <strong>${b.line.toFixed(1)}</strong></div>
        <div style="font-size:11px;color:#94a3b8;margin-top:3px;">${isVi ? "Chọn cột để lọc chéo" : "Click bar to filter"}</div>`;
      tip.style.display = "block";
      tip.style.left = Math.max(8, Math.min(rect.width - 210, mx + 12)) + "px";
      tip.style.top = Math.max(8, my - 30) + "px";
    });

    canvas.addEventListener("mouseleave", () => {
      tip.style.display = "none";
    });

    canvas.addEventListener("click", (e) => {
      if (!PBI_TREND_GEOM) return;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const { pad, pw, slotW, buckets } = PBI_TREND_GEOM;
      if (mx < pad.l || mx > pad.l + pw || !buckets.length) return;
      const idx = Math.min(buckets.length - 1, Math.max(0, Math.floor((mx - pad.l) / slotW)));
      const b = buckets[idx];
      STATE.pbi.lockedPeriod = STATE.pbi.lockedPeriod === b.key ? null : b.key;
      renderPbiStudio();
      openWeekDrawer(b.repWeek, b.key);
    });
  }

  function renderPbiOutletVisual(idxs) {
    const d = STATE.data;
    const wrap = document.getElementById("pbiOutletBars");
    if (!d || !wrap || !d.outlets_10_cube) return;
    const isVi = STATE.lang === "vi";
    const cube = d.outlets_10_cube;

    const items = Object.keys(OUTLET_NAMES).map((code) => {
      let u = 0, a = 0, tot = 0;
      idxs.forEach((i) => {
        u += cube[code]?.daru[i] || 0;
        a += cube[code]?.dara[i] || 0;
        tot += cube[code]?.tot[i] || 0;
      });
      return { code, name: OUTLET_NAMES[code][isVi ? "vi" : "en"], col: OUTLET_NAMES[code].col, u, a, tot };
    });
    items.sort((x, y) => y.u - x.u || y.a - x.a);
    const maxU = Math.max(1, items[0]?.u || 1);

    wrap.innerHTML = items
      .map((it) => {
        const pct = Math.max(3, (it.u / maxU) * 100);
        const cls = STATE.pbi.outlet ? (STATE.pbi.outlet === it.code ? "selected" : "dimmed") : "";
        return `<div class="pbi-ob-row ${cls}" onclick="togglePbiOutlet('${it.code}')">
          <div class="pbi-ob-name" title="${escHtml(it.name)}">${escHtml(it.name)}</div>
          <div class="pbi-ob-track"><div class="pbi-ob-fill" style="width:${pct.toFixed(1)}%;background:${it.col};"></div></div>
          <div class="pbi-ob-num">${it.u} DARU <span style="color:var(--ink-muted);font-weight:400;">/ ${it.a}</span></div>
        </div>`;
      })
      .join("");
  }

  function renderPbiDonutVisual(idxs) {
    const d = STATE.data;
    const svgWrap = document.getElementById("pbiDonutSvgWrap");
    const legWrap = document.getElementById("pbiDonutLegend");
    if (!d || !svgWrap || !legWrap) return;
    const isVi = STATE.lang === "vi";
    const wk = d.weekly;

    const vals = PILLAR_SPECS.map((p) => {
      let s = 0;
      idxs.forEach((i) => {
        s += wk[p.wkCol][i] || 0;
      });
      const avg = idxs.length ? s / idxs.length : 0;
      return { ...p, avg: +avg.toFixed(1) };
    });
    const totAvg = Math.max(1e-6, vals.reduce((a, b) => a + b.avg, 0));

    let cumAngle = -Math.PI / 2;
    const cx = 90, cy = 90, R = 74, rIn = 46;
    const paths = vals
      .map((v) => {
        const frac = Math.max(0.01, v.avg / totAvg);
        const ang = frac * Math.PI * 2;
        const x1 = cx + R * Math.cos(cumAngle);
        const y1 = cy + R * Math.sin(cumAngle);
        const x2 = cx + R * Math.cos(cumAngle + ang);
        const y2 = cy + R * Math.sin(cumAngle + ang);
        const xi1 = cx + rIn * Math.cos(cumAngle + ang);
        const yi1 = cy + rIn * Math.sin(cumAngle + ang);
        const xi2 = cx + rIn * Math.cos(cumAngle);
        const yi2 = cy + rIn * Math.sin(cumAngle);
        const large = ang > Math.PI ? 1 : 0;
        cumAngle += ang;
        const cls = STATE.pbi.pillar ? (STATE.pbi.pillar === v.key ? "selected" : "dimmed") : "";
        const dPath = `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${R} ${R} 0 ${large} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} L ${xi1.toFixed(2)} ${yi1.toFixed(2)} A ${rIn} ${rIn} 0 ${large} 0 ${xi2.toFixed(2)} ${yi2.toFixed(2)} Z`;
        return `<path d="${dPath}" fill="${v.col}" class="pbi-slice ${cls}" onclick="togglePbiPillar('${v.key}')"><title>${escHtml(isVi ? v.vi : v.en)}: ${v.avg}</title></path>`;
      })
      .join("");

    const centerLbl = isVi ? "4 chỉ số con" : "4 sub-indices";
    svgWrap.innerHTML = `<svg viewBox="0 0 180 180" role="img" aria-label="${isVi ? "Cơ cấu tương đối 4 chỉ số thành phần" : "Relative composition of 4 topic sub-indices"}">
      ${paths}
      <text x="90" y="92" text-anchor="middle" fill="var(--ink)" font-size="11" font-weight="700">${escHtml(centerLbl)}</text>
    </svg>`;

    legWrap.innerHTML = vals
      .map((v) => {
        const share = ((100 * v.avg) / totAvg).toFixed(1);
        const cls = STATE.pbi.pillar ? (STATE.pbi.pillar === v.key ? "selected" : "dimmed") : "";
        return `<div class="pbi-dleg-item ${cls}" onclick="togglePbiPillar('${v.key}')">
          <span style="display:inline-flex;align-items:center;gap:7px;font-weight:700;">
            <span style="width:10px;height:10px;border-radius:50%;background:${v.col};display:inline-block;"></span>
            ${escHtml(isVi ? v.vi : v.en)}
          </span>
          <span style="font-variant-numeric:tabular-nums;font-weight:700;">${v.avg.toFixed(1)} <span style="color:var(--ink-muted);font-weight:400;">(${share}%)</span></span>
        </div>`;
      })
      .join("");
  }

  function renderPbiMatrix() {
    const d = STATE.data;
    const box = document.getElementById("pbiMatrixBody");
    if (!d || !box) return;
    const isVi = STATE.lang === "vi";
    const tab = STATE.pbi.matTab;

    if (tab === "ledger") {
      const rows = (d.ledger_19 || []).filter((r) => !STATE.pbi.pillar || r.pillar === STATE.pbi.pillar);
      box.innerHTML = `<table class="data-table">
        <thead><tr><th>${isVi ? "Mã" : "Code"}</th><th>${isVi ? "Câu hỏi pháp lý" : "Legal question"}</th><th>${isVi ? "Nhóm" : "Pillar"}</th><th class="num">${isVi ? "Trạng thái" : "Status"}</th></tr></thead>
        <tbody>${rows
          .map(
            (r) => `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
            <td><strong>${escHtml(r.question_id)}</strong></td>
            <td>${escHtml(r.sub_question)}</td>
            <td><span class="badge-phase">${escHtml(r.pillar)}</span></td>
            <td class="num"><span class="${r.adjudicated_status === "OPEN" ? "badge-orange" : "badge-pass"}">${escHtml(r.adjudicated_status)}</span></td>
          </tr>`
          )
          .join("")}</tbody></table>`;
    } else {
      const sigPool = (STATE.report?.recent_signals || []).filter(
        (s) => !STATE.pbi.outlet || s.outlet_code === STATE.pbi.outlet
      );
      if (!sigPool.length) {
        box.innerHTML = `<div style="padding:14px;color:var(--ink-muted);">${isVi ? "Không có URL ứng viên khớp bộ lọc." : "No candidate URLs match the current filter."}</div>`;
      } else {
        box.innerHTML = `<table class="data-table">
          <thead><tr><th>${isVi ? "Ngày" : "Date"}</th><th>${isVi ? "Đầu báo" : "Newspaper"}</th><th>${isVi ? "Tóm tắt chủ đề tự động từ URL (không phải tiêu đề nguyên văn)" : "Automated topic summary from URL (not verbatim headline)"}</th><th class="num">URL</th></tr></thead>
          <tbody>${sigPool
            .map((s) => {
              const hl = isVi ? `Tóm tắt: ${s.headline_vi}` : `Summary: ${s.theme_en}`;
              const outNm = isVi ? s.outlet_vi : s.outlet_en;
              return `<tr>
                <td style="white-space:nowrap;">${escHtml(s.pub_date)}</td>
                <td><strong>${escHtml(outNm)}</strong></td>
                <td>${escHtml(hl)}</td>
                <td class="num"><a href="${escHtml(s.url)}" target="_blank" rel="noopener">↗</a></td>
              </tr>`;
            })
            .join("")}</tbody></table>`;
      }
    }
  }

  /* --- Detail Drawer Openers (Neutral Terminology) --- */
  function openDrawer(eyebrow, title, bodyHtml) {
    document.getElementById("pbiDrawerEyebrow").textContent = eyebrow;
    document.getElementById("pbiDrawerTitle").textContent = title;
    document.getElementById("pbiDrawerBody").innerHTML = bodyHtml;
    document.getElementById("pbiDrawer").classList.add("open");
    document.getElementById("pbiDrawerBackdrop").classList.add("open");
  }

  window.closePbiDrawer = function () {
    document.getElementById("pbiDrawer")?.classList.remove("open");
    document.getElementById("pbiDrawerBackdrop")?.classList.remove("open");
  };

  window.openWeekDrawer = function (wkStr, periodLbl) {
    const d = STATE.data;
    if (!d) return;
    const idx = d.weekly.week.indexOf(wkStr);
    if (idx < 0) return;
    const isVi = STATE.lang === "vi";
    const wk = d.weekly;
    const valU = (wk.active_daru || wk.bbd)[idx];
    const valA = wk.dara[idx];
    const cube = d.outlets_10_cube || {};

    const outRows = Object.keys(OUTLET_NAMES)
      .map((c) => ({
        name: OUTLET_NAMES[c][isVi ? "vi" : "en"],
        tot: cube[c]?.tot[idx] || 0,
        dara: cube[c]?.dara[idx] || 0,
        daru: cube[c]?.daru[idx] || 0,
      }))
      .sort((a, b) => b.daru - a.daru || b.dara - a.dara);

    const sunStr = addDaysIso(wkStr, 6);
    const closeMonStr = addDaysIso(wkStr, 7);
    openDrawer(
      isVi ? "Chi tiết kỳ chốt Thứ Hai (gộp 7 ngày chuẩn bài báo)" : "Monday release details (paper 7-day ISO aggregate)",
      `${periodLbl && periodLbl !== wkStr ? periodLbl + " • " : ""}${isVi ? `Kỳ chốt T2 ${fmtDmyVi(closeMonStr)} • Tuần ISO #${idx + 1} (${fmtWinVi(wkStr, sunStr)})` : `Mon ${closeMonStr} Cycle • ISO Week #${idx + 1} (${wkStr} to ${sunStr})`}`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>VN-DARU</span><strong>${valU !== null ? valU.toFixed(2) : "NaN"}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Khoảng Jeffreys 95%" : "Jeffreys 95% interval"}</span><strong>[${(wk.ci_lo[idx] || 0).toFixed(1)}, ${(wk.ci_hi[idx] || 0).toFixed(1)}]</strong></div>
        <div class="pbi-d-box"><span>VN-DARA</span><strong>${(valA || 0).toFixed(2)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Câu hỏi pháp lý mở" : "Open legal questions"}</span><strong>${wk.open_q[idx]} / 19</strong></div>
      </div>
      <div class="pbi-d-sec">${isVi ? "Số đếm trên 10 đầu báo quốc gia" : "Counts across 10 national newspapers"}</div>
      <table class="data-table"><thead><tr><th>Newspaper</th><th class="num">Sitemap</th><th class="num">DARA (n)</th><th class="num">DARU (n)</th></tr></thead>
      <tbody>${outRows.map((o) => `<tr><td><strong>${escHtml(o.name)}</strong></td><td class="num">${o.tot.toLocaleString()}</td><td class="num">${o.dara}</td><td class="num"><strong>${o.daru}</strong></td></tr>`).join("")}</tbody></table>`
    );
  };

  window.openOutletDrawer = function (code) {
    const d = STATE.data;
    if (!d || !d.outlets_10_cube?.[code]) return;
    const isVi = STATE.lang === "vi";
    const c = d.outlets_10_cube[code];
    const totU = c.daru.reduce((a, b) => a + b, 0);
    const totA = c.dara.reduce((a, b) => a + b, 0);
    const totRaw = c.tot.reduce((a, b) => a + b, 0);
    openDrawer(
      isVi ? "Thống kê theo đầu báo" : "Newspaper summary",
      `${OUTLET_NAMES[code][isVi ? "vi" : "en"]} (${code})`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>${isVi ? `Tổng URL Sitemap (${d.weekly?.week?.length || 308}w)` : "Total sitemap URLs"}</span><strong>${totRaw.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tổng bài VN-DARA (n)" : "Total VN-DARA (n)"}</span><strong>${totA.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tổng bài VN-DARU (n)" : "Total VN-DARU (n)"}</span><strong>${totU.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tỷ lệ DARU / DARA" : "Conditional share"}</span><strong>${totA > 0 ? ((100 * totU) / totA).toFixed(1) : "0.0"}%</strong></div>
      </div>`
    );
  };

  window.openQuestionDrawer = function (qid) {
    const d = STATE.data;
    const r = (d?.ledger_19 || []).find((x) => x.question_id === qid);
    if (!r) return;
    openDrawer(
      STATE.lang === "vi" ? "Chi tiết câu hỏi pháp lý" : "Statutory question details",
      `${r.question_id} — ${r.adjudicated_status}`,
      `<div style="font-weight:700;font-size:14.5px;margin-bottom:10px;">${escHtml(r.sub_question)}</div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Pillar</span><strong>${escHtml(r.pillar)}</strong></div>
        <div class="pbi-d-box"><span>Affected actor</span><strong style="font-size:13px;">${escHtml(r.affected_actor)}</strong></div>
        <div class="pbi-d-box"><span>Opened</span><strong style="font-size:13px;">${escHtml(r.open_date)} (${escHtml(r.open_source)})</strong></div>
        <div class="pbi-d-box"><span>Resolved</span><strong style="font-size:13px;">${r.resolved_date ? escHtml(r.resolved_date + " • " + r.resolved_doc_clause) : "OPEN"}</strong></div>
      </div>
      <div class="pbi-d-sec">Scope &amp; implementation note</div>
      <p>${escHtml(r.scope_note)}</p>`
    );
  };

  window.openJurDrawer = function (jcode) {
    const d = STATE.data;
    const r = (d?.asean_capital_7 || []).find((x) => x.jurisdiction_code === jcode);
    if (!r) return;
    openDrawer(
      STATE.lang === "vi" ? "Sổ cái pháp lý so sánh (thí điểm)" : "Comparative legal ledger (pilot)",
      `${r.jurisdiction_name}`,
      `<div class="pbi-d-sec">Primary regulator &amp; source clauses</div>
      <p><strong>${escHtml(r.primary_regulator)}</strong><br/>${escHtml(r.source_clause_citation)}<br/>
      ${r.primary_source_url ? `<a href="${escHtml(r.primary_source_url)}" target="_blank" rel="noopener">Direct source link ↗</a>` : "Direct clause link unverified"}${r.custody_source_url && r.custody_source_url !== r.primary_source_url ? ` • <a href="${escHtml(r.custody_source_url)}" target="_blank" rel="noopener">${r.jurisdiction_code === "ID" ? "PMK 50/2025 (Kemenkeu JDIH) ↗" : "Secondary legal link ↗"}</a>` : ""}</p>
      <div class="pbi-d-sec">Minimum capital &amp; ownership rules</div>
      <p><strong>${escHtml(r.min_capital_rule)}</strong><br/>${escHtml(r.ownership_and_prudential_rule)}</p>
      <div class="pbi-d-sec">Client-asset segregation</div>
      <p>${escHtml(r.client_custody_segregation)}</p>
      <div class="pbi-d-sec">Tax, Travel Rule &amp; sanctions</div>
      <p>${escHtml(r.tax_and_travel_rule)}<br/><strong>Sanctions:</strong> ${escHtml(r.unlicensed_sanctions)}</p>
      <div class="pbi-d-sec">Provenance &amp; FX note</div>
      <p style="font-size:12px;color:var(--ink-muted);">${escHtml(r.verification_status)} • Last checked: ${escHtml(r.last_checked_date)} (${escHtml(r.compiled_by)})<br/>${escHtml(r.fx_reference)}</p>`
    );
  };

  window.openFirmDrawer = function (ticker) {
    const d = STATE.data;
    const f = (d?.firms_85 || []).find((x) => x.ticker === ticker);
    if (!f) return;
    openDrawer(
      STATE.lang === "vi" ? "Tóm tắt BCTC 2024Q3 công khai (đang nghiên cứu)" : "Public 2024Q3 VAS summary (ongoing research)",
      `${f.ticker} (${f.exchange}) — ${f.name_en}`,
      `<div style="background:var(--surface-alt);border-left:3px solid #dc2626;padding:8px 11px;font-size:12px;margin-bottom:12px;">
        ${STATE.lang === "vi" ? "Không phải tư vấn đầu tư hay khuyến nghị cổ phiếu. Số liệu từ BCTC quý 3/2024 công bố ngày " + escHtml(f.public_date_2024q3) + "." : "Not investment advice or security recommendation. Summary from public 2024Q3 filing dated " + escHtml(f.public_date_2024q3) + "."}
      </div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>2024Q3 Equity</span><strong>${Number(f.eq_2024q3_bn).toLocaleString()} B VND</strong></div>
        <div class="pbi-d-box"><span>2024Q3 Charter capital</span><strong>${Number(f.charter_2024q3_bn).toLocaleString()} B VND</strong></div>
        <div class="pbi-d-box"><span>2024Q3 Total assets</span><strong>${Number(f.assets_2024q3_bn).toLocaleString()} B VND</strong></div>
        <div class="pbi-d-box"><span>Trailing 4Q net profit</span><strong>${Number(f.trailing_profit_2024q3_bn).toLocaleString()} B VND</strong></div>
      </div>
      <div class="pbi-d-sec">${STATE.lang === "vi" ? "Thông tin công bố công khai có ngày (đến 29/11/2026)" : "Dated public disclosures (through 2026-11-29)"}</div>
      <p>${escHtml((STATE.lang === "vi" ? f.verified_pilot_consortium_note : (f.verified_pilot_consortium_note_en || f.verified_pilot_consortium_note)) || (STATE.lang === "vi" ? "Không ghi nhận công bố dự án sàn riêng đến 29/11/2026." : "No separate exchange filing recorded through 2026-11-29."))}</p>
      <p style="font-size:11.5px;color:var(--ink-muted);margin-top:10px;">${escHtml(f.financial_data_source || "")}</p>`
    );
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closePbiDrawer();
      window.closeMobileMenu(true);
    }
  });
  document.addEventListener("click", (e) => {
    const hdr = document.getElementById("siteHeader");
    if (hdr && !hdr.contains(e.target)) {
      window.closeMobileMenu(false);
    }
  });

  /* =========================================================================
     CUSTOM DATE & ISO-WEEK RANGE STATISTICAL VERIFIER (EXACT JEFFREYS & STATS)
     ========================================================================= */
  function addDaysIso(isoDate, days) {
    const p = String(isoDate).split("-").map(Number);
    const dtObj = new Date(Date.UTC(p[0], p[1] - 1, p[2] + days));
    return dtObj.toISOString().slice(0, 10);
  }

  function lnGamma(z) {
    const c = [
      76.18009172947146, -86.50532032941677, 24.01409824083091,
      -1.231739572450155, 0.001208650973866179, -0.000005395239384953,
    ];
    let x = z;
    let y = z;
    let tmp = x + 5.5;
    tmp -= (x + 0.5) * Math.log(tmp);
    let ser = 1.000000000190015;
    for (let j = 0; j < 6; j++) {
      y += 1;
      ser += c[j] / y;
    }
    return -tmp + Math.log((2.5066282746310005 * ser) / x);
  }

  function gammaincP(a, x) {
    if (x <= 0) return 0;
    const gln = lnGamma(a);
    if (x < a + 1) {
      let ap = a;
      let sum = 1 / a;
      let del = sum;
      for (let n = 1; n <= 200; n++) {
        ap += 1;
        del *= x / ap;
        sum += del;
        if (Math.abs(del) < Math.abs(sum) * 1e-13) break;
      }
      return sum * Math.exp(-x + a * Math.log(x) - gln);
    }
    let b = x + 1 - a;
    let c = 1 / 1e-30;
    let d = 1 / b;
    let h = d;
    for (let i = 1; i <= 200; i++) {
      const an = -i * (i - a);
      b += 2;
      d = an * d + b;
      if (Math.abs(d) < 1e-30) d = 1e-30;
      c = b + an / c;
      if (Math.abs(c) < 1e-30) c = 1e-30;
      d = 1 / d;
      const del = d * c;
      h *= del;
      if (Math.abs(del - 1) < 1e-13) break;
    }
    return 1 - Math.exp(-x + a * Math.log(x) - gln) * h;
  }

  function gammaPpf(p, a) {
    if (p <= 0) return 0;
    if (p >= 1) return Infinity;
    const z = p < 0.5 ? -1.959963984540054 : 1.959963984540054;
    let x = a > 0.25 ? a * Math.pow(Math.max(0.05, 1 - 1 / (9 * a) + z / (3 * Math.sqrt(a))), 3) : Math.pow(p * Math.exp(lnGamma(a + 1)), 1 / a);
    if (!(x > 0) || !isFinite(x)) x = Math.max(1e-4, a);
    let lo = 0;
    let hi = Math.max(a + 25 + 12 * Math.sqrt(a), x * 4);
    while (gammaincP(a, hi) < p) hi *= 2;
    const gln = lnGamma(a);
    for (let it = 0; it < 60; it++) {
      const cdf = gammaincP(a, x);
      const err = cdf - p;
      if (Math.abs(err) < 1e-11) break;
      if (err < 0) lo = x;
      else hi = x;
      const pdf = Math.exp((a - 1) * Math.log(Math.max(x, 1e-300)) - x - gln);
      let xn = pdf > 1e-30 ? x - err / pdf : 0.5 * (lo + hi);
      if (!(xn > lo && xn < hi)) xn = 0.5 * (lo + hi);
      x = xn;
    }
    return x;
  }

  function jeffreysBoundsScaledJs(yCnt, denomSum, muPer10k) {
    const y = Math.max(0, Number(yCnt) || 0);
    const loC = y === 0 ? 0 : gammaPpf(0.025, y + 0.5);
    const hiC = gammaPpf(0.975, y + 0.5);
    const mult = (100 * (10000 / Math.max(Number(denomSum) || 1, 1))) / Math.max(Number(muPer10k) || 1e-6, 1e-6);
    return [+(loC * mult).toFixed(2), +(hiC * mult).toFixed(2)];
  }

  function quantileLinear(sortedArr, q) {
    if (!sortedArr.length) return null;
    if (sortedArr.length === 1) return sortedArr[0];
    const pos = (sortedArr.length - 1) * q;
    const base = Math.floor(pos);
    const rest = pos - base;
    if (sortedArr[base + 1] !== undefined) {
      return sortedArr[base] + rest * (sortedArr[base + 1] - sortedArr[base]);
    }
    return sortedArr[base];
  }

  function calcSeriesStats(arr, globalStartIdx) {
    const vals = [];
    let nMissing = 0, nZero = 0, nPos = 0, maxVal = -Infinity, minVal = Infinity, peakOffset = 0, minOffset = 0;
    for (let i = 0; i < arr.length; i++) {
      const v = arr[i];
      if (v === null || v === undefined || Number.isNaN(Number(v))) {
        nMissing++;
        continue;
      }
      const nv = Number(v);
      vals.push(nv);
      if (nv === 0) nZero++;
      if (nv > 0) nPos++;
      if (nv > maxVal) { maxVal = nv; peakOffset = i; }
      if (nv < minVal) { minVal = nv; minOffset = i; }
    }
    const nValid = vals.length;
    if (!nValid) {
      return { nValid: 0, nMissing, nZero: 0, nPos: 0, mean: null, sd: null, median: null, p25: null, p75: null, min: null, max: null, peakIdx: globalStartIdx, minIdx: globalStartIdx };
    }
    const mean = vals.reduce((a, b) => a + b, 0) / nValid;
    let sd = 0;
    if (nValid > 1) {
      const ss = vals.reduce((acc, x) => acc + (x - mean) * (x - mean), 0);
      sd = Math.sqrt(ss / (nValid - 1));
    }
    const sorted = vals.slice().sort((a, b) => a - b);
    return {
      nValid,
      nMissing,
      nZero,
      nPos,
      mean,
      sd,
      median: quantileLinear(sorted, 0.5),
      p25: quantileLinear(sorted, 0.25),
      p75: quantileLinear(sorted, 0.75),
      min: minVal,
      max: maxVal,
      peakIdx: globalStartIdx + peakOffset,
      minIdx: globalStartIdx + minOffset,
    };
  }

  function calcPearsonR(arrX, arrY) {
    const xs = [], ys = [];
    const n = Math.min(arrX.length, arrY.length);
    for (let i = 0; i < n; i++) {
      const x = arrX[i], y = arrY[i];
      if (x !== null && x !== undefined && y !== null && y !== undefined && !Number.isNaN(Number(x)) && !Number.isNaN(Number(y))) {
        xs.push(Number(x));
        ys.push(Number(y));
      }
    }
    const m = xs.length;
    if (m < 3) return { r: null, n: m };
    const mx = xs.reduce((a, b) => a + b, 0) / m;
    const my = ys.reduce((a, b) => a + b, 0) / m;
    let num = 0, dx2 = 0, dy2 = 0;
    for (let i = 0; i < m; i++) {
      const dx = xs[i] - mx, dy = ys[i] - my;
      num += dx * dy;
      dx2 += dx * dx;
      dy2 += dy * dy;
    }
    if (dx2 <= 1e-12 || dy2 <= 1e-12) return { r: null, n: m };
    return { r: num / Math.sqrt(dx2 * dy2), n: m };
  }

  function findWeekIdxForDate(dateIso, weeks) {
    if (!dateIso || !weeks.length) return 0;
    if (dateIso <= weeks[0]) return 0;
    const lastSun = addDaysIso(weeks[weeks.length - 1], 6);
    if (dateIso >= lastSun) return weeks.length - 1;
    for (let i = weeks.length - 1; i >= 0; i--) {
      if (dateIso >= weeks[i]) return i;
    }
    return 0;
  }

  function syncVerifierInputs() {
    const d = STATE.data;
    if (!d) return;
    const weeks = d.weekly.week;
    const sIdx = Math.max(0, Math.min(weeks.length - 1, STATE.ver.startIdx));
    const eIdx = Math.max(sIdx, Math.min(weeks.length - 1, STATE.ver.endIdx));
    STATE.ver.startIdx = sIdx;
    STATE.ver.endIdx = eIdx;

    const selS = document.getElementById("verStartWeek");
    const selE = document.getElementById("verEndWeek");
    const dtS = document.getElementById("verStartDate");
    const dtE = document.getElementById("verEndDate");
    const maxSun = addDaysIso(weeks[weeks.length - 1], 6);

    if (selS) selS.value = String(sIdx);
    if (selE) selE.value = String(eIdx);
    if (dtS) { dtS.min = weeks[0]; dtS.max = maxSun; dtS.value = weeks[sIdx]; }
    if (dtE) { dtE.min = weeks[0]; dtE.max = maxSun; dtE.value = addDaysIso(weeks[eIdx], 6); }

    document.querySelectorAll("#verPresetBtns .ver-pill").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-preset") === STATE.ver.preset);
    });
  }

  function initVerifierControls() {
    const d = STATE.data;
    if (!d) return;
    const weeks = d.weekly.week;
    const selS = document.getElementById("verStartWeek");
    const selE = document.getElementById("verEndWeek");
    if (!selS || !selE) return;

    const isVi = STATE.lang === "vi";
    const optsS = [];
    const optsE = [];
    for (let i = 0; i < weeks.length; i++) {
      const mon = weeks[i];
      const sun = addDaysIso(mon, 6);
      const numStr = String(i + 1).padStart(3, "0");
      const lblS = isVi ? `#${numStr} • T2 ${fmtDmyVi(mon)} (tuần ${fmtWinVi(mon, sun)})` : `#${numStr} • Mon ${mon} (${mon} to ${sun})`;
      const lblE = isVi ? `#${numStr} • CN ${fmtDmyVi(sun)} (tuần ${fmtWinVi(mon, sun)})` : `#${numStr} • Sun ${sun} (${mon} to ${sun})`;
      optsS.push(`<option value="${i}">${escHtml(lblS)}</option>`);
      optsE.push(`<option value="${i}">${escHtml(lblE)}</option>`);
    }
    selS.innerHTML = optsS.join("");
    selE.innerHTML = optsE.join("");

    if (!STATE.ver.initialized) {
      STATE.ver.startIdx = 0;
      STATE.ver.endIdx = Math.min(307, weeks.length - 1);
      STATE.ver.preset = "frozen308";
      STATE.ver.initialized = true;
    }
    syncVerifierInputs();
  }

  window.onVerifierDateChange = function (which) {
    const d = STATE.data;
    if (!d) return;
    const weeks = d.weekly.week;
    const rawVal = document.getElementById(which === "start" ? "verStartDate" : "verEndDate")?.value;
    if (!rawVal) return;
    const idx = findWeekIdxForDate(rawVal, weeks);
    if (which === "start") {
      STATE.ver.startIdx = idx;
      if (STATE.ver.endIdx < idx) STATE.ver.endIdx = idx;
    } else {
      STATE.ver.endIdx = idx;
      if (STATE.ver.startIdx > idx) STATE.ver.startIdx = idx;
    }
    STATE.ver.preset = "custom";
    syncVerifierInputs();
    renderRangeVerifier();
    if (STATE.range === "custom") renderChart();
  };

  window.onVerifierWeekChange = function (which) {
    const d = STATE.data;
    if (!d) return;
    const val = parseInt(document.getElementById(which === "start" ? "verStartWeek" : "verEndWeek")?.value || "0", 10);
    if (which === "start") {
      STATE.ver.startIdx = val;
      if (STATE.ver.endIdx < val) STATE.ver.endIdx = val;
    } else {
      STATE.ver.endIdx = val;
      if (STATE.ver.startIdx > val) STATE.ver.startIdx = val;
    }
    STATE.ver.preset = "custom";
    syncVerifierInputs();
    renderRangeVerifier();
    if (STATE.range === "custom") renderChart();
  };

  window.applyVerifierPreset = function (preset) {
    const d = STATE.data;
    if (!d) return;
    const weeks = d.weekly.week;
    const lastIdx = weeks.length - 1;
    const frzEnd = Math.min(307, lastIdx);
    let s = 0, e = lastIdx;
    if (preset === "frozen308") {
      s = 0; e = frzEnd;
    } else if (preset === "all") {
      s = 0; e = lastIdx;
    } else if (preset === "pre_break") {
      s = 0;
      const bi = weeks.findIndex((w) => w >= "2024-07-15");
      e = bi > 0 ? bi - 1 : frzEnd;
    } else if (preset === "post_break") {
      s = Math.max(0, weeks.findIndex((w) => w >= "2024-07-15"));
      e = frzEnd;
    } else if (preset === "law71") {
      s = Math.max(0, weeks.findIndex((w) => w >= "2025-06-09"));
      e = lastIdx;
    } else if (preset === "last13") {
      s = Math.max(0, lastIdx - 12);
      e = lastIdx;
    } else if (preset === "last4") {
      s = Math.max(0, lastIdx - 3);
      e = lastIdx;
    }
    STATE.ver.startIdx = s;
    STATE.ver.endIdx = e;
    STATE.ver.preset = preset;
    syncVerifierInputs();
    renderRangeVerifier();
    if (STATE.range === "custom") renderChart();
  };

  window.zoomChartToVerifiedRange = function () {
    const d = STATE.data;
    if (!d) return;
    const weeks = d.weekly.week;
    const mon = weeks[STATE.ver.startIdx];
    const sun = addDaysIso(weeks[STATE.ver.endIdx], 6);
    const customBtn = document.getElementById("btnRngCustom");
    if (customBtn) {
      customBtn.textContent = STATE.lang === "vi" ? `Kỳ chọn (${fmtWinVi(mon, sun)})` : `Custom (${mon} → ${sun})`;
    }
    window.setRange("custom", customBtn);
    document.getElementById("explorer")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  let LAST_VERIFIED_SUMMARY_TEXT = "";

  window.copyVerifiedSummary = function () {
    if (!LAST_VERIFIED_SUMMARY_TEXT) return;
    navigator.clipboard.writeText(LAST_VERIFIED_SUMMARY_TEXT).then(() => {
      const btn = document.getElementById("btnCopyVerSummary");
      if (!btn) return;
      const orig = btn.innerHTML;
      btn.innerHTML = STATE.lang === "vi" ? "✓ Đã sao chép thống kê" : "✓ Stats copied";
      setTimeout(() => { btn.innerHTML = orig; }, 1600);
    });
  };

  window.exportVerifiedRangeCSV = function () {
    const d = STATE.data;
    if (!d) return;
    const wk = d.weekly;
    const s = STATE.ver.startIdx;
    const e = STATE.ver.endIdx;
    const act = wk.active_daru || wk.bbd;
    const header = [
      "iso_week_index", "week_start_monday", "week_end_sunday",
      "VN_DARU_centered", "VN_DARU_Realtime_OneSided", "VN_DARU_active",
      "VN_DARU_Jeffreys95_lo", "VN_DARU_Jeffreys95_hi", "n_daru_stories",
      "VN_DARA", "n_dara_stories", "n_foreign_stories", "stabilized_denom_10papers",
      "SUB_licensing_Exo", "SUB_aml_fatf", "SUB_tax_accounting", "SUB_property_payment",
      "GDELT_Excl10_DARU", "open_questions_total", "is_provisional",
    ];
    const lines = [header.join(",")];
    for (let i = s; i <= e; i++) {
      const mon = wk.week[i];
      const sun = addDaysIso(mon, 6);
      const row = [
        i + 1,
        mon,
        sun,
        wk.bbd[i] ?? "",
        wk.realtime_onesided?.[i] ?? "",
        act[i] ?? "",
        wk.ci_lo?.[i] ?? "",
        wk.ci_hi?.[i] ?? "",
        wk.n_daru?.[i] ?? "",
        wk.dara?.[i] ?? "",
        wk.n_dara?.[i] ?? "",
        wk.n_fgn?.[i] ?? "",
        wk.denom?.[i] ?? "",
        wk.sub_lic?.[i] ?? "",
        wk.sub_aml?.[i] ?? "",
        wk.sub_tax?.[i] ?? "",
        wk.sub_prop?.[i] ?? "",
        wk.gdelt_excl10?.[i] ?? "",
        wk.open_q?.[i] ?? "",
        wk.is_provisional?.[i] ?? 0,
      ];
      lines.push(row.join(","));
    }
    const blob = new Blob([lines.join("\n") + "\n"], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `VN_DARU_Verified_${wk.week[s]}_to_${addDaysIso(wk.week[e], 6)}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  };

  function renderRangeVerifier() {
    const d = STATE.data;
    if (!d || !document.getElementById("verKpiGrid")) return;
    if (!STATE.ver.initialized) initVerifierControls();

    const isVi = STATE.lang === "vi";
    const wk = d.weekly;
    const m = d.meta;
    const cube = d.outlets_10_cube || {};
    const s = Math.max(0, Math.min(wk.week.length - 1, STATE.ver.startIdx));
    const e = Math.max(s, Math.min(wk.week.length - 1, STATE.ver.endIdx));
    const nSpan = e - s + 1;
    const startMon = wk.week[s];
    const endMon = wk.week[e];
    const endSun = addDaysIso(endMon, 6);

    const fmtN = (v, dig = 2) => {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
      const sNum = Number(v).toFixed(dig);
      return isVi ? sNum.replace(".", ",") : sNum;
    };

    const actSlice = (wk.active_daru || wk.bbd).slice(s, e + 1);
    const daraSlice = (wk.dara || []).slice(s, e + 1);
    const licSlice = (wk.sub_lic || []).slice(s, e + 1);
    const amlSlice = (wk.sub_aml || []).slice(s, e + 1);
    const taxSlice = (wk.sub_tax || []).slice(s, e + 1);
    const propSlice = (wk.sub_prop || []).slice(s, e + 1);
    const gdeltSlice = (wk.gdelt_excl10 || []).slice(s, e + 1);
    const openQSlice = (wk.open_q || []).slice(s, e + 1);

    const stDaru = calcSeriesStats(actSlice, s);
    const stDara = calcSeriesStats(daraSlice, s);
    const stLic = calcSeriesStats(licSlice, s);
    const stAml = calcSeriesStats(amlSlice, s);
    const stTax = calcSeriesStats(taxSlice, s);
    const stProp = calcSeriesStats(propSlice, s);
    const stGdelt = calcSeriesStats(gdeltSlice, s);

    // Exact story counts, denominators & provisional counts directly from is_provisional flag
    let sumDaruN = 0, sumDaraN = 0, sumFgnN = 0, sumDenom = 0, sumRawSitemap = 0;
    let nFrozenInSlice = 0, nRealtimeInSlice = 0, nProvInSlice = 0;
    for (let i = s; i <= e; i++) {
      if (Number(wk.is_provisional?.[i]) === 1) nProvInSlice++;
      if (wk.bbd[i] !== null && wk.bbd[i] !== undefined) {
        nFrozenInSlice++;
      } else {
        nRealtimeInSlice++;
      }
      if (Array.isArray(wk.n_daru)) sumDaruN += wk.n_daru[i] || 0;
      else Object.keys(cube).forEach((k) => { sumDaruN += cube[k]?.daru?.[i] || 0; });
      if (Array.isArray(wk.n_dara)) sumDaraN += wk.n_dara[i] || 0;
      else Object.keys(cube).forEach((k) => { sumDaraN += cube[k]?.dara?.[i] || 0; });
      if (Array.isArray(wk.n_fgn)) sumFgnN += wk.n_fgn[i] || 0;
      Object.keys(cube).forEach((k) => { sumRawSitemap += cube[k]?.tot?.[i] || 0; });
      sumDenom += Array.isArray(wk.denom) ? (wk.denom[i] || 0) : 11400;
    }

    const muCfg = Number(m.mu_rate_daru_per10k || 0.130198);
    const [poolCiLo, poolCiHi] = jeffreysBoundsScaledJs(sumDaruN, sumDenom, muCfg);
    const gdeltCorr = calcPearsonR(actSlice, gdeltSlice);
    const condSharePct = sumDaraN > 0 ? (100 * sumDaruN) / sumDaraN : 0;
    const zeroPct = stDaru.nValid > 0 ? (100 * stDaru.nZero) / stDaru.nValid : 0;

    const pkIdx = stDaru.peakIdx;
    const pkWeek = wk.week[pkIdx] || startMon;
    const pkSun = addDaysIso(pkWeek, 6);
    const pkStories = Array.isArray(wk.n_daru) ? (wk.n_daru[pkIdx] ?? 0) : 0;
    const pkCi = `[${fmtN(wk.ci_lo?.[pkIdx])}${isVi ? "; " : ", "}${fmtN(wk.ci_hi?.[pkIdx])}]`;

    const evsInWindow = (d.events || []).filter((ev) => ev.week >= startMon && ev.week <= endMon);

    // Banner (counts provisional weeks strictly from is_provisional === 1, plus 1-click switch to latest live weeks when viewing frozen308)
    const bannerEl = document.getElementById("verActiveBanner");
    if (bannerEl) {
      const nNewerBeyondSlice = Math.max(0, wk.week.length - 1 - e);
      const latestGlobalSun = addDaysIso(wk.week[wk.week.length - 1], 6);
      const newerHint = nNewerBeyondSlice > 0
        ? (isVi
            ? ` • <a href="#range-verifier" onclick="applyVerifierPreset('all');return false;" style="color:var(--primary);font-weight:700;text-decoration:underline;">Xem thêm +${nNewerBeyondSlice} tuần cập nhật Thứ Hai mới nhất (đến ${fmtDmyVi(latestGlobalSun)}, Tuần #${wk.week.length}) →</a>`
            : ` • <a href="#range-verifier" onclick="applyVerifierPreset('all');return false;" style="color:var(--primary);font-weight:700;text-decoration:underline;">Include +${nNewerBeyondSlice} latest Monday live week${nNewerBeyondSlice !== 1 ? "s" : ""} (through ${latestGlobalSun}, Week #${wk.week.length}) →</a>`)
        : "";
      const layerNote = isVi
        ? `${nFrozenInSlice} tuần v2.3.5 hai phía${nRealtimeInSlice > 0 ? ` + ${nRealtimeInSlice} tuần nối tiếp một phía` : ""} • Đếm từ cờ <code>is_provisional = 1</code>: <strong>${nProvInSlice}</strong> tuần tạm tính${newerHint}`
        : `${nFrozenInSlice} centered v2.3.5 week${nFrozenInSlice !== 1 ? "s" : ""}${nRealtimeInSlice > 0 ? ` + ${nRealtimeInSlice} one-sided live week${nRealtimeInSlice !== 1 ? "s" : ""}` : ""} • Counted from <code>is_provisional = 1</code>: <strong>${nProvInSlice}</strong> provisional week${nProvInSlice !== 1 ? "s" : ""}${newerHint}`;
      bannerEl.innerHTML = isVi
        ? `<div><strong>Khoảng đang kiểm chứng:</strong> Tuần ISO <code>#${String(s + 1).padStart(3, "0")}</code> đến <code>#${String(e + 1).padStart(3, "0")}</code> (từ <strong>${fmtDmyVi(startMon)}</strong> đến <strong>${fmtDmyVi(endSun)}</strong> — tổng cộng <strong>${nSpan} tuần ISO</strong>)</div><div style="font-size:12px;color:var(--ink-secondary);">${layerNote}</div>`
        : `<div><strong>Active verification window:</strong> ISO week <code>#${String(s + 1).padStart(3, "0")}</code> to <code>#${String(e + 1).padStart(3, "0")}</code> (<strong>${startMon}</strong> to <strong>${endSun}</strong> — <strong>${nSpan} ISO week${nSpan !== 1 ? "s" : ""}</strong>)</div><div style="font-size:12px;color:var(--ink-secondary);">${layerNote}</div>`;
    }

    // 6 Core KPI Cards
    const sep = isVi ? "; " : ", ";
    const kpiGrid = document.getElementById("verKpiGrid");
    kpiGrid.innerHTML = `
      <div class="ver-kpi-card">
        <div class="ver-kpi-lbl">${isVi ? "1. VN-DARU trung bình & khoảng Jeffreys 95% gộp" : "1. Mean VN-DARU & pooled Jeffreys 95%"}</div>
        <div class="ver-kpi-val">${fmtN(stDaru.mean)} <span style="font-size:13.5px;font-weight:600;color:var(--primary);">[${fmtN(poolCiLo)}${sep}${fmtN(poolCiHi)}]</span></div>
        <div class="ver-kpi-sub">${isVi ? `Độ lệch chuẩn (SD): <strong>${fmtN(stDaru.sd)}</strong> • Trung vị: <strong>${fmtN(stDaru.median)}</strong> (IQR: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})` : `Std. Dev. (SD): <strong>${fmtN(stDaru.sd)}</strong> • Median: <strong>${fmtN(stDaru.median)}</strong> (IQR: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#dc2626;">
        <div class="ver-kpi-lbl">${isVi ? "2. Tổng số bài phân loại & tỷ lệ có điều kiện" : "2. Classified article counts & conditional share"}</div>
        <div class="ver-kpi-val">${sumDaruN.toLocaleString()} <span style="font-size:13.5px;font-weight:600;color:var(--ink-muted);">DARU / ${sumDaraN.toLocaleString()} DARA</span></div>
        <div class="ver-kpi-sub">${isVi ? `Tỷ trọng DARU/DARA: <strong>${fmtN(condSharePct, 1)}%</strong> • Sitemap 10 báo: <strong>${sumRawSitemap.toLocaleString()}</strong> URL` : `DARU/DARA share: <strong>${fmtN(condSharePct, 1)}%</strong> • 10-outlet sitemaps: <strong>${sumRawSitemap.toLocaleString()}</strong> URLs`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#0f766e;">
        <div class="ver-kpi-lbl">${isVi ? "3. Độ thưa theo tuần (Sparsity)" : "3. Weekly sparsity (Zero-count weeks)"}</div>
        <div class="ver-kpi-val">${stDaru.nZero} / ${stDaru.nValid} <span style="font-size:13.5px;font-weight:600;color:var(--teal);">(${fmtN(zeroPct, 1)}% = 0)</span></div>
        <div class="ver-kpi-sub">${isVi ? `Số tuần có bài bất định (> 0): <strong>${stDaru.nPos}</strong> tuần (${fmtN(100 - zeroPct, 1)}%)` : `Weeks with positive uncertainty (> 0): <strong>${stDaru.nPos}</strong> weeks (${fmtN(100 - zeroPct, 1)}%)`}</div>
      </div>
      <div class="ver-kpi-card pbi-click-row" style="border-left-color:#f59e0b;cursor:pointer;" onclick="openWeekDrawer('${pkWeek}')">
        <div class="ver-kpi-lbl">${isVi ? "4. Đỉnh cao nhất trong khoảng đã chọn" : "4. Peak reading within selected range"}</div>
        <div class="ver-kpi-val">${fmtN(stDaru.max)} <span style="font-size:13px;font-weight:600;color:var(--ink-muted);">(${isVi ? fmtDmyVi(pkWeek) : pkWeek})</span></div>
        <div class="ver-kpi-sub">${isVi ? `Tuần ${fmtWinVi(pkWeek, pkSun)}: <strong>n = ${pkStories}</strong> bài • Jeffreys 95%: ${pkCi}` : `Week ${pkWeek} to ${pkSun}: <strong>n = ${pkStories}</strong> • Jeffreys 95%: ${pkCi}`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#6d28d9;">
        <div class="ver-kpi-lbl">${isVi ? "5. Đối chiếu GDELT (47 miền ngoài 10 báo) & tin quốc tế" : "5. Non-10-outlet GDELT correlation & foreign news"}</div>
        <div class="ver-kpi-val">${gdeltCorr.r !== null ? (isVi ? `r = ${gdeltCorr.r.toFixed(3).replace(".", ",")}` : `r = ${gdeltCorr.r.toFixed(3)}`) : (isVi ? "Không đủ N" : "Insufficient N")} <span style="font-size:13px;font-weight:600;color:var(--ink-muted);">(N = ${gdeltCorr.n})</span></div>
        <div class="ver-kpi-sub">${isVi ? `Trung bình GDELT: <strong>${fmtN(stGdelt.mean)}</strong> (${stGdelt.nMissing} tuần thiếu) • Bài quốc tế: <strong>${sumFgnN.toLocaleString()}</strong>` : `GDELT mean: <strong>${fmtN(stGdelt.mean)}</strong> (${stGdelt.nMissing} missing wks) • Foreign reg. stories: <strong>${sumFgnN.toLocaleString()}</strong>`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#475569;">
        <div class="ver-kpi-lbl">${isVi ? "6. Sổ cái 19 câu hỏi & mốc pháp lý trong kỳ" : "6. 19-question ledger & statutory milestones in range"}</div>
        <div class="ver-kpi-val">${openQSlice[0] ?? 0} → ${openQSlice[openQSlice.length - 1] ?? 0} <span style="font-size:13px;font-weight:600;color:var(--ink-muted);">/ 19 OPEN</span></div>
        <div class="ver-kpi-sub">${evsInWindow.length > 0 ? `<div class="ver-events-strip">${evsInWindow.map((ev) => `<span class="ver-ev-chip" title="${escHtml(isVi ? ev.vi : ev.en)}"><strong>${escHtml(isVi ? ev.code : (ev.code_en || ev.code))}</strong> (${ev.week})</span>`).join("")}</div>` : (isVi ? "Không có mốc ban hành chính trong 8 đường gióng rơi vào khoảng này." : "None of the 8 major charted statutory signing dates fall inside this slice.")}</div>
      </div>`;

    // Table A: 7 Series Descriptive Statistics
    const seriesDefs = [
      { nmVi: "1. VN-DARU (Bất định pháp lý nội địa — chính)", nmEn: "1. VN-DARU (Domestic uncertainty — primary)", st: stDaru, bold: true },
      { nmVi: "2. VN-DARA (Chú ý chính sách nội địa)", nmEn: "2. VN-DARA (Domestic regulatory attention)", st: stDara, bold: false },
      { nmVi: "3. Lic-Excl (Cấp phép loại trừ 85 DN — Paper 3)", nmEn: "3. Lic-Excl (Firm-excluded licensing — Paper 3)", st: stLic, bold: true },
      { nmVi: "4. AML / FATF & Chế tài (SUB_aml_fatf)", nmEn: "4. AML / FATF & Sanctions (SUB_aml_fatf)", st: stAml, bold: false },
      { nmVi: "5. Thuế & Kế toán lưu ký (SUB_tax_accounting)", nmEn: "5. Tax & Custody Accounting (SUB_tax_accounting)", st: stTax, bold: false },
      { nmVi: "6. Quyền tài sản & Thanh toán (SUB_property_payment)", nmEn: "6. Property & Payment Rules (SUB_property_payment)", st: stProp, bold: false },
      { nmVi: "7. GDELT 47 miền ngoài 10 báo (GDELT_Excl10_DARU)", nmEn: "7. Non-10-outlet GDELT (GDELT_Excl10_DARU)", st: stGdelt, bold: false },
    ];
    const tbSer = document.querySelector("#verSeriesStatsTable tbody");
    if (tbSer) {
      tbSer.innerHTML = seriesDefs
        .map((row) => {
          const st = row.st;
          const nm = isVi ? row.nmVi : row.nmEn;
          return `<tr>
            <td>${row.bold ? `<strong>${escHtml(nm)}</strong>` : escHtml(nm)}</td>
            <td class="num">${st.nValid}${st.nMissing > 0 ? ` <span style="font-size:11px;color:var(--ink-muted);">(-${st.nMissing})</span>` : ""}</td>
            <td class="num"><strong>${fmtN(st.mean)}</strong></td>
            <td class="num">${fmtN(st.sd)}</td>
            <td class="num">${fmtN(st.median)}</td>
            <td class="num">${fmtN(st.p25)} – ${fmtN(st.p75)}</td>
            <td class="num">${fmtN(st.min)} – ${fmtN(st.max)}</td>
            <td class="num">${st.nPos}/${st.nValid} <span style="font-size:11px;color:var(--ink-muted);">(${st.nValid > 0 ? fmtN((100 * st.nPos) / st.nValid, 0) : "0"}%)</span></td>
          </tr>`;
        })
        .join("");
    }

    // Table B: 10 National Newspapers Breakdown in Selected Slice
    const outletRows = Object.keys(OUTLET_NAMES).map((code) => {
      let tot = 0, dara = 0, daru = 0;
      for (let i = s; i <= e; i++) {
        tot += cube[code]?.tot?.[i] || 0;
        dara += cube[code]?.dara?.[i] || 0;
        daru += cube[code]?.daru?.[i] || 0;
      }
      return { code, name: OUTLET_NAMES[code][isVi ? "vi" : "en"], tot, dara, daru };
    });
    outletRows.sort((a, b) => b.daru - a.daru || b.dara - a.dara || b.tot - a.tot);
    const totOutDaru = Math.max(1, outletRows.reduce((acc, r) => acc + r.daru, 0));
    const hasOutDaru = outletRows.some((r) => r.daru > 0);
    const tbOut = document.querySelector("#verOutletsTable tbody");
    if (tbOut) {
      tbOut.innerHTML =
        outletRows
          .map((o) => {
            const sh = hasOutDaru ? (100 * o.daru) / totOutDaru : 0;
            return `<tr class="pbi-click-row" onclick="openOutletDrawer('${o.code}')">
              <td><strong>${escHtml(o.name)}</strong></td>
              <td class="num">${o.tot.toLocaleString()}</td>
              <td class="num">${o.dara.toLocaleString()}</td>
              <td class="num"><strong>${o.daru.toLocaleString()}</strong></td>
              <td class="num">${fmtN(sh, 1)}%</td>
            </tr>`;
          })
          .join("") +
        `<tr style="background:var(--surface-alt);font-weight:700;">
          <td>${isVi ? "Tổng cộng 10 báo" : "Total (10 newspapers)"}</td>
          <td class="num">${sumRawSitemap.toLocaleString()}</td>
          <td class="num">${sumDaraN.toLocaleString()}</td>
          <td class="num">${sumDaruN.toLocaleString()}</td>
          <td class="num">${hasOutDaru ? (isVi ? "100,0%" : "100.0%") : (isVi ? "0,0%" : "0.0%")}</td>
        </tr>`;
    }

    // Collapsible Week-by-Week Slice Table
    const sumToggle = document.getElementById("verWeeklyToggleSummary");
    if (sumToggle) {
      sumToggle.textContent = isVi
        ? `Xem bảng dữ liệu chi tiết từng tuần ISO (${nSpan} tuần từ ${fmtDmyVi(startMon)} đến ${fmtDmyVi(endSun)} — bấm vào từng dòng để xem chi tiết 10 báo)`
        : `View week-by-week ISO records (${nSpan} week${nSpan !== 1 ? "s" : ""} from ${startMon} to ${endSun} — click any row for 10-newspaper details)`;
    }
    const tbWk = document.querySelector("#verWeeklySliceTable tbody");
    if (tbWk) {
      const wRows = [];
      const actArr = wk.active_daru || wk.bbd;
      for (let i = e; i >= s; i--) {
        const mon = wk.week[i];
        const sun = addDaysIso(mon, 6);
        const closeM = addDaysIso(mon, 7);
        const isRt = wk.bbd[i] === null || wk.bbd[i] === undefined;
        const badge = isRt
          ? ` <span class="badge-orange" style="font-size:10px;">${isVi ? `Kỳ T2 ${fmtDmyVi(closeM).slice(0, 5)}` : `Mon ${closeM.slice(5)}`}</span>`
          : wk.is_provisional?.[i] === 1
          ? ` <span class="badge-neutral" style="font-size:10px;">prov</span>`
          : "";
        wRows.push(`<tr class="pbi-click-row" onclick="openWeekDrawer('${mon}')">
          <td>${i + 1}</td>
          <td style="white-space:nowrap;"><strong>${isVi ? fmtWinVi(mon, sun) : `${mon} → ${sun}`}</strong>${badge}</td>
          <td class="num"><strong>${fmtN(actArr[i])}</strong></td>
          <td class="num" style="white-space:nowrap;">[${fmtN(wk.ci_lo?.[i])}${sep}${fmtN(wk.ci_hi?.[i])}]</td>
          <td class="num">${wk.n_daru?.[i] ?? 0}</td>
          <td class="num">${fmtN(wk.dara?.[i])}</td>
          <td class="num">${wk.n_dara?.[i] ?? 0}</td>
          <td class="num">${fmtN(wk.sub_lic?.[i])}</td>
          <td class="num">${fmtN(wk.sub_aml?.[i])}</td>
          <td class="num">${fmtN(wk.sub_tax?.[i])}</td>
          <td class="num">${wk.gdelt_excl10?.[i] !== null && wk.gdelt_excl10?.[i] !== undefined ? fmtN(wk.gdelt_excl10[i]) : "—"}</td>
          <td class="num">${wk.open_q?.[i] ?? 0}/19</td>
        </tr>`);
      }
      tbWk.innerHTML = wRows.join("");
    }

    // Plain-text summary for 1-click clipboard export
    LAST_VERIFIED_SUMMARY_TEXT = isVi
      ? [
          `[VN-DARU Kiểm chứng số liệu theo kỳ] Tuần ISO #${s + 1} đến #${e + 1} (${fmtDmyVi(startMon)} – ${fmtDmyVi(endSun)}; N = ${nSpan} tuần)`,
          `- VN-DARU: Trung bình = ${fmtN(stDaru.mean)} | Khoảng Jeffreys 95% gộp = [${fmtN(poolCiLo)}; ${fmtN(poolCiHi)}] | SD = ${fmtN(stDaru.sd)} | Trung vị = ${fmtN(stDaru.median)} (IQR: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`,
          `- Số đếm & Độ thưa: n_DARU = ${sumDaruN} / n_DARA = ${sumDaraN} (${fmtN(condSharePct, 1)}%) | Tuần = 0: ${stDaru.nZero}/${stDaru.nValid} (${fmtN(zeroPct, 1)}%) | Đỉnh = ${fmtN(stDaru.max)} (tuần ${pkWeek}, n = ${pkStories})`,
          `- Chỉ số thành phần (trung bình): Lic-Excl = ${fmtN(stLic.mean)} | AML/FATF = ${fmtN(stAml.mean)} | Thuế/KT = ${fmtN(stTax.mean)} | Tài sản/TT = ${fmtN(stProp.mean)}`,
          `- Đối chiếu GDELT (47 miền): r = ${gdeltCorr.r !== null ? gdeltCorr.r.toFixed(3).replace(".", ",") : "N/A"} (N = ${gdeltCorr.n} tuần) | Sổ cái câu hỏi mở: ${openQSlice[0]} -> ${openQSlice[openQSlice.length - 1]}/19`,
        ].join("\n")
      : [
          `[VN-DARU Custom Range Verification] ISO Week #${s + 1} to #${e + 1} (${startMon} to ${endSun}; N = ${nSpan} weeks)`,
          `- VN-DARU: Mean = ${fmtN(stDaru.mean)} | Pooled Jeffreys 95% = [${fmtN(poolCiLo)}, ${fmtN(poolCiHi)}] | SD = ${fmtN(stDaru.sd)} | Median = ${fmtN(stDaru.median)} (IQR: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`,
          `- Counts & Sparsity: n_DARU = ${sumDaruN} / n_DARA = ${sumDaraN} (${fmtN(condSharePct, 1)}%) | Zero weeks: ${stDaru.nZero}/${stDaru.nValid} (${fmtN(zeroPct, 1)}%) | Peak = ${fmtN(stDaru.max)} (week ${pkWeek}, n = ${pkStories})`,
          `- Sub-index means: Lic-Excl = ${fmtN(stLic.mean)} | AML/FATF = ${fmtN(stAml.mean)} | Tax/Acct = ${fmtN(stTax.mean)} | Property/Pay = ${fmtN(stProp.mean)}`,
          `- Non-10-outlet GDELT correlation: r = ${gdeltCorr.r !== null ? gdeltCorr.r.toFixed(3) : "N/A"} (N = ${gdeltCorr.n} weeks) | Open legal questions: ${openQSlice[0]} -> ${openQSlice[openQSlice.length - 1]}/19`,
        ].join("\n");
  }

  /* =========================================================================
     UPFRONT MONTHLY PRIMER CHART (PLACED BEFORE METHODOLOGY)
     ========================================================================= */
  let MONTHLY_PRIMER_GEOM = null;

  function getMonthlySeriesFromData(d) {
    if (Array.isArray(d?.monthly) && d.monthly.length > 0) return d.monthly;
    const wk = d?.weekly;
    if (!wk || !Array.isArray(wk.week)) return [];
    const map = new Map();
    const act = wk.active_daru || wk.bbd || [];
    for (let i = 0; i < wk.week.length; i++) {
      const thu = addDaysIso(wk.week[i], 3);
      const ym = thu.slice(0, 7);
      if (!map.has(ym)) map.set(ym, { ym, sumU: 0, cntU: 0, sumA: 0, cntA: 0, n_daru: 0, n_dara: 0, is_provisional: 0 });
      const g = map.get(ym);
      if (act[i] !== null && act[i] !== undefined) { g.sumU += Number(act[i]); g.cntU++; }
      if (wk.dara?.[i] !== null && wk.dara?.[i] !== undefined) { g.sumA += Number(wk.dara[i]); g.cntA++; }
      g.n_daru += Number(wk.n_daru?.[i] || 0);
      g.n_dara += Number(wk.n_dara?.[i] || 0);
      if (Number(wk.is_provisional?.[i]) === 1) g.is_provisional = 1;
    }
    return Array.from(map.values()).map((g) => ({
      ym: g.ym,
      daru: g.cntU > 0 ? +(g.sumU / g.cntU).toFixed(2) : 0,
      dara: g.cntA > 0 ? +(g.sumA / g.cntA).toFixed(2) : 0,
      n_daru: g.n_daru,
      n_dara: g.n_dara,
      is_provisional: g.is_provisional,
    }));
  }

  function renderMonthlyPrimerChart() {
    const canvas = document.getElementById("monthlyPrimerChart");
    if (!canvas || !STATE.data) return;
    const rows = getMonthlySeriesFromData(STATE.data);
    if (!rows.length) return;

    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.parentElement.getBoundingClientRect();
    const W = Math.max(280, rect.width - 8);
    const H = Math.max(210, rect.height - 8);
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    const isDark = STATE.theme === "dark";
    const isVi = STATE.lang === "vi";
    const pad = { l: 42, r: 14, t: 22, b: 28 };
    const pw = Math.max(120, W - pad.l - pad.r);
    const ph = Math.max(110, H - pad.t - pad.b);

    let yMax = 150;
    rows.forEach((r) => {
      yMax = Math.max(yMax, Number(r.daru || 0), Number(r.dara || 0));
    });
    yMax = Math.ceil((yMax * 1.12) / 50) * 50;

    const n = rows.length;
    const stepX = pw / n;
    const xCenter = (i) => pad.l + (i + 0.5) * stepX;
    const yOf = (v) => pad.t + ph - (Math.max(0, v) / yMax) * ph;

    ctx.strokeStyle = isDark ? "#1e293b" : "#e2e8f0";
    ctx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    ctx.font = "10.5px sans-serif";
    ctx.textAlign = "right";
    const yStep = yMax <= 400 ? 100 : 150;
    for (let yv = 0; yv <= yMax; yv += yStep) {
      const yy = yOf(yv);
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(pad.l + pw, yy);
      ctx.stroke();
      ctx.fillText(String(yv), pad.l - 6, yy + 3.5);
    }

    ctx.save();
    ctx.setLineDash([4, 3]);
    ctx.strokeStyle = isDark ? "#94a3b8" : "#475569";
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.moveTo(pad.l, yOf(100));
    ctx.lineTo(pad.l + pw, yOf(100));
    ctx.stroke();
    ctx.restore();

    const barW = Math.max(2.5, stepX * 0.68);
    rows.forEach((r, i) => {
      const v = Number(r.daru || 0);
      const bh = Math.max(0, (v / yMax) * ph);
      const bx = xCenter(i) - barW / 2;
      const by = pad.t + ph - bh;
      ctx.fillStyle = r.is_provisional
        ? (isDark ? "rgba(96, 165, 250, 0.55)" : "rgba(37, 99, 235, 0.52)")
        : (isDark ? "#3b82f6" : "#1d4ed8");
      if (bh > 0) ctx.fillRect(bx, by, barW, bh);
    });

    ctx.beginPath();
    rows.forEach((r, i) => {
      const xx = xCenter(i);
      const yy = yOf(Number(r.dara || 0));
      if (i === 0) ctx.moveTo(xx, yy);
      else ctx.lineTo(xx, yy);
    });
    ctx.strokeStyle = isDark ? "#fbbf24" : "#d97706";
    ctx.lineWidth = 2.0;
    ctx.stroke();

    const mMarks = [
      { ym: "2025-03", vi: "CT 05", en: "Dir. 05" },
      { ym: "2025-06", vi: "Luật 71", en: "Law 71" },
      { ym: "2025-09", vi: "NQ 05", en: "Res. 05" },
      { ym: "2026-03", vi: "TT 15/32", en: "Circ. 15/32" },
    ];
    mMarks.forEach((mk) => {
      const idx = rows.findIndex((r) => r.ym === mk.ym);
      if (idx >= 0) {
        const xx = xCenter(idx);
        ctx.save();
        ctx.setLineDash([2, 2]);
        ctx.strokeStyle = isDark ? "rgba(248, 113, 113, 0.55)" : "rgba(185, 28, 28, 0.45)";
        ctx.beginPath();
        ctx.moveTo(xx, pad.t);
        ctx.lineTo(xx, pad.t + ph);
        ctx.stroke();
        ctx.fillStyle = isDark ? "#fca5a5" : "#991b1b";
        ctx.font = "bold 9.5px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(isVi ? mk.vi : mk.en, xx, pad.t - 5);
        ctx.restore();
      }
    });

    if (STATE.hoverMonthIdx !== null && STATE.hoverMonthIdx >= 0 && STATE.hoverMonthIdx < n) {
      const hi = STATE.hoverMonthIdx;
      const hx = xCenter(hi);
      ctx.save();
      ctx.strokeStyle = isDark ? "rgba(226, 232, 240, 0.5)" : "rgba(15, 23, 42, 0.4)";
      ctx.setLineDash([2, 2]);
      ctx.beginPath();
      ctx.moveTo(hx, pad.t);
      ctx.lineTo(hx, pad.t + ph);
      ctx.stroke();
      ctx.restore();
    }

    ctx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    ctx.font = "10.5px sans-serif";
    rows.forEach((r, i) => {
      if (i === n - 1) {
        const lbl = r.is_provisional ? `${r.ym}*` : r.ym;
        ctx.textAlign = "right";
        ctx.fillText(lbl, pad.l + pw, H - 8);
      } else if (r.ym.endsWith("-01") && xCenter(n - 1) - xCenter(i) >= 48) {
        ctx.textAlign = "center";
        ctx.fillText(r.ym, xCenter(i), H - 8);
      }
    });

    MONTHLY_PRIMER_GEOM = { pad, pw, ph, rows, stepX };
  }

  function setupMonthlyPrimerEvents() {
    const canvas = document.getElementById("monthlyPrimerChart");
    const tip = document.getElementById("monthlyPrimerTip");
    if (!canvas || !tip) return;
    const handleMonthlyPointer = (clientX, clientY) => {
      if (!MONTHLY_PRIMER_GEOM) return;
      const rect = canvas.getBoundingClientRect();
      const mx = clientX - rect.left;
      const my = clientY - rect.top;
      const { pad, pw, rows, stepX } = MONTHLY_PRIMER_GEOM;
      if (mx < pad.l || mx > pad.l + pw) {
        STATE.hoverMonthIdx = null;
        tip.style.display = "none";
        renderMonthlyPrimerChart();
        return;
      }
      const idx = Math.max(0, Math.min(rows.length - 1, Math.floor((mx - pad.l) / stepX)));
      if (STATE.hoverMonthIdx !== idx) {
        STATE.hoverMonthIdx = idx;
        renderMonthlyPrimerChart();
      }
      const r = rows[idx];
      const isVi = STATE.lang === "vi";
      const fmtV = (x) => fmtScoreLocale(x);
      const closeMonMeta = STATE.data?.meta?.closing_monday_cycle || "";
      const provTag = r.is_provisional
        ? (idx === rows.length - 1 && closeMonMeta
            ? (isVi ? ` (dữ liệu tạm tính — kỳ ${fmtDmyVi(closeMonMeta)}*)` : ` (provisional — ${closeMonMeta} cycle*)`)
            : (isVi ? " (có dữ liệu tạm tính*)" : " (incl. provisional*)"))
        : "";
      tip.innerHTML =
        `<div style="font-weight:700;color:#38bdf8;margin-bottom:3px;">${isVi ? "Tháng" : "Month"}: ${escHtml(r.ym)}${provTag}</div>` +
        `<div>VN-DARU: <strong>${fmtV(r.daru)}</strong> <span style="color:#cbd5e1;">(n = ${r.n_daru} ${isVi ? "bài" : "articles"})</span></div>` +
        `<div>VN-DARA: <strong>${fmtV(r.dara)}</strong> <span style="color:#cbd5e1;">(n = ${r.n_dara} ${isVi ? "bài" : "articles"})</span></div>`;
      tip.style.display = "block";
      const leftPos = Math.min(Math.max(8, mx + 12), Math.max(8, rect.width - 250));
      tip.style.left = `${leftPos}px`;
      tip.style.top = `${Math.max(8, my - 68)}px`;
    };
    canvas.addEventListener("mousemove", (e) => handleMonthlyPointer(e.clientX, e.clientY));
    canvas.addEventListener("touchstart", (e) => {
      if (e.touches && e.touches[0]) handleMonthlyPointer(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
    canvas.addEventListener("touchmove", (e) => {
      if (e.touches && e.touches[0]) handleMonthlyPointer(e.touches[0].clientX, e.touches[0].clientY);
    }, { passive: true });
    canvas.addEventListener("mouseleave", () => {
      STATE.hoverMonthIdx = null;
      tip.style.display = "none";
      renderMonthlyPrimerChart();
    });
  }

  function renderAll() {
    populateMetaAndTables();
    renderMonthlyPrimerChart();
    renderPbiStudio();
    setupPbiTrendEvents();
    renderAseanSection();
    renderSimRegimeButtons();
    renderFirmSimulator();
    renderLedgerExplorer();
    renderChart();
    setupHover();
  }

  function init() {
    applyTheme();
    updateHeaderScrollOffset();
    const utmSel = document.getElementById("shareUtmChannel");
    if (utmSel) {
      utmSel.addEventListener("change", () => {
        const txtEl = document.getElementById("sharePeriodUrlText");
        if (txtEl) txtEl.textContent = getCurrentPeriodPermalinkWithUtm();
      });
    }
    const ensureExtOpenForHash = () => {
      const h = (window.location.hash || "").toLowerCase();
      if (h === "#ongoing-research" || h === "#firm-simulator" || h === "#asean-mica") {
        const det = document.getElementById("ongoingResearchDetails");
        if (det) det.open = true;
      }
    };
    ensureExtOpenForHash();
    window.addEventListener("hashchange", ensureExtOpenForHash);

    let initLang = "vi";
    try {
      const qLang = new URLSearchParams(window.location.search).get("lang");
      if (qLang === "en" || qLang === "vi") initLang = qLang;
    } catch (_) {}
    if (!STATE.report) {
      fetch("data/vndaru_weekly_report.json?t=" + Date.now(), { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((rep) => {
          if (rep) {
            STATE.report = rep;
            renderWeeklyReport();
            renderPbiStudio();
          }
        })
        .catch(() => {});
    }
    if (STATE.data) {
      window.setLang(initLang);
      setupMonthlyPrimerEvents();
      setupPbiTrendEvents();
      setupHover();
    } else {
      fetch("data/vndaru_portal_data.json?t=" + Date.now(), { cache: "no-store" })
        .then((r) => r.json())
        .then((json) => {
          STATE.data = json;
          window.setLang(initLang);
          setupMonthlyPrimerEvents();
          setupPbiTrendEvents();
          setupHover();
        });
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
