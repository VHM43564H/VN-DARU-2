/* VN-DARU Open Data Portal Interactive Script (Dataset v2.3.5 — Academic & Approachable Vietnamese Register) */
(function () {
  let STATE = {
    lang: "vi",
    theme: localStorage.getItem("vndaru_theme") || "light",
    mode: "headline",
    range: "all",
    citeFmt: "apa",
    hoverMonthIdx: null,
    simRegimeIdx: 5, // Default: Vietnam Res. 05 Art. 8 10,000B VND + positive 4Q profit benchmark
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
    signalsFilter: "all",
    data: window.VNDARU_DATA || null,
    report: window.VNDARU_WEEKLY_REPORT || null,
  };

  // Parent-firm 2024Q3 charter capital vs. statutory exchange thresholds (illustrative comparison, never licensing eligibility)
  const SIM_REGIMES = [
    { code: "EU_MiCA", vi: "Mức vốn sàn EU MiCA nhóm 3 (€150.000 ≈ 4,05 tỷ đồng)", en: "EU MiCA Class 3 floor (€150k ≈ 4.05B VND)", vndBn: 4.05, vnRule: false },
    { code: "SG_PSA", vi: "Mức vốn Singapore MPI (250.000 SGD ≈ 4,65 tỷ đồng)", en: "Singapore MPI floor (S$250k ≈ 4.65B VND)", vndBn: 4.65, vnRule: false },
    { code: "PH_BSP", vi: "Mức vốn Philippines VASP (50 triệu PHP ≈ 21,5 tỷ đồng)", en: "Philippines VASP floor (₱50M ≈ 21.5B VND)", vndBn: 21.5, vnRule: false },
    { code: "TH_SEC", vi: "Mức vốn sàn Thái Lan DAX (100 triệu THB ≈ 72,5 tỷ đồng)", en: "Thailand DAX floor (฿100M ≈ 72.5B VND)", vndBn: 72.5, vnRule: false },
    { code: "ID_OJK", vi: "Mức vốn sàn Indonesia PAKD (100 tỷ IDR ≈ 157,5 tỷ đồng)", en: "Indonesia PAKD floor (Rp100B ≈ 157.5B VND)", vndBn: 157.5, vnRule: false },
    { code: "VN_10T", vi: "Mức so sánh Việt Nam: vốn ≥ 10.000 tỷ đồng và có lãi 4 quý (Điều 8 NQ 05)", en: "Vietnam benchmark: charter ≥ 10,000B VND & positive 4Q profit (Res. 05 Art. 8)", vndBn: 10000.0, vnRule: true },
  ];

  const SECTOR_LABELS = {
    BANK: { vi: "Ngân hàng", en: "BANK" },
    BROKERAGE: { vi: "Chứng khoán", en: "BROKERAGE" },
    TECH: { vi: "Công nghệ", en: "TECH" },
    CONTROL: { vi: "Đối chứng", en: "CONTROL" },
  };

  const PILLAR_LABELS = {
    Licensing_Sandbox: { vi: "Cấp phép và thí điểm", en: "Licensing / Sandbox" },
    Tax_Accounting: { vi: "Thuế và kế toán", en: "Tax & Accounting" },
    AML_FATF: { vi: "Phòng, chống rửa tiền và FATF", en: "AML / FATF" },
    Property_Payment: { vi: "Tài sản và thanh toán", en: "Property & Payment" },
  };

  const I18N = {
    vi: {
      brand_open_tag: "DỮ LIỆU MỞ",
      nav_menu_btn: "Menu",
      nav_notes: "Ghi chú thứ Hai",
      nav_primer: "Cách đọc chỉ số",
      nav_method: "Phương pháp",
      nav_chart: "Biểu đồ",
      nav_verify: "Tra cứu",
      nav_data: "Tải dữ liệu",
      nav_cite: "Cách trích dẫn",
      nav_ledger: "Câu hỏi pháp lý",
      nav_ongoing: "Nghiên cứu mở rộng",
      nav_report: "Bản tin tuần",
      nav_author_profile: "Huỳnh Tấn Tới",
      site_title: "VN-DARU – Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
      site_sub: "Dự kiến cập nhật vào sáng thứ Hai",
      hero_h1: "Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
      hero_desc: "VN-DARU theo dõi mức độ báo chí đề cập đến những điểm chưa rõ trong quy định về tài sản số tại Việt Nam. Chỉ số được tính từ tin, bài của 10 báo trong nước.",
      auth_coauthors_prefix: "Đồng tác giả bộ dữ liệu",
      author_1_display: "Huỳnh Tấn Tới",
      auth_and: "và",
      author_2_display: "Trần Thị Mỹ Hướng",
      corr_badge: "Tác giả liên hệ",
      doi_rel_lbl: "Bản nghiên cứu v2.3.5",
      doi_con_lbl: "DOI chung cho mọi phiên bản",
      doi_cov_lbl: "310 tuần, từ 4/1/2021 đến 13/12/2026",
      hero_legal_rev_lbl: "Rà soát văn bản",
      hero_sched_strip: "Tuần 7–13/12/2026 · Kỳ 14/12/2026 · Có số liệu tạm tính",
      hero_pts_unit: "điểm",
      hero_two_ways_toggle: "Vì sao có hai cách tính?",
      hero_two_ways_explain: "Trung bình 13 tuần cộng điểm của từng tuần rồi chia cho 13 nên mỗi tuần có trọng số như nhau. Điểm gộp cộng số bài của cả 13 tuần rồi tính trên tổng lượng tin đã điều chỉnh của 10 báo trong cả kỳ.",
      hero_two_ways_link: "Xem chi tiết",
      hero_limits_link: "Xem giới hạn của chỉ số",
      btn_dl_v235: "Tải bản nghiên cứu v2.3.5 · 308 tuần",
      btn_dl_live_csv: "Tải số liệu cập nhật (CSV)",
      btn_open_period_page: "Đọc bản tin tuần",
      btn_hero_primer: "Cách đọc chỉ số",
      btn_jump_cite: "Cách trích dẫn",
      btn_open_dict: "Xem giải thích các cột dữ liệu",
      btn_dl_brief: "Đọc tóm tắt chính sách số 01 (PDF)",
      cite_title_inline: "Cách trích dẫn bộ dữ liệu v2.3.5 (Zenodo · DOI: 10.5281/zenodo.24855725 · CC BY 4.0)",
      btn_repo: "Xem mã nguồn trên GitHub",
      auth_heading: "Nhóm tác giả",
      kpi1_lbl: "VN-DARU trung bình 13 tuần",
      kpi2_lbl: "Mức cao nhất kể từ 2021",
      kpi3_lbl: "Câu hỏi pháp lý cần làm rõ",
      hero_13w_chart_title: "Trong 13 tuần qua, mỗi tuần có bao nhiêu bài nêu điểm chưa rõ?",
      hero_13w_tbl_toggle: "Xem số liệu từng tuần",
      th_policy_n: "Bài về chính sách",
      th_labeled_u_n: "Trong đó, bài nêu điểm chưa rõ",
      th_labeled_u_short: "Bài nêu điểm chưa rõ",
      th_open_q_col: "Câu hỏi mở",
      mn_eyebrow: "Ghi chú thứ Hai",
      mn_btn_author: "Hồ sơ Huỳnh Tấn Tới",
      mn_btn_archive: "Xem các bản tin trước",
      chg_lbl_wk_score: "Điểm tuần",
      chg_lbl_u_cnt: "Bài nêu vướng mắc",
      btn_follow_weekly: "Theo dõi bản tin thứ Hai",
      btn_follow_archive: "Xem các kỳ đã đăng",
      btn_copy_feed_url: "Sao chép địa chỉ nhận tin qua RSS/Atom",
      btn_download_ics: "Thêm lịch nhắc (.ics)",
      follow_feed_hint: "Dán liên kết này vào ứng dụng đọc tin để nhận bản mới.",
      follow_ics_note: "Lịch nhắc đọc một lần lúc 09:00 sáng thứ Hai tới (giờ Việt Nam). Đây là lịch nhắc đọc, không cam kết giờ dữ liệu sẵn sàng.",
      aside_eyebrow: "Theo dõi văn bản pháp luật",
      aside_open_heading: "7 trong 19 câu hỏi còn cần làm rõ",
      aside_open_p2: "Tuần nào ít tin trên báo không có nghĩa là vấn đề pháp lý đó đã được giải quyết.",
      aside_open_link: "Xem 19 câu hỏi pháp lý",
      rep_eyebrow: "Bản tin tự động",
      rep_title: "Bản tin tuần và tóm tắt chính sách",
      rep_btn_permalink: "Mở trang bản tin tuần này",
      rep_btn_pb01: "Tóm tắt chính sách số 01 (PDF)",
      rep_btn_pb01_erratum: "Đính chính bản tiếng Anh (trang 2) · Q16 → Q12",
      rep_btn_html: "Xem bản đầy đủ (HTML)",
      rep_btn_pdf: "Tải bản PDF",
      rep_disclosure_static: "Bản tin được tạo tự động từ số liệu hằng tuần. Nhận định của tác giả được đăng riêng trong mục Ghi chú thứ Hai.",
      rep_outlets_toggle: "Xem số bài của từng báo",
      rep_th_outlet: "Báo",
      rep_th_raw: "Số đường dẫn trong sơ đồ trang",
      rep_th_dara: "Bài về chính sách",
      rep_th_daru: "Bài nêu điểm chưa rõ",
      share_bar_lbl: "Chia sẻ bản tin tuần này",
      share_utm_lbl: "Gắn nguồn chia sẻ (không bắt buộc)",
      utm_none: "Liên kết gốc",
      btn_copy_period_url: "Sao chép liên kết",
      btn_copy_share_draft: "Sao chép lời chia sẻ",
      copy_fail_msg: "Chưa sao chép được. Bạn có thể chọn và sao chép nội dung bên dưới.",
      primer_title: "Đưa tin nhiều hơn có đồng nghĩa với nhiều vướng mắc hơn?",
      primer_story_p1: "Giả sử một tờ báo đăng tin về quy định cấp phép mới. Hôm sau, báo đăng thêm một bài hỏi doanh nghiệp phải nộp giấy tờ gì khi chưa có hướng dẫn cụ thể.",
      primer_story_p2: "Cả hai bài đều nói về chính sách tài sản số. Bài thứ hai còn nêu một điểm chưa rõ trong cách áp dụng quy định. Đó là điều mô hình tìm khi phân loại bài cho VN-DARU.",
      primer_story_p3: "VN-DARA cho biết báo chí đưa tin về chính sách nhiều đến đâu. VN-DARU giúp theo dõi mức độ báo chí nhắc đến những điểm còn chưa rõ trong chính sách ấy.",
      primer_tbl_th_wk: "Tuần",
      primer_tbl_r1_wk: "3–9/3/2025",
      primer_tbl_r2_wk: "8–14/9/2025",
      primer_quote_note: "Tuần tháng 9 có gần gấp đôi số bài về chính sách so với tuần tháng 3. Dù vậy, số bài nêu điểm chưa rõ chưa bằng một nửa.",
      primer_model_count_note: "Số bài do mô hình phân loại.",
      primer_scale_note: "Bảng trên dùng số bài, còn biểu đồ dùng điểm. Mỗi chỉ số có mốc 100 riêng (mức trung bình của 308 tuần gốc). Chỉ số ở mức 150 nghĩa là tỷ lệ bài của nhóm đó cao hơn 50% so với mức gốc của chính nó — không phải 150 bài, không phải 150% rủi ro và không so sánh trực tiếp hai điểm để suy ra tỷ trọng bài.",
      primer_chart_h: "VN-DARU và VN-DARA theo tháng",
      primer_chart_note: "Di chuột hoặc chạm để xem từng tháng · Mức gốc = 100",
      primer_leg_u: "VN-DARU theo tháng",
      primer_leg_a: "VN-DARA theo tháng",
      primer_leg_m: "Mức gốc = 100 · * tháng có số liệu tạm tính",
      monthly_tbl_toggle: "Xem số liệu 12 tháng gần nhất",
      th_month_ym: "Tháng",
      led_sec_title: "Các câu hỏi pháp lý đang theo dõi",
      led_sec_sub: "Hai tác giả đối chiếu từng câu hỏi với 16 văn bản pháp luật của Việt Nam. Văn bản mới phát hiện sau lần rà soát được ghi kèm ngày cập nhật và chờ hai tác giả xác nhận.",
      led_date_legal_badge: "Lần rà soát gần nhất · 29/11/2026",
      led_date_news_badge: "Tuần báo chí mới nhất · 7–13/12/2026",
      led_date_note: "Trạng thái câu hỏi chỉ thay đổi khi có văn bản pháp luật mới được rà soát, không đổi tự động theo tin tức hằng tuần.",
      lf_all: "Tất cả (19)",
      lf_open: "Cần làm rõ (7)",
      lf_res: "Đã có quy định (12)",
      pil_lic: "Cấp phép và thí điểm",
      pil_tax: "Thuế và kế toán",
      pil_aml: "Phòng, chống rửa tiền và FATF",
      pil_aml_short: "Phòng, chống rửa tiền",
      pil_prop: "Tài sản và thanh toán",
      l19_th_id: "Mã",
      l19_th_q: "Câu hỏi và đối tượng liên quan",
      l19_th_pil: "Nhóm chủ đề",
      l19_th_open: "Ngày bắt đầu theo dõi",
      l19_th_res: "Căn cứ và phạm vi áp dụng",
      l19_th_st: "Trạng thái",
      chart_title: "Biểu đồ chỉ số theo tuần",
      chart_sub: "Di chuột hoặc chạm vào biểu đồ để xem điểm của từng tuần, số bài và khoảng hậu nghiệm 95%. Các đường dọc đánh dấu ngày ban hành hoặc thông qua văn bản.",
      rng_pilot: "Từ năm 2025",
      rng_custom: "Khoảng đang chọn",
      rng_all: "Toàn bộ 310 tuần",
      btn_export_png: "Tải ảnh biểu đồ (PNG)",
      tab_head: "VN-DARU và khoảng 95%",
      tab_cmp: "So với VN-DARA và GDELT",
      tab_sub: "Theo nhóm chủ đề",
      tab_open_q: "Số câu hỏi pháp lý còn mở",
      tab_spill: "Kết quả mô hình hồi quy",
      lbl_ma13: "Hiện đường trung bình 13 tuần",
      eq_table_toggle: "Xem bảng số liệu theo quý",
      th_q: "Quý",
      th_lic: "Cấp phép (đã lọc)",
      th_tax: "Thuế và kế toán",
      quarterly_footnotes: "<strong>Chú thích:</strong> <em>Cấp phép (đã lọc)</em> đã loại các bài nhắc tên 85 doanh nghiệp trong mẫu nghiên cứu. <em>Thuế và kế toán</em> có số bài theo tuần ít nên xem theo tháng hoặc quý sẽ ổn định hơn. Dấu <code>*</code> ở <code>2026Q4*</code> chỉ đánh dấu quý có chứa các tuần mang cờ số liệu tạm tính.",
      fold_dashboard: "Mở bộ lọc số bài theo năm, báo và chủ đề",
      fold_verifier: "Mở phần tra cứu số liệu theo thời gian",
      dash_badge: "Bộ lọc dữ liệu",
      pbi_title: "Lọc số bài theo năm, giai đoạn, tờ báo và nhóm chủ đề",
      pbi_reset: "Xóa bộ lọc",
      pbi_sl_yr: "Năm",
      pbi_sl_gran: "Xem theo",
      pbi_gr_q: "Theo quý",
      pbi_gr_w: "Theo tuần",
      pbi_sl_reg: "Giai đoạn",
      pbi_v1_sub: "Chọn một cột để lọc bảng 10 báo theo kỳ đó.",
      pbi_v2_title: "Số bài theo từng báo",
      pbi_v2_sub: "Chọn tên một báo để xem riêng số liệu của báo đó.",
      pbi_v3_title: "Tỷ trọng giữa bốn nhóm chủ đề",
      pbi_v3_sub: "Chọn một nhóm để lọc danh sách câu hỏi pháp lý bên cạnh.",
      pbi_v4_title: "Danh sách chi tiết",
      pbi_v4_sub: "Chọn một dòng để xem câu hỏi pháp lý hoặc các bài báo gần đây.",
      pbi_mt_led: "19 câu hỏi pháp lý",
      pbi_mt_news: "Bài báo gần đây",
      ver_title: "Tra cứu số liệu theo thời gian",
      ver_sub: "Chọn ngày đầu và ngày cuối để xem điểm chỉ số, số bài và kết quả theo từng báo. Nếu chọn một ngày giữa tuần, bạn sẽ thấy số liệu của cả tuần đó, từ thứ Hai đến Chủ nhật.",
      ver_btn_static_page: "Đối chiếu số liệu với tệp gốc",
      ver_lbl_start_date: "Từ ngày",
      ver_lbl_start_week: "Tuần bắt đầu (thứ Hai)",
      ver_lbl_end_date: "Đến ngày",
      ver_lbl_end_week: "Tuần kết thúc (Chủ nhật)",
      ver_preset_lbl: "Chọn nhanh",
      ver_p_308: "Bản nghiên cứu v2.3.5 · 308 tuần",
      ver_p_all: "Tất cả các tuần",
      ver_p_pre: "Trước mốc 15/7/2024",
      ver_p_post: "Từ 15/7/2024 đến 29/11/2026",
      ver_p_law71: "Từ tuần 9/6/2025 đến nay",
      ver_p_13w: "13 tuần gần nhất",
      ver_p_4w: "4 tuần gần nhất",
      ver_btn_zoom: "Xem giai đoạn này trên biểu đồ",
      ver_btn_copy: "Sao chép kết quả",
      ver_btn_csv: "Tải dữ liệu giai đoạn này (CSV)",
      ver_tbl_series_title: "Thống kê các chỉ số trong khoảng thời gian đã chọn",
      ver_tbl_outlets_title: "Số bài của từng báo trong khoảng thời gian đã chọn",
      ver_th_ser: "Chỉ số",
      ver_th_n: "Số tuần có dữ liệu",
      ver_th_mean: "Trung bình",
      ver_th_sd: "Độ lệch chuẩn",
      ver_th_med: "Trung vị",
      ver_th_pos: "Số tuần lớn hơn 0",
      ver_th_share: "Tỷ trọng bài nêu điểm chưa rõ",
      ver_weekly_toggle: "Xem điểm của từng tuần trong khoảng đã chọn",
      ver_th_wk_mon: "Tuần (thứ Hai – Chủ nhật)",
      ver_th_jeff: "Khoảng hậu nghiệm 95%",
      meth_title: "Phương pháp tính chỉ số và giới hạn sử dụng",
      meth_sub: "Trước khi dùng số liệu cho nghiên cứu hoặc trích dẫn, hãy xem chỉ số đo điều gì, mô hình có thể sai ở đâu và vì sao nhiều tuần có điểm bằng 0.",
      meth_btn_static_page: "Đọc trang phương pháp",
      vsep_web_lbl: "Giao diện",
      vsep_data_lbl: "Bản dữ liệu cố định",
      vsep_legal_lbl: "Lần rà soát văn bản gần nhất",
      m_b1_h: "Cách tính VN-DARU, VN-DARA và khoảng hậu nghiệm 95%",
      m_b1_p: "<strong>VN-DARU</strong> phản ánh tỷ lệ bài báo có nêu điểm chưa rõ trong quy định về tài sản số trên 10 báo trong nước, sau khi điều chỉnh theo lượng tin trung vị 13 tuần. Mức trung bình của 308 tuần gốc được đặt bằng 100. <strong>VN-DARA</strong> phản ánh tỷ lệ bài báo bàn về chính sách tài sản số. Đi kèm mỗi điểm là <strong>khoảng hậu nghiệm 95%</strong> tính theo phương pháp Jeffreys cho dữ liệu đếm.",
      m_b2_h: "Mô hình có thể nhầm ở đâu?",
      m_b2_p: "Hằng tuần, hệ thống dùng mô hình hồi quy logistic chạy cục bộ để phân loại bài viết. Hai tác giả đã rà soát mẫu 150 bài với sự hỗ trợ của AI. Trong số bài mô hình xếp vào nhóm nêu điểm chưa rõ, khoảng <strong>55,5%</strong> được tác giả xác nhận đúng. Trong số bài tác giả xác định có nêu điểm chưa rõ, mô hình tìm được khoảng <strong>21,3%</strong> (khoảng hậu nghiệm 95% từ 9,3% đến 42,7%). Vì vậy, tuần có điểm 0 vẫn có thể có bài mà mô hình bỏ sót.",
      m_b3_h: "Vì sao nên xem theo 13 tuần và kết quả so sánh nguồn khác",
      m_b3_p: "Trong 308 tuần gốc, có 152 tuần mô hình không ghi nhận bài nào nêu điểm chưa rõ. Chỉ một bài cũng có thể làm điểm tuần thay đổi đáng kể; hãy xem trung bình 13 tuần để theo dõi diễn biến dài hơn. Nhóm tác giả cũng so sánh với 47 nguồn báo chí khác trong GDELT (tương quan theo tháng <code>r = 0,885</code>, theo tuần <code>r = 0,702</code> trên 301 tuần). Cả hai nhóm nguồn dùng cùng mô hình phân loại, nên phép so sánh này chủ yếu giúp xem kết quả có đổi khi thay nguồn báo hay không.",
      m_b4_h: "Nên dùng bản dữ liệu nào?",
      m_b4_p: "Nếu muốn kiểm tra lại kết quả nghiên cứu, hãy tải bản <strong>v2.3.5</strong> trên Zenodo. Bản này gồm <strong>308 tuần</strong> từ 4/1/2021 đến 29/11/2026 và được giữ nguyên như khi công bố. Nếu muốn xem các tuần sau đó, hãy tải tệp cập nhật.",
      rev_log_toggle: "Xem lịch sử cập nhật và mã kiểm tra tệp",
      rl_th_cyc: "Kỳ cập nhật thứ Hai",
      rl_th_dt: "Ngày tạo tệp",
      rl_th_ver: "Phiên bản gốc",
      rl_th_frz: "Số tuần bản v2.3.5",
      rl_th_prv: "Số tuần tạm tính",
      rl_th_app: "Số tuần bổ sung",
      rl_th_rng: "Tuần mới nhất đã tính đủ",
      rl_th_sha: "Mã SHA-256 của tệp chỉ số tuần",
      dl_title: "Tải dữ liệu và cách trích dẫn",
      dl_sub: "Các tệp CSV dùng bảng mã UTF-8. Mỗi tệp đều có mã kiểm tra để đối chiếu khi tải về.",
      dl_btn_catalog_page: "Xem toàn bộ danh mục tệp",
      btn_full_dict: "Giải thích các cột dữ liệu",
      dl_hash_toggle: "Kiểm tra tệp tải về",
      dl1_desc: "Gồm 310 tuần từ 4/1/2021 đến 13/12/2026: điểm VN-DARU, khoảng hậu nghiệm 95%, VN-DARA, 4 nhóm chủ đề, chuỗi GDELT và số câu hỏi pháp lý còn mở.",
      dl2_desc: "Số liệu theo tuần của 10 báo trong nước, gồm số đường dẫn trong sơ đồ trang, tổng lượng tin đã điều chỉnh, số bài về chính sách và số bài nêu điểm chưa rõ.",
      dl3_desc: "38.189 đường dẫn bài báo đưa vào phân loại (bản v2.3.5 có 38.089 dòng), kèm kết quả và xác suất của mô hình. Tệp không lưu tiêu đề hay toàn văn bài báo; số dòng của tệp này không phải số bài được tính vào VN-DARU.",
      dl4_led_title: "4. Bảng 19 câu hỏi pháp lý",
      dl4_led_desc: "Gồm bản đang theo dõi theo các lần rà soát văn bản mới và bản cố định công bố ngày 29/11/2026 trong bộ dữ liệu v2.3.5.",
      dl6_title: "5. Dữ liệu 85 doanh nghiệp niêm yết",
      dl6_desc: "Các chỉ tiêu tài chính quý III/2024 tra cứu qua Vietcap IQ-Insight và Simplize ngày 1/12/2026, kèm ghi chú từ công bố của doanh nghiệp. Giấy phép CC BY 4.0 không áp dụng cho số liệu báo cáo tài chính từ bên thứ ba.",
      dl5_title: "6. Bảng so sánh quy định tại ASEAN và EU",
      dl5_desc: "Tổng hợp quy định về vốn, lưu ký, thuế và chế tài tại 6 nước ASEAN và quy định của EU về thị trường tài sản mã hóa (MiCA). Kiểm tra ngày 5/12/2026, đính chính dòng Indonesia theo PMK 50/2025 ngày 11/12/2026.",
      dl_btn_zen308: "Tải bản v2.3.5 trên Zenodo",
      dl_btn_csv: "Tải tệp cập nhật (CSV)",
      dl_btn_panel: "Tải số liệu 10 báo (CSV)",
      dl_btn_man: "Tải danh sách đường dẫn (CSV)",
      dl_btn_led19: "Tải bản đang theo dõi (CSV)",
      dl_btn_led19_frozen: "Tải bản v2.3.5",
      dl_btn_firms: "Tải tệp 85 doanh nghiệp (CSV)",
      dl_btn_asean: "Tải bảng so sánh (CSV)",
      lbl_col_dict: "Xem giải thích cột",
      dict_inline_toggle: "Xem nhanh các cột chính của tệp chỉ số tuần và nguồn dữ liệu bên thứ ba",
      dict_th_col: "Cột",
      dict_th_unit: "Đơn vị",
      dict_th_def: "Ý nghĩa và cách tính",
      dict_th_miss: "Khi thiếu dữ liệu",
      dict_r1_d: "Ngày thứ Hai đầu tuần. Ví dụ, <code>2026-11-23</code> là tuần từ 23 đến 29/11/2026.",
      dict_r2_d: "Chuỗi chính của bản nghiên cứu cố định, tính từ tỷ lệ bài nêu điểm chưa rõ trên tổng lượng tin đã điều chỉnh (trung vị 13 tuần hai phía). Trung bình của 308 tuần gốc bằng 100.",
      dict_r3_d: "Cận dưới và cận trên của khoảng hậu nghiệm 95% theo phương pháp Jeffreys cho từng tuần.",
      dict_r4_d: "Chuỗi tính bằng mẫu số trung vị 13 tuần tính lùi về trước, dùng cho các tuần cập nhật sáng thứ Hai.",
      dict_r5_d: "Chỉ số phản ánh mức độ báo chí đưa tin về chính sách tài sản số trong nước. Mức gốc bằng 100.",
      dict_r6_d: "Số bài sau khi loại trùng trên 10 báo trong nước, gồm bài nêu điểm chưa rõ và bài về chính sách.",
      dict_r7_d: "Chỉ số của nhóm chủ đề cấp phép và thí điểm sau khi loại các bài có nhắc tên 85 doanh nghiệp trong mẫu.",
      dict_r8_d: "Chuỗi so sánh từ 47 nguồn báo chí Việt Nam trong GDELT ngoài 10 báo chính, phân loại bằng cùng mô hình.",
      dict_r9_d: "Số câu hỏi pháp lý còn mở theo lần rà soát văn bản gần nhất đã được xác nhận.",
      dict_r10_d: "Chuỗi thử nghiệm có điều chỉnh sai số đo lường. Kết quả nhạy với giả định nên không dùng làm chuỗi chính.",
      dict_m_none: "Không có",
      dict_m_prov: "Để trống ở các tuần bổ sung sau bản cố định",
      dict_m_gdelt: "Để trống ở 7 tuần không có dữ liệu GDELT",
      dict_u_cnt: "Số bài",
      dict_u_aux: "Chỉ số thử nghiệm",
      third_party_note: "Nguồn bên thứ ba và phạm vi giấy phép: Dữ liệu GDELT lấy từ <em>GDELT Project</em> (Leetaru &amp; Schrodt, 2013; truy vấn bảng BigQuery <code>gdelt-bq.gdeltv2.gkg_partitioned</code> từ 4/1/2021 đến 29/11/2026, lần cuối ngày 2/12/2026). Số liệu tài chính quý III/2024 của 85 doanh nghiệp lấy từ báo cáo công bố công khai qua <em>Vietcap IQ-Insight</em> và <em>Simplize</em> ngày 1/12/2026; giấy phép CC BY 4.0 không áp dụng cho dữ liệu từ bên thứ ba. Dự án không lưu hay phát hành lại tiêu đề và toàn văn bài báo.",
      btn_copy: "Sao chép mẫu trích dẫn",
      btn_dl_bib: "Tải BibTeX (.bib)",
      btn_dl_ris: "Tải trích dẫn (.ris)",
      btn_dl_cff: "Tải tệp CITATION.cff",
      cite_tab_press: "Cách ghi nguồn ngắn",
      badge_ongoing_1: "Nghiên cứu mở rộng",
      ext_sec_title: "Vốn của doanh nghiệp niêm yết và quy định về tài sản số tại ASEAN và EU",
      ext_sec_sub: "Trong 85 doanh nghiệp được khảo sát, có 67 doanh nghiệp thuộc các ngành ngân hàng, chứng khoán và công nghệ. 18 doanh nghiệp ngoài ngành tài chính được dùng làm nhóm đối chứng.",
      ext_btn_page: "Đọc kết quả nghiên cứu",
      ext_toggle_lbl: "Xem bảng và bộ lọc ngay tại đây",
      sim_title: "Vốn điều lệ của 85 doanh nghiệp niêm yết · Quý III/2024",
      sim_sub: "Bảng dưới đây so sánh vốn điều lệ của công ty mẹ trên báo cáo tài chính quý III/2024 với mức vốn tối thiểu đặt ra cho đơn vị vận hành sàn. Theo Điều 8 Nghị quyết 05/2025/NQ-CP, đơn vị tham gia thí điểm phải lập pháp nhân riêng và đáp ứng cơ cấu cổ đông tổ chức, nên bảng này không đánh giá doanh nghiệp nào đủ điều kiện cấp phép. Ở mẫu 67 doanh nghiệp thuộc ba ngành ngân hàng, chứng khoán và công nghệ, có 24 trong 67 doanh nghiệp (35,8%) đạt đồng thời vốn điều lệ từ 10.000 tỷ đồng và lợi nhuận sau thuế 4 quý dương, trong đó có 3 trong 28 công ty chứng khoán (10,7%).",
      btn_dl_85firms: "Tải tệp 85 doanh nghiệp (CSV)",
      firm_disclaimer_box: "Các tác giả trình bày quan điểm cá nhân, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM. Bảng số liệu dưới đây phục vụ nghiên cứu, không phải tư vấn pháp lý, tư vấn đầu tư hay khuyến nghị mua bán cổ phiếu.",
      sec_all: "Tất cả (85)",
      sec_bank: "Ngân hàng (27)",
      sec_brok: "Chứng khoán (28)",
      sec_tech: "Công nghệ (12)",
      sec_ctrl: "Nhóm đối chứng (18)",
      sim_search_ph: "Tìm mã cổ phiếu hoặc tên doanh nghiệp, ví dụ SSI, TCB, VPB…",
      f_th_ticker: "Mã cổ phiếu và sàn",
      f_th_sector: "Ngành",
      f_th_pub: "Ngày công bố quý III/2024",
      f_th_eq: "Vốn chủ sở hữu (tỷ đồng)",
      f_th_ch: "Vốn điều lệ (tỷ đồng)",
      f_th_prof: "Lợi nhuận sau thuế 4 quý (tỷ đồng)",
      f_th_note: "Thông tin công bố đến ngày 29/11/2026",
      f_th_pass: "Kết quả so sánh",
      firm_source_foot: "Số liệu lấy từ báo cáo tài chính quý III/2024 của doanh nghiệp theo chuẩn mực kế toán Việt Nam, tra cứu qua Vietcap IQ-Insight và Simplize ngày 1/12/2026. Giấy phép CC BY 4.0 của dự án không áp dụng cho các số liệu này.",
      badge_ongoing_2: "Bảng tổng hợp quy định",
      asean_sec_title: "So sánh quy định tại 6 nước ASEAN và EU",
      asean_sec_sub: "Bảng so sánh quy định tại Việt Nam, 5 nước ASEAN khác và quy định của EU về thị trường tài sản mã hóa (MiCA), do Huỳnh Tấn Tới và Trần Thị Mỹ Hướng tổng hợp từ văn bản pháp luật (kiểm tra ngày 5/12/2026; đính chính ngày 11/12/2026 ở dòng Indonesia theo PMK 50/2025, hiệu lực 1/8/2025). Chọn một dòng để xem điều khoản và ngày kiểm tra. Travel Rule là yêu cầu về thông tin người chuyển và người nhận đi kèm giao dịch. Với 5 nước ASEAN ngoài Việt Nam, dự án mới tổng hợp văn bản và vụ việc công khai, chưa tính chỉ số báo chí.",
      btn_dl_asean_mat: "Tải bảng 7 khu vực (CSV)",
      btn_dl_asean_led: "Tải bảng 36 mục chi tiết (CSV)",
      atab_comp: "Vốn, lưu ký, thuế và chế tài",
      atab_enf: "11 văn bản và vụ việc công khai",
      atab_nodes: "Phạm vi dữ liệu từng nước",
      ac_th_jur: "Quốc gia hoặc khu vực và cơ quan quản lý",
      ac_th_cap: "Vốn tối thiểu và tỷ lệ sở hữu",
      ac_th_cust: "Tách riêng tài sản của khách hàng",
      ac_th_tax: "Thuế, thông tin giao dịch và chế tài",
      ac_th_src: "Căn cứ pháp lý",
      ac_th_chk: "Tình trạng kiểm tra",
      ef_th_dt: "Ngày ban hành",
      ef_th_cty: "Quốc gia và mã hồ sơ",
      ef_th_cat: "Hình thức",
      ef_th_sum: "Nội dung chính",
      ef_th_lnk: "Nguồn và ngày kiểm tra",
      th_country: "Quốc gia hoặc khu vực",
      th_regime: "Văn bản chính",
      th_status: "Loại dữ liệu và cách cập nhật",
      ft_lnk_bulletins: "Bản tin theo tuần",
      ft_lnk_toi: "Huỳnh Tấn Tới",
      ft_lnk_authors: "Nhóm tác giả",
      ft_lnk_method: "Phương pháp",
      ft_lnk_verify: "Đối chiếu số liệu",
      ft_lnk_data: "Tải dữ liệu và trích dẫn",
      ft_lnk_ext: "Nghiên cứu mở rộng",
      ft_authors_names: "Huỳnh Tấn Tới và Trần Thị Mỹ Hướng",
      footer_disclaimer: "Các tác giả trình bày quan điểm cá nhân. Nội dung trên trang không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM và không thay thế tư vấn pháp lý hoặc đầu tư.",
      footer_lic: "Nhóm tác giả công bố bộ chỉ số chính và bảng câu hỏi pháp lý theo giấy phép CC BY 4.0. Khi sử dụng lại, vui lòng ghi nguồn.",
      footer_contact_lbl: "Liên hệ",
    },
    en: {
      brand_open_tag: "OPEN DATA",
      nav_menu_btn: "Menu",
      nav_notes: "Monday Notes",
      nav_primer: "How to read",
      nav_method: "Methodology",
      nav_chart: "Charts",
      nav_verify: "Verifier",
      nav_data: "Downloads",
      nav_cite: "How to cite",
      nav_ledger: "Legal questions",
      nav_ongoing: "Extended research",
      nav_report: "Weekly bulletin",
      nav_author_profile: "Huynh Tan Toi",
      site_title: "Digital-Asset Regulatory Uncertainty Index for Vietnam — VN-DARU",
      site_sub: "Expected update: Monday mornings",
      hero_h1: "Digital-Asset Regulatory Uncertainty Index for Vietnam",
      hero_desc: "VN-DARU tracks how domestic newspapers cover unresolved points in Vietnam's digital-asset regulations. The index is computed from news and articles across 10 national newspapers.",
      auth_coauthors_prefix: "Dataset co-authors",
      author_1_display: "Huynh Tan Toi",
      auth_and: "and",
      author_2_display: "Tran Thi My Huong",
      corr_badge: "Corresponding author",
      doi_rel_lbl: "Fixed research release v2.3.5",
      doi_con_lbl: "Concept DOI (all versions)",
      doi_cov_lbl: "310 ISO weeks, from 2021-01-04 to 2026-12-13",
      hero_legal_rev_lbl: "Legal review",
      hero_sched_strip: "Week 2026-12-07 to 2026-12-13 · Cycle 2026-12-14 · Includes provisional data",
      hero_pts_unit: "points",
      hero_two_ways_toggle: "Why are there two calculation methods?",
      hero_two_ways_explain: "The 13-week average sums each week's score and divides by 13 (equal weight per week). The pooled score sums article counts over all 13 weeks against the 13-week stabilized newspaper denominator.",
      hero_two_ways_link: "Read details",
      hero_limits_link: "View index limitations",
      btn_dl_v235: "Download v2.3.5 release · 308 weeks",
      btn_dl_live_csv: "Download updated data (CSV)",
      btn_open_period_page: "Read weekly bulletin",
      btn_hero_primer: "How to read the index",
      btn_jump_cite: "How to cite",
      btn_open_dict: "View column definitions",
      btn_dl_brief: "Read Policy Brief No. 01 (PDF)",
      cite_title_inline: "How to cite dataset v2.3.5 (Zenodo · DOI: 10.5281/zenodo.24855725 · CC BY 4.0)",
      btn_repo: "View source code on GitHub",
      auth_heading: "Authors",
      kpi1_lbl: "13-week average VN-DARU",
      kpi2_lbl: "Highest reading since 2021",
      kpi3_lbl: "Open legal questions",
      hero_13w_chart_title: "How many articles mentioned unresolved points each week over the past 13 weeks?",
      hero_13w_tbl_toggle: "View weekly counts",
      th_policy_n: "Policy articles",
      th_labeled_u_n: "Of which, mentioning unresolved points",
      th_labeled_u_short: "Uncertainty articles",
      th_open_q_col: "Open Qs",
      mn_eyebrow: "Monday Notes",
      mn_btn_author: "Huynh Tan Toi profile",
      mn_btn_archive: "Browse past bulletins",
      chg_lbl_wk_score: "Weekly score",
      chg_lbl_u_cnt: "Obstacle articles",
      btn_follow_weekly: "Follow Monday bulletins",
      btn_follow_archive: "Browse past bulletins",
      btn_copy_feed_url: "Copy RSS/Atom feed URL",
      btn_download_ics: "Add reading reminder (.ics)",
      follow_feed_hint: "Paste this link into any feed reader to receive new bulletins.",
      follow_ics_note: "One-time reading reminder for 09:00 next Monday (ICT). This is a reading reminder and does not guarantee data readiness time.",
      aside_eyebrow: "Statutory review tracker",
      aside_open_heading: "7 of 19 legal questions remain open",
      aside_open_p2: "Low newspaper volume in a single week does not imply that an underlying legal question has been resolved.",
      aside_open_link: "View all 19 legal questions",
      rep_eyebrow: "Automated bulletin",
      rep_title: "Weekly data bulletin and policy brief",
      rep_btn_permalink: "Open this week's bulletin page",
      rep_btn_pb01: "Policy Brief No. 01 (PDF, EN)",
      rep_btn_pb01_erratum: "Erratum (EN PDF p.2): Q16 → Q12",
      rep_btn_html: "Full English HTML",
      rep_btn_pdf: "Download PDF (EN)",
      rep_disclosure_static: "This bulletin is generated automatically from weekly data. Signed author commentary is published separately in Monday Notes.",
      rep_outlets_toggle: "View counts by newspaper",
      rep_th_outlet: "Newspaper",
      rep_th_raw: "Sitemap URLs",
      rep_th_dara: "Policy articles",
      rep_th_daru: "Uncertainty articles",
      share_bar_lbl: "Share this week's bulletin",
      share_utm_lbl: "Optional share tag",
      utm_none: "Direct link",
      btn_copy_period_url: "Copy link",
      btn_copy_share_draft: "Copy share text",
      copy_fail_msg: "Automatic copy failed. Select and copy the text below.",
      primer_title: "Does more policy coverage mean more regulatory uncertainty?",
      primer_story_p1: "Suppose a newspaper reports a new licensing regulation. The next day, it publishes a follow-up asking what documents firms must file while detailed guidelines remain pending.",
      primer_story_p2: "Both articles cover digital-asset policy. The second article also highlights an unresolved point in applying the rule — which is what the classifier looks for when scoring VN-DARU.",
      primer_story_p3: "VN-DARA measures how much the press covers digital-asset policy overall. VN-DARU tracks how often that coverage mentions points that remain unclear.",
      primer_tbl_th_wk: "Week",
      primer_tbl_r1_wk: "3–9 Mar 2025",
      primer_tbl_r2_wk: "8–14 Sep 2025",
      primer_quote_note: "The September week had nearly twice as many policy articles as the March week, yet fewer than half as many articles mentioning unresolved points.",
      primer_model_count_note: "Article counts classified by the model.",
      primer_scale_note: "The table shows article counts while the chart plots index points. Each index has its own 100-point baseline (mean across 308 baseline weeks). A score of 150 means that group's coverage rate is 50% above its own baseline — not 150 articles, not 150% risk, and the two index levels cannot be divided directly to infer article shares.",
      primer_chart_h: "Monthly VN-DARU and VN-DARA",
      primer_chart_note: "Hover or tap to inspect each month · Baseline = 100",
      primer_leg_u: "Monthly VN-DARU",
      primer_leg_a: "Monthly VN-DARA",
      primer_leg_m: "Baseline = 100 · * month includes provisional data",
      monthly_tbl_toggle: "View trailing 12 months",
      th_month_ym: "Month",
      led_sec_title: "Tracked legal questions",
      led_sec_sub: "The co-authors review each question against 16 Vietnamese statutory instruments. Instruments found after that review are shown with their update date and await co-author confirmation.",
      led_date_legal_badge: "Latest legal review · 2026-11-29",
      led_date_news_badge: "Latest news week · 2026-12-07 to 2026-12-13",
      led_date_note: "Question status changes only when newly enacted statutory texts are reviewed, never automatically from weekly news.",
      lf_all: "All (19)",
      lf_open: "Open (7)",
      lf_res: "Codified (12)",
      pil_lic: "Licensing / Sandbox",
      pil_tax: "Tax & Accounting",
      pil_aml: "AML / FATF",
      pil_aml_short: "AML / FATF",
      pil_prop: "Property & Payment",
      l19_th_id: "Code",
      l19_th_q: "Question & affected actor",
      l19_th_pil: "Topic pillar",
      l19_th_open: "Tracked since",
      l19_th_res: "Statutory basis & scope",
      l19_th_st: "Status",
      chart_title: "Weekly index time series",
      chart_sub: "Hover or tap on the chart to inspect weekly scores, article counts, and 95% posterior intervals. Vertical lines mark statutory signing or passage dates.",
      rng_pilot: "From 2025",
      rng_custom: "Selected range",
      rng_all: "All 310 weeks",
      btn_export_png: "Download chart (PNG)",
      tab_head: "VN-DARU & 95% interval",
      tab_cmp: "Compare with VN-DARA & GDELT",
      tab_sub: "By topic group",
      tab_open_q: "Open legal questions",
      tab_spill: "Regression estimates",
      lbl_ma13: "Show 13-week moving average",
      eq_table_toggle: "View quarterly data table",
      th_q: "Quarter",
      th_lic: "Licensing (filtered)",
      th_tax: "Tax & accounting",
      quarterly_footnotes: "<strong>Notes:</strong> <em>Licensing (filtered)</em> excludes articles naming any of the 85 sample firms. <em>Tax &amp; accounting</em> has sparse weekly counts and is more stable at monthly or quarterly frequency. The asterisk on <code>2026Q4*</code> indicates that the quarter contains provisional weeks.",
      fold_dashboard: "Open article-count filters by year, outlet and topic",
      fold_verifier: "Open the date-range lookup",
      dash_badge: "Data filter",
      pbi_title: "Filter article counts by year, period, newspaper, and topic group",
      pbi_reset: "Clear filters",
      pbi_sl_yr: "Year",
      pbi_sl_gran: "View by",
      pbi_gr_q: "Quarter",
      pbi_gr_w: "Week",
      pbi_sl_reg: "Period",
      pbi_v1_sub: "Select a bar to filter the 10-newspaper breakdown to that period.",
      pbi_v2_title: "Articles by newspaper",
      pbi_v2_sub: "Select a newspaper to isolate its time series.",
      pbi_v3_title: "Relative share across four topic groups",
      pbi_v3_sub: "Select a group to filter the legal questions list on the right.",
      pbi_v4_title: "Detailed list",
      pbi_v4_sub: "Select any row to inspect a legal question or recent articles.",
      pbi_mt_led: "19 legal questions",
      pbi_mt_news: "Recent articles",
      ver_title: "Query data by date range",
      ver_sub: "Choose a start date and end date to inspect index scores, article counts, and per-newspaper totals. Mid-week dates map to their full Monday–Sunday week.",
      ver_btn_static_page: "Compare with source CSV benchmarks",
      ver_lbl_start_date: "From date",
      ver_lbl_start_week: "Start week (Monday)",
      ver_lbl_end_date: "To date",
      ver_lbl_end_week: "End week (Sunday)",
      ver_preset_lbl: "Quick presets",
      ver_p_308: "v2.3.5 release · 308 weeks",
      ver_p_all: "All weeks",
      ver_p_pre: "Before 2024-07-15",
      ver_p_post: "2024-07-15 to 2026-11-29",
      ver_p_law71: "From 2025-06-09 to present",
      ver_p_13w: "Trailing 13 weeks",
      ver_p_4w: "Trailing 4 weeks",
      ver_btn_zoom: "Show this range on chart",
      ver_btn_copy: "Copy results",
      ver_btn_csv: "Download range data (CSV)",
      ver_tbl_series_title: "Descriptive statistics across index series in selected range",
      ver_tbl_outlets_title: "Article counts by newspaper in selected range",
      ver_th_ser: "Series",
      ver_th_n: "Weeks with data",
      ver_th_mean: "Mean",
      ver_th_sd: "Std. Dev.",
      ver_th_med: "Median",
      ver_th_pos: "Weeks > 0",
      ver_th_share: "Share of uncertainty articles",
      ver_weekly_toggle: "View week-by-week scores in selected range",
      ver_th_wk_mon: "Week (Mon – Sun)",
      ver_th_jeff: "95% posterior interval",
      meth_title: "Methodology and limitations",
      meth_sub: "Before citing or modeling the series, review what the index measures, where the classifier can err, and why many single weeks equal zero.",
      meth_btn_static_page: "Read methodology page",
      vsep_web_lbl: "Interface",
      vsep_data_lbl: "Fixed dataset",
      vsep_legal_lbl: "Latest legal review",
      m_b1_h: "How VN-DARU, VN-DARA, and 95% posterior intervals are computed",
      m_b1_p: "<strong>VN-DARU</strong> measures the rate of articles mentioning unresolved points in digital-asset regulations across 10 domestic newspapers over a 13-week rolling median denominator, scaled so the 308-week baseline mean equals 100. <strong>VN-DARA</strong> measures overall domestic policy coverage. Each reading is paired with a <strong>95% Jeffreys posterior interval</strong> for count data.",
      m_b2_h: "Where can the model err?",
      m_b2_p: "Weekly updates run a local probability-calibrated logistic regression. Both co-authors reviewed an AI-assisted sample of 150 articles: estimated precision among articles classified as mentioning unresolved points is <strong>55.5%</strong>, and estimated recall is <strong>21.3%</strong> (95% posterior interval 9.3% to 42.7%). A zero-score week can still contain missed articles.",
      m_b3_h: "Why use 13-week averages and cross-source checks",
      m_b3_p: "Across 308 baseline weeks, 152 weeks have zero classified uncertainty articles, so a single story can shift a weekly score substantially; 13-week averages better capture multi-week movement. Comparing against 47 additional Vietnamese news domains in GDELT yields <code>r = 0.885</code> monthly (<code>r = 0.702</code> across 301 weeks) using the same classifier, testing sensitivity to news-source selection.",
      m_b4_h: "Which dataset version should you download?",
      m_b4_p: "To replicate research findings, download the immutable <strong>v2.3.5</strong> archive on Zenodo (<strong>308 weeks</strong> from 2021-01-04 to 2026-11-29). To inspect subsequent weeks, download the rolling updated CSV.",
      rev_log_toggle: "View update history and file checksums",
      rl_th_cyc: "Monday update cycle",
      rl_th_dt: "File build date",
      rl_th_ver: "Base version",
      rl_th_frz: "v2.3.5 weeks",
      rl_th_prv: "Provisional weeks",
      rl_th_app: "Appended weeks",
      rl_th_rng: "Latest complete week",
      rl_th_sha: "Weekly CSV SHA-256",
      dl_title: "Downloads and citation",
      dl_sub: "UTF-8 CSV files with SHA-256 verification digests.",
      dl_btn_catalog_page: "View full file catalog",
      btn_full_dict: "Column definitions",
      dl_hash_toggle: "Verify downloaded file",
      dl1_desc: "310 weeks from 2021-01-04 to 2026-12-13: VN-DARU scores, 95% posterior intervals, VN-DARA, 4 topic groups, GDELT series, and open legal question counts.",
      dl2_desc: "Weekly counts across 10 national newspapers: sitemap URLs, stabilized denominators, policy articles, and uncertainty articles.",
      dl3_desc: "38,189 classified article URLs (38,089 rows in fixed v2.3.5) with model labels and probabilities. Zero article titles or full text redistributed; row count is candidate URLs, not VN-DARU count.",
      dl4_led_title: "4. 19 Legal Questions Table",
      dl4_led_desc: "Includes both the active tracker updated upon confirmed statutory reviews and the immutable 2026-11-29 snapshot in v2.3.5.",
      dl6_title: "5. 85 Listed Firms Data",
      dl6_desc: "2024Q3 VAS financial summary metrics retrieved via Vietcap IQ-Insight and Simplize on 2026-12-01, plus dated public disclosures. Excluded from CC BY 4.0 relicensing.",
      dl5_title: "6. Comparative ASEAN & EU Rules",
      dl5_desc: "Capital, custody, tax, and sanctions across 6 ASEAN jurisdictions and EU Markets in Crypto-Assets Regulation (MiCA). Checked 2026-12-05; dated erratum on Indonesia PMK 50/2025 on 2026-12-11.",
      dl_btn_zen308: "Download v2.3.5 on Zenodo",
      dl_btn_csv: "Download updated CSV",
      dl_btn_panel: "Download 10-outlet CSV",
      dl_btn_man: "Download URL manifest (CSV)",
      dl_btn_led19: "Download active table (CSV)",
      dl_btn_led19_frozen: "Download v2.3.5 copy",
      dl_btn_firms: "Download 85-firm CSV (EN)",
      dl_btn_asean: "Download comparison CSV",
      lbl_col_dict: "Column definitions",
      dict_inline_toggle: "Quick column guide for the weekly index file and third-party sources",
      dict_th_col: "Column",
      dict_th_unit: "Unit",
      dict_th_def: "Meaning & formula",
      dict_th_miss: "When missing",
      dict_r1_d: "ISO week Monday start date (e.g., <code>2026-11-23</code> covers 23–29 Nov 2026).",
      dict_r2_d: "Primary series in the fixed release: rate of uncertainty articles over centered 13-week rolling median denominator (308-week mean = 100).",
      dict_r3_d: "Lower and upper bounds of the weekly 95% Jeffreys posterior interval.",
      dict_r4_d: "Series using backward-looking one-sided 13-week rolling median denominator for Monday updates.",
      dict_r5_d: "Domestic digital-asset policy coverage index (baseline mean = 100).",
      dict_r6_d: "Deduplicated weekly article counts across 10 national newspapers (uncertainty and policy).",
      dict_r7_d: "Licensing and pilot sub-index excluding articles naming any of the 85 sample firms.",
      dict_r8_d: "Comparison series across 47 non-panel Vietnamese news domains in GDELT scored with the same classifier.",
      dict_r9_d: "Count of open legal questions from the latest confirmed statutory review.",
      dict_r10_d: "Experimental measurement-error-adjusted series; sensitive to assumptions and not used as primary series.",
      dict_m_none: "None",
      dict_m_prov: "Blank on post-release appended weeks",
      dict_m_gdelt: "Blank in 7 weeks without GDELT coverage",
      dict_u_cnt: "Articles",
      dict_u_aux: "Experimental index",
      third_party_note: "Third-party sources & licensing: GDELT data from <em>The GDELT Project</em> (Leetaru &amp; Schrodt, 2013; BigQuery <code>gdelt-bq.gdeltv2.gkg_partitioned</code>, 2021-01-04 to 2026-11-29, accessed 2026-12-02). 2024Q3 financial figures for 85 firms retrieved from public filings via <em>Vietcap IQ-Insight</em> and <em>Simplize</em> on 2026-12-01; CC BY 4.0 does not apply to third-party financial data. Zero newspaper headlines or body text redistributed.",
      btn_copy: "Copy citation",
      btn_dl_bib: "Download BibTeX (.bib)",
      btn_dl_ris: "Download RIS (.ris)",
      btn_dl_cff: "Download CITATION.cff",
      cite_tab_press: "Short credit",
      badge_ongoing_1: "Extended research",
      ext_sec_title: "Listed-firm capital and digital-asset regulations across ASEAN and the EU",
      ext_sec_sub: "Of the 85 surveyed listed companies, 67 operate in banking, securities brokerage, and technology, while 18 non-financial companies serve as a control group.",
      ext_btn_page: "Read research summary",
      ext_toggle_lbl: "View interactive tables and filters here",
      sim_title: "Charter capital of 85 listed companies · Q3 2024",
      sim_sub: "Compares parent-company charter capital reported in Q3 2024 VAS financial statements against statutory capital floors for exchange operators. Article 8 of Resolution 05/2025/NQ-CP requires establishing a standalone operating entity meeting institutional ownership rules, so this table never labels any firm eligible for licensing. Across 67 banking, brokerage, and tech firms, 24 of 67 (35.8%) met both the VND 10,000B charter benchmark and positive trailing 4-quarter profit, including 3 of 28 brokerages (10.7%).",
      btn_dl_85firms: "Download 85-firm CSV (EN)",
      firm_disclaimer_box: "Views belong solely to the authors and do not represent Agribank or the Banking University of Ho Chi Minh City. Provided for academic research only; not legal, investment, or stock advice.",
      sec_all: "All (85)",
      sec_bank: "Banking (27)",
      sec_brok: "Brokerage (28)",
      sec_tech: "Technology (12)",
      sec_ctrl: "Control group (18)",
      sim_search_ph: "Search ticker or company name, e.g. SSI, TCB, VPB…",
      f_th_ticker: "Ticker & exchange",
      f_th_sector: "Sector",
      f_th_pub: "Q3 2024 filing date",
      f_th_eq: "Equity (B VND)",
      f_th_ch: "Charter capital (B VND)",
      f_th_prof: "4Q net profit (B VND)",
      f_th_note: "Public disclosures through 2026-11-29",
      f_th_pass: "Comparison result",
      firm_source_foot: "Retrieved from Q3 2024 corporate VAS financial statements via Vietcap IQ-Insight and Simplize on 2026-12-01. Excluded from CC BY 4.0 relicensing.",
      badge_ongoing_2: "Statutory comparison",
      asean_sec_title: "Regulatory comparison across 6 ASEAN jurisdictions and the EU",
      asean_sec_sub: "Compares rules in Vietnam, 5 other ASEAN jurisdictions, and the EU Markets in Crypto-Assets Regulation (MiCA), compiled by Huynh Tan Toi and Tran Thi My Huong (checked 2026-12-05; dated erratum 2026-12-11 on Indonesia PMK 50/2025). Select any row for statutory clauses and check dates. Travel Rule refers to originator and beneficiary information accompanying transfers.",
      btn_dl_asean_mat: "Download 7-jurisdiction CSV",
      btn_dl_asean_led: "Download 36-item CSV",
      atab_comp: "Capital, custody, tax & sanctions",
      atab_enf: "11 public regulatory & judicial actions",
      atab_nodes: "Data scope by jurisdiction",
      ac_th_jur: "Jurisdiction & regulator",
      ac_th_cap: "Minimum capital & ownership",
      ac_th_cust: "Client-asset segregation",
      ac_th_tax: "Tax, Travel Rule & sanctions",
      ac_th_src: "Statutory basis",
      ac_th_chk: "Verification status",
      ef_th_dt: "Issue date",
      ef_th_cty: "Jurisdiction & ID",
      ef_th_cat: "Action type",
      ef_th_sum: "Summary",
      ef_th_lnk: "Source & check date",
      th_country: "Jurisdiction",
      th_regime: "Core instruments",
      th_status: "Data type & update method",
      ft_lnk_bulletins: "Weekly bulletins",
      ft_lnk_toi: "Huynh Tan Toi",
      ft_lnk_authors: "Authors",
      ft_lnk_method: "Methodology",
      ft_lnk_verify: "Data verification",
      ft_lnk_data: "Downloads & citation",
      ft_lnk_ext: "Extended research",
      ft_authors_names: "Huynh Tan Toi and Tran Thi My Huong",
      footer_disclaimer: "The authors express their personal academic views. Content on this site does not represent Agribank or the Banking University of Ho Chi Minh City and does not substitute for legal or investment advice.",
      footer_lic: "The primary index series and legal questions table are published under CC BY 4.0. Please attribute the source when reusing.",
      footer_contact_lbl: "Contact",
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
    policy_vi: `Nguồn dữ liệu: Bộ dữ liệu mở Chỉ số bất định pháp lý về tài sản số tại Việt Nam (VN-DARU, bản v2.3.5), Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (2026), DOI: https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724).`,
    policy_en: `Source: Vietnam Digital-Asset Regulatory Uncertainty Index Open Dataset (VN-DARU, Release v2.3.5), Huynh Tan Toi & Tran Thi My Huong (2026), Release DOI: https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724).`,
  };

  function getCitationText(fmt) {
    if (fmt === "policy") {
      return STATE.lang === "vi" ? CITATIONS.policy_vi : CITATIONS.policy_en;
    }
    return CITATIONS[fmt] || CITATIONS.bibtex;
  }

  function escHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtDmyVi(isoStr) {
    const p = String(isoStr || "").trim().split("-");
    if (p.length !== 3) return String(isoStr || "");
    const d = parseInt(p[2], 10);
    const m = parseInt(p[1], 10);
    if (!Number.isFinite(d) || !Number.isFinite(m)) return String(isoStr || "");
    return `${d}/${m}/${p[0]}`;
  }

  function fmtWinVi(monIso, sunIso, includeYear = true) {
    const p1 = String(monIso || "").trim().split("-");
    const p2 = String(sunIso || "").trim().split("-");
    if (p1.length !== 3 || p2.length !== 3) return `${monIso} – ${sunIso}`;
    const d1 = parseInt(p1[2], 10), m1 = parseInt(p1[1], 10), y1 = p1[0];
    const d2 = parseInt(p2[2], 10), m2 = parseInt(p2[1], 10), y2 = p2[0];
    const yrS = includeYear ? `/${y2}` : "";
    if (y1 === y2 && m1 === m2) return `${d1}–${d2}/${m1}${yrS}`;
    if (y1 === y2) return `${d1}/${m1}–${d2}/${m2}${yrS}`;
    return `${d1}/${m1}/${y1}–${d2}/${m2}/${y2}`;
  }

  function fmtSpanFromToVi(startIso, endIso, includeFrom = true) {
    const p1 = String(startIso || "").trim().split("-");
    const p2 = String(endIso || "").trim().split("-");
    if (p1.length !== 3 || p2.length !== 3) return `${startIso} – ${endIso}`;
    const d1 = parseInt(p1[2], 10), m1 = parseInt(p1[1], 10), y1 = p1[0];
    const d2 = parseInt(p2[2], 10), m2 = parseInt(p2[1], 10), y2 = p2[0];
    const pref = includeFrom ? "từ " : "";
    if (y1 === y2) return `${pref}${d1}/${m1} đến ${d2}/${m2}/${y2}`;
    return `${pref}${d1}/${m1}/${y1} đến ${d2}/${m2}/${y2}`;
  }

  function compareScoreToBaseline100(scoreVal, isVi) {
    if (scoreVal === null || scoreVal === undefined || Number.isNaN(Number(scoreVal))) {
      return isVi
        ? "Chưa đủ 13 tuần dữ liệu liên tiếp để tính mức trung bình 13 tuần."
        : "Fewer than 13 consecutive weeks available to compute the 13-week average.";
    }
    const rounded = Number(Number(scoreVal).toFixed(2));
    if (rounded < 100.0) {
      return isVi
        ? "100 là mức trung bình của 308 tuần gốc. Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ thấp hơn mức trung bình của giai đoạn gốc."
        : "100 is the mean across the 308 baseline weeks. Over these 13 weeks, the rate of articles mentioning unresolved points is lower than the baseline period average.";
    }
    if (rounded > 100.0) {
      return isVi
        ? "100 là mức trung bình của 308 tuần gốc. Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ cao hơn mức trung bình của giai đoạn gốc."
        : "100 is the mean across the 308 baseline weeks. Over these 13 weeks, the rate of articles mentioning unresolved points is higher than the baseline period average.";
    }
    return isVi
      ? "100 là mức trung bình của 308 tuần gốc. Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ bằng mức trung bình của giai đoạn gốc."
      : "100 is the mean across the 308 baseline weeks. Over these 13 weeks, the rate of articles mentioning unresolved points equals the baseline period average.";
  }

  function copyWithFallback(textToCopy, btnEl, successVi, successEn, fallbackBoxId, fallbackInputId, onSuccess) {
    const fbBox = fallbackBoxId ? document.getElementById(fallbackBoxId) : null;
    const fbInp = fallbackInputId ? document.getElementById(fallbackInputId) : null;
    if (fbBox) fbBox.style.display = "none";

    const revealFallback = () => {
      if (fbBox && fbInp) {
        fbBox.style.display = "block";
        fbInp.value = textToCopy;
        fbInp.focus();
        fbInp.select();
      }
    };

    if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
      revealFallback();
      return;
    }
    navigator.clipboard
      .writeText(textToCopy)
      .then(() => {
        if (typeof onSuccess === "function") {
          try {
            onSuccess();
          } catch (_) {}
        }
        if (!btnEl) return;
        const orig = btnEl.textContent;
        btnEl.textContent = STATE.lang === "vi" ? successVi : successEn;
        setTimeout(() => {
          btnEl.textContent = orig;
        }, 1800);
      })
      .catch(() => {
        revealFallback();
      });
  }

  function getAlignedReport() {
    const rep = STATE.report;
    const endMon = STATE.data?.meta?.period_end_monday;
    if (!rep || !endMon || rep.week_start !== endMon) return null;
    return rep;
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
      ? "VN-DARU – Chỉ số bất định pháp lý về tài sản số tại Việt Nam"
      : "Digital-Asset Regulatory Uncertainty Index for Vietnam — VN-DARU Open Data";

    ["homeShareFallback", "verCopyFallback", "citeCopyFallback", "feedCopyFallback"].forEach((id) => {
      const fb = document.getElementById(id);
      if (fb) fb.style.display = "none";
    });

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
    copyWithFallback(
      txt,
      document.getElementById("btnCopyCite"),
      "Đã sao chép kết quả.",
      "Copied.",
      "citeCopyFallback",
      "citeCopyFallbackInput"
    );
  };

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
    copyWithFallback(
      u,
      document.getElementById("btnCopyPeriodUrl"),
      "Đã sao chép liên kết.",
      "Link copied.",
      "homeShareFallback",
      "homeShareFallbackInput"
    );
  };

  window.copyCurrentPeriodDraft = function () {
    const d = STATE.data;
    if (!d) return;
    const m = d.meta;
    const isVi = STATE.lang === "vi";
    const u = getCurrentPeriodPermalinkWithUtm();
    const narVi = STATE.report?.narrative?.vi || {};
    let draft = "";
    if (isVi && narVi.share_draft_prefix) {
      draft = `${narVi.share_draft_prefix} ${u}`;
    } else if (isVi) {
      const wkShort = fmtWinVi(m.period_end_monday, m.period_end_sunday, false);
      draft = `Tuần ${wkShort}, mô hình ghi nhận ${m.latest_n_dara} bài về chính sách tài sản số, trong đó có ${m.latest_n_daru} bài nêu điểm chưa rõ. Xem bản tin và căn cứ của từng câu hỏi tại ${u}`;
    } else {
      draft = `Week ${m.period_end_monday} to ${m.period_end_sunday}: the model recorded ${m.latest_n_dara} domestic digital-asset policy articles (${m.latest_n_daru} mentioning unresolved points); ${m.open_questions_now}/${m.total_questions_now} tracked legal questions remain open. Read the bulletin at ${u}`;
    }
    window.trackPortalEvent("copy_period_share_draft", { period: m.period_end_monday });
    copyWithFallback(
      draft,
      document.getElementById("btnCopyShareDraft"),
      "Đã sao chép kết quả.",
      "Share text copied.",
      "homeShareFallback",
      "homeShareFallbackInput"
    );
  };

  window.openExampleQuestionFromReport = function () {
    const qid = STATE.report?.narrative?.vi?.legal_example_qid;
    if (qid) {
      window.openQuestionDrawer(qid);
    } else {
      document.getElementById("statutory-ledger")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  window.openReportArticlesOrOutlets = function () {
    const alignedRep = getAlignedReport();
    const nDara = Number((alignedRep || STATE.report)?.metrics?.n_dara_stories || 0);
    const sigBox = document.getElementById("repSignalsBox");
    if (nDara > 0 && sigBox && sigBox.style.display !== "none") {
      sigBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    window.revealReportOutletsTable();
  };

  window.setReportSignalsFilter = function (mode) {
    STATE.signalsFilter = mode === "dara" ? "dara" : "all";
    renderWeeklyReport();
  };

  window.copyWeeklyFeedUrl = function () {
    const base = (STATE.data?.meta?.portal_url || "https://vhm43564h.github.io/VN-DARU-2/").replace(/\/?$/, "/");
    const feedUrl = `${base}feed.xml`;
    const wk = STATE.data?.meta?.period_end_monday || "";
    copyWithFallback(
      feedUrl,
      document.getElementById("btnCopyFeedUrl"),
      "Đã sao chép địa chỉ RSS/Atom.",
      "RSS/Atom feed URL copied.",
      "feedCopyFallback",
      "feedCopyFallbackInput",
      () => {
        window.trackPortalEvent("copy_weekly_feed", { week: wk, location: "weekly_report" });
      }
    );
  };

  window.revealReportOutletsTable = function () {
    const det = document.getElementById("repOutletsDetails");
    if (det) {
      det.open = true;
      det.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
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
    const isVi = STATE.lang === "vi";
    octx.fillStyle = isDark ? "#0f172a" : "#ffffff";
    octx.fillRect(0, 0, out.width, out.height);

    octx.save();
    octx.scale(dpr, dpr);
    const hCss = out.height / dpr;
    octx.fillStyle = isDark ? "#f1f5f9" : "#0b2545";
    octx.font = "bold 14.5px sans-serif";
    const modeNamesVi = {
      headline: "VN-DARU (bản v2.3.5): Chỉ số tuần, trung bình 13 tuần và khoảng hậu nghiệm 95%",
      compare: "So sánh VN-DARU với mức độ đưa tin chính sách VN-DARA và nguồn GDELT",
      subindices: "VN-DARU theo bốn nhóm chủ đề (Cấp phép đã lọc, Thuế & kế toán, Phòng chống rửa tiền, Tài sản & thanh toán)",
      open_ledger: "Số câu hỏi pháp lý còn cần làm rõ trong 19 câu hỏi theo dõi (2021–2026)",
      spillover: "Ước lượng hệ số hồi quy hậu nghiệm và khoảng hậu nghiệm 95% (vùng ROPE ±0,10 SD)",
    };
    const modeNamesEn = {
      headline: "VN-DARU (v2.3.5): Observed Weekly Index, 13-Week Mean & Jeffreys 95% Interval",
      compare: "VN-DARU vs. VN-DARA Policy Coverage vs. Same-Classifier GDELT",
      subindices: "VN-DARU Topic Sub-Indices (Licensing-Filtered, Tax/Acct, AML/FATF, Property/Payment)",
      open_ledger: "Vietnam 19 Tracked Legal Questions: Count of Open Questions (2021–2026)",
      spillover: "Observed-Series Bayesian Posterior Slopes & 95% Posterior Intervals (±0.10 SD ROPE)",
    };
    octx.fillText((isVi ? modeNamesVi : modeNamesEn)[STATE.mode] || "VN-DARU v2.3.5", 18, 26);
    octx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    octx.font = "12px sans-serif";
    octx.fillText(
      isVi
        ? "Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (2026) · DOI: 10.5281/zenodo.24855725 · CC BY 4.0"
        : "Huynh Tan Toi & Tran Thi My Huong (2026) · DOI: 10.5281/zenodo.24855725 · CC BY 4.0",
      18,
      45
    );
    octx.restore();

    octx.drawImage(srcCanvas, 0, padTop * dpr);

    octx.save();
    octx.scale(dpr, dpr);
    octx.fillStyle = isDark ? "#64748b" : "#94a3b8";
    octx.font = "11px sans-serif";
    octx.fillText(
      isVi
        ? "https://vhm43564h.github.io/VN-DARU-2/ · Các tác giả trình bày quan điểm cá nhân; không thay thế tư vấn pháp lý hoặc đầu tư."
        : "https://vhm43564h.github.io/VN-DARU-2/ · Personal academic views; not legal or investment advice.",
      18,
      hCss - 11
    );
    octx.restore();

    const a = document.createElement("a");
    a.download = `VN_DARU_v235_${STATE.mode}_${STATE.range}.png`;
    a.href = out.toDataURL("image/png");
    a.click();
  };

  const LEDGER_STATUS = {
    OPEN: { vi: "Cần làm rõ", en: "OPEN", cls: "badge-orange" },
    PENDING_CONFIRMATION: { vi: "Có quy định mới, chờ xác nhận", en: "New rule, awaiting confirmation", cls: "badge-pending" },
    RESOLVED: { vi: "Đã có quy định", en: "RESOLVED", cls: "badge-pass" },
  };
  const ledgerStatus = (r) => LEDGER_STATUS[r.adjudicated_status] || LEDGER_STATUS.OPEN;

  function selectIllustrativeOpenQuestion(d) {
    const openRows = (d?.ledger_19 || []).filter((r) => r.adjudicated_status === "OPEN");
    if (!openRows.length) return null;
    return openRows.find((r) => r.question_id === "Q03") || openRows[0];
  }

  function populateMetaAndTables() {
    const d = STATE.data;
    if (!d) return;
    const m = d.meta;
    const isVi = STATE.lang === "vi";

    const nWeeks = Number(m.n_weeks || (d.weekly?.week?.length || 308));
    const nApp = Math.max(0, Number(m.n_appended_realtime_weeks ?? (nWeeks - 308)));
    const provArr = Array.isArray(d.weekly?.is_provisional) ? d.weekly.is_provisional : [];
    const frzCap = Math.min(308, provArr.length);
    let nFrzProv = 0, nTotProv = 0, n13Prov = 0;
    const w13StartIdx = Math.max(0, provArr.length - 13);
    for (let i = 0; i < provArr.length; i++) {
      if (Number(provArr[i]) === 1) {
        nTotProv++;
        if (i < frzCap) nFrzProv++;
        if (i >= w13StartIdx) n13Prov++;
      }
    }
    if (!provArr.length) {
      nFrzProv = Number(m.n_right_edge_provisional_weeks ?? 4);
      nTotProv = Number(m.n_provisional_weeks ?? (nFrzProv + nApp));
      n13Prov = Number(m.latest_13w_provisional_weeks ?? nTotProv);
    }

    const legalVerified = m.legal_ledger_vn_verified !== false && Boolean(m.legal_ledger_vn_reviewed_date);
    const legalRevIso = legalVerified ? m.legal_ledger_vn_reviewed_date : "unverified";
    const legalRevVi = legalVerified ? fmtDmyVi(legalRevIso) : "chưa xác minh";
    const totQ = Number(m.total_questions_now || (d.ledger_19?.length || 19));
    const openQ = Number(m.open_questions_now ?? 7);
    const resQ = Number(m.resolved_questions_now ?? (totQ - openQ));
    const pendQ = Number(m.other_questions_now || 0);
    const lw = m.legal_watch && m.legal_watch.checked_on ? m.legal_watch : null;
    const revFullVi = lw ? `${legalRevVi}, cập nhật ngày ${lw.checked_on_vi}` : legalRevVi;
    const revFullEn = lw ? `${legalRevIso}, updated ${lw.checked_on}` : legalRevIso;
    const queueN = Number(m.legal_press_queue_n || 0);
    const lwTailVi = `${lw?.line_vi ? ` ${lw.line_vi}` : ""}${queueN ? ` Có ${queueN} bài báo mới nhắc tới văn bản vừa ban hành, đang chờ đối chiếu.` : ""}`;
    const lwTailEn = `${lw?.line_en ? ` ${lw.line_en}` : ""}${queueN ? ` ${queueN} recent article(s) mention newly issued instruments and await checking.` : ""}`;
    const openIds = Array.isArray(m.open_question_ids_now) ? m.open_question_ids_now : [];
    const portalVer = m.portal_version || "2.5.0-web";
    const manFrozenRows = Number(m.manifest_frozen_rows || 38089);
    const manLiveRows = Number(m.manifest_live_rows || 38189);

    const endMon = m.period_end_monday || d.weekly?.week?.[nWeeks - 1] || "2026-11-23";
    const endSun = m.period_end_sunday || "2026-11-29";
    const w13Mon = m.period_13w_start_monday || d.weekly?.week?.[Math.max(0, nWeeks - 13)] || "2026-08-31";
    const endSunVi = fmtDmyVi(endSun);
    const wkWinVi = fmtWinVi(endMon, endSun, true);
    const w13FromToVi = fmtSpanFromToVi(w13Mon, endSun, true);
    const closeMonIso = m.closing_monday_cycle || addDaysIso(endSun, 1);
    const nextCronIso = m.next_scheduled_monday || addDaysIso(closeMonIso, 7);
    const closeMonVi = fmtDmyVi(closeMonIso);
    const nextCronVi = fmtDmyVi(nextCronIso);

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
      "hero_sched_strip",
      `Tuần ${escHtml(wkWinVi)} · Kỳ ${escHtml(closeMonVi)}${nTotProv > 0 ? " · Có số liệu tạm tính" : ""}`,
      `Week ${escHtml(endMon)} to ${escHtml(endSun)} · Cycle ${escHtml(closeMonIso)}${nTotProv > 0 ? " · Includes provisional data" : ""}`
    );

    const overdueEl = document.getElementById("overdueUpdateBanner");
    if (overdueEl) {
      const dueMs = Date.parse(`${nextCronIso}T08:00:00+07:00`);
      if (Number.isFinite(dueMs) && Date.now() > dueMs + 7 * 3600 * 1000) {
        overdueEl.style.display = "block";
        overdueEl.innerHTML = isVi
          ? `<strong>Thông báo lịch cập nhật:</strong> Số liệu tuần mới sau kỳ <code>${escHtml(nextCronVi)}</code> đang được kiểm tra. Kỳ gần nhất có đủ dữ liệu là <strong>tuần ${escHtml(wkWinVi)}</strong>.`
          : `<strong>Update notice:</strong> Data after the scheduled <code>${escHtml(nextCronIso)}</code> window is currently being checked. Showing the latest complete week: <strong>${escHtml(endMon)} to ${escHtml(endSun)}</strong>.`;
      } else {
        overdueEl.style.display = "none";
      }
    }

    setI18nDynamic(
      "doi_cov_lbl",
      escHtml(m.period_human_vi || `${nWeeks} tuần, từ 4/1/2021 đến ${endSunVi}`),
      escHtml(m.period_human_en || `${nWeeks} ISO weeks, from 2021-01-04 to ${endSun}`)
    );
    setI18nDynamic(
      "kpi3_lbl",
      `Câu hỏi pháp lý cần làm rõ (rà soát ngày ${escHtml(revFullVi)})`,
      `Open legal questions (reviewed ${escHtml(revFullEn)})`
    );
    setI18nDynamic("lf_all", `Tất cả (${totQ})`, `All (${totQ})`);
    setI18nDynamic("lf_open", `Cần làm rõ (${openQ})`, `Open (${openQ})`);
    setI18nDynamic("lf_res", `Đã có quy định (${resQ})`, `Codified (${resQ})`);
    const btnPend = document.getElementById("btnLfPending");
    if (btnPend) {
      btnPend.hidden = pendQ === 0;
      btnPend.textContent = isVi ? `Chờ xác nhận (${pendQ})` : `Awaiting confirmation (${pendQ})`;
    }
    const scopeEl = document.getElementById("heroScopeNote");
    if (scopeEl) {
      const sc = m.scope_check_13w || {};
      scopeEl.textContent = (isVi ? sc.line_vi : sc.line_en) || "";
      scopeEl.hidden = !scopeEl.textContent;
    }
    const provEl = document.getElementById("labelProvenanceNote");
    const lp = m.label_provenance_150;
    if (provEl && lp) {
      const nf = (x) => Number(x).toLocaleString(isVi ? "vi-VN" : "en-US");
      provEl.textContent = isVi
        ? `Sau khi phân xử, nhãn cuối cùng trùng với gợi ý ban đầu của AI ở ${nf(lp.n_cells_equal_ai)}/${nf(lp.n_cells)} ô nhãn. Vì vậy hai tỷ lệ trên cũng phụ thuộc vào chất lượng gợi ý của AI.`
        : `After adjudication, the final labels equal the initial AI suggestions in ${nf(lp.n_cells_equal_ai)} of ${nf(lp.n_cells)} label cells, so both rates above also depend on the quality of those suggestions.`;
    }
    setI18nDynamic("rng_all", `Toàn bộ ${nWeeks} tuần`, `All ${nWeeks} weeks`);
    setI18nDynamic("ver_p_all", "Tất cả các tuần", `All weeks (${nWeeks})`);
    setI18nDynamic("ver_p_pre", "Trước mốc 15/7/2024", "Before 2024-07-15");
    setI18nDynamic("ver_p_post", "Từ 15/7/2024 đến 29/11/2026", "2024-07-15 to 2026-11-29");
    setI18nDynamic("ver_p_law71", `Từ tuần 9/6/2025 đến ${escHtml(endSunVi)}`, `From 2025-06-09 to ${escHtml(endSun)}`);

    setI18nDynamic(
      "m_b4_p",
      `Nếu muốn kiểm tra lại kết quả nghiên cứu, hãy tải bản <strong>v2.3.5</strong> trên Zenodo. Bản này gồm <strong>308 tuần</strong> từ 4/1/2021 đến 29/11/2026 và được giữ nguyên như khi công bố (trong đó ${nFrzProv} tuần cuối còn tạm tính). Nếu muốn xem các tuần sau đó, hãy tải tệp cập nhật (hiện có <strong>${nWeeks} tuần</strong> đến ngày ${escHtml(endSunVi)}, gồm ${nApp} tuần bổ sung và tổng cộng ${nTotProv} tuần còn tạm tính).`,
      `To replicate the research findings, download the immutable <strong>v2.3.5</strong> archive on Zenodo (<strong>308 weeks</strong> from 2021-01-04 to 2026-11-29, including ${nFrzProv} trailing provisional weeks). To inspect subsequent weeks, download the rolling CSV (currently <strong>${nWeeks} weeks</strong> through ${escHtml(endSun)}, with ${nApp} appended weeks and ${nTotProv} total provisional weeks).`
    );
    setI18nDynamic(
      "led_date_legal_badge",
      `Lần rà soát gần nhất · ${escHtml(revFullVi)}`,
      `Latest legal review · ${escHtml(revFullEn)}`
    );
    setI18nDynamic(
      "led_date_news_badge",
      `Tuần báo chí mới nhất · ${escHtml(wkWinVi)}`,
      `Latest news week · ${escHtml(endMon)} to ${escHtml(endSun)}`
    );
    setI18nDynamic(
      "dl1_desc",
      nApp > 0
        ? `Gồm ${nWeeks} tuần từ 4/1/2021 đến ${escHtml(endSunVi)} (308 tuần trong bản nghiên cứu v2.3.5 và ${nApp} tuần bổ sung; tổng cộng ${nTotProv} tuần còn tạm tính): điểm VN-DARU, khoảng hậu nghiệm 95%, VN-DARA, 4 nhóm chủ đề, chuỗi GDELT và số câu hỏi pháp lý còn mở.`
        : `Gồm 308 tuần từ 4/1/2021 đến 29/11/2026 (${nFrzProv} tuần cuối còn tạm tính): điểm VN-DARU, khoảng hậu nghiệm 95%, VN-DARA, 4 nhóm chủ đề, chuỗi GDELT và số câu hỏi pháp lý còn mở.`,
      nApp > 0
        ? `Covers ${nWeeks} weeks from 2021-01-04 to ${escHtml(endSun)} (308 fixed v2.3.5 weeks plus ${nApp} appended weeks; ${nTotProv} total provisional weeks): VN-DARU scores, 95% posterior intervals, VN-DARA, 4 topic groups, GDELT, and open legal question counts.`
        : `Covers 308 weeks from 2021-01-04 to 2026-11-29 (${nFrzProv} trailing provisional weeks): VN-DARU scores, 95% posterior intervals, VN-DARA, 4 topic groups, GDELT, and open legal question counts.`
    );
    setI18nDynamic(
      "dl2_desc",
      `Số liệu theo tuần của 10 báo trong nước trong ${nWeeks} tuần, gồm số đường dẫn trong sơ đồ trang, tổng lượng tin đã điều chỉnh, số bài về chính sách và số bài nêu điểm chưa rõ.`,
      `Weekly counts across 10 domestic newspapers over ${nWeeks} weeks: sitemap URLs, stabilized denominators, policy articles, and uncertainty articles.`
    );
    setI18nDynamic(
      "dl3_desc",
      `${fmtIntLocale(manLiveRows)} đường dẫn bài báo đưa vào phân loại (bản v2.3.5 có ${fmtIntLocale(manFrozenRows)} dòng), kèm kết quả và xác suất của mô hình. Tệp không lưu tiêu đề hay toàn văn bài báo; số dòng của tệp này không phải số bài được tính vào VN-DARU.`,
      `${fmtIntLocale(manLiveRows)} classified article URLs (${fmtIntLocale(manFrozenRows)} rows in fixed v2.3.5) with model labels and probabilities. Zero headlines or article text redistributed; row count is candidate URLs, not VN-DARU story count.`
    );

    // Hero 13-week score, baseline-100 dynamic comparison, pooled score + 95% interval, and conditional provisional caveat
    const has13Weeks = nWeeks >= 13 && m.latest_13w_mean !== undefined && m.latest_13w_mean !== null;
    const el13 = document.getElementById("kpi13wMean");
    const span13El = document.getElementById("hero13wSpan");
    const baseExpEl = document.getElementById("heroBaselineExplain");
    const cav13El = document.getElementById("heroInlineCaveat");
    const sub13 = document.getElementById("kpi13wSub");

    if (el13) el13.textContent = has13Weeks ? fmtScoreLocale(m.latest_13w_mean) : (isVi ? "Chưa đủ số liệu" : "Insufficient data");
    if (span13El) {
      const capSpanVi = w13FromToVi ? w13FromToVi.charAt(0).toUpperCase() + w13FromToVi.slice(1) : "";
      span13El.textContent = isVi
        ? capSpanVi
        : `From ${w13Mon} to ${endSun}`;
    }

    // 13-week change line & short reason directly below score (strictly from aligned report, never recalculated from rounded arrays)
    const alignedRepHero = getAlignedReport();
    const repHeroNar = alignedRepHero?.narrative?.[isVi ? "vi" : "en"] || null;
    const heroChgOk = Boolean(has13Weeks && repHeroNar && repHeroNar.change_available && repHeroNar.change_math);
    const heroDeltaEl = document.getElementById("heroDelta13w");
    const heroReasonWrapEl = document.getElementById("heroReasonWrap");
    const heroReasonEl = document.getElementById("heroReason13w");
    const heroWhyBtnEl = document.getElementById("btnHeroWhyChange");
    if (heroDeltaEl) {
      heroDeltaEl.hidden = !heroChgOk;
      heroDeltaEl.textContent = heroChgOk ? (repHeroNar.change_line || "") : "";
    }
    if (heroReasonWrapEl) {
      heroReasonWrapEl.hidden = !heroChgOk;
    }
    if (heroReasonEl) {
      heroReasonEl.textContent = heroChgOk ? (repHeroNar.change_short_reason || "") : "";
    }
    if (heroWhyBtnEl && heroChgOk) {
      heroWhyBtnEl.textContent = repHeroNar.change_cta_label || (isVi ? "Xem cách tính" : "See calculation");
    }

    const portalBaseUrl = (m.portal_url || "https://vhm43564h.github.io/VN-DARU-2/").replace(/\/?$/, "/");
    const feedFullUrl = `${portalBaseUrl}feed.xml`;
    const feedTxtEl = document.getElementById("weeklyFeedUrlText");
    if (feedTxtEl) feedTxtEl.textContent = feedFullUrl;
    const feedFbInp = document.getElementById("feedCopyFallbackInput");
    if (feedFbInp) feedFbInp.value = feedFullUrl;
    setI18nDynamic(
      "follow_ics_note",
      `Lịch nhắc đọc một lần lúc 09:00 sáng thứ Hai, ${escHtml(nextCronVi)} (giờ Việt Nam). Đây là lịch nhắc đọc, không cam kết giờ dữ liệu sẵn sàng.`,
      `One-time reading reminder for 09:00 on Monday, ${escHtml(nextCronIso)} (ICT). This is a reading reminder and does not guarantee data readiness time.`
    );
    if (baseExpEl) {
      baseExpEl.textContent = compareScoreToBaseline100(has13Weeks ? m.latest_13w_mean : null, isVi);
    }
    if (cav13El) {
      if (isVi) {
        const provPart = n13Prov > 0 ? "Số liệu tạm tính có thể thay đổi. " : "";
        cav13El.textContent = `${provPart}Mô hình có thể bỏ sót hoặc xếp nhầm bài. Điểm số phản ánh cách báo chí đưa tin, không cho biết xác suất gặp rủi ro pháp lý.`;
      } else {
        const provPartEn = n13Prov > 0 ? "Provisional figures may be revised. " : "";
        cav13El.textContent = `${provPartEn}The classifier may miss or misclassify articles. Scores reflect newspaper coverage rates, not the probability of encountering legal risk.`;
      }
    }
    if (sub13) {
      const hasPooled = m.latest_13w_pooled !== undefined && m.latest_13w_pooled !== null;
      if (hasPooled) {
        sub13.textContent = isVi
          ? `Điểm gộp 13 tuần: ${fmtScoreLocale(m.latest_13w_pooled)} điểm (khoảng hậu nghiệm 95% của điểm gộp: từ ${fmtScoreLocale(m.latest_13w_ci_lo)} đến ${fmtScoreLocale(m.latest_13w_ci_hi)} điểm · ${m.latest_13w_n_daru} bài nêu điểm chưa rõ trong ${m.latest_13w_n_dara} bài về chính sách)`
          : `13-week pooled score: ${fmtScoreLocale(m.latest_13w_pooled)} points (95% posterior interval of pooled score: ${fmtScoreLocale(m.latest_13w_ci_lo)} to ${fmtScoreLocale(m.latest_13w_ci_hi)} · ${m.latest_13w_n_daru} uncertainty articles out of ${m.latest_13w_n_dara} policy articles)`;
      } else {
        sub13.textContent = isVi ? "Điểm gộp 13 tuần: Chưa đủ số liệu." : "13-week pooled score: Insufficient data.";
      }
    }

    // Historical Peak Card
    const elPk = document.getElementById("kpiPeak");
    const subPk = document.getElementById("kpiPeakSub");
    if (elPk && m.peak_bbd !== undefined) {
      const pkEnd = addDaysIso(m.peak_week, 6);
      const evVi = m.peak_event_vi ? ` (${m.peak_event_vi})` : "";
      const evEn = m.peak_event_en ? ` (${m.peak_event_en})` : "";
      elPk.textContent = fmtScoreLocale(m.peak_bbd);
      if (subPk) {
        subPk.textContent = isVi
          ? `Tuần ${fmtWinVi(m.peak_week, pkEnd)}${evVi} · ${m.peak_n_daru} bài nêu điểm chưa rõ · Khoảng hậu nghiệm 95%: ${fmtScoreLocale(m.peak_ci_lo)} – ${fmtScoreLocale(m.peak_ci_hi)}`
          : `Week ${m.peak_week} to ${pkEnd}${evEn} · ${m.peak_n_daru} uncertainty articles · 95% posterior interval: ${fmtScoreLocale(m.peak_ci_lo)} – ${fmtScoreLocale(m.peak_ci_hi)}`;
      }
    }

    // Open Legal Questions Card (review date placed right alongside count)
    const elOq = document.getElementById("kpiOpenQ");
    const subOq = document.getElementById("kpiOpenQSub");
    if (elOq && m.open_questions_now !== undefined) {
      elOq.textContent = `${openQ} / ${totQ}`;
      if (subOq) {
        subOq.textContent = isVi
          ? `Lần rà soát ngày ${revFullVi}: ${openQ} câu cần làm rõ, ${pendQ ? `${pendQ} câu vừa có quy định mới đang chờ xác nhận, ` : ""}${resQ} câu đã có quy định (lịch rà soát văn bản tách riêng với tuần báo chí)`
          : `Reviewed on ${revFullEn}: ${openQ} open, ${pendQ ? `${pendQ} newly answered and awaiting confirmation, ` : ""}${resQ} codified (statutory review schedule is separate from weekly press counts)`;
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
          const rngFull = isVi ? fmtWinVi(b.week_start, b.week_end, true) : `${b.week_start} to ${b.week_end}`;
          const tipStr = isVi
            ? `Tuần ${rngFull} · VN-DARU ${fmtScoreLocale(b.vn_daru)} điểm · ${cnt} bài nêu điểm chưa rõ trong ${b.n_dara} bài về chính sách.`
            : `Week ${rngFull} · VN-DARU ${fmtScoreLocale(b.vn_daru)} points · ${cnt} uncertainty articles out of ${b.n_dara} policy articles.`;
          return `<div class="hbar" tabindex="0" role="listitem" data-bidx="${idx}" title="${escHtml(tipStr)}" aria-label="${escHtml(tipStr)}"><b>${cnt}</b><i class="${isPk ? "hbar-peak" : ""}" style="height:${hPx}px"></i></div>`;
        })
        .join("");

      const showBarReadout = (idx) => {
        const b = bars13[idx];
        if (!b || !hbarsAct) return;
        hbarsEl.querySelectorAll(".hbar").forEach((el, j) => el.classList.toggle("active", j === idx));
        const rngLbl = isVi ? fmtWinVi(b.week_start, b.week_end, true) : `${b.week_start}–${b.week_end}`;
        hbarsAct.textContent = isVi
          ? `Tuần ${rngLbl} · VN-DARU ${fmtScoreLocale(b.vn_daru)} điểm · ${b.n_daru} / ${b.n_dara} bài`
          : `Week ${rngLbl} · VN-DARU ${fmtScoreLocale(b.vn_daru)} pts · ${b.n_daru} / ${b.n_dara} articles`;
      };
      if (hbarsAct) {
        hbarsAct.textContent = isVi ? "Chọn một cột để xem tuần đó" : "Select a bar for week details";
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
      setI18nDynamic(
        "hero_13w_legend_mid",
        `13 tuần · ${m.latest_13w_n_daru} bài nêu điểm chưa rõ`,
        `13 weeks · ${m.latest_13w_n_daru} uncertainty articles`
      );
      setI18nDynamic("hero_13w_legend_end", fmtDmyVi(bars13[bars13.length - 1].week_end), bars13[bars13.length - 1].week_end);

      const h13Body = document.querySelector("#hero13wTable tbody");
      if (h13Body) {
        h13Body.innerHTML = bars13
          .slice()
          .reverse()
          .map((b) => {
            const wLbl = isVi ? fmtWinVi(b.week_start, b.week_end, true) : `${b.week_start} → ${b.week_end}`;
            const provTag = b.is_provisional
              ? ` <span class="badge-neutral">${isVi ? "tạm tính" : "provisional"}</span>`
              : "";
            return `<tr class="pbi-click-row" onclick="openWeekDrawer('${b.week_start}')">
              <td><strong>${escHtml(wLbl)}</strong>${provTag}</td>
              <td class="num">${b.n_dara}</td>
              <td class="num"><strong>${b.n_daru}</strong></td>
              <td class="num">${fmtScoreLocale(b.vn_daru)}</td>
            </tr>`;
          })
          .join("");
      }
    }

    // Signed Monday Notes (`Ghi chú thứ Hai` — strict two-mode display, never showing empty placeholder card)
    const mnSection = document.getElementById("monday-notes");
    const mnCol = document.getElementById("mondayNoteCol");
    const mnBox = document.getElementById("mondayNoteContainer");
    const mnTeaser = document.getElementById("mondayNoteTeaser");
    const olderNoteWrap = document.getElementById("latestOlderNoteWrap");
    const appNotes = Array.isArray(d.approved_notes) ? d.approved_notes : [];
    const curNote = appNotes.find((n) => n.week_start === endMon && n.language === STATE.lang) || null;
    const curNoteViOnly = !isVi ? (appNotes.find((n) => n.week_start === endMon && n.language === "vi") || null) : null;

    if (curNote) {
      const authNm = isVi ? curNote.author.name_vi : curNote.author.name_en;
      const pubLbl = isVi ? fmtDmyVi(curNote.published_on) : curNote.published_on;
      const wkNoteLbl = isVi ? fmtWinVi(curNote.week_start, curNote.week_end) : `${curNote.week_start} to ${curNote.week_end}`;
      const srcLinks = (curNote.sources || [])
        .map((su, si) => `<a href="${escHtml(su)}" target="_blank" rel="noopener">${isVi ? `Tài liệu #${si + 1}` : `Source #${si + 1}`}</a>`)
        .join(" · ");
      if (mnSection) mnSection.classList.remove("single-col");
      if (mnCol) mnCol.hidden = false;
      if (mnBox) {
        mnBox.setAttribute("data-signed-note", "true");
        mnBox.innerHTML = `
          <h2 class="editorial-h2">${escHtml(curNote.title)}</h2>
          <div class="editorial-note-body">${curNote.body_html}</div>
          <div class="monday-byline">
            <span class="monday-avatar">${escHtml(curNote.author.initials || "TT")}</span>
            <div>
              <a href="${escHtml(curNote.author.profile_path)}" class="author-link">${escHtml(authNm)}</a>
              <span style="font-weight:400;color:var(--ink-muted);font-size:12.8px;">
                · ${isVi ? `Ngày ${pubLbl} (tuần ${wkNoteLbl})` : `Dated ${pubLbl} (week ${wkNoteLbl})`}
                ${srcLinks ? ` · ${srcLinks}` : ""}
              </span>
            </div>
          </div>`;
      }
      if (mnTeaser) {
        const noteHref = `ban-tin/${escHtml(curNote.week_start)}/#ghi-chu-thu-hai`;
        mnTeaser.hidden = false;
        mnTeaser.innerHTML = `
          <div class="editorial-eyebrow">${isVi ? "Ghi chú thứ Hai" : "Monday Notes"} · ${escHtml(authNm)} · ${isVi ? `Ngày ${escHtml(pubLbl)}` : `Dated ${escHtml(pubLbl)}`}</div>
          <h3>${escHtml(curNote.title)}</h3>
          <p>${escHtml(curNote.excerpt || "")}</p>
          <a href="${noteHref}" class="btn btn-outline btn-sm">${isVi ? "Đọc ghi chú →" : "Read note →"}</a>`;
      }
      if (olderNoteWrap) {
        olderNoteWrap.hidden = true;
        olderNoteWrap.innerHTML = "";
      }
    } else {
      if (mnSection) mnSection.classList.add("single-col");
      if (mnCol) mnCol.hidden = true;
      if (mnBox) {
        mnBox.removeAttribute("data-signed-note");
        mnBox.innerHTML = "";
      }
      if (curNoteViOnly && mnTeaser) {
        const authEn = curNoteViOnly.author.name_en || "Huynh Tan Toi";
        const noteHrefVi = `ban-tin/${escHtml(curNoteViOnly.week_start)}/#ghi-chu-thu-hai`;
        mnTeaser.hidden = false;
        mnTeaser.innerHTML = `
          <div class="editorial-eyebrow">Monday Notes (Vietnamese / Tiếng Việt) · ${escHtml(authEn)} · ${escHtml(curNoteViOnly.published_on)}</div>
          <h3>${escHtml(curNoteViOnly.title)}</h3>
          <p>An approved author-signed note for this week is published in Vietnamese (no machine translation is attached to the author's name).</p>
          <a href="${noteHrefVi}" class="btn btn-outline btn-sm">Read Vietnamese note (Tiếng Việt) →</a>`;
        if (olderNoteWrap) {
          olderNoteWrap.hidden = true;
          olderNoteWrap.innerHTML = "";
        }
      } else {
        if (mnTeaser) {
          mnTeaser.hidden = true;
          mnTeaser.innerHTML = "";
        }
        const olderCandidates = appNotes
          .filter((n) => String(n.week_start) < String(endMon) && (!n.author?.id || n.author.id === "huynh-tan-toi"))
          .slice()
          .sort((a, b) => String(b.week_start).localeCompare(String(a.week_start)));
        const olderNote = olderCandidates.find((n) => n.language === STATE.lang) || olderCandidates[0] || null;
        if (olderNoteWrap) {
          if (olderNote) {
            const oldHref = `ban-tin/${escHtml(olderNote.week_start)}/#ghi-chu-thu-hai`;
            olderNoteWrap.hidden = false;
            if (isVi) {
              const langNoteVi = olderNote.language !== "vi" ? ", bản tiếng Anh" : "";
              olderNoteWrap.innerHTML = `<a href="${oldHref}" class="author-link"><strong>Đọc ghi chú gần nhất của Huỳnh Tấn Tới</strong></a> (ngày ${escHtml(fmtDmyVi(olderNote.published_on))}, tuần ${escHtml(fmtWinVi(olderNote.week_start, olderNote.week_end))}${langNoteVi}).`;
            } else {
              const langNoteEn = olderNote.language === "vi" ? ", in Vietnamese" : "";
              olderNoteWrap.innerHTML = `<a href="${oldHref}" class="author-link"><strong>Read the latest signed note by Huynh Tan Toi</strong></a> (dated ${escHtml(olderNote.published_on)}, week ${escHtml(olderNote.week_start)} to ${escHtml(olderNote.week_end)}${langNoteEn}).`;
            }
          } else {
            olderNoteWrap.hidden = true;
            olderNoteWrap.innerHTML = "";
          }
        }
      }
    }

    setI18nDynamic(
      "aside_open_heading",
      openQ > 0 ? `${openQ} trong ${totQ} câu hỏi còn cần làm rõ` : `Cả ${totQ} câu hỏi đã có quy định`,
      openQ > 0 ? `${openQ} of ${totQ} legal questions remain open` : `All ${totQ} tracked questions codified`
    );
    if (openQ > 0) {
      setI18nDynamic(
        "aside_open_p1",
        `Ở lần rà soát văn bản ngày <strong>${escHtml(revFullVi)}</strong> (tách riêng với tuần báo chí ${escHtml(wkWinVi)}), có ${resQ} câu hỏi đã có quy định và <strong>${openQ}</strong> câu hỏi còn cần làm rõ (<code>${escHtml(openIds.join(", "))}</code>).${escHtml(lwTailVi)}`,
        `As of the <strong>${escHtml(revFullEn)}</strong> statutory review (separate from news week ${escHtml(endMon)} to ${escHtml(endSun)}), ${resQ} questions are codified and <strong>${openQ}</strong> remain open (<code>${escHtml(openIds.join(", "))}</code>).${escHtml(lwTailEn)}`
      );
    } else {
      setI18nDynamic(
        "aside_open_p1",
        `Ở lần rà soát văn bản ngày <strong>${escHtml(legalRevVi)}</strong> (tách riêng với tuần báo chí ${escHtml(wkWinVi)}), cả ${totQ} câu hỏi trong phạm vi theo dõi đều đã có quy định.`,
        `As of the <strong>${escHtml(legalRevIso)}</strong> statutory review (separate from news week ${escHtml(endMon)} to ${escHtml(endSun)}), all ${totQ} tracked questions have enacted rules within their defined scope.`
      );
    }
    setI18nDynamic(
      "aside_open_link",
      `Xem ${totQ} câu hỏi pháp lý`,
      `View all ${totQ} legal questions`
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
          const rngDisp = isVi && rngParts.length === 2
            ? fmtWinVi(rngParts[0].trim(), rngParts[1].trim(), true)
            : r.latest_week_range;
          return `<tr>
            <td><strong>${escHtml(isVi ? fmtDmyVi(cycIso) : cycIso)}</strong></td>
            <td>${escHtml(isVi ? fmtDmyVi(r.run_date) : r.run_date)}</td>
            <td><strong>v${escHtml(r.dataset_version)}</strong></td>
            <td class="num">${r.n_frozen_weeks}</td>
            <td class="num">${r.n_provisional_weeks}</td>
            <td class="num">${r.n_appended_weeks || 0}</td>
            <td>${escHtml(rngDisp)}</td>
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
            <div class="cl-head">${escHtml(c.version)} — ${escHtml(t)} <span class="cl-date">(${escHtml(isVi ? fmtDmyVi(c.date) : c.date)})</span></div>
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

  /* --- Comparative ASEAN & EU MiCA Legal Table --- */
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
          const jName = isVi ? (r.jurisdiction_name_vi || r.jurisdiction_name) : r.jurisdiction_name;
          const jReg = isVi ? (r.primary_regulator_vi || r.primary_regulator) : r.primary_regulator;
          const jCap = isVi ? (r.min_capital_rule_vi || r.min_capital_rule) : r.min_capital_rule;
          const jOwn = isVi ? (r.ownership_and_prudential_rule_vi || r.ownership_and_prudential_rule) : r.ownership_and_prudential_rule;
          const jCust = isVi ? (r.client_custody_segregation_vi || r.client_custody_segregation) : r.client_custody_segregation;
          const jTax = isVi ? (r.tax_and_travel_rule_vi || r.tax_and_travel_rule) : r.tax_and_travel_rule;
          const jSanc = isVi ? (r.unlicensed_sanctions_vi || r.unlicensed_sanctions) : r.unlicensed_sanctions;
          const jVer = isVi ? (r.verification_note_vi || r.verification_status) : r.verification_status;
          const chkDateDisp = isVi ? fmtDmyVi(r.last_checked_date) : r.last_checked_date;

          const lnkMain = r.primary_source_url
            ? `<a href="${escHtml(r.primary_source_url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${isVi ? "Mở văn bản gốc ↗" : "Primary text ↗"}</a>`
            : `<span>${isVi ? "Chưa có liên kết trực tiếp" : "Direct link unverified"}</span>`;
          const secLbl = r.jurisdiction_code === "ID"
            ? (isVi ? "Quy định thuế PMK 50/2025 ↗" : "PMK 50/2025 Tax ↗")
            : (isVi ? "Văn bản lưu ký / án lệ ↗" : "Custody / Case law ↗");
          const lnkCust = r.custody_source_url && r.custody_source_url !== r.primary_source_url
            ? ` · <a href="${escHtml(r.custody_source_url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${secLbl}</a>`
            : "";

          return `<tr class="pbi-click-row" onclick="openJurDrawer('${escHtml(r.jurisdiction_code)}')">
            <td><strong>${escHtml(jName)}</strong><br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(jReg)}</span></td>
            <td><strong>${escHtml(jCap)}</strong><br/><span style="font-size:11.5px;color:var(--ink-secondary);">${escHtml(jOwn)}</span></td>
            <td>${escHtml(jCust)}</td>
            <td>${escHtml(jTax)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${isVi ? "Chế tài" : "Sanctions"}: ${escHtml(jSanc)}</span></td>
            <td>${escHtml(r.source_clause_citation)}<br/><span style="font-size:11.5px;">${lnkMain}${lnkCust}</span></td>
            <td><span style="font-size:11.5px;">${escHtml(jVer)}</span><br/><span class="badge-neutral">${isVi ? "Kiểm tra" : "Checked"}: ${escHtml(chkDateDisp)}</span></td>
          </tr>`;
        })
        .join("");
    }

    const tbEnf = document.querySelector("#enfEventsTable tbody");
    if (tbEnf && Array.isArray(d.asean_enforcement)) {
      const enfSorted = d.asean_enforcement.slice().sort((a, b) => String(b.event_date).localeCompare(String(a.event_date)));
      tbEnf.innerHTML = enfSorted
        .map((e) => {
          const evDt = isVi ? fmtDmyVi(e.event_date) : e.event_date;
          const evCty = isVi ? (e.country_vi || e.country) : e.country;
          const evCat = isVi ? (e.action_category_vi || e.action_category) : e.action_category;
          const evSum = isVi ? (e.summary_vi || e.summary) : e.summary;
          const evSt = isVi ? (e.source_status_vi || e.source_verification_status) : e.source_verification_status;
          const lnk = e.verified_url
            ? `<a href="${escHtml(e.verified_url)}" target="_blank" rel="noopener">${isVi ? "Mở nguồn gốc ↗" : "Source link ↗"}</a><br/><span style="font-size:11px;color:var(--ink-muted);">${escHtml(evSt)}</span>`
            : `<span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(evSt || (isVi ? "Chưa có liên kết trực tiếp" : "Direct permalink unverified"))}</span>`;
          return `<tr>
            <td><strong>${escHtml(evDt)}</strong></td>
            <td><strong>${escHtml(evCty)}</strong> · <code>${escHtml(e.source_id)}</code></td>
            <td><span class="badge-phase">${escHtml(evCat)}</span></td>
            <td>${escHtml(evSum)}</td>
            <td>${lnk}</td>
          </tr>`;
        })
        .join("");
    }
  }

  /* --- 85 Listed Firms Capital Comparison (Zero "eligible for licensing" claims) --- */
  function evaluateFirmConditions(firm, reg) {
    const isFinTech = firm.sector_group === "BANK" || firm.sector_group === "BROKERAGE" || firm.sector_group === "TECH";
    const ch = Number(firm.charter_2024q3_bn) || 0;
    const eq = Number(firm.eq_2024q3_bn) || 0;
    const prof = Number(firm.trailing_profit_2024q3_bn) || 0;
    if (!isFinTech) {
      return { isControl: true, meetsAll: false, chOk: false, eqOk: false, profOk: false };
    }
    if (reg.vnRule) {
      const chOk = ch >= reg.vndBn;
      const profOk = prof > 0;
      return { isControl: false, meetsAll: chOk && profOk, chOk, eqOk: eq >= reg.vndBn, profOk };
    }
    const chOk = ch >= reg.vndBn;
    const eqOk = eq >= reg.vndBn;
    return { isControl: false, meetsAll: chOk && eqOk, chOk, eqOk, profOk: prof > 0 };
  }

  function renderSimRegimeButtons() {
    const wrap = document.getElementById("simRegimeBtns");
    if (!wrap) return;
    wrap.innerHTML = SIM_REGIMES.map((r, idx) => {
      const lbl = STATE.lang === "vi" ? r.vi : r.en;
      const cls = `sim-pill ${idx === STATE.simRegimeIdx ? "active" : ""}`;
      return `<button type="button" class="${cls}" onclick="setSimRegime(${idx})">${escHtml(lbl)}</button>`;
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
      if (evaluateFirmConditions(f, reg).meetsAll) {
        if (f.sector_group === "BANK") passBank++;
        else if (f.sector_group === "BROKERAGE") passBrok++;
        else if (f.sector_group === "TECH") passTech++;
      }
    });
    const passTot = passBank + passBrok + passTech;
    const pctFmt = (num, den) => fmtScoreLocale((100 * num) / den, 1) + "%";

    const condNote = reg.vnRule
      ? (isVi ? "Xét đồng thời 2 điều kiện: vốn điều lệ ≥ 10.000 tỷ đồng và lợi nhuận sau thuế 4 quý > 0" : "Evaluates 2 conditions jointly: charter ≥ 10,000B VND and 4Q net profit > 0")
      : (isVi ? `Xét điều kiện vốn: vốn điều lệ và vốn chủ sở hữu ≥ ${fmtScoreLocale(reg.vndBn)} tỷ đồng` : `Evaluates capital floor: charter and equity ≥ ${fmtScoreLocale(reg.vndBn)}B VND`);

    const statsEl = document.getElementById("simStatsStrip");
    if (statsEl) {
      statsEl.innerHTML = `
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Ngân hàng (trên 27 đơn vị)" : "Banks (of 27 firms)"}</div>
          <div class="sim-stat-val">${passBank}/27 <span style="font-size:13px;color:var(--ink-muted);">(${pctFmt(passBank, 27)})</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Công ty chứng khoán (trên 28 đơn vị)" : "Brokerages (of 28 firms)"}</div>
          <div class="sim-stat-val">${passBrok}/28 <span style="font-size:13px;color:var(--ink-muted);">(${pctFmt(passBrok, 28)})</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Doanh nghiệp công nghệ (trên 12 đơn vị)" : "Tech firms (of 12 firms)"}</div>
          <div class="sim-stat-val">${passTech}/12 <span style="font-size:13px;color:var(--ink-muted);">(${pctFmt(passTech, 12)})</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Cộng 3 ngành tài chính – công nghệ (trên 67 đơn vị, tách riêng 18 đối chứng)" : "Combined 3 sectors (of 67 firms, excluding 18 controls)"}</div>
          <div class="sim-stat-val">${passTot}/67 <span style="font-size:13px;color:var(--ink-muted);">(${pctFmt(passTot, 67)})</span></div>
          <div style="font-size:11.3px;color:var(--ink-muted);margin-top:3px;">${escHtml(condNote)}</div>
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
        const ev = evaluateFirmConditions(f, reg);
        let statusHtml = "";
        if (ev.isControl) {
          statusHtml = `<span class="badge-neutral">${isVi ? "Nhóm đối chứng" : "Control group"}</span>`;
        } else if (reg.vnRule) {
          const mainLbl = ev.meetsAll
            ? (isVi ? "Đạt cả 2 điều kiện so sánh" : "Meets both benchmark conditions")
            : (isVi ? "Chưa đạt đủ 2 điều kiện" : "Below joint benchmark");
          const subCond = isVi
            ? `Vốn ≥ 10.000 tỷ: ${ev.chOk ? "Đạt" : "Dưới mức"} · Lãi 4 quý > 0: ${ev.profOk ? "Đạt" : "Chưa đạt"}`
            : `Charter ≥ 10,000B: ${ev.chOk ? "Met" : "Below"} · 4Q profit > 0: ${ev.profOk ? "Met" : "Not met"}`;
          statusHtml = `<span class="${ev.meetsAll ? "badge-pass" : "badge-neutral"}">${escHtml(mainLbl)}</span><span class="cond-subnote">${escHtml(subCond)}</span>`;
        } else if (ev.meetsAll) {
          statusHtml = `<span class="badge-pass">${isVi ? "Đạt mức vốn so sánh" : "Meets capital benchmark"}</span>`;
        } else {
          statusHtml = `<span class="badge-neutral">${isVi ? "Dưới mức vốn so sánh" : "Below capital benchmark"}</span>`;
        }

        const loc = isVi ? "vi-VN" : "en-US";
        const eq = Number(f.eq_2024q3_bn).toLocaleString(loc, { maximumFractionDigits: 1 });
        const ch = Number(f.charter_2024q3_bn).toLocaleString(loc, { maximumFractionDigits: 1 });
        const pf = Number(f.trailing_profit_2024q3_bn).toLocaleString(loc, { maximumFractionDigits: 1 });
        const secDisp = (SECTOR_LABELS[f.sector_group] || { vi: f.sector_group, en: f.sector_group })[isVi ? "vi" : "en"];
        const pubDisp = isVi && f.public_date_2024q3 ? fmtDmyVi(f.public_date_2024q3) : (f.public_date_2024q3 || "—");
        const rawNote = isVi ? f.verified_pilot_consortium_note : (f.verified_pilot_consortium_note_en || f.verified_pilot_consortium_note);
        const note = rawNote
          ? `<span>${escHtml(rawNote)}</span>`
          : `<span style="color:var(--ink-muted);">${isVi ? "Chưa ghi nhận công bố dự án sàn riêng đến ngày 29/11/2026" : "No separate exchange filing recorded through 2026-11-29"}</span>`;
        return `<tr class="pbi-click-row" onclick="openFirmDrawer('${escHtml(f.ticker)}')">
          <td><strong>${escHtml(f.ticker)}</strong> <span style="font-size:11px;color:var(--ink-muted);">(${escHtml(f.exchange)})</span><br/><span style="font-size:11px;color:var(--ink-muted);">${escHtml(f.name_en)}</span></td>
          <td><span class="badge-phase">${escHtml(secDisp)}</span></td>
          <td>${escHtml(pubDisp)}</td>
          <td class="num">${eq}</td>
          <td class="num"><strong>${ch}</strong></td>
          <td class="num">${pf}</td>
          <td>${note}</td>
          <td class="num">${statusHtml}</td>
        </tr>`;
      })
      .join("");
  };

  /* --- 19 Legal Questions Table --- */
  window.setLedFilter = function (flt, btn) {
    STATE.ledFilter = flt;
    document.querySelectorAll("#ledFilterTabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderLedgerExplorer();
  };

  function renderLedgerExplorer() {
    const d = STATE.data;
    if (!d) return;
    const isVi = STATE.lang === "vi";
    const l19 = (d.ledger_19 || []).filter((r) => {
      if (STATE.ledFilter === "ALL") return true;
      if (STATE.ledFilter in LEDGER_STATUS) return r.adjudicated_status === STATE.ledFilter;
      return r.pillar === STATE.ledFilter;
    });

    const tb19 = document.querySelector("#ledger19Table tbody");
    if (tb19) {
      tb19.innerHTML = l19
        .map((r) => {
          const stDef = ledgerStatus(r);
          const stBadge = `<span class="${stDef.cls}">${escHtml(isVi ? stDef.vi : stDef.en)}</span>`;

          const qText = isVi ? (r.question_vi || r.sub_question) : r.sub_question;
          const topicChip = isVi && r.topic_vi ? `<div style="font-size:11.5px;color:var(--teal);font-weight:700;margin-bottom:2px;">${escHtml(r.topic_vi)}</div>` : "";
          const actorText = isVi ? (r.actor_vi || r.affected_actor) : r.affected_actor;
          const pilText = isVi ? (r.pillar_vi || PILLAR_LABELS[r.pillar]?.vi || r.pillar) : (PILLAR_LABELS[r.pillar]?.en || r.pillar);
          const openDt = isVi ? fmtDmyVi(r.open_date) : r.open_date;
          const openSrc = isVi ? (r.open_source_vi || r.open_source) : r.open_source;
          const resDoc = isVi ? (r.resolved_doc_clause_vi || r.resolved_doc_clause) : r.resolved_doc_clause;
          const partDoc = isVi ? (r.partial_doc_clause_vi || "") : "";
          const scopeTxt = isVi ? (r.scope_note_vi || r.scope_note) : r.scope_note;

          let dateClause = "";
          if (r.resolved_date) {
            const bDt = isVi ? fmtDmyVi(r.resolved_date) : r.resolved_date;
            const eDt = r.effective_date ? (isVi ? fmtDmyVi(r.effective_date) : r.effective_date) : "";
            dateClause = isVi
              ? ` <span style="font-size:11.5px;color:var(--ink-secondary);">(Ban hành: ${escHtml(bDt)}${eDt ? ` · Hiệu lực: ${escHtml(eDt)}` : ""})</span>`
              : ` <span style="font-size:11.5px;color:var(--ink-secondary);">(Issued: ${escHtml(bDt)}${eDt ? ` · Effective: ${escHtml(eDt)}` : ""})</span>`;
          }

          let resInfo = "";
          if (resDoc) {
            resInfo = `<strong>${escHtml(resDoc)}</strong>${dateClause}<br/><span style="font-size:11.8px;color:var(--ink-muted);">${escHtml(scopeTxt)}</span>`;
          } else if (partDoc) {
            resInfo = `<span style="font-size:12px;font-weight:600;color:var(--ink-secondary);">${escHtml(partDoc)}</span><br/><span style="font-size:11.8px;color:var(--ink-muted);">${escHtml(scopeTxt)}</span>`;
          } else {
            resInfo = `<span style="color:var(--ink-muted);">${escHtml(scopeTxt)}</span>`;
          }

          return `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
            <td><strong>${escHtml(r.question_id)}</strong></td>
            <td>${topicChip}<strong>${escHtml(qText)}</strong><br/><span style="font-size:11.8px;color:var(--ink-muted);">${isVi ? "Liên quan đến" : "Affected actor"}: ${escHtml(actorText)}</span></td>
            <td><span class="badge-phase">${escHtml(pilText)}</span></td>
            <td>${escHtml(openDt)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(openSrc)}</span></td>
            <td>${resInfo}</td>
            <td class="num">${stBadge}</td>
          </tr>`;
        })
        .join("");
    }
  }

  /* --- 1-Minute Automated Weekly Bulletin --- */
  function renderWeeklyReport() {
    const rep = STATE.data ? getAlignedReport() : STATE.report;
    const grid = document.getElementById("repNarrativeGrid");
    if (!grid) return;
    if (!rep) {
      ["lastQuestionAnswer", "changeDetails", "nextWeekQuestion"].forEach((hid) => {
        const el = document.getElementById(hid);
        if (el) el.hidden = true;
      });
      return;
    }

    const isVi = STATE.lang === "vi";
    const narVi = rep.narrative?.vi || {};
    const narEn = rep.narrative?.en || {};
    const nar = isVi ? narVi : narEn;
    const m = rep.metrics || {};
    const wkRangeVi = fmtWinVi(rep.week_start, rep.week_end, true);
    const closeMonIso = rep.closing_monday_cycle || addDaysIso(rep.week_end, 1);
    const closeMonVi = fmtDmyVi(closeMonIso);
    const dtStEl = document.getElementById("repDateStatus");
    if (dtStEl) {
      const fallbackEyebrowVi = `Bản tin tự động · Tuần ${wkRangeVi} · ${rep.is_provisional_week ? "Số liệu tạm tính" : "Bản nghiên cứu cố định"}`;
      dtStEl.textContent = isVi
        ? (narVi.eyebrow_line || narVi.date_status_line || fallbackEyebrowVi)
        : `Automated bulletin · Week ${rep.week_start} to ${rep.week_end} · ${rep.is_provisional_week ? "Provisional data" : "Fixed release"}`;
    }
    const cycEl = document.getElementById("repCycleInfo");
    if (cycEl) {
      cycEl.textContent = isVi ? `Kỳ công bố: ${closeMonVi}` : `Publication cycle: ${closeMonIso}`;
    }
    const hlEl = document.getElementById("repHeadline");
    if (hlEl) {
      const isZeroHeadline = Number(m.vn_daru) === 0 && Number(m.n_daru_stories) === 0 && Number(m.open_questions) > 0;
      hlEl.textContent = isVi
        ? (narVi.headline || (isZeroHeadline ? `Vì sao VN-DARU bằng 0 mà vẫn còn ${m.open_questions} câu hỏi pháp lý?` : "Báo chí viết gì về chính sách tài sản số tuần này?"))
        : (isZeroHeadline
            ? `Why is weekly VN-DARU 0 while ${m.open_questions} legal questions remain open?`
            : "What did newspapers cover on digital-asset policy this week?");
    }

    // Followup on previous period's published question (`#lastQuestionAnswer`)
    const lastQBox = document.getElementById("lastQuestionAnswer");
    const fu = nar.followup || null;
    if (lastQBox) {
      lastQBox.hidden = !fu;
      if (fu) {
        const lqEye = document.getElementById("lastQEyebrow");
        const lqHead = document.getElementById("lastQHeading");
        const lqBody = document.getElementById("lastQBody");
        const lqLnk = document.getElementById("lastQLink");
        if (lqEye) lqEye.textContent = fu.eyebrow || (isVi ? "Từ số liệu tuần" : "From weekly data");
        if (lqHead) lqHead.textContent = fu.heading || (isVi ? "Nhìn lại câu hỏi kỳ trước" : "Looking back at last week's question");
        if (lqBody) lqBody.textContent = fu.answer_text || "";
        if (lqLnk) {
          lqLnk.textContent = fu.link_label || (isVi ? "Xem câu hỏi tuần trước" : "View last week's question");
          lqLnk.setAttribute("href", fu.previous_rel_href || "ban-tin/");
        }
      }
    }

    // 1-minute story box (shown once, never repeating headline verbatim in body)
    const wsEl = document.getElementById("repWeekStoryStatic");
    const fwEl = document.getElementById("repFourWeekStatic");
    const lhEl = document.getElementById("repLegalWhyHeadingStatic");
    const lpEl = document.getElementById("repLegalWhyParaStatic");
    const leEl = document.getElementById("repLegalExampleStatic");
    const btnArtEl = document.getElementById("btnRepArticlesCta");
    const btnExEl = document.getElementById("btnRepOpenExampleQ");

    if (btnArtEl) {
      const nDaraCta = Number(m.n_dara_stories || 0);
      btnArtEl.textContent =
        nar.articles_cta_label ||
        (nDaraCta > 0
          ? (isVi ? `Đối chiếu ${nDaraCta} bài về chính sách` : `Cross-check ${nDaraCta} policy article${nDaraCta !== 1 ? "s" : ""}`)
          : (isVi ? "Xem số liệu 10 báo" : "View 10-newspaper counts"));
    }

    if (isVi) {
      if (wsEl) wsEl.textContent = narVi.week_story_para || "";
      if (fwEl) fwEl.textContent = narVi.four_week_para || "";
      if (lhEl) lhEl.textContent = narVi.legal_why_heading || "Tin báo chí trong tuần và rà soát văn bản pháp luật";
      if (lpEl) lpEl.textContent = narVi.legal_why_para || "";
      if (leEl) {
        const exP = narVi.legal_example_para || "";
        leEl.textContent = exP;
        leEl.style.display = exP ? "block" : "none";
      }
      if (btnExEl) {
        btnExEl.textContent = narVi.legal_cta_label || "Xem bảng câu hỏi pháp lý";
      }
    } else {
      const exRowEn = selectIllustrativeOpenQuestion(STATE.data);
      const lrIso = rep.legal_review?.reviewed_date || "unverified";
      if (wsEl) wsEl.textContent = narEn.lead_brief || "";
      if (fwEl) fwEl.textContent = "";
      if (lhEl) {
        lhEl.textContent = `Weekly press counts vs. statutory review (${m.open_questions} open of ${m.total_questions})`;
      }
      if (lpEl) {
        lpEl.textContent = `A single-week score reflects newspaper classification counts for that week. To determine which regulatory issues remain unresolved, the authors review enacted statutory instruments (as of ${lrIso}, ${m.open_questions} of ${m.total_questions} questions remain open).`;
      }
      if (leEl) {
        if (exRowEn && Number(m.open_questions) > 0) {
          leEl.textContent = `For example (${exRowEn.question_id}): ${exRowEn.sub_question}`;
          leEl.style.display = "block";
        } else {
          leEl.textContent = "";
          leEl.style.display = "none";
        }
      }
      if (btnExEl) {
        btnExEl.textContent = exRowEn && Number(m.open_questions) > 0 ? `Inspect ${exRowEn.question_id} & statutory basis` : "View 19 legal questions";
      }
    }

    // Expandable 13-week change explanation & incoming/outgoing 2-week math (`#changeDetails`)
    const chgDet = document.getElementById("changeDetails");
    const chgOk = Boolean(nar.change_available && nar.change_math && Array.isArray(nar.change_math.rows) && nar.change_math.rows.length === 2);
    if (chgDet) {
      chgDet.hidden = !chgOk;
      if (chgOk) {
        const cm = nar.change_math;
        const rOut = cm.rows[0];
        const rIn = cm.rows[1];
        const setTxt = (id, val) => {
          const el = document.getElementById(id);
          if (el) el.textContent = val ?? "";
        };
        setTxt("changeDetailsTitle", nar.change_title || "");
        setTxt("changeDetailsToggleLbl", cm.toggle_label || (isVi ? "Xem cách tính" : "See calculation"));
        setTxt("changeDetailsReason", nar.change_reason || "");
        setTxt("changeDetailsMeaningHead", nar.change_meaning_heading || (isVi ? "Điều này có ý nghĩa gì?" : "What does this mean?"));
        setTxt("changeDetailsMeaning", nar.change_meaning || "");
        setTxt("changeMathIntro", cm.intro || "");
        setTxt("changeOutRole", rOut.role);
        setTxt("changeOutWeek", rOut.week_label);
        setTxt("changeOutScore", rOut.score_fmt);
        setTxt("changeOutDaru", String(rOut.daru));
        setTxt("changeInRole", rIn.role);
        setTxt("changeInWeek", rIn.week_label);
        setTxt("changeInScore", rIn.score_fmt);
        setTxt("changeInDaru", String(rIn.daru));
        setTxt("changeMathFormula", cm.formula || "");
        const extraNote = [cm.rounding_note, cm.revision_note].filter(Boolean).join(" ").trim();
        const noteEl = document.getElementById("changeMathNote");
        if (noteEl) {
          noteEl.hidden = !extraNote;
          noteEl.textContent = extraNote;
        }
      }
    }

    // Next-Monday verifiable question & illustrative zero-score check (`#nextWeekQuestion`)
    const nextQBox = document.getElementById("nextWeekQuestion");
    const nq = nar.next_question || null;
    if (nextQBox) {
      nextQBox.hidden = !nq;
      if (nq) {
        const nqEye = document.getElementById("nextQEyebrow");
        const nqHead = document.getElementById("nextQHeading");
        const nqBody = document.getElementById("nextQBody");
        const nqSched = document.getElementById("nextQSchedule");
        const nqDet = document.getElementById("nextQTryZeroDetails");
        const nqTog = document.getElementById("nextQTryZeroToggle");
        const nqTry = document.getElementById("nextQTryZeroBody");
        if (nqEye) nqEye.textContent = nq.eyebrow || (isVi ? "Từ số liệu tuần" : "From weekly data");
        if (nqHead) nqHead.textContent = nq.heading || (isVi ? "Điều đáng xem vào thứ Hai tới" : "What to watch next Monday");
        if (nqBody) {
          nqBody.hidden = !nq.question_text;
          nqBody.textContent = nq.question_text || "";
        }
        if (nqSched) nqSched.textContent = nq.schedule_line || "";
        if (nqDet) nqDet.hidden = !nq.try_zero_body;
        if (nqTog) nqTog.textContent = nq.try_zero_toggle || (isVi ? "Thử tính nếu tuần tới vẫn 0 điểm" : "Illustrative check if next week scores 0");
        if (nqTry) nqTry.textContent = nq.try_zero_body || "";
      }
    }

    // Supporting structured blocks: (1) Four topic groups table; (2) Foreign news & Legal questions; (3) Where could numbers err?
    const tRows = Array.isArray(narVi.topic_rows) && narVi.topic_rows.length
      ? narVi.topic_rows
      : [
          { code: "SUB_licensing_Exo", label_vi: "Cấp phép và thí điểm (đã lọc tên doanh nghiệp)", label_en: "Firm-excluded licensing & pilot", note_vi: "Đã loại các bài nhắc tên 85 doanh nghiệp trong mẫu nghiên cứu.", week_score: m.sub_licensing_exo, ma13_score: m.ma13_sub_licensing_exo },
          { code: "SUB_tax_accounting", label_vi: "Thuế và kế toán", label_en: "Tax & accounting", note_vi: "Theo dõi bài về thuế chuyển nhượng, hạch toán và tách riêng tài sản khách hàng.", week_score: m.sub_tax_accounting, ma13_score: m.ma13_sub_tax_accounting },
          { code: "SUB_aml_fatf", label_vi: "Phòng, chống rửa tiền và FATF", label_en: "AML / FATF & supervision", note_vi: "Theo dõi bài về nhận biết khách hàng, thông tin đi kèm giao dịch và yêu cầu của FATF.", week_score: m.sub_aml_fatf, ma13_score: m.ma13_sub_aml_fatf },
          { code: "SUB_property_payment", label_vi: "Tài sản và thanh toán", label_en: "Civil property & payment", note_vi: "Theo dõi bài về tư cách tài sản dân sự, biện pháp bảo đảm và phương tiện thanh toán.", week_score: m.sub_property_payment, ma13_score: m.ma13_sub_property_payment },
        ];

    const topicTableHtml = `
      <div class="rep-card" style="grid-column: 1 / -1;">
        <div class="rep-card-tag">${isVi ? "Bốn nhóm chủ đề" : "Four topic groups"}</div>
        <div class="table-scroll" style="margin-top:6px;">
          <table class="data-table">
            <thead>
              <tr>
                <th>${isVi ? "Nhóm chủ đề" : "Topic group"}</th>
                <th class="num">${isVi ? "Điểm tuần" : "Week score"}</th>
                <th class="num">${isVi ? "Trung bình 13 tuần" : "13-week average"}</th>
              </tr>
            </thead>
            <tbody>
              ${tRows
                .map(
                  (tr) => `<tr>
                    <td><strong>${escHtml(isVi ? tr.label_vi : tr.label_en)}</strong>${isVi && tr.note_vi ? `<br/><span style="font-size:11.6px;color:var(--ink-muted);">${escHtml(tr.note_vi)}</span>` : ""}</td>
                    <td class="num"><strong>${fmtScoreLocale(tr.week_score)}</strong></td>
                    <td class="num">${fmtScoreLocale(tr.ma13_score)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
        <details style="margin-top:8px;font-size:12.2px;color:var(--ink-muted);">
          <summary style="cursor:pointer;color:var(--teal);font-weight:600;">${isVi ? "Xem định nghĩa tên biến" : "View variable codes"}</summary>
          <div style="margin-top:5px;">${tRows.map((tr) => `<code>${escHtml(tr.code)}</code>: ${escHtml(isVi ? tr.label_vi : tr.label_en)}`).join(" · ")}.</div>
        </details>
      </div>`;

    const fgnTxt = isVi
      ? (narVi.foreign_news_note || `Tuần này có ${m.n_foreign_stories || 0} bài về thị trường hoặc quy định ở nước ngoài. Những bài này nằm ngoài phạm vi VN-DARU.`)
      : `This week recorded ${m.n_foreign_stories || 0} articles on foreign digital-asset markets or regulations across the 10 outlets. Foreign coverage is excluded from VN-DARU by design.`;
    const legTxt = isVi
      ? (narVi.legal_status_note || "")
      : narEn.p3_regime_context || "";
    const guardTxt = isVi ? (narVi.p4_method_guard || "") : (narEn.p4_method_guard || "");

    grid.innerHTML =
      topicTableHtml +
      `<div class="rep-card">
        <div class="rep-card-tag">${isVi ? "Tin quốc tế" : "Foreign coverage"}</div>
        <p>${escHtml(fgnTxt)}</p>
      </div>
      <div class="rep-card">
        <div class="rep-card-tag">${isVi ? "Câu hỏi pháp lý" : "Tracked legal questions"}</div>
        <p>${escHtml(legTxt)}</p>
      </div>
      <div class="rep-card" style="grid-column: 1 / -1;">
        <div class="rep-card-tag">${isVi ? "Số liệu có thể sai ở đâu?" : "Where could the figures err?"}</div>
        <p>${escHtml(guardTxt)} <a href="#methodology" style="font-weight:600;">${isVi ? "Xem phương pháp và giới hạn →" : "Read methodology & limitations →"}</a></p>
      </div>`;

    // Articles for cross-checking (`Bài báo để đối chiếu` — VN-DARA rows sorted first, with filter when non-DARA rows are also present)
    const sigBox = document.getElementById("repSignalsBox");
    const allWkSigsRaw = Array.isArray(rep.week_signals) ? rep.week_signals : [];
    const daraAll = allWkSigsRaw.filter((s) => Number(s.is_vn_reg) === 1);
    const nonDaraAll = allWkSigsRaw.filter((s) => Number(s.is_vn_reg) !== 1);
    const orderedWkSigs = daraAll.concat(nonDaraAll);
    const totWkReg = Number(rep.week_signals_meta?.total_week_reg_candidates ?? orderedWkSigs.length);
    const capRows = Math.max(16, daraAll.length);
    const wkSigs = orderedWkSigs.slice(0, capRows);
    const shownDaraRows = wkSigs.filter((s) => Number(s.is_vn_reg) === 1);
    const shownNonDaraCount = wkSigs.length - shownDaraRows.length;
    const hasMixedGroups = shownDaraRows.length > 0 && shownNonDaraCount > 0;
    const activeFilter = hasMixedGroups && STATE.signalsFilter === "dara" ? "dara" : "all";
    const visibleRows = activeFilter === "dara" ? shownDaraRows : wkSigs;
    const isPartialWk = wkSigs.length < totWkReg;
    if (sigBox) {
      if (wkSigs.length > 0) {
        const headVi = isPartialWk
          ? `Một số bài để đối chiếu (tuần ${wkRangeVi} · hiển thị ${wkSigs.length}/${totWkReg})`
          : `Bài báo để đối chiếu (tuần ${wkRangeVi})`;
        const headEn = isPartialWk
          ? `Selected articles for reference (${rep.week_start} – ${rep.week_end} · ${wkSigs.length}/${totWkReg})`
          : `Articles for reference (${rep.week_start} – ${rep.week_end})`;
        const groupNoteVi = hasMixedGroups
          ? ` — ${shownDaraRows.length} bài đầu thuộc nhóm chính sách trong nước (VN-DARA), ${shownNonDaraCount} dòng còn lại nằm ngoài nhóm chính sách trong nước`
          : "";
        const groupNoteEn = hasMixedGroups
          ? ` — first ${shownDaraRows.length} row(s) belong to domestic policy (VN-DARA), remaining ${shownNonDaraCount} row(s) are outside domestic policy`
          : "";
        const filterHtml = hasMixedGroups
          ? `<div class="rep-sig-filters" role="group" aria-label="${isVi ? "Lọc danh sách bài đối chiếu" : "Filter reference articles"}">
              <button type="button" class="sig-filter-btn ${activeFilter === "all" ? "active" : ""}" aria-pressed="${activeFilter === "all" ? "true" : "false"}" onclick="setReportSignalsFilter('all')">${isVi ? `Tất cả (${wkSigs.length})` : `All (${wkSigs.length})`}</button>
              <button type="button" class="sig-filter-btn ${activeFilter === "dara" ? "active" : ""}" aria-pressed="${activeFilter === "dara" ? "true" : "false"}" onclick="setReportSignalsFilter('dara')">${isVi ? `Riêng nhóm chính sách VN-DARA (${shownDaraRows.length})` : `Policy group VN-DARA only (${shownDaraRows.length})`}</button>
            </div>`
          : "";
        sigBox.style.display = "block";
        sigBox.innerHTML = `
          <div class="rep-sig-head">
            <span>${escHtml(isVi ? headVi : headEn)}</span>
            <span style="font-weight:500;color:var(--ink-muted);">${escHtml(
              (isVi
                ? "Hai cột chỉ số phản ánh đúng nhãn của mô hình; gợi ý chủ đề lấy từ đường dẫn, không phải tiêu đề gốc"
                : "Index columns show exact model flags; topic hint is derived from URL slug") +
                (isVi ? groupNoteVi : groupNoteEn)
            )}</span>
          </div>
          ${filterHtml}
          <div class="table-scroll" style="margin-top:8px;">
            <table class="data-table">
              <thead>
                <tr>
                  <th>${isVi ? "Báo và ngày" : "Newspaper & date"}</th>
                  <th class="num">${isVi ? "Nhóm chính sách (VN-DARA)" : "Policy (VN-DARA)"}</th>
                  <th class="num">${isVi ? "Nhóm nêu điểm chưa rõ (VN-DARU)" : "Uncertainty (VN-DARU)"}</th>
                  <th>${isVi ? "Kết quả phân loại và đường dẫn" : "Model classification & URL"}</th>
                </tr>
              </thead>
              <tbody>
                ${visibleRows
                  .map((s) => {
                    const outTxt = isVi ? s.outlet_vi : s.outlet_en;
                    const dtTxt = isVi ? fmtDmyVi(s.pub_date) : s.pub_date;
                    const inDara = isVi
                      ? (s.in_dara_vi || (Number(s.is_vn_reg) === 1 ? "Có" : "Không"))
                      : (s.in_dara_en || (Number(s.is_vn_reg) === 1 ? "Yes" : "No"));
                    const inDaru = isVi
                      ? (s.in_daru_vi || (Number(s.is_daru) === 1 ? "Có" : "Không"))
                      : (s.in_daru_en || (Number(s.is_daru) === 1 ? "Yes" : "No"));
                    const statusTxt = isVi ? (s.index_status_vi || s.category_vi) : (s.index_status_en || s.category_en);
                    const hintTxt = isVi ? (s.topic_hint_vi || s.headline_vi) : (s.topic_hint_en || s.theme_en);
                    return `<tr>
                      <td style="white-space:nowrap;"><strong>${escHtml(outTxt)}</strong> · ${escHtml(dtTxt)}</td>
                      <td class="num"><span class="${Number(s.is_vn_reg) === 1 ? "badge-pass" : "badge-neutral"}">${escHtml(inDara)}</span></td>
                      <td class="num"><span class="${Number(s.is_daru) === 1 ? "badge-orange" : "badge-neutral"}">${escHtml(inDaru)}</span></td>
                      <td>${escHtml(statusTxt)}<br/><span style="font-size:11.8px;color:var(--ink-muted);">${escHtml(hintTxt)} · <a href="${escHtml(s.url)}" target="_blank" rel="noopener">${isVi ? "Mở bài báo ↗" : "Open article ↗"}</a></span></td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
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
            <td><strong>${escHtml(isVi ? o.name_vi : o.name_en)}</strong></td>
            <td class="num">${fmtIntLocale(o.tot_raw)}</td>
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
    const W = Math.max(260, wrap.clientWidth - 16);
    const H = Math.max(220, wrap.clientHeight - 16);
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
          label: STATE.lang === "vi" ? "VN-DARU từng tuần" : "Weekly VN-DARU",
          color: isDark ? "#64748b" : "#94a3b8",
          width: 1.0,
          values: activeDaru.slice(startIdx, endExcl),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU trung bình 13 tuần" : "VN-DARU (13-week average)",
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
          label: STATE.lang === "vi" ? "Tuần mới cập nhật (tạm tính)" : "Provisional extension",
          color: "#14b8a6",
          width: 2.35,
          values: rtConnected.slice(startIdx, endExcl),
        });
      }
    } else if (STATE.mode === "compare") {
      series = [
        { label: STATE.lang === "vi" ? "VN-DARU (10 báo trong nước)" : "VN-DARU (10 domestic newspapers)", color: isDark ? "#38bdf8" : "#0b2545", width: 2.2, values: rollingMeanNullable(activeDaru, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "VN-DARA (đưa tin về chính sách)" : "VN-DARA (policy coverage)", color: "#f59e0b", width: 1.85, values: rollingMeanNullable(wk.dara, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "GDELT 47 nguồn khác (cùng mô hình)" : "GDELT 47 domains (same classifier)", color: "#14b8a6", width: 1.75, values: rollingMeanNullable(wk.gdelt_excl10, win).slice(startIdx, endExcl) },
      ];
    } else if (STATE.mode === "subindices") {
      series = [
        { label: STATE.lang === "vi" ? "Cấp phép và thí điểm (đã lọc)" : "Licensing & pilot (filtered)", color: "#3b82f6", width: 2.2, values: rollingMeanNullable(wk.sub_lic, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "Phòng, chống rửa tiền và FATF" : "AML / FATF", color: "#a78bfa", width: 1.85, values: rollingMeanNullable(wk.sub_aml, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "Thuế và kế toán" : "Tax & accounting", color: "#f59e0b", width: 1.55, values: rollingMeanNullable(wk.sub_tax, win).slice(startIdx, endExcl) },
        { label: STATE.lang === "vi" ? "Tài sản và thanh toán" : "Property & payment", color: "#14b8a6", width: 1.55, values: rollingMeanNullable(wk.sub_prop, win).slice(startIdx, endExcl) },
      ];
    } else if (isLedgerMode) {
      series = [
        {
          label: STATE.lang === "vi" ? "Số câu hỏi pháp lý còn cần làm rõ (trên 19 câu)" : "Open legal questions (out of 19)",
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
    let lastTickLeft = Infinity;
    if (lastWIdx >= 0) {
      const endSunLast = addDaysIso(weeks[lastWIdx], 6);
      const lastTickLbl = isViAxis ? fmtDmyVi(endSunLast) : endSunLast;
      ctx.textAlign = "right";
      ctx.fillText(lastTickLbl, xRightEdge, H - 10);
      lastTickLeft = xRightEdge - ctx.measureText(lastTickLbl).width - 14;
    }
    const step = Math.max(1, Math.floor(weeks.length / 7));
    ctx.textAlign = "center";
    let prevTickRight = -Infinity;
    for (let i = 0; i < lastWIdx; i += step) {
      const tickLbl = weeks.length <= 26
        ? (isViAxis ? fmtDmyVi(weeks[i]) : weeks[i])
        : weeks[i].slice(0, 7);
      const cx = xOf(i);
      const hw = ctx.measureText(tickLbl).width / 2;
      if (cx + hw > lastTickLeft || cx - hw < prevTickRight + 10) continue;
      ctx.fillText(tickLbl, cx, H - 10);
      prevTickRight = cx + hw;
    }

    let legHtml = "";
    if (bandLo) {
      legHtml += `<span class="legend-item"><span class="legend-swatch" style="background:#38bdf8"></span>${STATE.lang === "vi" ? "Khoảng hậu nghiệm 95%" : "95% posterior interval"}</span>`;
    }
    legHtml += series
      .map((s) => `<span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${escHtml(s.label)}</span>`)
      .join("");
    document.getElementById("chartLegend").innerHTML = legHtml;

    CHART_GEOM = {
      pad, pw, ph, weeks, startIdx, series, evMap,
      rawActiveDaru: activeDaru.slice(startIdx, endExcl),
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
    const pad = { l: Math.min(335, Math.floor(W * 0.44)), r: Math.min(150, Math.floor(W * 0.22)), t: 28, b: 36 };
    const pw = Math.max(90, W - pad.l - pad.r);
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
      ctx.font = "11px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(lbl, pad.l - 10, cy + 4);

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
      ctx.font = "bold 10.4px sans-serif";
      ctx.textAlign = "left";
      const loS = fmtScoreLocale(r.eti_lo !== undefined ? r.eti_lo : r.beta - 1.96 * psd, 3);
      const hiS = fmtScoreLocale(r.eti_hi !== undefined ? r.eti_hi : r.beta + 1.96 * psd, 3);
      ctx.fillText(`${fmtScoreLocale(r.beta, 3)} [${loS}; ${hiS}]`, Math.max(ciR, x1) + 6, cy + 4);
    });

    document.getElementById("chartLegend").innerHTML =
      STATE.lang === "vi"
        ? `<span>Thanh ngang biểu thị trung vị hậu nghiệm và khoảng hậu nghiệm 95% theo đơn vị độ lệch chuẩn (SD); vùng xanh là ngưỡng tương đương thực tiễn ROPE ±0,10 SD cho hệ số hồi quy.</span>`
        : `<span>Bars and whiskers display posterior medians and 95% posterior intervals in SD units; the shaded band marks the ±0.10 SD ROPE for regression slopes.</span>`;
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
      const { pad, pw, weeks, series, evMap, rawActiveDaru, openQ, ciLo, ciHi, nDaru, nDara, isLedgerMode } = CHART_GEOM;
      if (mx < pad.l || mx > pad.l + pw) {
        STATE.hoverIdx = null;
        tip.style.display = "none";
        renderChart();
        return;
      }
      const idx = Math.round(((mx - pad.l) / Math.max(1, pw)) * (weeks.length - 1));
      if (idx < 0 || idx >= weeks.length) return;
      if (STATE.hoverIdx !== idx) {
        STATE.hoverIdx = idx;
        renderChart();
      }
      const isViTip = STATE.lang === "vi";
      const monIso = weeks[idx];
      const sunIso = addDaysIso(monIso, 6);
      const wkRange = isViTip ? fmtWinVi(monIso, sunIso, true) : `${monIso} to ${sunIso}`;
      const totQNow = STATE.data?.meta?.total_questions_now || 19;
      const rawWkScore = rawActiveDaru?.[idx];
      let html = "";

      if (!isLedgerMode) {
        if (rawWkScore === null || rawWkScore === undefined || Number.isNaN(Number(rawWkScore))) {
          html += `<div style="font-weight:700;color:#fde68a;">${isViTip ? "Chưa có số liệu cho tuần này." : "No data available for this week."}</div>`;
        } else {
          const leadLine = isViTip
            ? `Tuần ${wkRange} · VN-DARU ${fmtScoreLocale(rawWkScore)} điểm · ${nDaru?.[idx] ?? 0} bài nêu điểm chưa rõ trong ${nDara?.[idx] ?? 0} bài về chính sách.`
            : `Week ${wkRange} · VN-DARU ${fmtScoreLocale(rawWkScore)} points · ${nDaru?.[idx] ?? 0} uncertainty articles out of ${nDara?.[idx] ?? 0} policy articles.`;
          html += `<div style="font-weight:700;margin-bottom:4px;color:#38bdf8;">${escHtml(leadLine)}</div>`;
        }
      } else {
        html += `<div style="font-weight:700;margin-bottom:4px;color:#38bdf8;">${isViTip ? `Tuần ${wkRange}` : `Week ${wkRange}`}</div>`;
      }

      series.forEach((s) => {
        const val = s.values[idx];
        const vStr = val === null || val === undefined || Number.isNaN(Number(val))
          ? (isViTip ? "Chưa có số liệu cho tuần này." : "No data for this week.")
          : isLedgerMode
          ? `${val} / ${totQNow}`
          : `${fmtScoreLocale(val)}${isViTip ? " điểm" : ""}`;
        html += `<div>${escHtml(s.label)}: <strong>${escHtml(vStr)}</strong></div>`;
      });

      if (!isLedgerMode && ciLo && ciLo[idx] !== null && ciLo[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;margin-top:2px;">${isViTip ? "Khoảng hậu nghiệm 95% của tuần" : "Weekly 95% posterior interval"}: <strong>${fmtScoreLocale(ciLo[idx])} – ${fmtScoreLocale(ciHi[idx])}</strong></div>`;
      }
      if (!isLedgerMode && openQ && openQ[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;">${isViTip ? "Câu hỏi pháp lý cần làm rõ" : "Open legal questions"}: <strong>${openQ[idx]} / ${totQNow}</strong></div>`;
      }
      if (evMap[idx]) {
        const evTxt = isViTip ? evMap[idx].vi : evMap[idx].en;
        html += `<div style="margin-top:5px;padding-top:4px;border-top:1px solid #334155;color:#fde68a;">${escHtml(evTxt)}</div>`;
      }

      tip.innerHTML = html;
      tip.style.display = "block";
      const leftPos = mx + 18 + 290 > rect.width ? mx - 295 : mx + 16;
      tip.style.left = Math.max(8, leftPos) + "px";
      tip.style.top = Math.max(8, Math.min(rect.height - 145, my - 20)) + "px";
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
    window.addEventListener("resize", () => {
      updateHeaderScrollOffset();
      renderMonthlyPrimerChart();
      renderChart();
      renderPbiTrendVisual();
    });
  }

  /* =========================================================================
     INTERACTIVE CROSS-FILTERING DASHBOARD
     ========================================================================= */
  const OUTLET_NAMES = {
    BaoChinhPhu: { vi: "Báo Chính phủ", en: "Bao Chinh phu", col: "#ef4444" },
    CafeF: { vi: "CafeF", en: "CafeF", col: "#2563eb" },
    VnEconomy: { vi: "VnEconomy", en: "VnEconomy", col: "#0ea5e9" },
    TinNhanhCK: { vi: "Tin Nhanh Chứng Khoán", en: "Tin Nhanh CK", col: "#6366f1" },
    TuoiTre: { vi: "Tuổi Trẻ", en: "Tuoi Tre", col: "#14b8a6" },
    ThanhNien: { vi: "Thanh Niên", en: "Thanh Nien", col: "#10b981" },
    DanTri: { vi: "Dân Trí", en: "Dan Tri", col: "#f59e0b" },
    VietNamNet: { vi: "VietNamNet", en: "VietNamNet", col: "#d97706" },
    NhanDan: { vi: "Nhân Dân", en: "Nhan Dan", col: "#dc2626" },
    VTV: { vi: "VTV News", en: "VTV News", col: "#8b5cf6" },
  };

  const PILLAR_SPECS = [
    { key: "Licensing_Sandbox", wkCol: "sub_lic", vi: "Cấp phép và thí điểm (đã lọc)", en: "Licensing & pilot (filtered)", col: "#2563eb" },
    { key: "AML_FATF", wkCol: "sub_aml", vi: "Phòng, chống rửa tiền và FATF", en: "AML / FATF", col: "#7c3aed" },
    { key: "Tax_Accounting", wkCol: "sub_tax", vi: "Thuế và kế toán", en: "Tax & accounting", col: "#f59e0b" },
    { key: "Property_Payment", wkCol: "sub_prop", vi: "Tài sản và thanh toán", en: "Property & payment", col: "#14b8a6" },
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
          return `<button type="button" class="pbi-chiclet ${STATE.pbi.year === y ? "active" : ""}" onclick="setPbiYear('${y}')">${lbl}</button>`;
        })
        .join("");
    }
    const rgEl = document.getElementById("pbiRegimeSlicers");
    if (rgEl) {
      rgEl.innerHTML = PBI_REGIMES.map(
        (r) => `<button type="button" class="pbi-chiclet ${STATE.pbi.regime === r.code ? "active" : ""}" onclick="setPbiRegime('${r.code}')">${isVi ? r.vi : r.en}</button>`
      ).join("");
    }

    const chips = [];
    if (STATE.pbi.year !== "ALL") chips.push(`<span class="pbi-chip" onclick="clearPbiDim('year')">${isVi ? "Năm" : "Year"}: ${STATE.pbi.year} ✕</span>`);
    if (STATE.pbi.regime !== "ALL") {
      const ro = PBI_REGIMES.find((x) => x.code === STATE.pbi.regime);
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('regime')">${escHtml(ro ? (isVi ? ro.vi : ro.en) : STATE.pbi.regime)} ✕</span>`);
    }
    if (STATE.pbi.lockedPeriod) chips.push(`<span class="pbi-chip" onclick="clearPbiDim('period')">${escHtml(STATE.pbi.lockedPeriod)} ✕</span>`);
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

    const muUOutlet = Number(d.meta?.mu_rate_daru_per10k);
    idxs.forEach((i) => {
      let v = activeSeries[i];
      if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
        const cU = cube[STATE.pbi.outlet].daru[i] || 0;
        const cTot = Number(cube[STATE.pbi.outlet].tot[i] || 0);
        v = cTot > 0 && Number.isFinite(muUOutlet) && muUOutlet > 0
          ? +((1000000 * cU) / (cTot * muUOutlet)).toFixed(2)
          : null;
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

    const meanVal = cntVal > 0 ? sumVal / cntVal : null;
    const ledPool = (d.ledger_19 || []).filter((r) => !STATE.pbi.pillar || r.pillar === STATE.pbi.pillar);
    const nOpen = ledPool.filter((r) => r.adjudicated_status === "OPEN").length;
    const nPend = ledPool.filter((r) => r.adjudicated_status === "PENDING_CONFIRMATION").length;
    const nRes = ledPool.length - nOpen - nPend;

    const kpiRow = document.getElementById("pbiKpiRow");
    if (kpiRow) {
      kpiRow.innerHTML = `
        <div class="pbi-kpi-tile">
          <div class="pbi-kpi-t-lbl">${isVi ? "Điểm trung bình kỳ đang lọc" : "Filtered period mean"}</div>
          <div class="pbi-kpi-t-val">${meanVal !== null ? fmtScoreLocale(meanVal, 1) : "—"}</div>
          <div class="pbi-kpi-t-sub">${idxs.length} ${isVi ? "tuần" : "weeks"} (${nZero} ${isVi ? "tuần = 0" : "zero weeks"})</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#dc2626;">
          <div class="pbi-kpi-t-lbl">${isVi ? "Bài nêu điểm chưa rõ" : "Uncertainty articles"}</div>
          <div class="pbi-kpi-t-val">${fmtIntLocale(sumDaruStories)}</div>
          <div class="pbi-kpi-t-sub">${isVi ? `Trong ${fmtIntLocale(sumDaraStories)} bài về chính sách` : `Out of ${fmtIntLocale(sumDaraStories)} policy articles`}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#f59e0b;" onclick="${peakWk !== "--" ? `openWeekDrawer('${peakWk}')` : ""}">
          <div class="pbi-kpi-t-lbl">${isVi ? "Tuần có điểm cao nhất" : "Highest week in filter"}</div>
          <div class="pbi-kpi-t-val">${peakVal >= 0 ? fmtScoreLocale(peakVal, 1) : "—"}</div>
          <div class="pbi-kpi-t-sub">${peakWk !== "--" ? (isVi ? `Tuần ${fmtWinVi(peakWk, addDaysIso(peakWk, 6))}` : `${peakWk} → ${addDaysIso(peakWk, 6)}`) : "—"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#14b8a6;" onclick="setPbiMatrixTab('ledger')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Câu hỏi pháp lý trong nhóm" : "Legal questions in group"}</div>
          <div class="pbi-kpi-t-val">${isVi ? `${nOpen} mở / ${nRes} đã quy định` : `${nOpen} Open / ${nRes} Codified`}</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Theo nhóm chủ đề đang chọn" : "Within active topic filter"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#475569;">
          <div class="pbi-kpi-t-lbl">${isVi ? "Đường dẫn trong sơ đồ trang" : "Sitemap URLs"}</div>
          <div class="pbi-kpi-t-val">${fmtIntLocale(Math.round(sumRawUrls / 1000))}${isVi ? " nghìn" : "k"}</div>
          <div class="pbi-kpi-t-sub">${fmtIntLocale(sumRawUrls)} ${isVi ? "đường dẫn" : "URLs"}</div>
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
    const W = Math.max(240, wrap.clientWidth);
    const H = Math.max(180, wrap.clientHeight);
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
      if (outObj) suffix += ` · ${outObj[isVi ? "vi" : "en"]}`;
      if (pilObj) suffix += ` · ${pilObj[isVi ? "vi" : "en"]}`;
      tTitle.textContent = (isVi ? "Điểm trung bình theo kỳ đang lọc" : "Period mean index") + suffix;
    }

    const muUTrend = Number(d.meta?.mu_rate_daru_per10k);
    const muATrend = Number(d.meta?.mu_rate_dara_per10k);
    let buckets = [];
    if (STATE.pbi.gran === "quarter") {
      const qMap = new Map();
      timeIdxs.forEach((i) => {
        const q = weekToQuarter(wk.week[i]);
        if (!qMap.has(q)) qMap.set(q, []);
        qMap.get(q).push(i);
      });
      qMap.forEach((arr, q) => {
        const vals = [];
        arr.forEach((i) => {
          if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
            const cU = cube[STATE.pbi.outlet].daru[i] || 0;
            const cT = Number(cube[STATE.pbi.outlet].tot[i] || 0);
            if (cT > 0 && Number.isFinite(muUTrend) && muUTrend > 0) {
              vals.push((1000000 * cU) / (cT * muUTrend));
            }
            return;
          }
          const src = pilObj ? wk[pilObj.wkCol] : wk.active_daru || wk.bbd;
          vals.push(src[i] || 0);
        });
        const daraVals = [];
        arr.forEach((i) => {
          if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
            const cA = cube[STATE.pbi.outlet].dara[i] || 0;
            const cT = Number(cube[STATE.pbi.outlet].tot[i] || 0);
            if (cT > 0 && Number.isFinite(muATrend) && muATrend > 0) {
              daraVals.push((1000000 * cA) / (cT * muATrend));
            }
            return;
          }
          daraVals.push(wk.dara[i] || 0);
        });
        const meanV = vals.length > 0 ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
        const meanA = daraVals.length > 0 ? daraVals.reduce((a, b) => a + b, 0) / daraVals.length : 0;
        buckets.push({ key: q, val: +meanV.toFixed(1), line: +meanA.toFixed(1), repWeek: wk.week[arr[arr.length - 1]] });
      });
    } else {
      buckets = timeIdxs.map((i) => {
        let v = 0, a = 0;
        if (STATE.pbi.outlet && cube[STATE.pbi.outlet]) {
          const cU = cube[STATE.pbi.outlet].daru[i] || 0;
          const cA = cube[STATE.pbi.outlet].dara[i] || 0;
          const cT = Number(cube[STATE.pbi.outlet].tot[i] || 0);
          v = cT > 0 && Number.isFinite(muUTrend) && muUTrend > 0 ? (1000000 * cU) / (cT * muUTrend) : 0;
          a = cT > 0 && Number.isFinite(muATrend) && muATrend > 0 ? (1000000 * cA) / (cT * muATrend) : 0;
        } else {
          const src = pilObj ? wk[pilObj.wkCol] : wk.active_daru || wk.bbd;
          v = src[i] || 0;
          a = wk.dara[i] || 0;
        }
        return { key: wk.week[i], sunKey: addDaysIso(wk.week[i], 6), nDaru: wk.n_daru?.[i] ?? 0, nDara: wk.n_dara?.[i] ?? 0, val: +v.toFixed(1), line: +a.toFixed(1), repWeek: wk.week[i] };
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
        const endLast = addDaysIso(bLast.key, 6);
        lastLbl = isVi ? fmtDmyVi(endLast) : endLast;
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
        lbl = buckets.length <= 26 ? (isVi ? fmtDmyVi(buckets[i].key) : buckets[i].key) : buckets[i].key.slice(0, 7);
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
      if (STATE.pbi.gran !== "quarter") {
        const bSunIso = b.sunKey || addDaysIso(b.key, 6);
        const rng = isVi ? fmtWinVi(b.key, bSunIso, true) : `${b.key} to ${bSunIso}`;
        tip.innerHTML = isVi
          ? `<div style="font-weight:700;color:#fde047;">Tuần ${escHtml(rng)} · VN-DARU ${fmtScoreLocale(b.val, 1)} điểm</div><div>${b.nDaru} bài nêu điểm chưa rõ trong ${b.nDara} bài về chính sách · VN-DARA: ${fmtScoreLocale(b.line, 1)}</div>`
          : `<div style="font-weight:700;color:#fde047;">Week ${escHtml(rng)} · VN-DARU ${fmtScoreLocale(b.val, 1)} pts</div><div>${b.nDaru} uncertainty / ${b.nDara} policy articles · VN-DARA: ${fmtScoreLocale(b.line, 1)}</div>`;
      } else {
        const headLbl = b.key === "2026Q4" ? (isVi ? "2026Q4* (có số liệu tạm tính)" : "2026Q4* (provisional)") : b.key;
        tip.innerHTML = `
          <div style="font-weight:700;color:#fde047;">${escHtml(headLbl)}</div>
          <div>VN-DARU: <strong>${fmtScoreLocale(b.val, 1)}</strong></div>
          <div>VN-DARA: <strong>${fmtScoreLocale(b.line, 1)}</strong></div>`;
      }
      tip.style.display = "block";
      tip.style.left = Math.max(8, Math.min(rect.width - 230, mx + 12)) + "px";
      tip.style.top = Math.max(8, my - 34) + "px";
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
        const cntTxt = isVi
          ? `${it.u} bài chưa rõ <span style="color:var(--ink-muted);font-weight:400;">/ ${it.a}</span>`
          : `${it.u} DARU <span style="color:var(--ink-muted);font-weight:400;">/ ${it.a}</span>`;
        return `<div class="pbi-ob-row ${cls}" onclick="togglePbiOutlet('${it.code}')">
          <div class="pbi-ob-name" title="${escHtml(it.name)}">${escHtml(it.name)}</div>
          <div class="pbi-ob-track"><div class="pbi-ob-fill" style="width:${pct.toFixed(1)}%;background:${it.col};"></div></div>
          <div class="pbi-ob-num">${cntTxt}</div>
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
    const rawTotAvg = vals.reduce((a, b) => a + b.avg, 0);
    const hasPosAvg = rawTotAvg > 1e-6;
    const totAvg = Math.max(1e-6, rawTotAvg);

    let cumAngle = -Math.PI / 2;
    const cx = 90, cy = 90, R = 74, rIn = 46;
    const paths = vals
      .map((v) => {
        const frac = hasPosAvg ? Math.max(0.01, v.avg / totAvg) : 0.25;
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
        return `<path d="${dPath}" fill="${v.col}" class="pbi-slice ${cls}" onclick="togglePbiPillar('${v.key}')"><title>${escHtml(isVi ? v.vi : v.en)}: ${fmtScoreLocale(v.avg, 1)}</title></path>`;
      })
      .join("");

    const centerLbl = isVi ? "4 nhóm chủ đề" : "4 topic groups";
    svgWrap.innerHTML = `<svg viewBox="0 0 180 180" role="img" aria-label="${isVi ? "Tỷ trọng giữa bốn nhóm chủ đề" : "Relative share across four topic groups"}">
      ${paths}
      <text x="90" y="92" text-anchor="middle" fill="var(--ink)" font-size="11" font-weight="700">${escHtml(centerLbl)}</text>
    </svg>`;

    legWrap.innerHTML = vals
      .map((v) => {
        const shareStr = hasPosAvg ? `${fmtScoreLocale((100 * v.avg) / totAvg, 1)}%` : "—";
        const cls = STATE.pbi.pillar ? (STATE.pbi.pillar === v.key ? "selected" : "dimmed") : "";
        return `<div class="pbi-dleg-item ${cls}" onclick="togglePbiPillar('${v.key}')">
          <span style="display:inline-flex;align-items:center;gap:7px;font-weight:700;">
            <span style="width:10px;height:10px;border-radius:50%;background:${v.col};display:inline-block;"></span>
            ${escHtml(isVi ? v.vi : v.en)}
          </span>
          <span style="font-variant-numeric:tabular-nums;font-weight:700;">${fmtScoreLocale(v.avg, 1)} <span style="color:var(--ink-muted);font-weight:400;">(${shareStr})</span></span>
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
        <thead><tr><th>${isVi ? "Mã" : "Code"}</th><th>${isVi ? "Câu hỏi" : "Question"}</th><th>${isVi ? "Nhóm chủ đề" : "Topic"}</th><th class="num">${isVi ? "Trạng thái" : "Status"}</th></tr></thead>
        <tbody>${rows
          .map((r) => {
            const stDef = ledgerStatus(r);
            const qTxt = isVi ? (r.question_vi || r.sub_question) : r.sub_question;
            const pilTxt = isVi ? (r.pillar_vi || PILLAR_LABELS[r.pillar]?.vi || r.pillar) : (PILLAR_LABELS[r.pillar]?.en || r.pillar);
            return `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
              <td><strong>${escHtml(r.question_id)}</strong></td>
              <td>${escHtml(qTxt)}</td>
              <td><span class="badge-phase">${escHtml(pilTxt)}</span></td>
              <td class="num"><span class="${stDef.cls}">${escHtml(isVi ? stDef.vi : stDef.en)}</span></td>
            </tr>`;
          })
          .join("")}</tbody></table>`;
    } else {
      const sigPool = (STATE.report?.recent_signals || []).filter(
        (s) => !STATE.pbi.outlet || s.outlet_code === STATE.pbi.outlet
      );
      if (!sigPool.length) {
        box.innerHTML = `<div style="padding:14px;color:var(--ink-muted);">${
          isVi
            ? "Không tìm thấy bài nào. Thử chọn thêm báo hoặc mở rộng khoảng thời gian."
            : "No articles found. Try selecting additional newspapers or widening the date range."
        }</div>`;
      } else {
        box.innerHTML = `<div style="padding:6px 10px;font-size:11.8px;color:var(--ink-muted);">${
          isVi ? "Một số bài để đối chiếu (tách riêng nhãn chỉ số của mô hình và chủ đề gợi ý từ đường dẫn)" : "Selected articles for reference (model index flags separated from URL topic hints)"
        }</div><table class="data-table">
          <thead><tr><th>${isVi ? "Ngày" : "Date"}</th><th>${isVi ? "Báo" : "Newspaper"}</th><th class="num">VN-DARA</th><th class="num">VN-DARU</th><th>${isVi ? "Phân loại của mô hình & gợi ý đường dẫn" : "Model classification & URL hint"}</th><th class="num">${isVi ? "Liên kết" : "Link"}</th></tr></thead>
          <tbody>${sigPool
            .map((s) => {
              const st = isVi ? (s.index_status_vi || s.category_vi) : (s.index_status_en || s.category_en);
              const hl = isVi ? (s.topic_hint_vi || s.headline_vi) : (s.topic_hint_en || s.theme_en);
              const outNm = isVi ? s.outlet_vi : s.outlet_en;
              const dtDisp = isVi ? fmtDmyVi(s.pub_date) : s.pub_date;
              const daraLbl = isVi ? (Number(s.is_vn_reg) === 1 ? "Có" : "Không") : (Number(s.is_vn_reg) === 1 ? "Yes" : "No");
              const daruLbl = isVi ? (Number(s.is_daru) === 1 ? "Có" : "Không") : (Number(s.is_daru) === 1 ? "Yes" : "No");
              return `<tr>
                <td style="white-space:nowrap;">${escHtml(dtDisp)}</td>
                <td><strong>${escHtml(outNm)}</strong></td>
                <td class="num">${escHtml(daraLbl)}</td>
                <td class="num">${escHtml(daruLbl)}</td>
                <td>${escHtml(st)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(hl)}</span></td>
                <td class="num"><a href="${escHtml(s.url)}" target="_blank" rel="noopener">↗</a></td>
              </tr>`;
            })
            .join("")}</tbody></table>`;
      }
    }
  }

  /* --- Detail Drawers (100% localized in Vietnamese & English) --- */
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
    const valUStr = valU !== null && valU !== undefined ? fmtScoreLocale(valU) : (isVi ? "Chưa có số liệu cho tuần này." : "No data");
    const valAStr = valA !== null && valA !== undefined ? fmtScoreLocale(valA) : (isVi ? "Chưa có số liệu cho tuần này." : "No data");

    openDrawer(
      isVi ? `Chi tiết tuần dữ liệu · Kỳ ${fmtDmyVi(closeMonStr)}` : `Weekly data details · Cycle ${closeMonStr}`,
      `${periodLbl && periodLbl !== wkStr ? periodLbl + " · " : ""}${isVi ? `Tuần ${fmtWinVi(wkStr, sunStr, true)} (tuần thứ ${idx + 1})` : `Week ${wkStr} to ${sunStr} (#${idx + 1})`}`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>VN-DARU</span><strong>${escHtml(valUStr)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Khoảng hậu nghiệm 95%" : "95% posterior interval"}</span><strong>${fmtScoreLocale(wk.ci_lo[idx] ?? 0, 1)} – ${fmtScoreLocale(wk.ci_hi[idx] ?? 0, 1)}</strong></div>
        <div class="pbi-d-box"><span>VN-DARA</span><strong>${escHtml(valAStr)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Câu hỏi pháp lý cần làm rõ" : "Open legal questions"}</span><strong>${wk.open_q[idx]} / 19</strong></div>
      </div>
      <div class="pbi-d-sec">${isVi ? "Số bài của từng báo trong tuần" : "Counts across 10 national newspapers"}</div>
      <table class="data-table"><thead><tr><th>${isVi ? "Báo" : "Newspaper"}</th><th class="num">${isVi ? "Đường dẫn sơ đồ trang" : "Sitemap URLs"}</th><th class="num">${isVi ? "Bài về chính sách" : "Policy"}</th><th class="num">${isVi ? "Bài nêu điểm chưa rõ" : "Uncertainty"}</th></tr></thead>
      <tbody>${outRows.map((o) => `<tr><td><strong>${escHtml(o.name)}</strong></td><td class="num">${fmtIntLocale(o.tot)}</td><td class="num">${o.dara}</td><td class="num"><strong>${o.daru}</strong></td></tr>`).join("")}</tbody></table>`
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
    const nW = d.weekly?.week?.length || 308;
    const shareHtml = totA > 0
      ? `<strong>${fmtScoreLocale((100 * totU) / totA, 1)}%</strong>`
      : `<strong>—</strong><div style="font-size:11.3px;color:var(--ink-muted);margin-top:3px;">${isVi ? "Không tính được tỷ lệ vì không có bài trong nhóm này." : "Share cannot be computed because there are zero articles in this group."}</div>`;

    openDrawer(
      isVi ? "Thống kê theo từng báo" : "Newspaper summary",
      `${OUTLET_NAMES[code][isVi ? "vi" : "en"]} (${code})`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>${isVi ? `Số đường dẫn sơ đồ trang (${nW} tuần)` : `Total sitemap URLs (${nW}w)`}</span><strong>${fmtIntLocale(totRaw)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Bài về chính sách" : "Policy articles"}</span><strong>${fmtIntLocale(totA)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Bài nêu điểm chưa rõ" : "Uncertainty articles"}</span><strong>${fmtIntLocale(totU)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tỷ lệ trong nhóm bài chính sách" : "Share within policy articles"}</span>${shareHtml}</div>
      </div>`
    );
  };

  window.openQuestionDrawer = function (qid) {
    const d = STATE.data;
    const r = (d?.ledger_19 || []).find((x) => x.question_id === qid);
    if (!r) return;
    const isVi = STATE.lang === "vi";
    const stDef = ledgerStatus(r);
    const revDateRaw = d?.meta?.legal_ledger_vn_reviewed_date;
    const updRaw = (r.watch_sources || []).length ? d?.meta?.legal_watch?.checked_on : "";
    const revDateDisp = revDateRaw
      ? (isVi
          ? `${fmtDmyVi(revDateRaw)}${updRaw ? `, cập nhật ngày ${fmtDmyVi(updRaw)}` : ""}`
          : `${revDateRaw}${updRaw ? `, updated ${updRaw}` : ""}`)
      : (isVi ? "chưa xác minh" : "unverified");
    const watchLinks = (r.watch_sources || [])
      .map((s) => `<li><a href="${escHtml(s.url)}" target="_blank" rel="noopener">${escHtml(isVi ? s.title_vi : s.title_en)}</a></li>`)
      .join("");
    const watchHtml = watchLinks
      ? `<div class="pbi-d-sec">${isVi ? "Văn bản mới cập nhật" : "Newly tracked instruments"}</div><ul>${watchLinks}</ul>`
      : "";

    if (!isVi) {
      openDrawer(
        "Tracked legal question",
        `${r.question_id} — ${stDef.en}`,
        `<div style="font-weight:700;font-size:15px;margin-bottom:10px;">${escHtml(r.sub_question)}</div>
        <div class="pbi-d-kv">
          <div class="pbi-d-box"><span>Status (reviewed ${escHtml(revDateDisp)})</span><strong>${escHtml(stDef.en)}</strong></div>
          <div class="pbi-d-box"><span>Topic pillar</span><strong>${escHtml(PILLAR_LABELS[r.pillar]?.en || r.pillar)}</strong></div>
          <div class="pbi-d-box"><span>Affected actor</span><strong style="font-size:13px;">${escHtml(r.affected_actor)}</strong></div>
          <div class="pbi-d-box"><span>Tracked since</span><strong style="font-size:13px;">${escHtml(r.open_date)} (${escHtml(r.open_source)})</strong></div>
        </div>
        <div class="pbi-d-sec">Statutory basis &amp; dates</div>
        <p>${r.resolved_doc_clause ? `<strong>${escHtml(r.resolved_doc_clause)}</strong><br/>Promulgated: ${escHtml(r.resolved_date || "—")} · Effective: ${escHtml(r.effective_date || "—")}` : "No resolving statutory clause enacted within the reviewed scope."}</p>
        <div class="pbi-d-sec">Scope &amp; implementation note</div>
        <p>${escHtml(r.scope_note)}</p>${watchHtml}`
      );
      return;
    }

    // Exact Section 6 line 186 reading order:
    // 1. Câu hỏi -> 2. Trạng thái kèm ngày rà soát -> 3. Người liên quan -> 4. Căn cứ (tách ngày ban hành & ngày hiệu lực) -> 5. Phạm vi -> 6. Xem nguyên văn tiếng Anh
    const stTextVi = stDef.vi;
    const pilVi = r.pillar_vi || PILLAR_LABELS[r.pillar]?.vi || r.pillar;
    const openDtVi = fmtDmyVi(r.open_date);
    const issuedDtVi = r.resolved_date ? fmtDmyVi(r.resolved_date) : "";
    const effDtVi = r.effective_date ? fmtDmyVi(r.effective_date) : "";

    let basisHtml = `<p style="margin:6px 0;"><strong>Mốc bắt đầu theo dõi:</strong> ngày ${escHtml(openDtVi)} (${escHtml(r.open_source_vi || r.open_source)}).</p>`;
    if (r.resolved_doc_clause_vi || r.resolved_doc_clause) {
      basisHtml += `<p style="margin:6px 0;"><strong>Văn bản quy định:</strong> ${escHtml(r.resolved_doc_clause_vi || r.resolved_doc_clause)}.<br/>
        <strong>Ngày ban hành:</strong> ${escHtml(issuedDtVi || "—")} · <strong>Ngày có hiệu lực:</strong> ${escHtml(effDtVi || "—")}.</p>`;
    } else if (r.partial_doc_clause_vi) {
      basisHtml += `<p style="margin:6px 0;"><strong>Văn bản liên quan một phần:</strong> ${escHtml(r.partial_doc_clause_vi)} (chưa có văn bản hướng dẫn đầy đủ cho câu hỏi này).</p>`;
    }

    openDrawer(
      `Câu hỏi pháp lý · ${r.topic_vi || r.question_id}`,
      `${r.question_id} · ${stTextVi}`,
      `<div style="font-weight:700;font-size:15.5px;line-height:1.45;margin-bottom:12px;color:var(--ink);">${escHtml(r.question_vi || r.sub_question)}</div>

      <div style="background:var(--surface-alt);border:1px solid var(--border-strong);border-radius:7px;padding:10px 12px;margin-bottom:12px;font-size:13.2px;">
        <div><strong>Trạng thái:</strong> <span class="${stDef.cls}">${escHtml(stTextVi)}</span> · <strong>Ngày rà soát văn bản:</strong> ${escHtml(revDateDisp)}</div>
        <div style="color:var(--ink-muted);font-size:12px;margin-top:4px;">Đánh giá trong phạm vi câu hỏi nghiên cứu và 16 văn bản đã rà soát; nhãn “Đã có quy định” không khẳng định mọi vướng mắc thực tế khi triển khai đều đã được giải quyết.</div>
      </div>

      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Người và đơn vị liên quan</span><strong style="font-size:13.2px;">${escHtml(r.actor_vi || r.affected_actor)}</strong></div>
        <div class="pbi-d-box"><span>Nhóm chủ đề</span><strong style="font-size:13.2px;">${escHtml(pilVi)}</strong></div>
      </div>

      <div class="pbi-d-sec">Căn cứ pháp lý</div>
      ${basisHtml}
      ${watchHtml}
      <p style="font-size:12px;color:var(--ink-muted);margin:4px 0 10px;">Bản dịch hoặc cách gọi tắt tiêu đề văn bản chỉ giúp tra cứu nhanh, không thay thế nội dung văn bản gốc.</p>

      <div class="pbi-d-sec">Phạm vi và điểm cần lưu ý</div>
      <p style="margin:6px 0 12px;line-height:1.58;">${escHtml(r.scope_note_vi || r.scope_note)}</p>

      <details class="hash-details" style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border);">
        <summary>Xem nguyên văn tiếng Anh</summary>
        <div style="margin-top:8px;font-size:12.6px;color:var(--ink-secondary);line-height:1.5;">
          <p style="margin:0 0 6px;"><strong>Original question:</strong> ${escHtml(r.sub_question)}</p>
          <p style="margin:0 0 6px;"><strong>Affected actor:</strong> ${escHtml(r.affected_actor)}</p>
          ${r.resolved_doc_clause ? `<p style="margin:0 0 6px;"><strong>Statutory clause:</strong> ${escHtml(r.resolved_doc_clause)}</p>` : ""}
          <p style="margin:0;"><strong>Scope note:</strong> ${escHtml(r.scope_note)}</p>
        </div>
      </details>`
    );
  };

  window.openJurDrawer = function (jcode) {
    const d = STATE.data;
    const r = (d?.asean_capital_7 || []).find((x) => x.jurisdiction_code === jcode);
    if (!r) return;
    const isVi = STATE.lang === "vi";

    if (!isVi) {
      openDrawer(
        "Comparative regulatory table",
        r.jurisdiction_name,
        `<div class="pbi-d-sec">Primary regulator &amp; source clauses</div>
        <p><strong>${escHtml(r.primary_regulator)}</strong><br/>${escHtml(r.source_clause_citation)}<br/>
        ${r.primary_source_url ? `<a href="${escHtml(r.primary_source_url)}" target="_blank" rel="noopener">Direct source link ↗</a>` : "Direct clause link unverified"}${r.custody_source_url && r.custody_source_url !== r.primary_source_url ? ` · <a href="${escHtml(r.custody_source_url)}" target="_blank" rel="noopener">${r.jurisdiction_code === "ID" ? "PMK 50/2025 (Kemenkeu JDIH) ↗" : "Secondary legal link ↗"}</a>` : ""}</p>
        <div class="pbi-d-sec">Minimum capital &amp; ownership rules</div>
        <p><strong>${escHtml(r.min_capital_rule)}</strong><br/>${escHtml(r.ownership_and_prudential_rule)}</p>
        <div class="pbi-d-sec">Client-asset segregation</div>
        <p>${escHtml(r.client_custody_segregation)}</p>
        <div class="pbi-d-sec">Tax, Travel Rule &amp; sanctions</div>
        <p>${escHtml(r.tax_and_travel_rule)}<br/><strong>Sanctions:</strong> ${escHtml(r.unlicensed_sanctions)}</p>
        <div class="pbi-d-sec">Verification &amp; FX note</div>
        <p style="font-size:12px;color:var(--ink-muted);">${escHtml(r.verification_status)} · Checked: ${escHtml(r.last_checked_date)} (${escHtml(r.compiled_by)})<br/>${escHtml(r.fx_reference)}</p>`
      );
      return;
    }

    openDrawer(
      "So sánh quy định khu vực",
      r.jurisdiction_name_vi || r.jurisdiction_name,
      `<div class="pbi-d-sec">Cơ quan quản lý và văn bản trích dẫn</div>
      <p><strong>${escHtml(r.primary_regulator_vi || r.primary_regulator)}</strong><br/>
      Căn cứ gốc: <code>${escHtml(r.source_clause_citation)}</code><br/>
      ${r.primary_source_url ? `<a href="${escHtml(r.primary_source_url)}" target="_blank" rel="noopener">Mở văn bản nguồn ↗</a>` : "Chưa có liên kết trực tiếp"}${r.custody_source_url && r.custody_source_url !== r.primary_source_url ? ` · <a href="${escHtml(r.custody_source_url)}" target="_blank" rel="noopener">${r.jurisdiction_code === "ID" ? "Quy định thuế PMK 50/2025 ↗" : "Văn bản lưu ký / án lệ ↗"}</a>` : ""}</p>
      <div class="pbi-d-sec">Vốn tối thiểu và cơ cấu sở hữu</div>
      <p><strong>${escHtml(r.min_capital_rule_vi || r.min_capital_rule)}</strong><br/>${escHtml(r.ownership_and_prudential_rule_vi || r.ownership_and_prudential_rule)}</p>
      <div class="pbi-d-sec">Tách riêng tài sản của khách hàng</div>
      <p>${escHtml(r.client_custody_segregation_vi || r.client_custody_segregation)}</p>
      <div class="pbi-d-sec">Thuế, thông tin đi kèm giao dịch (Travel Rule) và chế tài</div>
      <p>${escHtml(r.tax_and_travel_rule_vi || r.tax_and_travel_rule)}<br/><strong>Chế tài:</strong> ${escHtml(r.unlicensed_sanctions_vi || r.unlicensed_sanctions)}</p>
      <div class="pbi-d-sec">Ngày kiểm tra và quy đổi tham khảo</div>
      <p style="font-size:12.4px;color:var(--ink-muted);">${escHtml(r.verification_note_vi || r.verification_status)} · Kiểm tra ngày ${escHtml(fmtDmyVi(r.last_checked_date))}<br/>${escHtml(r.fx_reference_vi || r.fx_reference)}</p>`
    );
  };

  window.openFirmDrawer = function (ticker) {
    const d = STATE.data;
    const f = (d?.firms_85 || []).find((x) => x.ticker === ticker);
    if (!f) return;
    const isVi = STATE.lang === "vi";
    const loc = isVi ? "vi-VN" : "en-US";
    const reg = SIM_REGIMES[STATE.simRegimeIdx] || SIM_REGIMES[5];
    const ev = evaluateFirmConditions(f, reg);
    const pubDisp = isVi && f.public_date_2024q3 ? fmtDmyVi(f.public_date_2024q3) : (f.public_date_2024q3 || "—");
    const unitLbl = isVi ? "tỷ đồng" : "B VND";

    let condSummaryHtml = "";
    if (ev.isControl) {
      condSummaryHtml = isVi ? "Thuộc nhóm 18 doanh nghiệp đối chứng ngoài ngành tài chính." : "Part of the 18 non-financial control companies.";
    } else if (reg.vnRule) {
      condSummaryHtml = isVi
        ? `So với mức tham chiếu Điều 8 Nghị quyết 05/2025/NQ-CP trên số liệu công ty mẹ quý III/2024:<br/>• Vốn điều lệ ≥ 10.000 tỷ đồng: <strong>${ev.chOk ? "Đạt mức vốn so sánh" : "Dưới mức vốn so sánh"}</strong><br/>• Lợi nhuận sau thuế 4 quý > 0: <strong>${ev.profOk ? "Đạt" : "Chưa đạt"}</strong>`
        : `Compared against the Res. 05 Art. 8 benchmark on Q3 2024 parent-firm figures:<br/>• Charter ≥ 10,000B VND: <strong>${ev.chOk ? "Met" : "Below"}</strong><br/>• 4Q net profit > 0: <strong>${ev.profOk ? "Met" : "Not met"}</strong>`;
    } else {
      condSummaryHtml = isVi
        ? `So với ngưỡng vốn ${fmtScoreLocale(reg.vndBn)} tỷ đồng trên số liệu công ty mẹ quý III/2024: <strong>${ev.meetsAll ? "Đạt mức vốn so sánh" : "Dưới mức vốn so sánh"}</strong>.`
        : `Compared against the ${fmtScoreLocale(reg.vndBn)}B VND capital benchmark: <strong>${ev.meetsAll ? "Meets capital benchmark" : "Below capital benchmark"}</strong>.`;
    }

    openDrawer(
      isVi ? "Số liệu báo cáo tài chính quý III/2024" : "Public Q3 2024 financial summary",
      `${f.ticker} (${f.exchange}) — ${f.name_en}`,
      `<div style="background:var(--surface-alt);border-left:3px solid #dc2626;padding:8px 11px;font-size:12.4px;margin-bottom:12px;">
        ${isVi
          ? "Số liệu từ báo cáo tài chính quý III/2024 công bố ngày " + escHtml(pubDisp) + ". Phép so sánh trên công ty mẹ không kết luận doanh nghiệp đủ điều kiện cấp phép và không phải khuyến nghị cổ phiếu."
          : "Summary from public Q3 2024 filing dated " + escHtml(pubDisp) + ". Parent-company comparison does not imply licensing eligibility and is not investment advice."}
      </div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>${isVi ? "Vốn chủ sở hữu quý III/2024" : "Q3 2024 Equity"}</span><strong>${Number(f.eq_2024q3_bn).toLocaleString(loc)} ${unitLbl}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Vốn điều lệ quý III/2024" : "Q3 2024 Charter capital"}</span><strong>${Number(f.charter_2024q3_bn).toLocaleString(loc)} ${unitLbl}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tổng tài sản quý III/2024" : "Q3 2024 Total assets"}</span><strong>${Number(f.assets_2024q3_bn).toLocaleString(loc)} ${unitLbl}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Lợi nhuận sau thuế 4 quý" : "Trailing 4Q net profit"}</span><strong>${Number(f.trailing_profit_2024q3_bn).toLocaleString(loc)} ${unitLbl}</strong></div>
      </div>
      <div class="pbi-d-sec">${isVi ? "Kết quả đối chiếu điều kiện" : "Benchmark comparison"}</div>
      <p style="font-size:13.4px;line-height:1.55;">${condSummaryHtml}</p>
      <div class="pbi-d-sec">${isVi ? "Thông tin công bố đến ngày 29/11/2026" : "Dated public disclosures (through 2026-11-29)"}</div>
      <p>${escHtml((isVi ? f.verified_pilot_consortium_note : (f.verified_pilot_consortium_note_en || f.verified_pilot_consortium_note)) || (isVi ? "Chưa ghi nhận công bố dự án sàn riêng đến ngày 29/11/2026." : "No separate exchange filing recorded through 2026-11-29."))}</p>
      <p style="font-size:11.8px;color:var(--ink-muted);margin-top:10px;">${escHtml(isVi ? "Nguồn: báo cáo tài chính chuẩn mực kế toán Việt Nam, tra cứu qua Vietcap IQ-Insight và Simplize ngày 1/12/2026." : (f.financial_data_source || ""))}</p>`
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
     CUSTOM DATE & WEEK RANGE VERIFIER (NO DUMMY FALLBACKS, SEPARATE POOLED 95%)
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
    const dSum = Number(denomSum);
    const mu = Number(muPer10k);
    if (!(Number.isFinite(dSum) && dSum > 0 && Number.isFinite(mu) && mu > 0)) {
      return [null, null];
    }
    const loC = y === 0 ? 0 : gammaPpf(0.025, y + 0.5);
    const hiC = gammaPpf(0.975, y + 0.5);
    const mult = 1e6 / (dSum * mu);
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
      const lblS = isVi ? `#${numStr} · Thứ Hai ${fmtDmyVi(mon)} (tuần ${fmtWinVi(mon, sun)})` : `#${numStr} · Mon ${mon} (${mon} to ${sun})`;
      const lblE = isVi ? `#${numStr} · Chủ nhật ${fmtDmyVi(sun)} (tuần ${fmtWinVi(mon, sun)})` : `#${numStr} · Sun ${sun} (${mon} to ${sun})`;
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
      customBtn.textContent = STATE.lang === "vi" ? `Khoảng đang chọn (${fmtWinVi(mon, sun)})` : `Selected (${mon} → ${sun})`;
    }
    window.setRange("custom", customBtn);
    document.getElementById("explorer")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  let LAST_VERIFIED_SUMMARY_TEXT = "";

  window.copyVerifiedSummary = function () {
    if (!LAST_VERIFIED_SUMMARY_TEXT) return;
    copyWithFallback(
      LAST_VERIFIED_SUMMARY_TEXT,
      document.getElementById("btnCopyVerSummary"),
      "Đã sao chép kết quả.",
      "Results copied.",
      "verCopyFallback",
      "verCopyFallbackInput"
    );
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
    const m = d.meta || {};
    const cube = d.outlets_10_cube || {};
    const s = Math.max(0, Math.min(wk.week.length - 1, STATE.ver.startIdx));
    const e = Math.max(s, Math.min(wk.week.length - 1, STATE.ver.endIdx));
    const nSpan = e - s + 1;
    const startMon = wk.week[s];
    const endMon = wk.week[e];
    const endSun = addDaysIso(endMon, 6);

    const fmtN = (v, dig = 2) => {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
      return Number(v).toLocaleString(isVi ? "vi-VN" : "en-US", {
        minimumFractionDigits: dig,
        maximumFractionDigits: dig,
      });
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

    // Strict counting — requires verified weekly denominators and mu_rate_daru_per10k from models/v22_scaling_constants.json (zero dummy fallback constants)
    let sumDaruN = 0, sumDaraN = 0, sumFgnN = 0, sumDenom = 0, sumRawSitemap = 0;
    let nProvInSlice = 0;
    let hasAllDenom = Array.isArray(wk.denom);
    for (let i = s; i <= e; i++) {
      if (Number(wk.is_provisional?.[i]) === 1) nProvInSlice++;
      if (Array.isArray(wk.n_daru)) sumDaruN += wk.n_daru[i] || 0;
      else Object.keys(cube).forEach((k) => { sumDaruN += cube[k]?.daru?.[i] || 0; });
      if (Array.isArray(wk.n_dara)) sumDaraN += wk.n_dara[i] || 0;
      else Object.keys(cube).forEach((k) => { sumDaraN += cube[k]?.dara?.[i] || 0; });
      if (Array.isArray(wk.n_fgn)) sumFgnN += wk.n_fgn[i] || 0;
      Object.keys(cube).forEach((k) => { sumRawSitemap += cube[k]?.tot?.[i] || 0; });
      const di = Array.isArray(wk.denom) ? Number(wk.denom[i]) : NaN;
      if (Number.isFinite(di) && di > 0) {
        sumDenom += di;
      } else {
        hasAllDenom = false;
      }
    }

    const muCfg = Number(m.mu_rate_daru_per10k);
    const hasPooledInputs = hasAllDenom && sumDenom > 0 && Number.isFinite(muCfg) && muCfg > 0;
    const pooledDaru = hasPooledInputs ? (1e6 * sumDaruN) / (sumDenom * muCfg) : null;
    const [poolCiLo, poolCiHi] = hasPooledInputs ? jeffreysBoundsScaledJs(sumDaruN, sumDenom, muCfg) : [null, null];

    const gdeltCorr = calcPearsonR(actSlice, gdeltSlice);
    const zeroPct = stDaru.nValid > 0 ? (100 * stDaru.nZero) / stDaru.nValid : null;

    const pkIdx = stDaru.peakIdx;
    const pkWeek = wk.week[pkIdx] || startMon;
    const pkSun = addDaysIso(pkWeek, 6);
    const pkStories = Array.isArray(wk.n_daru) ? (wk.n_daru[pkIdx] ?? 0) : 0;
    const pkCi = `${fmtN(wk.ci_lo?.[pkIdx])} – ${fmtN(wk.ci_hi?.[pkIdx])}`;

    const evsInWindow = (d.events || []).filter((ev) => ev.week >= startMon && ev.week <= endMon);

    // Active Window Banner — exact Section 5 lines 163-164 phrasing
    const bannerEl = document.getElementById("verActiveBanner");
    if (bannerEl) {
      const nNewerBeyondSlice = Math.max(0, wk.week.length - 1 - e);
      const latestGlobalSun = addDaysIso(wk.week[wk.week.length - 1], 6);
      const newerHint = nNewerBeyondSlice > 0
        ? (isVi
            ? ` · <a href="#range-verifier" onclick="applyVerifierPreset('all');return false;" style="color:var(--primary);font-weight:700;text-decoration:underline;">Xem thêm ${nNewerBeyondSlice} tuần đến ${fmtDmyVi(latestGlobalSun)}</a>`
            : ` · <a href="#range-verifier" onclick="applyVerifierPreset('all');return false;" style="color:var(--primary);font-weight:700;text-decoration:underline;">View ${nNewerBeyondSlice} newer week${nNewerBeyondSlice !== 1 ? "s" : ""} through ${latestGlobalSun}</a>`)
        : "";
      bannerEl.innerHTML = isVi
        ? `<div>Đang xem <strong>${nSpan} tuần</strong>, từ <strong>${fmtDmyVi(startMon)}</strong> đến <strong>${fmtDmyVi(endSun)}</strong>. Trong đó có <strong>${nProvInSlice} tuần tạm tính</strong>.${newerHint}</div>`
        : `<div>Viewing <strong>${nSpan} week${nSpan !== 1 ? "s" : ""}</strong>, from <strong>${startMon}</strong> to <strong>${endSun}</strong>, including <strong>${nProvInSlice} provisional week${nProvInSlice !== 1 ? "s" : ""}</strong>.${newerHint}</div>`;
    }

    // Zero-denominator safe formatting (Section 5 line 177)
    const zeroShareExplain = isVi
      ? "Không tính được tỷ lệ vì không có bài trong nhóm này."
      : "Share cannot be computed because there are zero articles in this group.";
    const condShareHtml = sumDaraN > 0
      ? `<strong>${fmtN((100 * sumDaruN) / sumDaraN, 1)}%</strong>`
      : `<strong>—</strong> <span style="color:var(--ink-muted);">(${escHtml(zeroShareExplain)})</span>`;
    const condSharePlain = sumDaraN > 0
      ? `${fmtN((100 * sumDaruN) / sumDaraN, 1)}%`
      : `— (${zeroShareExplain})`;

    const pooledBlockHtml = hasPooledInputs
      ? `<div style="margin-top:7px;padding-top:7px;border-top:1px dashed var(--border-strong);">
          <div style="font-size:12px;font-weight:700;color:var(--teal);">${isVi ? "Điểm gộp cả kỳ" : "Pooled full-period score"}: <span style="font-size:16px;color:var(--ink);">${fmtN(pooledDaru)}</span> ${isVi ? "điểm" : "pts"}</div>
          <div style="font-size:12px;color:var(--ink-secondary);">${isVi ? `Khoảng hậu nghiệm 95% của điểm gộp: <strong>${fmtN(poolCiLo)} – ${fmtN(poolCiHi)}</strong>` : `95% posterior interval of pooled score: <strong>${fmtN(poolCiLo)} – ${fmtN(poolCiHi)}</strong>`}</div>
        </div>`
      : `<div style="margin-top:7px;padding-top:7px;border-top:1px dashed var(--border-strong);font-size:12px;color:var(--ink-muted);">
          ${isVi ? "Điểm gộp cả kỳ: <strong>Chưa đủ số liệu</strong>" : "Pooled full-period score: <strong>Insufficient data</strong>"}
        </div>`;

    const gdeltValHtml = gdeltCorr.r !== null
      ? `r = ${fmtN(gdeltCorr.r, 3)} <span style="font-size:12.5px;font-weight:600;color:var(--ink-muted);">(${gdeltCorr.n} ${isVi ? "tuần" : "wks"})</span>`
      : `<span style="font-size:13.8px;font-weight:600;color:var(--ink-secondary);">${isVi ? "Chưa đủ số tuần để tính tương quan." : "Not enough weeks to compute correlation."}</span>`;

    const kpiGrid = document.getElementById("verKpiGrid");
    kpiGrid.innerHTML = `
      <div class="ver-kpi-card">
        <div class="ver-kpi-lbl">${isVi ? "Điểm trung bình mỗi tuần" : "Weekly average score"}</div>
        <div class="ver-kpi-val">${stDaru.nValid > 0 ? `${fmtN(stDaru.mean)} <span style="font-size:13.5px;font-weight:600;color:var(--ink-muted);">${isVi ? "điểm" : "pts"}</span>` : (isVi ? "Chưa đủ số liệu" : "Insufficient data")}</div>
        <div class="ver-kpi-sub">${isVi ? `Độ lệch chuẩn: <strong>${fmtN(stDaru.sd)}</strong> · Trung vị: <strong>${fmtN(stDaru.median)}</strong> (${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})` : `Std. Dev.: <strong>${fmtN(stDaru.sd)}</strong> · Median: <strong>${fmtN(stDaru.median)}</strong> (${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`}</div>
        ${pooledBlockHtml}
      </div>
      <div class="ver-kpi-card" style="border-left-color:#dc2626;">
        <div class="ver-kpi-lbl">${isVi ? "Số bài do mô hình phân loại" : "Classified article counts"}</div>
        <div class="ver-kpi-val">${fmtIntLocale(sumDaruN)} <span style="font-size:13.5px;font-weight:600;color:var(--ink-muted);">/ ${fmtIntLocale(sumDaraN)} ${isVi ? "bài chính sách" : "policy articles"}</span></div>
        <div class="ver-kpi-sub">${isVi ? `Tỷ lệ trong nhóm bài chính sách: ${condShareHtml}<br/>Đường dẫn sơ đồ trang 10 báo: <strong>${fmtIntLocale(sumRawSitemap)}</strong>` : `Share within policy articles: ${condShareHtml}<br/>10-outlet sitemap URLs: <strong>${fmtIntLocale(sumRawSitemap)}</strong>`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#0f766e;">
        <div class="ver-kpi-lbl">${isVi ? "Số tuần không ghi nhận bài nêu điểm chưa rõ" : "Weeks with zero uncertainty articles"}</div>
        <div class="ver-kpi-val">${stDaru.nZero} / ${stDaru.nValid} ${zeroPct !== null ? `<span style="font-size:13.5px;font-weight:600;color:var(--teal);">(${fmtN(zeroPct, 1)}%)</span>` : ""}</div>
        <div class="ver-kpi-sub">${isVi ? `Số tuần có ít nhất 1 bài nêu điểm chưa rõ: <strong>${stDaru.nPos}</strong> tuần${zeroPct !== null ? ` (${fmtN(100 - zeroPct, 1)}%)` : ""}` : `Weeks with at least 1 uncertainty article: <strong>${stDaru.nPos}</strong>${zeroPct !== null ? ` (${fmtN(100 - zeroPct, 1)}%)` : ""}`}</div>
      </div>
      <div class="ver-kpi-card pbi-click-row" style="border-left-color:#f59e0b;cursor:pointer;" onclick="openWeekDrawer('${pkWeek}')">
        <div class="ver-kpi-lbl">${isVi ? "Tuần có điểm cao nhất" : "Highest-scoring week"}</div>
        <div class="ver-kpi-val">${fmtN(stDaru.max)} <span style="font-size:13px;font-weight:600;color:var(--ink-muted);">(${isVi ? fmtDmyVi(pkWeek) : pkWeek})</span></div>
        <div class="ver-kpi-sub">${isVi ? `Tuần ${fmtWinVi(pkWeek, pkSun)}: <strong>${pkStories}</strong> bài nêu điểm chưa rõ · Khoảng 95%: ${pkCi}` : `Week ${pkWeek} to ${pkSun}: <strong>${pkStories}</strong> articles · 95% interval: ${pkCi}`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#6d28d9;">
        <div class="ver-kpi-lbl">${isVi ? "So sánh với 47 nguồn GDELT và tin quốc tế" : "47-source GDELT correlation & foreign coverage"}</div>
        <div class="ver-kpi-val">${gdeltValHtml}</div>
        <div class="ver-kpi-sub">${isVi ? `Trung bình GDELT: <strong>${fmtN(stGdelt.mean)}</strong> (${stGdelt.nMissing} tuần không có dữ liệu) · Tin quốc tế ngoài chỉ số: <strong>${fmtIntLocale(sumFgnN)}</strong> bài` : `GDELT mean: <strong>${fmtN(stGdelt.mean)}</strong> (${stGdelt.nMissing} missing wks) · Excluded foreign articles: <strong>${fmtIntLocale(sumFgnN)}</strong>`}</div>
      </div>
      <div class="ver-kpi-card" style="border-left-color:#475569;">
        <div class="ver-kpi-lbl">${isVi ? "Câu hỏi còn mở đầu kỳ và cuối kỳ" : "Open legal questions at start and end"}</div>
        <div class="ver-kpi-val">${openQSlice[0] ?? 0} → ${openQSlice[openQSlice.length - 1] ?? 0} <span style="font-size:13px;font-weight:600;color:var(--ink-muted);">/ 19</span></div>
        <div class="ver-kpi-sub">${evsInWindow.length > 0 ? `<div class="ver-events-strip">${evsInWindow.map((ev) => `<span class="ver-ev-chip" title="${escHtml(isVi ? ev.vi : ev.en)}"><strong>${escHtml(isVi ? ev.code : (ev.code_en || ev.code))}</strong> (${isVi ? fmtDmyVi(ev.week) : ev.week})</span>`).join("")}</div>` : (isVi ? "Không có mốc chính sách nào trên biểu đồ trong khoảng đã chọn." : "No charted policy milestones fall inside the selected range.")}</div>
      </div>`;

    // Table A: 7 Series Descriptive Statistics
    const seriesDefs = [
      { nmVi: "1. VN-DARU (bài nêu điểm chưa rõ — chỉ số chính)", nmEn: "1. VN-DARU (Uncertainty — primary)", st: stDaru, bold: true },
      { nmVi: "2. VN-DARA (bài về chính sách tài sản số)", nmEn: "2. VN-DARA (Domestic policy coverage)", st: stDara, bold: false },
      { nmVi: "3. Cấp phép và thí điểm (đã lọc tên 85 doanh nghiệp)", nmEn: "3. Licensing & pilot (85-firm filtered)", st: stLic, bold: true },
      { nmVi: "4. Phòng, chống rửa tiền và FATF", nmEn: "4. AML / FATF & supervision", st: stAml, bold: false },
      { nmVi: "5. Thuế và kế toán", nmEn: "5. Tax & custody accounting", st: stTax, bold: false },
      { nmVi: "6. Tài sản và thanh toán", nmEn: "6. Civil property & payment", st: stProp, bold: false },
      { nmVi: "7. GDELT (47 nguồn báo chí khác ngoài 10 báo chính)", nmEn: "7. Non-10-outlet GDELT (47 news domains)", st: stGdelt, bold: false },
    ];
    const tbSer = document.querySelector("#verSeriesStatsTable tbody");
    if (tbSer) {
      tbSer.innerHTML = seriesDefs
        .map((row) => {
          const st = row.st;
          const nm = isVi ? row.nmVi : row.nmEn;
          const posShare = st.nValid > 0 ? `${fmtN((100 * st.nPos) / st.nValid, 0)}%` : "—";
          return `<tr>
            <td>${row.bold ? `<strong>${escHtml(nm)}</strong>` : escHtml(nm)}</td>
            <td class="num">${st.nValid}${st.nMissing > 0 ? ` <span style="font-size:11px;color:var(--ink-muted);">(-${st.nMissing})</span>` : ""}</td>
            <td class="num"><strong>${fmtN(st.mean)}</strong></td>
            <td class="num">${fmtN(st.sd)}</td>
            <td class="num">${fmtN(st.median)}</td>
            <td class="num">${fmtN(st.p25)} – ${fmtN(st.p75)}</td>
            <td class="num">${fmtN(st.min)} – ${fmtN(st.max)}</td>
            <td class="num">${st.nPos}/${st.nValid} <span style="font-size:11px;color:var(--ink-muted);">(${posShare})</span></td>
          </tr>`;
        })
        .join("");
    }

    // Table B: 10 National Newspapers Breakdown (zero denominator -> "—" + explanation, never 0,0%)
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
    const totOutDaru = outletRows.reduce((acc, r) => acc + r.daru, 0);
    const hasOutDaru = totOutDaru > 0;
    const tbOut = document.querySelector("#verOutletsTable tbody");
    if (tbOut) {
      const zeroNoteRow = !hasOutDaru
        ? `<tr><td colspan="5" style="font-size:12px;color:var(--ink-muted);padding-top:6px;">${escHtml(zeroShareExplain)}</td></tr>`
        : "";
      tbOut.innerHTML =
        outletRows
          .map((o) => {
            const shCell = hasOutDaru
              ? `${fmtN((100 * o.daru) / totOutDaru, 1)}%`
              : `<span title="${escHtml(zeroShareExplain)}">—</span>`;
            return `<tr class="pbi-click-row" onclick="openOutletDrawer('${o.code}')">
              <td><strong>${escHtml(o.name)}</strong></td>
              <td class="num">${fmtIntLocale(o.tot)}</td>
              <td class="num">${fmtIntLocale(o.dara)}</td>
              <td class="num"><strong>${fmtIntLocale(o.daru)}</strong></td>
              <td class="num">${shCell}</td>
            </tr>`;
          })
          .join("") +
        `<tr style="background:var(--surface-alt);font-weight:700;">
          <td>${isVi ? "Tổng 10 báo" : "Total (10 newspapers)"}</td>
          <td class="num">${fmtIntLocale(sumRawSitemap)}</td>
          <td class="num">${fmtIntLocale(sumDaraN)}</td>
          <td class="num">${fmtIntLocale(sumDaruN)}</td>
          <td class="num">${hasOutDaru ? (isVi ? "100,0%" : "100.0%") : `<span title="${escHtml(zeroShareExplain)}">—</span>`}</td>
        </tr>` +
        zeroNoteRow;
    }

    // Collapsible Week-by-Week Slice Table
    const sumToggle = document.getElementById("verWeeklyToggleSummary");
    if (sumToggle) {
      sumToggle.textContent = isVi
        ? `Xem điểm của từng tuần trong khoảng đã chọn (${nSpan} tuần, từ ${fmtDmyVi(startMon)} đến ${fmtDmyVi(endSun)})`
        : `View week-by-week scores in selected range (${nSpan} week${nSpan !== 1 ? "s" : ""}, from ${startMon} to ${endSun})`;
    }
    const tbWk = document.querySelector("#verWeeklySliceTable tbody");
    if (tbWk) {
      const wRows = [];
      const actArr = wk.active_daru || wk.bbd;
      for (let i = e; i >= s; i--) {
        const mon = wk.week[i];
        const sun = addDaysIso(mon, 6);
        const isProv = Number(wk.is_provisional?.[i]) === 1;
        const badge = isProv
          ? ` <span class="badge-neutral" style="font-size:10px;">${isVi ? "tạm tính" : "provisional"}</span>`
          : "";
        wRows.push(`<tr class="pbi-click-row" onclick="openWeekDrawer('${mon}')">
          <td>${i + 1}</td>
          <td style="white-space:nowrap;"><strong>${isVi ? fmtWinVi(mon, sun) : `${mon} → ${sun}`}</strong>${badge}</td>
          <td class="num"><strong>${fmtN(actArr[i])}</strong></td>
          <td class="num" style="white-space:nowrap;">${fmtN(wk.ci_lo?.[i])} – ${fmtN(wk.ci_hi?.[i])}</td>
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

    // Clipboard text — strictly pairs 95% interval ONLY with Pooled full-period score, never with Weekly average!
    const pooledClipVi = hasPooledInputs
      ? `${fmtN(pooledDaru)} điểm (khoảng hậu nghiệm 95% của điểm gộp: ${fmtN(poolCiLo)} – ${fmtN(poolCiHi)})`
      : "Chưa đủ số liệu";
    const pooledClipEn = hasPooledInputs
      ? `${fmtN(pooledDaru)} points (95% posterior interval of pooled score: ${fmtN(poolCiLo)} – ${fmtN(poolCiHi)})`
      : "Insufficient data";
    const gdeltClipVi = gdeltCorr.r !== null
      ? `r = ${fmtN(gdeltCorr.r, 3)} (${gdeltCorr.n} tuần)`
      : "Chưa đủ số tuần để tính tương quan.";
    const gdeltClipEn = gdeltCorr.r !== null
      ? `r = ${fmtN(gdeltCorr.r, 3)} (${gdeltCorr.n} weeks)`
      : "Not enough weeks to compute correlation.";

    LAST_VERIFIED_SUMMARY_TEXT = isVi
      ? [
          `[VN-DARU Tra cứu số liệu] ${nSpan} tuần, từ ${fmtDmyVi(startMon)} đến ${fmtDmyVi(endSun)} (trong đó có ${nProvInSlice} tuần tạm tính)`,
          `- Điểm trung bình mỗi tuần: ${fmtN(stDaru.mean)} điểm (độ lệch chuẩn: ${fmtN(stDaru.sd)}; trung vị: ${fmtN(stDaru.median)}; P25–P75: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`,
          `- Điểm gộp cả kỳ: ${pooledClipVi}`,
          `- Số bài phân loại: ${sumDaruN} bài nêu điểm chưa rõ trong ${sumDaraN} bài về chính sách (tỷ lệ: ${condSharePlain}) | Số tuần không ghi nhận bài nêu điểm chưa rõ: ${stDaru.nZero}/${stDaru.nValid} | Tuần có điểm cao nhất: ${fmtN(stDaru.max)} điểm (tuần ${fmtWinVi(pkWeek, pkSun)}, ${pkStories} bài)`,
          `- Trung bình 4 nhóm chủ đề: Cấp phép (đã lọc) = ${fmtN(stLic.mean)} | Phòng, chống rửa tiền và FATF = ${fmtN(stAml.mean)} | Thuế và kế toán = ${fmtN(stTax.mean)} | Tài sản và thanh toán = ${fmtN(stProp.mean)}`,
          `- So sánh GDELT (47 nguồn): ${gdeltClipVi} | Câu hỏi còn mở đầu kỳ và cuối kỳ: ${openQSlice[0] ?? 0} -> ${openQSlice[openQSlice.length - 1] ?? 0} / 19`,
        ].join("\n")
      : [
          `[VN-DARU Range Query] ${nSpan} weeks, from ${startMon} to ${endSun} (${nProvInSlice} provisional weeks)`,
          `- Weekly average score: ${fmtN(stDaru.mean)} points (SD: ${fmtN(stDaru.sd)}; median: ${fmtN(stDaru.median)}; P25–P75: ${fmtN(stDaru.p25)} – ${fmtN(stDaru.p75)})`,
          `- Pooled full-period score: ${pooledClipEn}`,
          `- Classified counts: ${sumDaruN} uncertainty articles out of ${sumDaraN} policy articles (share: ${condSharePlain}) | Zero-count weeks: ${stDaru.nZero}/${stDaru.nValid} | Highest week: ${fmtN(stDaru.max)} (week ${pkWeek} to ${pkSun}, ${pkStories} articles)`,
          `- Topic group averages: Licensing (filtered) = ${fmtN(stLic.mean)} | AML/FATF = ${fmtN(stAml.mean)} | Tax & accounting = ${fmtN(stTax.mean)} | Property & payment = ${fmtN(stProp.mean)}`,
          `- Non-10-outlet GDELT correlation: ${gdeltClipEn} | Open legal questions (start -> end): ${openQSlice[0] ?? 0} -> ${openQSlice[openQSlice.length - 1] ?? 0} / 19`,
        ].join("\n");
  }

  /* =========================================================================
     MONTHLY PRIMER CHART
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
    const W = Math.max(260, rect.width - 8);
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
      const provTag = r.is_provisional
        ? (isVi ? " (có số liệu tạm tính*)" : " (includes provisional data*)")
        : "";
      tip.innerHTML =
        `<div style="font-weight:700;color:#38bdf8;margin-bottom:3px;">${isVi ? "Tháng" : "Month"} ${escHtml(r.ym)}${provTag}</div>` +
        `<div>VN-DARU: <strong>${fmtScoreLocale(r.daru)}</strong> <span style="color:#cbd5e1;">(${r.n_daru} ${isVi ? "bài nêu điểm chưa rõ" : "uncertainty articles"})</span></div>` +
        `<div>VN-DARA: <strong>${fmtScoreLocale(r.dara)}</strong> <span style="color:#cbd5e1;">(${r.n_dara} ${isVi ? "bài về chính sách" : "policy articles"})</span></div>`;
      tip.style.display = "block";
      const leftPos = Math.min(Math.max(8, mx + 12), Math.max(8, rect.width - 255));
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

  function handleDeepLinkParams() {
    try {
      const qParam = new URLSearchParams(window.location.search).get("q");
      if (qParam && STATE.data?.ledger_19?.some((r) => r.question_id === qParam)) {
        window.openQuestionDrawer(qParam);
      }
    } catch (_) {}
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
    // One-time retention interaction listeners (registered once in init, never duplicated on VI -> EN -> VI)
    let suppressNextChangeToggleTrack = false;
    const heroWhyBtn = document.getElementById("btnHeroWhyChange");
    const changeDetEl = document.getElementById("changeDetails");
    if (heroWhyBtn && changeDetEl) {
      heroWhyBtn.addEventListener("click", (ev) => {
        ev.preventDefault();
        if (changeDetEl.hidden) return;
        if (!changeDetEl.open) {
          suppressNextChangeToggleTrack = true;
          changeDetEl.open = true;
        }
        window.trackPortalEvent("open_change_explanation", {
          week: STATE.data?.meta?.period_end_monday || "",
          location: "hero_why_button",
        });
        changeDetEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
        const sumEl = changeDetEl.querySelector("summary");
        if (sumEl) sumEl.focus({ preventScroll: true });
      });
    }
    if (changeDetEl) {
      changeDetEl.addEventListener("toggle", () => {
        if (suppressNextChangeToggleTrack) {
          suppressNextChangeToggleTrack = false;
          return;
        }
        if (changeDetEl.open) {
          window.trackPortalEvent("open_change_explanation", {
            week: STATE.data?.meta?.period_end_monday || "",
            location: "weekly_report_details",
          });
        }
      });
    }
    const lastQLnkEl = document.getElementById("lastQLink");
    if (lastQLnkEl) {
      lastQLnkEl.addEventListener("click", () => {
        window.trackPortalEvent("open_previous_answer", {
          week: STATE.data?.meta?.period_end_monday || "",
          location: "weekly_report_followup",
        });
      });
    }

    const ensureExtOpenForHash = () => {
      const h = (window.location.hash || "").toLowerCase();
      if (h === "#ongoing-research" || h === "#firm-simulator" || h === "#asean-mica") {
        const det = document.getElementById("ongoingResearchDetails");
        if (det) det.open = true;
      } else if (h === "#changedetails") {
        const cdet = document.getElementById("changeDetails");
        if (cdet && !cdet.hidden) cdet.open = true;
      } else if (h === "#interactive-dashboard" || h === "#range-verifier") {
        const fold = document.getElementById(h === "#range-verifier" ? "foldVerifier" : "foldDashboard");
        if (fold) fold.open = true;
        document.getElementById(h.slice(1))?.scrollIntoView({ block: "start" });
      }
    };
    // Long tools start folded on phones and open on wide screens; a link to them always opens them.
    const wideScreen = window.matchMedia("(min-width: 900px)").matches;
    ["foldDashboard", "foldVerifier"].forEach((fid) => {
      const fold = document.getElementById(fid);
      if (!fold) return;
      fold.open = wideScreen;
      fold.addEventListener("toggle", () => {
        if (fold.open && STATE.data) window.dispatchEvent(new Event("resize"));
        if (fold.open && STATE.data && fid === "foldDashboard") renderPbiStudio();
      });
    });
    document.addEventListener("click", (ev) => {
      const a = ev.target.closest?.('a[href="#interactive-dashboard"], a[href="#range-verifier"], a[href="#ongoing-research"]');
      if (a && a.getAttribute("href") === window.location.hash) ensureExtOpenForHash();
    });
    if (!wideScreen) {
      STATE.ledFilter = "OPEN";
      document.querySelectorAll("#ledFilterTabs .tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.i18n === "lf_open"));
    }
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
            populateMetaAndTables();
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
      handleDeepLinkParams();
    } else {
      fetch("data/vndaru_portal_data.json?t=" + Date.now(), { cache: "no-store" })
        .then((r) => r.json())
        .then((json) => {
          STATE.data = json;
          window.setLang(initLang);
          setupMonthlyPrimerEvents();
          setupPbiTrendEvents();
          setupHover();
          handleDeepLinkParams();
        });
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
