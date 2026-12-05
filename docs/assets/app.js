/* VN-DARU / ASEAN-DARU Interactive Bilingual Observatory Engine v2.4.0 (Zero External Dependencies) */
(function () {
  let STATE = {
    lang: "vi",
    theme: localStorage.getItem("vndaru_theme") || "light",
    mode: "headline",
    range: "all",
    citeFmt: "bibtex",
    simRegimeIdx: 8, // Default: Vietnam Res. 05 Standalone 10,000B VND Floor (highlights the 2,469x wall)
    simSector: "ALL",
    ledView: "vn19",
    ledFilter: "ALL",
    radarTab: "signals",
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
    data: window.VNDARU_DATA || null,
    report: window.VNDARU_WEEKLY_REPORT || null,
  };

  const SIM_REGIMES = [
    { code: "EU_MiCA", vi: "EU MiCA Class 3 (€150k ≈ 4,05 tỷ)", en: "EU MiCA Class 3 (€150k ≈ 4.05B VND)", vndBn: 4.05, vnRule: false },
    { code: "SG_PSA", vi: "Singapore PSA MPI (S$250k ≈ 4,65 tỷ)", en: "Singapore PSA MPI (S$250k ≈ 4.65B VND)", vndBn: 4.65, vnRule: false },
    { code: "PH_BSP", vi: "Philippines BSP (₱50M ≈ 21,5 tỷ)", en: "Philippines BSP (₱50M ≈ 21.5B VND)", vndBn: 21.5, vnRule: false },
    { code: "TH_SEC", vi: "Thái Lan SEC DAX (฿100M ≈ 72,5 tỷ)", en: "Thailand SEC DAX (฿100M ≈ 72.5B VND)", vndBn: 72.5, vnRule: false },
    { code: "MY_SC", vi: "Malaysia SC DAX (RM15M ≈ 85 tỷ)", en: "Malaysia SC DAX (RM15M ≈ 85B VND)", vndBn: 85.0, vnRule: false },
    { code: "ID_OJK", vi: "Indonesia OJK (Rp100B ≈ 157,5 tỷ)", en: "Indonesia OJK (Rp100B ≈ 157.5B VND)", vndBn: 157.5, vnRule: false },
    { code: "VN_TRANCHE", vi: "VN Đồng sáng lập SPV (≥1.750 tỷ & Có lãi)", en: "VN JV Co-Anchor (≥1,750B VND & Profitable)", vndBn: 1750.0, vnRule: true },
    { code: "VN_EXP", vi: "VN Expected_Exposure (VCSH 15k/5k tỷ)", en: "VN Expected_Exposure (15T/5T Eq.)", vndBn: null, vnRule: true },
    { code: "VN_10T", vi: "★ VN Độc lập NQ 05 (≥10.000 tỷ VND)", en: "★ VN Standalone Res. 05 (≥10,000B VND)", vndBn: 10000.0, vnRule: true },
  ];

  const I18N = {
    vi: {
      site_title: "Đài Quan Sát Dữ Liệu Mở Bất Định Pháp Lý Tài Sản Số (v2.4.0)",
      site_sub: "Chuỗi Quan sát 308 Tuần (Mean=100) • Đối sánh ASEAN-6 & EU MiCA • Mô phỏng 85 Định chế Niêm yết",
      nav_pbi: "Phân tích Đa chiều",
      nav_chart: "Biểu đồ",
      nav_asean: "ASEAN & MiCA",
      nav_sim: "Mô phỏng 85 DN",
      nav_ledger: "Sổ cái 19 Q",
      nav_report: "Báo cáo Tuần",
      nav_radar: "Điểm báo & Lộ trình",
      nav_data: "Dữ liệu CSV",
      nav_cite: "Trích dẫn",
      cron_badge: "Tự động 08:00 Thứ Hai",
      hero_eyebrow: "Hạ tầng Dữ liệu Mở Học thuật & Pháp lý Tài chính (CC-BY 4.0 • Observatory v2.4.0 / Dataset v2.3.5)",
      hero_h1: "VN-DARU & ASEAN-DARU: Bất định Pháp lý Tài sản số, Ngưỡng Vốn Pháp định & Thích ứng Định chế Tài chính",
      hero_desc: "Chuẩn hóa trên <strong>308 tuần ISO đầy đủ</strong> (2021–2026) từ <strong>3.573.983 mục XML Sitemap</strong> của 10 đầu báo quốc gia và <strong>13.772.017 bản ghi GDELT</strong>: kết nối trực tiếp chỉ số vĩ mô <code>VN-DARU</code> (<code>Mean = 100.00</code>), ma trận pháp lý so sánh <strong>7 vùng tài phán ASEAN & EU MiCA</strong>, và mô hình kiểm định bảng cân đối kế toán <strong>85 doanh nghiệp niêm yết</strong> trong khuôn khổ Nghị quyết 05/2025/NQ-CP & Thông tư 15/2026/TT-BTC.",
      btn_open_pbi: "Bảng Phân Tích Đa Chiều",
      btn_dl_csv: "↓ Tải Chuỗi Tuần CSV (2021–2026+)",
      btn_open_sim: "Mô Phỏng Vốn 85 DN",
      btn_open_asean: "Đối Sánh ASEAN & EU MiCA",
      btn_dl_brief: "Policy Brief Số 01 (PDF)",
      pbi_title: "Bảng Phân Tích Đa Chiều — Chọn Cột Thời Gian, Đầu Báo Hoặc Trụ Cột Pháp Lý Để Lọc Chéo",
      pbi_reset: "↺ Đặt lại bộ lọc",
      pbi_sl_yr: "NĂM:",
      pbi_sl_gran: "ĐỘ PHÂN GIẢI:",
      pbi_gr_q: "Theo Quý",
      pbi_gr_w: "Theo Tuần",
      pbi_sl_reg: "GIAI ĐOẠN:",
      pbi_v2_title: "2. Phân Bổ Theo 10 Đầu Báo Quốc Gia (Chọn Để Lọc Chéo)",
      pbi_v2_sub: "Chọn tên đầu báo để tách riêng chuỗi thời gian và thống kê của tờ báo đó.",
      pbi_v3_title: "3. Tỷ Trọng 4 Trụ Cột Pháp Lý (Chọn Để Lọc Chéo)",
      pbi_v3_sub: "Chọn trụ cột để cập nhật biểu đồ xu hướng và lọc bảng câu hỏi pháp lý tương ứng.",
      pbi_v4_title: "4. Ma Trận Dữ Liệu Chi Tiết (Chọn Dòng Để Xem Hồ Sơ)",
      pbi_v4_sub: "Chuyển tab để tra cứu Sổ cái 19 Câu hỏi, Ma trận 7 Vùng tài phán, Khối Định chế hoặc Danh mục Báo chí.",
      pbi_mt_led: "Sổ cái 19 Q",
      pbi_mt_jur: "7 Nước & MiCA",
      pbi_mt_firms: "Khối Định chế",
      pbi_mt_news: "Báo chí Chính sách",
      auth_heading: "Nhóm Tác Giả Sáng Lập & Quản Trị Chỉ Số",
      corr_badge: "Tác giả liên hệ",
      brand_note: "Hệ sinh thái dữ liệu mở: <strong>VN-DARU v2.3.5</strong> (Chỉ số vĩ mô 308 tuần) • <strong>Khối 85 Định chế Niêm yết</strong> (Mô phỏng vốn & lưu ký VAS) • <strong>ASEAN-DARU v1.0</strong> (Sổ cái pháp lý & cưỡng chế 6 nước ASEAN + EU MiCA). Bản quyền CC-BY 4.0, 0 văn bản báo chí gốc.",
      kpi1_lbl: "VN-DARU Tuần Đầy Đủ Gần Nhất",
      kpi2_lbl: "Đỉnh Lịch Sử (NQ 05/2025/NQ-CP)",
      kpi3_lbl: "Điểm Gãy Bayes (Nhị thức Âm Quan sát)",
      kpi_wall_lbl: "Ngưỡng Vốn Pháp Định VASP (VN vs. MiCA)",
      kpi_wall_sub: "10.000 tỷ ($400M) vs. €150k Class 3",
      kpi4_lbl: "Panel 85 DN (Mundlak Bayes, 25.479 obs)",
      kpi4_sub: "P(β > 0) = 0,9992 • Tiền mặt +0,72 pp TS",
      kpi5_lbl: "Đối Chiếu GDELT & Sổ Cái ASEAN",
      kpi5_sub: "GDELT tháng • Sổ cái 19Q vs 6Q r = 0,894",
      chart_title: "Biểu Đồ Tương Tác Chuỗi Thời Gian VN-DARU, Hậu Nghiệm Panel 85 DN & Sổ Cái ASEAN-6 (2021–2026+)",
      chart_sub: "Di chuột để tra cứu giá trị từng tuần ISO, dải tin cậy Jeffreys 95%, vùng tương đương ROPE ±0,10 SD và các mốc ban hành văn bản pháp lý.",
      rng_pilot: "Chuyển đổi (2025–2026)",
      rng_all: "Toàn bộ (2021–2026)",
      btn_export_png: "↓ Xuất PNG",
      tab_head: "1. VN-DARU & Dải Jeffreys 95%",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. GDELT",
      tab_sub: "3. Cấp phép Ngoại sinh & Chỉ số Con",
      tab_spill: "4. Hậu nghiệm Danh mục & 85 DN",
      tab_asean_bk: "5. Sổ Cái Pháp Lý 6 Nước ASEAN",
      lbl_ma4: "Trung bình trượt 4 tuần (4W-MA)",
      asean_sec_title: "Đối Sánh Pháp Lý Xuyên Biên Giới & Ma Trận Rủi Ro Định Chế: Việt Nam – ASEAN-6 – EU MiCA",
      asean_sec_sub: "Đối chiếu trực tiếp ngưỡng vốn điều lệ sàn VASP (thang logarit), cơ chế tách biệt lưu ký ngoại bảng (Thông tư 15/2026/TT-BTC vs. MiCA Điều 70 & 75) và điểm rủi ro pháp lý (1–25) có liên kết văn bản gốc xác thực.",
      btn_dl_asean_mat: "↓ Tải Ma Trận 7 Nước CSV",
      btn_dl_asean_led: "↓ Tải Sổ Cái 36 Mục CSV",
      capwall_heading: "So Sánh Ngưỡng Vốn Điều Lệ Tối Thiểu Đối Với Sàn Giao Dịch Có Lưu Ký (Quy Đổi USD — Thang Logarit)",
      ac_th_jur: "Vùng tài phán & Cơ quan",
      ac_th_stat: "Đạo luật gốc xác thực",
      ac_th_cap: "Vốn tối thiểu (vs. MiCA)",
      ac_th_cust: "Tách biệt Lưu ký & Phá sản",
      ac_th_tax: "Thuế & Travel Rule",
      ac_th_risk: "Điểm Rủi Ro (1–25)",
      sim_title: "Mô Phỏng Ngưỡng Vốn Pháp Định & Hồ Sơ 85 Doanh Nghiệp Niêm Yết (BCTC VAS 2024Q3 Point-in-Time)",
      sim_sub: "Chọn chuẩn vốn pháp định bên dưới để đối chiếu trên báo cáo tài chính 2024Q3: 100% (67/67) ngân hàng, CTCK và doanh nghiệp công nghệ niêm yết đáp ứng ngưỡng vốn độc lập của EU MiCA, Singapore, Thái Lan, Philippines — giảm xuống 35,8% (chỉ 3/28 CTCK) dưới ngưỡng vốn điều lệ 10.000 tỷ VND tại Điều 8 Nghị quyết 05/2025/NQ-CP.",
      btn_dl_85firms: "↓ Tải Hồ Sơ 85 DN CSV",
      sec_all: "Tất cả (85)",
      sec_bank: "Ngân hàng (27)",
      sec_brok: "Chứng khoán (28)",
      sec_tech: "Công nghệ (12)",
      sec_ctrl: "Đối chứng (18)",
      sim_search_ph: "Tìm mã CK hoặc tên định chế (VD: SSI, TCB, VPB, MBB, FPT, VIX...)",
      f_th_ticker: "Mã CK (Sàn)",
      f_th_sector: "Nhóm ngành",
      f_th_eq: "Vốn CSH 24Q3 (Tỷ)",
      f_th_ch: "Vốn Điều lệ 24Q3 (Tỷ)",
      f_th_prof: "LNST 4Q (Tỷ)",
      f_th_dae: "Công bố Số <2025",
      f_th_note: "Hồ sơ Liên minh Thí điểm / Ghi chú",
      f_th_pass: "Trạng thái Ngưỡng Chọn",
      led_sec_title: "Sổ Cái 19 Câu Hỏi Pháp Lý Nguyên Tử (VN-DARU) & Nhật Ký Cưỡng Chế Xác Thực Khu Vực (2021–2026)",
      led_sec_sub: "Theo dõi trực tiếp 12 câu hỏi pháp lý đã được quy định cụ thể (Luật 71, Nghị quyết 05, Thông tư 15/32/41, Nghị định 284) và 7 vấn đề thực thi đang mở (cấp phép vận hành Q07, thi hành án dân sự Q03, Travel Rule Q10b, cơ chế sandbox Q11, sửa đổi Bộ luật Hình sự Q14b, hạn chuyển tiếp sàn ngoại Q14c).",
      led_tab_19: "1. Sổ cái 19 Câu hỏi Pháp lý VN",
      led_tab_enf: "2. Nhật ký Cưỡng chế & Án lệ ASEAN (11)",
      lf_all: "Tất cả (19)",
      lf_open: "Đang Mở — OPEN (7)",
      lf_res: "Đã Giải Quyết — RESOLVED (12)",
      l19_th_q: "Câu hỏi pháp lý nguyên tử & Chủ thể chịu tác động",
      l19_th_pil: "Trụ cột",
      l19_th_open: "Mốc mở vấn đề",
      l19_th_res: "Văn bản giải quyết / Ghi chú",
      l19_th_st: "Trạng thái",
      ef_th_dt: "Ngày ban hành",
      ef_th_cty: "Quốc gia / Nguồn",
      ef_th_cat: "Loại chế tài / Phán quyết",
      ef_th_sum: "Nội dung thực thi xác thực",
      ef_th_lnk: "Nguồn gốc",
      rep_title: "Báo Cáo Phân Tích Định Kỳ Hàng Tuần (Cập Nhật Tự Động 08:00 Thứ Hai)",
      rep_btn_html: "Bản In Web Song Ngữ ↗",
      rep_btn_pdf: "↓ Tải Báo Cáo Tuần PDF (2 Trang)",
      rep_outlets_toggle: "Xem bảng phân rã hoạt động 10 đầu báo quốc gia trong tuần hoàn chỉnh gần nhất",
      rep_th_outlet: "Đầu báo Quốc gia",
      rep_th_raw: "Tổng mục XML Sitemap",
      rep_th_dara: "Số tin VN-DARA (Chú ý)",
      rep_th_daru: "Số tin VN-DARU (Bất định)",
      dl_title: "Trung Tâm Tải Dữ Liệu Mở (Open Data & SHA-256)",
      dl_sub: "Định dạng CSV chuẩn UTF-8 (.gitattributes khóa byte LF), kiểm chứng mã băm SHA-256 tự động mỗi Thứ Hai.",
      dl1_desc: "308 tuần ISO đầy đủ: chuỗi chính VN-DARU (Mean=100 & dải Jeffreys 95%), chuỗi một phía thời gian thực, VN-DARA, GDELT khớp miền & sổ cái 19 câu hỏi.",
      dl2_desc: "Bảng cấp đầu báo (10 báo quốc gia × 308 tuần): tổng bài thô, mẫu số trung vị 13 tuần (hai phía & một phía), số tin VN-DARA & VN-DARU.",
      dl3_desc: "38.089 URL ứng viên (38.089 × 26 cột) kèm phân tầng nội dung, xác suất hiệu chuẩn Platt & 0 cột văn bản báo chí bản quyền.",
      dl5_desc: "Chuỗi tồn đọng pháp lý 308 tuần của 6 nước ASEAN (r = 0,894 với sổ cái VN-DARU) & bảng đối sánh vốn/rủi ro với EU MiCA.",
      dl6_title: "5. Hồ Sơ 85 Định Chế & Ngưỡng Vốn VASP",
      dl6_desc: "Dữ liệu BCTC VAS 2024Q3 point-in-time của 27 ngân hàng, 28 CTCK, 12 công nghệ, 18 đối chứng kèm ghi chú liên minh VASP.",
      dl4_title: "6. VN-DARU Policy Brief (Số 01 — v2.3.5)",
      dl4_desc: "Báo cáo 2 trang PDF song ngữ: Điểm gãy Bayes trên chuỗi quan sát, sổ cái 19 câu hỏi pháp lý & chênh lệch danh mục CTCK.",
      dl_btn_csv: "↓ Tải CSV Chuỗi Tuần",
      dl_btn_panel: "↓ Tải Bảng 10 Báo CSV",
      dl_btn_man: "↓ Tải Manifest CSV",
      dl_btn_asean: "↓ Tải ASEAN-DARU CSV",
      dl_btn_firms: "↓ Tải Panel 85 DN CSV",
      dl_btn_brief: "↓ Tải Policy Brief PDF",
      q_title: "Bảng Theo Dõi Theo Quý (2025Q1–2026Q4*) & Mạng Lưới ASEAN-DARU",
      q_sub: "Điểm trung bình quý của VN-DARU (chuẩn 100) và trạng thái kết nối 6 quốc gia ASEAN + chuẩn EU MiCA.",
      th_q: "Quý",
      th_lic: "Lic-Excl",
      th_tax: "Thuế/KT*",
      th_country: "Nút mạng ASEAN-DARU",
      th_regime: "Khung pháp lý trọng tâm",
      th_status: "Trạng thái",
      cite_title: "Khung Trích Dẫn Chuẩn — \"How to Cite VN-DARU & ASEAN-DARU\"",
      cite_sub: "Sử dụng thống nhất tên gọi VN-DARU / ASEAN-DARU để đồng bộ chỉ mục Google Scholar, SSRN và Zenodo.",
      btn_copy: "Sao chép trích dẫn",
      cite_tab_press: "Trích dẫn Báo chí & Policy Brief",
      rad_title: "Theo Dõi Báo Chí Chính Sách & Tiến Trình Thể Chế Hóa (2023–2026)",
      rad_sub: "Tổng hợp bài viết chính sách gần nhất từ 10 đầu báo quốc gia, 8 mốc ban hành văn bản trọng yếu (2023–2026) và 7 vấn đề pháp lý thực thi đang mở.",
      rad_tab_sig: "1. Điểm báo Chính sách",
      rad_tab_jrn: "2. Lộ trình 8 Mốc Thể chế",
      rad_tab_opn: "3. Vấn đề Đang mở (7)",
      footer_lic: "Dữ liệu phát hành theo giấy phép Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
    en: {
      site_title: "VN-DARU & ASEAN-DARU Open Data Observatory (v2.4.0)",
      site_sub: "308-Week Observed Primary Series (Mean=100) • ASEAN-6 & EU MiCA Legal Matrix • 85-Firm Simulator",
      nav_pbi: "Analytics Studio",
      nav_chart: "Charts",
      nav_asean: "ASEAN & MiCA",
      nav_sim: "85-Firm Simulator",
      nav_ledger: "19-Q Ledger",
      nav_report: "Weekly Report",
      nav_radar: "Press & Timeline",
      nav_data: "Open CSVs",
      nav_cite: "Cite",
      cron_badge: "Auto Monday 08:00 ICT",
      hero_eyebrow: "Open Academic & Macroprudential Data Infrastructure (CC-BY 4.0 • Observatory v2.4.0 / Dataset v2.3.5)",
      hero_h1: "VN-DARU & ASEAN-DARU: Digital-Asset Regulatory Uncertainty, Statutory Capital Thresholds & Intermediary Adaptation",
      hero_desc: "Standardized across <strong>308 complete ISO weeks</strong> (2021–2026) over <strong>3,573,983 XML sitemap entries</strong> from 10 national Vietnamese outlets and <strong>13,772,017 GDELT records</strong>: linking primary observed <code>VN-DARU</code> (<code>Mean = 100.00</code>), a <strong>7-jurisdiction ASEAN & EU MiCA comparative legal matrix</strong>, and an empirical <strong>85-firm balance-sheet simulator</strong> covering Resolution 05/2025/NQ-CP & Circular 15/2026/TT-BTC.",
      btn_open_pbi: "Multi-Dimensional Studio",
      btn_dl_csv: "↓ Download Weekly CSV (2021–2026+)",
      btn_open_sim: "85-Firm Simulator",
      btn_open_asean: "ASEAN & EU MiCA Matrix",
      btn_dl_brief: "Policy Brief No. 01 (PDF)",
      pbi_title: "Multi-Dimensional Analytics Studio — Select Any Period, Outlet, Pillar, or Row to Cross-Filter",
      pbi_reset: "↺ Reset Filters",
      pbi_sl_yr: "YEAR:",
      pbi_sl_gran: "GRANULARITY:",
      pbi_gr_q: "Quarterly",
      pbi_gr_w: "Weekly",
      pbi_sl_reg: "REGIME:",
      pbi_v2_title: "2. Distribution Across 10 National Outlets (Click to Cross-Filter)",
      pbi_v2_sub: "Select any newspaper bar to isolate its weekly stream and open outlet details.",
      pbi_v3_title: "3. Statutory Pillar Composition (Click to Cross-Filter)",
      pbi_v3_sub: "Select a pillar slice to update the trend chart and filter the statutory ledger.",
      pbi_v4_title: "4. Detailed Reference Matrix (Select Any Row to Inspect)",
      pbi_v4_sub: "Switch tabs to examine the 19-Question Ledger, 7-Jurisdiction Matrix, Institutional Panel, or Policy Press Digest.",
      pbi_mt_led: "19-Q Ledger",
      pbi_mt_jur: "7 Countries & MiCA",
      pbi_mt_firms: "Institutions",
      pbi_mt_news: "Policy Press",
      auth_heading: "Founding Authors & Index Curators",
      corr_badge: "Corresponding Author",
      brand_note: "Open Data Ecosystem: <strong>VN-DARU v2.3.5</strong> (308-Week Macro Index) • <strong>85-Firm Institutional Panel</strong> (VAS Capital & Custody Suite) • <strong>ASEAN-DARU v1.0</strong> (6-Country Statutory & Enforcement Ledger + EU MiCA). CC-BY 4.0; zero copyrighted prose.",
      kpi1_lbl: "Latest Complete ISO Week",
      kpi2_lbl: "All-Time Peak (Resolution 05)",
      kpi3_lbl: "Bayesian Change-Point (Observed NB)",
      kpi_wall_lbl: "Statutory VASP Capital Ratio (VN vs. MiCA)",
      kpi_wall_sub: "VND 10,000B ($400M) vs. €150k Class 3",
      kpi4_lbl: "85-Firm Panel (Bayesian Mundlak, 25,479 obs)",
      kpi4_sub: "P(β > 0) = 0.9992 • Cash Buffer +0.72 pp",
      kpi5_lbl: "Matched GDELT & ASEAN Ledger",
      kpi5_sub: "Monthly GDELT • 19Q vs 6Q Ledger r = 0.894",
      chart_title: "Interactive Explorer: VN-DARU v2.3.5, 85-Firm Posteriors & ASEAN-6 Statutory Backlogs (2021–2026+)",
      chart_sub: "Hover to examine weekly observed rates, Jeffreys 95% credible intervals, ±0.10 SD ROPE bounds, and statutory milestones (Law 71, Res. 05, Circulars 15 & 32).",
      rng_pilot: "Transition (2025–2026)",
      rng_all: "All 308 Weeks (2021–2026)",
      btn_export_png: "↓ Export PNG",
      tab_head: "1. VN-DARU & Jeffreys 95% Band",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. GDELT",
      tab_sub: "3. Exogenous Licensing & Sub-Indices",
      tab_spill: "4. Portfolio & 85-Firm Posteriors",
      tab_asean_bk: "5. ASEAN-6 Statutory Backlogs",
      lbl_ma4: "4-Week Moving Average (4W-MA)",
      asean_sec_title: "Cross-Border Prudential Architecture & Legal Risk Matrix: Vietnam – ASEAN-6 – EU MiCA",
      asean_sec_sub: "Side-by-side comparison of minimum custodial VASP capital floors (log scale), off-balance-sheet custody segregation (Circular 15/2026/TT-BTC vs. MiCA Arts. 70 & 75), and 1–25 institutional risk scores with verified primary links.",
      btn_dl_asean_mat: "↓ 7-Jurisdiction Matrix CSV",
      btn_dl_asean_led: "↓ 36-Item ASEAN Ledger CSV",
      capwall_heading: "Minimum Statutory Paid-In Capital for Custodial Crypto Exchanges (USD Equivalent — Log Scale)",
      ac_th_jur: "Jurisdiction & Regulator",
      ac_th_stat: "Verified Primary Statute",
      ac_th_cap: "Min Capital (vs. MiCA)",
      ac_th_cust: "Custody Segregation & Insolvency",
      ac_th_tax: "Taxation & Travel Rule",
      ac_th_risk: "Risk Score (1–25)",
      sim_title: "Statutory Capital-Threshold Simulator & 85-Firm Listed Universe (2024Q3 Point-in-Time VAS)",
      sim_sub: "Select any statutory capital rule below to evaluate pre-event 2024Q3 VAS balance sheets: 100% (67/67) of listed Vietnamese banks, brokerages, and ICT firms meet EU MiCA, Singapore, Thailand, and Philippines standalone floors — declining to 35.8% (3/28 brokerages) under Resolution 05's VND 10,000B charter requirement.",
      btn_dl_85firms: "↓ Download 85-Firm Dossier CSV",
      sec_all: "All Firms (85)",
      sec_bank: "Banks (27)",
      sec_brok: "Brokerages (28)",
      sec_tech: "ICT / Tech (12)",
      sec_ctrl: "Controls (18)",
      sim_search_ph: "Search ticker or institution name (e.g., SSI, TCB, VPB, MBB, FPT, VIX...)",
      f_th_ticker: "Ticker (Exch)",
      f_th_sector: "Sector",
      f_th_eq: "24Q3 Equity (Bn)",
      f_th_ch: "24Q3 Charter (Bn)",
      f_th_prof: "4Q Profit (Bn)",
      f_th_dae: "Pre-25 DAE",
      f_th_note: "Pilot Consortium Dossier / Notes",
      f_th_pass: "Selected Threshold Status",
      led_sec_title: "Atomic 19-Question Statutory Ledger (VN-DARU) & Verified ASEAN Enforcement Feed (2021–2026)",
      led_sec_sub: "Examine all 12 codified statutory items (Law 71, Resolution 05, Circulars 15/32/41, Decree 284) and the 7 unresolved implementation questions (first VASP operating license Q07, civil execution Q03, Travel Rule Q10b, IFC sandbox Q11, Penal Code provisions Q14b, 6-month offshore transition Q14c).",
      led_tab_19: "1. Vietnam 19-Question Statutory Ledger",
      led_tab_enf: "2. Verified ASEAN Enforcement & Case Law (11)",
      lf_all: "All Items (19)",
      lf_open: "Unresolved — OPEN (7)",
      lf_res: "Clarified — RESOLVED (12)",
      l19_th_q: "Atomic Statutory Question & Primary Affected Actor",
      l19_th_pil: "Pillar",
      l19_th_open: "Opened By",
      l19_th_res: "Resolving Instrument / Scope Note",
      l19_th_st: "Status",
      ef_th_dt: "Date",
      ef_th_cty: "Jurisdiction / Source",
      ef_th_cat: "Action Type",
      ef_th_sum: "Verified Supervisory / Judicial Summary",
      ef_th_lnk: "Source Link",
      rep_title: "Automated Weekly Regulatory & Market Analysis (Every Monday at 08:00 ICT)",
      rep_btn_html: "Printable Bilingual Web Report ↗",
      rep_btn_pdf: "↓ Download Weekly Report PDF (2 Pages)",
      rep_outlets_toggle: "View disaggregated 10-outlet sitemap & classification counts for the latest completed week",
      rep_th_outlet: "National Newspaper",
      rep_th_raw: "Raw Sitemap URLs",
      rep_th_dara: "VN-DARA Stories (Attention)",
      rep_th_daru: "VN-DARU Stories (Uncertainty)",
      dl_title: "Open Data Download Center (UTF-8 CSV & SHA-256 Checksums)",
      dl_sub: "Byte-locked LF UTF-8 CSV releases verified automatically every Monday via CI SHA-256 gates.",
      dl1_desc: "308 complete ISO weeks: primary observed VN-DARU (Mean=100 & Jeffreys 95% bounds), real-time one-sided series, VN-DARA, matched GDELT & 19-question ledger.",
      dl2_desc: "Outlet-level weekly panel (10 national outlets × 308 weeks): raw sitemap counts, centered & one-sided 13w medians, VN-DARA & VN-DARU counts.",
      dl3_desc: "38,089 candidate URLs (38,089 × 26 cols) with content_tier flags, calibrated Platt probabilities & zero copyrighted newspaper prose.",
      dl5_desc: "308-week harmonized statutory uncertainty backlogs across 6 ASEAN jurisdictions (r = 0.894 vs. VN 19-Q ledger) & EU MiCA risk comparison.",
      dl6_title: "5. 85-Firm Balance-Sheet & Capital Threshold Suite",
      dl6_desc: "Point-in-time 2024Q3 VAS balance sheets for 27 banks, 28 brokerages, 12 ICT firms & 18 controls with verified VASP consortium notes.",
      dl4_title: "6. VN-DARU Policy Brief (Issue No. 01 — v2.3.5)",
      dl4_desc: "2-page bilingual brief covering observed-count Bayesian break dating, the 19-question legal ledger, and brokerage–control spread evidence.",
      dl_btn_csv: "↓ Download Weekly CSV",
      dl_btn_panel: "↓ Download 10-Outlet Panel",
      dl_btn_man: "↓ Download Manifest CSV",
      dl_btn_asean: "↓ Download ASEAN-DARU CSV",
      dl_btn_firms: "↓ Download 85-Firm CSV",
      dl_btn_brief: "↓ Download Policy Brief PDF",
      q_title: "Quarterly Monitor (2025Q1–2026Q4*) & ASEAN-DARU Network",
      q_sub: "Quarterly means standardized to 2021–2026 Mean = 100 and live ASEAN-6 + EU MiCA node status.",
      th_q: "Quarter",
      th_lic: "Lic-Excl",
      th_tax: "Tax/Acct*",
      th_country: "ASEAN-DARU Node",
      th_regime: "Core Regulatory Framework",
      th_status: "Status",
      cite_title: "How to Cite VN-DARU & ASEAN-DARU",
      cite_sub: "Cite the open Zenodo dataset, GitHub replication suite, corporate-finance panel, and bilingual Policy Brief.",
      btn_copy: "Copy Citation",
      cite_tab_press: "Media & Policy Brief Citation",
      rad_title: "Policy Media Monitor & Institutional Codification Timeline (2023–2026)",
      rad_sub: "Synthesizes recent regulatory press coverage across 10 national outlets, 8 institutional milestones (2023–2026), and the 7 unresolved statutory questions.",
      rad_tab_sig: "1. Policy Press Digest",
      rad_tab_jrn: "2. 8 Institutional Milestones",
      rad_tab_opn: "3. Open Statutory Issues (7)",
      footer_lic: "Licensed under Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
  };

  const CITATIONS = {
    bibtex: `@dataset{HuynhTran2026_VNDARU_Dataset,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {{VN-DARU} and {VN-DARA}: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021--2026 (Release v2.3.5)},
  year         = {2026},
  publisher    = {Zenodo},
  version      = {v2.3.5},
  doi          = {10.5281/zenodo.24855725},
  url          = {https://doi.org/10.5281/zenodo.24855725}
}

@article{HuynhTran2026_Intermediary_Micro,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {Regulatory Uncertainty, Pilot Entry Capacity, and Financial-Intermediary Adaptation: Firm-Level Bayesian Evidence from Vietnam's Crypto-Asset Pilot},
  year         = {2026},
  note         = {VN-DARU / ASEAN-DARU Research Suite (85-Firm VAS & OHLCV Panel, 2021--2026)},
  url          = {https://github.com/VHM43564H/VN-DARU-2}
}`,
    apa: `1. Open Dataset on Zenodo (Release v2.3.5):
Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (v2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725

2. Corporate-Finance & Cross-Border Prudential Architecture (85-Firm Institutional Panel & ASEAN-DARU v1.0):
Huynh, T. T., & Tran, T. M. H. (2026). Regulatory uncertainty, pilot entry capacity, and financial-intermediary adaptation: Firm-level Bayesian evidence from Vietnam's crypto-asset pilot. https://vhm43564h.github.io/VN-DARU-2/`,
    policy: `[VN] Nguồn dữ liệu: Đài Quan sát Dữ liệu Mở Chỉ số Bất định Pháp lý Tài sản số Việt Nam & Đông Nam Á (VN-DARU v2.3.5 / ASEAN-DARU Observatory v2.4.0), xây dựng bởi Huỳnh Tấn Tới (Agribank) & Trần Thị Mỹ Hướng* (Trường Đại học Ngân hàng TP.HCM), truy cập tại https://vhm43564h.github.io/VN-DARU-2/ (DOI: https://doi.org/10.5281/zenodo.24855725).

[EN] Source: Vietnam & ASEAN Digital-Asset Regulatory Uncertainty Open Data Observatory (VN-DARU v2.3.5 / Observatory v2.4.0), developed by Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City), available at https://vhm43564h.github.io/VN-DARU-2/ (DOI: https://doi.org/10.5281/zenodo.24855725).`,
  };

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
    STATE.lang = lang;
    document.documentElement.lang = lang;
    document.getElementById("btnVi").classList.toggle("active", lang === "vi");
    document.getElementById("btnEn").classList.toggle("active", lang === "en");
    const dict = I18N[lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.innerHTML = dict[k];
    });
    const srch = document.getElementById("simSearchInput");
    if (srch && dict.sim_search_ph) srch.placeholder = dict.sim_search_ph;
    populateMetaAndTables();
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
    document.getElementById("maToggleWrap").style.visibility =
      mode === "spillover" || mode === "asean_backlog" ? "hidden" : "visible";
    renderChart();
  };

  window.setRange = function (rng, btn) {
    STATE.range = rng;
    STATE.hoverIdx = null;
    document.querySelectorAll(".range-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderChart();
  };

  window.setCiteFmt = function (fmt, btn) {
    STATE.citeFmt = fmt;
    document.querySelectorAll(".cite-tabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    document.getElementById("citeBox").textContent = CITATIONS[fmt];
  };

  window.copyCitation = function () {
    const txt = CITATIONS[STATE.citeFmt];
    navigator.clipboard.writeText(txt).then(() => {
      const b = document.getElementById("btnCopyCite");
      const orig = b.innerHTML;
      b.innerHTML = STATE.lang === "vi" ? "✓ Đã sao chép!" : "✓ Copied!";
      setTimeout(() => { b.innerHTML = orig; }, 1600);
    });
  };

  window.exportChartPNG = function () {
    const srcCanvas = document.getElementById("mainChart");
    if (!srcCanvas) return;
    const out = document.createElement("canvas");
    const padTop = 58;
    const padBot = 32;
    out.width = srcCanvas.width;
    out.height = srcCanvas.height + (padTop + padBot) * (window.devicePixelRatio || 1);
    const dpr = window.devicePixelRatio || 1;
    const octx = out.getContext("2d");
    const isDark = STATE.theme === "dark";
    octx.fillStyle = isDark ? "#0f172a" : "#ffffff";
    octx.fillRect(0, 0, out.width, out.height);

    octx.save();
    octx.scale(dpr, dpr);
    const wCss = out.width / dpr;
    const hCss = out.height / dpr;
    octx.fillStyle = isDark ? "#f1f5f9" : "#0b2545";
    octx.font = "bold 15px sans-serif";
    const modeNames = {
      headline: "VN-DARU v2.3.5 Weekly Regulatory Uncertainty Index & Jeffreys 95% Credible Band",
      compare: "VN-DARU vs. VN-DARA Regulatory Attention vs. Domain-Matched GDELT",
      subindices: "VN-DARU Firm-Excluded Licensing & Statutory Pillar Sub-Indices",
      spillover: "VN-DARU Bayesian Portfolio & 85-Firm Mundlak Posterior Estimates (±0.10 SD ROPE)",
      asean_backlog: "ASEAN-DARU v1.0 Harmonized 6-Country Statutory Uncertainty Backlogs (2021–2026)",
    };
    octx.fillText(modeNames[STATE.mode] || "VN-DARU Observatory", 18, 26);
    octx.fillStyle = isDark ? "#94a3b8" : "#64748b";
    octx.font = "12px sans-serif";
    octx.fillText("Huynh Tan Toi & Tran Thi My Huong (2026) • https://vhm43564h.github.io/VN-DARU-2/ • CC-BY 4.0", 18, 45);
    octx.restore();

    octx.drawImage(srcCanvas, 0, padTop * dpr);

    octx.save();
    octx.scale(dpr, dpr);
    octx.fillStyle = isDark ? "#64748b" : "#94a3b8";
    octx.font = "11px sans-serif";
    octx.fillText("DOI: 10.5281/zenodo.24855725 • Exported from VN-DARU / ASEAN-DARU Open Data Observatory", 18, hCss - 11);
    octx.restore();

    const a = document.createElement("a");
    a.download = `VN_DARU_${STATE.mode}_${STATE.range}.png`;
    a.href = out.toDataURL("image/png");
    a.click();
  };

  function populateMetaAndTables() {
    const d = STATE.data;
    if (!d) return;
    const m = d.meta;
    document.getElementById("kpiLatest").textContent = m.latest_bbd.toFixed(1);
    document.getElementById("kpiLatestSub").textContent =
      STATE.lang === "vi"
        ? `Tuần ${m.period_end} • 4W-MA: ${m.latest_bbd_4w_ma.toFixed(1)}`
        : `Week ${m.period_end} • 4W-MA: ${m.latest_bbd_4w_ma.toFixed(1)}`;
    document.getElementById("kpiPeak").textContent = m.peak_bbd.toFixed(1);
    document.getElementById("kpiPeakSub").textContent =
      STATE.lang === "vi" ? `Tuần ${m.peak_week} (Nghị quyết 05)` : `Week ${m.peak_week} (Resolution 05)`;
    document.getElementById("kpiShiftSub").textContent =
      STATE.lang === "vi" ? `95% CI: 15/07 đến 25/11/2024` : `95% CI: 15 Jul to 25 Nov 2024`;

    if (m.sha256_checksums) {
      const setH = (id, fn) => {
        const el = document.getElementById(id);
        if (el && m.sha256_checksums[fn]) {
          el.textContent = "SHA-256: " + m.sha256_checksums[fn].slice(0, 26) + "...";
        }
      };
      setH("hashWeekly", "VN_DARU_Weekly_Index.csv");
      setH("hashPanel", "VN_DARU_10Papers_Panel.csv");
      setH("hashManifest", "VN_DARU_Article_Manifest_Public.csv");
      setH("hashAsean", "asean_daru_weekly_backlog_308w.csv");
      setH("hashFirms", "tab_b3_v22_firm_consortium_dossiers_85.csv");
    }

    const qBody = document.querySelector("#quarterlyTable tbody");
    const qRows = d.quarterly.filter((r) => r.yq >= "2025Q1");
    qBody.innerHTML = qRows
      .map(
        (r) => `<tr>
          <td><strong>${r.yq}${r.yq === "2026Q4" ? "*" : ""}</strong></td>
          <td class="num"><strong>${r.bbd.toFixed(1)}</strong></td>
          <td class="num">${r.sub_lic.toFixed(1)}</td>
          <td class="num">${r.sub_tax.toFixed(1)}</td>
          <td class="num">${r.sub_aml.toFixed(1)}</td>
        </tr>`
      )
      .join("");

    const aBody = document.querySelector("#aseanTable tbody");
    aBody.innerHTML = (d.asean_daru || [])
      .map((a) => {
        const nm = STATE.lang === "vi" ? a.name_vi : a.name_en;
        const cls = a.iso === "VN" ? "badge-live" : "badge-phase";
        return `<tr>
          <td><strong>${escHtml(nm)}</strong></td>
          <td>${escHtml(a.regime)}</td>
          <td><span class="${cls}">${escHtml(a.status)}</span></td>
        </tr>`;
      })
      .join("");

    document.getElementById("citeBox").textContent = CITATIONS[STATE.citeFmt];
    renderWeeklyReport();
    renderPolicyRadar();
  }

  /* --- Section 2: ASEAN-6 & EU MiCA Cross-Border Capital Bars & Legal Risk Matrix --- */
  function renderAseanSection() {
    const d = STATE.data;
    if (!d || !Array.isArray(d.asean_capital_7)) return;
    const rows = d.asean_capital_7.slice();

    // 1. Visual Log-Scale Bars (sorted descending by USD capital)
    const sorted = rows.slice().sort((a, b) => Number(b.min_capital_usd_m) - Number(a.min_capital_usd_m));
    const logMin = Math.log10(0.08);
    const logMax = Math.log10(450);
    const barWrap = document.getElementById("capWallBars");
    if (barWrap) {
      barWrap.innerHTML = sorted
        .map((r) => {
          const usd = Number(r.min_capital_usd_m);
          const pct = Math.max(4, Math.min(100, ((Math.log10(usd) - logMin) / (logMax - logMin)) * 100));
          const col = r.jurisdiction_code === "VN" ? "#b91c1c" : r.jurisdiction_code === "EU" ? "#2563eb" : "#475569";
          const usdLbl = usd >= 1 ? `$${usd.toFixed(1)}M` : `$${(usd * 1000).toFixed(0)}k`;
          const mult = Number(r.multiple_vs_eu_mica_class3);
          const multLbl = mult >= 10 ? `${mult.toFixed(0)}x MiCA` : `${mult.toFixed(2)}x MiCA`;
          return `<div class="cw-row">
            <div class="cw-label">${escHtml(r.jurisdiction_code)} — ${escHtml(r.jurisdiction_name.split(" (")[0])}</div>
            <div class="cw-track"><div class="cw-fill" style="width:${pct.toFixed(1)}%;background:${col};"></div></div>
            <div class="cw-val" style="${r.jurisdiction_code === "VN" ? "color:var(--crimson);" : ""}">${usdLbl} (${multLbl})</div>
          </div>`;
        })
        .join("");
    }

    // 2. 7-Jurisdiction Table
    const tbody = document.querySelector("#aseanCompareTable tbody");
    if (!tbody) return;
    tbody.innerHTML = rows
      .map((r) => {
        const usd = Number(r.min_capital_usd_m);
        const usdLbl = usd >= 1 ? `$${usd.toFixed(2)}M` : `$${(usd * 1000).toFixed(0)}k`;
        const mult = Number(r.multiple_vs_eu_mica_class3);
        const multStr = mult >= 10 ? `${mult.toLocaleString()}x` : `${mult.toFixed(2)}x`;
        const statCell = r.flagship_url
          ? `<a href="${escHtml(r.flagship_url)}" target="_blank" rel="noopener">${escHtml(r.flagship_statute)} ↗</a> <span class="badge-neutral">${escHtml(r.verification_tag)}</span>`
          : `${escHtml(r.flagship_statute)} <span class="badge-neutral">${escHtml(r.verification_tag)}</span>`;
        const custCell = r.custody_url
          ? `${escHtml(r.client_custody_segregation)} (<a href="${escHtml(r.custody_url)}" target="_blank" rel="noopener">Source ↗</a>)`
          : escHtml(r.client_custody_segregation);
        const score = Number(r.risk_score_1_25);
        const rCls = score >= 16 ? "badge-red" : score >= 10 ? "badge-orange" : "badge-yellow";
        return `<tr class="pbi-click-row" onclick="openJurDrawer('${escHtml(r.jurisdiction_code)}')">
          <td><strong>${escHtml(r.jurisdiction_name)}</strong><br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.primary_regulator)}</span></td>
          <td>${statCell}</td>
          <td class="num"><strong>${usdLbl}</strong><br/><span style="font-size:11.5px;color:var(--crimson);font-weight:700;">${multStr} MiCA</span></td>
          <td>${custCell}</td>
          <td>${escHtml(r.tax_regime)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">AML: ${escHtml(r.travel_rule_and_aml)}</span></td>
          <td class="num"><span class="${rCls}">${score}/25 • ${escHtml(r.risk_level.split(" ")[0])}</span><br/><span style="font-size:11px;color:var(--ink-muted);">S=${r.risk_severity_1_5} × L=${r.risk_likelihood_1_5}</span></td>
        </tr>`;
      })
      .join("");
  }

  /* --- Section 3: Interactive 85-Firm Capital-Wall Simulator --- */
  function firmPassesRegime(firm, reg) {
    const isFinTech = firm.sector_group === "BANK" || firm.sector_group === "BROKERAGE" || firm.sector_group === "TECH";
    if (!isFinTech) return false;
    const ch = Number(firm.charter_2024q3_bn) || 0;
    const eq = Number(firm.eq_2024q3_bn) || 0;
    const prof = Number(firm.trailing_profit_2024q3_bn) || 0;
    if (reg.code === "VN_EXP") {
      return Number(firm.Expected_Exposure) === 1;
    }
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
      const cls = `sim-pill ${r.vnRule ? "vn-wall" : ""} ${idx === STATE.simRegimeIdx ? "active" : ""}`;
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
    const reg = SIM_REGIMES[STATE.simRegimeIdx] || SIM_REGIMES[8];
    const allFirms = d.firms_85;
    const isVi = STATE.lang === "vi";

    let passBank = 0, passBrok = 0, passTech = 0;
    allFirms.forEach((f) => {
      if (firmPassesRegime(f, reg)) {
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
          <div class="sim-stat-lbl">${isVi ? "Ngân hàng Thương mại Đạt chuẩn" : "Eligible Commercial Banks"}</div>
          <div class="sim-stat-val">${passBank}/27 <span style="font-size:13px;color:var(--teal);">(${((100 * passBank) / 27).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Công ty Chứng khoán Đạt chuẩn" : "Eligible Securities Brokerages"}</div>
          <div class="sim-stat-val" style="color:${passBrok <= 7 ? "var(--crimson)" : "var(--ink)"};">${passBrok}/28 <span style="font-size:13px;">(${((100 * passBrok) / 28).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Doanh nghiệp Công nghệ / ICT" : "Eligible ICT / Tech Firms"}</div>
          <div class="sim-stat-val">${passTech}/12 <span style="font-size:13px;color:var(--teal);">(${((100 * passTech) / 12).toFixed(1)}%)</span></div>
        </div>
        <div class="sim-stat-card">
          <div class="sim-stat-lbl">${isVi ? "Tổng Định chế Đủ Điều kiện (Trên 67)" : "Total Eligible Intermediaries (of 67)"}</div>
          <div class="sim-stat-val" style="color:var(--primary);">${passTot}/67 <span style="font-size:13px;">(${((100 * passTot) / 67).toFixed(1)}%)</span></div>
        </div>`;
    }

    const q = (document.getElementById("simSearchInput")?.value || "").trim().toLowerCase();
    const filtered = allFirms
      .filter((f) => STATE.simSector === "ALL" || f.sector_group === STATE.simSector)
      .filter((f) => !q || String(f.ticker).toLowerCase().includes(q) || String(f.name_en).toLowerCase().includes(q) || String(f.verified_pilot_consortium_note || "").toLowerCase().includes(q))
      .sort((a, b) => Number(b.eq_2024q3_bn) - Number(a.eq_2024q3_bn));

    const tbody = document.querySelector("#firms85Table tbody");
    if (!tbody) return;
    tbody.innerHTML = filtered
      .map((f) => {
        const isControl = f.sector_group === "CONTROL";
        const ok = firmPassesRegime(f, reg);
        let statusHtml = "";
        if (isControl) {
          statusHtml = `<span class="badge-neutral">${isVi ? "Nhóm Đối chứng" : "Control Group"}</span>`;
        } else if (ok) {
          statusHtml = `<span class="badge-pass">${isVi ? "✓ ĐẠT NGƯỠNG" : "✓ PASSES FLOOR"}</span>`;
        } else {
          statusHtml = `<span class="badge-fail">${isVi ? "✗ CHƯA ĐẠT" : "✗ BELOW FLOOR"}</span>`;
        }
        const eq = Number(f.eq_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const ch = Number(f.charter_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const pf = Number(f.trailing_profit_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 1 });
        const dae = Number(f.raw_dae_pre2025_strict) || 0;
        const note = f.verified_pilot_consortium_note
          ? `<strong style="color:var(--teal);">${escHtml(f.verified_pilot_consortium_note)}</strong>`
          : `<span style="color:var(--ink-muted);">${escHtml(f.name_en)}</span>`;
        return `<tr class="pbi-click-row" onclick="openFirmDrawer('${escHtml(f.ticker)}')">
          <td><strong>${escHtml(f.ticker)}</strong> <span style="font-size:11px;color:var(--ink-muted);">(${escHtml(f.exchange)})</span></td>
          <td><span class="badge-phase">${escHtml(f.sector_group)}</span></td>
          <td class="num"><strong>${eq}</strong></td>
          <td class="num">${ch}</td>
          <td class="num" style="color:${Number(f.trailing_profit_2024q3_bn) < 0 ? "var(--crimson)" : "inherit"};">${pf}</td>
          <td class="num">${dae > 0 ? `<strong>${dae}</strong>` : "0"}</td>
          <td>${note}</td>
          <td class="num">${statusHtml}</td>
        </tr>`;
      })
      .join("");
  };

  /* --- Section 4: 19-Question Statutory Ledger & Verified ASEAN Enforcement --- */
  window.setLedgerView = function (view, btn) {
    STATE.ledView = view;
    document.getElementById("btnLedView19").classList.toggle("active", view === "vn19");
    document.getElementById("btnLedViewEnf").classList.toggle("active", view === "enf");
    document.getElementById("ledger19Pane").style.display = view === "vn19" ? "block" : "none";
    document.getElementById("ledgerEnfPane").style.display = view === "enf" ? "block" : "none";
  };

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
          const stBadge = isOpen
            ? `<span class="badge-red">OPEN</span>`
            : `<span class="badge-pass">RESOLVED</span>`;
          const resInfo = r.resolved_doc_clause
            ? `<strong>${escHtml(r.resolved_doc_clause)}</strong> (${escHtml(r.resolved_date)})<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.scope_note)}</span>`
            : `<span style="color:var(--ink-muted);">${escHtml(r.scope_note)}</span>`;
          return `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
            <td><strong>${escHtml(r.question_id)}</strong></td>
            <td><strong>${escHtml(r.sub_question)}</strong><br/><span style="font-size:11.5px;color:var(--ink-muted);">Actor: ${escHtml(r.affected_actor)}</span></td>
            <td><span class="badge-phase">${escHtml(r.pillar)}</span></td>
            <td>${escHtml(r.open_date)}<br/><span style="font-size:11.5px;color:var(--ink-muted);">${escHtml(r.open_source)}</span></td>
            <td>${resInfo}</td>
            <td class="num">${stBadge}</td>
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
            ? `<a href="${escHtml(e.verified_url)}" target="_blank" rel="noopener">${escHtml(e.verification_tag)} ↗</a>`
            : `<span class="badge-neutral">${escHtml(e.verification_tag)}</span>`;
          return `<tr>
            <td><strong>${escHtml(e.event_date)}</strong></td>
            <td><strong>${escHtml(e.country)}</strong> • <code>${escHtml(e.ldh_source)}</code></td>
            <td><span class="badge-orange">${escHtml(e.action_category)}</span></td>
            <td>${escHtml(e.summary)} <span style="font-size:11px;color:var(--ink-muted);">[${escHtml(e.source_id)}]</span></td>
            <td class="num">${lnk}</td>
          </tr>`;
        })
        .join("");
    }
  }

  function fmtBoldHtml(s) {
    return escHtml(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  }

  function renderWeeklyReport() {
    const rep = STATE.report;
    const grid = document.getElementById("repNarrativeGrid");
    if (!rep || !grid) return;

    const isVi = STATE.lang === "vi";
    const nar = isVi ? rep.narrative.vi : rep.narrative.en;
    const subEl = document.getElementById("repSubtitle");
    if (subEl) {
      subEl.textContent = isVi
        ? `Kỳ báo cáo: Tuần ISO ${rep.week_start} đến ${rep.week_end} (N = ${rep.n_total_weeks} tuần) • Phát hành tự động: ${rep.generated_at_ict} • Tổng hợp định kỳ từ 10 đầu báo quốc gia & Sổ cái pháp lý`
        : `Reporting window: ISO Week ${rep.week_start} to ${rep.week_end} (N = ${rep.n_total_weeks} weeks) • Published: ${rep.generated_at_ict} • Synthesized across 10 national outlets & statutory ledger`;
    }
    const hlEl = document.getElementById("repHeadline");
    if (hlEl) hlEl.textContent = nar.headline;

    const cards = isVi
      ? [
          { tag: "1. Diễn biến chỉ số & tiêu điểm chính sách trong tuần", body: nar.p1_exec },
          { tag: "2. Phân rã theo trụ cột pháp lý & thích ứng định chế", body: nar.p2_sub_and_ledger },
          { tag: "3. Liên thông chính sách quốc tế & đối sánh khu vực", body: nar.p3_regime_context },
          { tag: "4. Triển vọng thực thi & các vấn đề pháp lý đang mở", body: nar.p4_method_guard },
        ]
      : [
          { tag: "1. Weekly Index Dynamics & Domestic Policy Developments", body: nar.p1_exec },
          { tag: "2. Statutory Pillar Disaggregation & Institutional Implications", body: nar.p2_sub_and_ledger },
          { tag: "3. International Regulatory Spillovers & Comparative Context", body: nar.p3_regime_context },
          { tag: "4. Implementation Outlook & Unresolved Statutory Questions", body: nar.p4_method_guard },
        ];

    grid.innerHTML = cards
      .map((c) => `<div class="rep-card"><div class="rep-card-tag">${escHtml(c.tag)}</div><p>${fmtBoldHtml(c.body)}</p></div>`)
      .join("");

    const sigBox = document.getElementById("repSignalsBox");
    const wkSigs = Array.isArray(rep.week_signals) ? rep.week_signals.slice(0, 6) : [];
    if (sigBox) {
      if (wkSigs.length > 0) {
        sigBox.style.display = "block";
        sigBox.innerHTML = `
          <div class="rep-sig-head">
            <span>${isVi ? `Danh mục bài viết chính sách tiêu biểu ghi nhận trong tuần (${rep.week_start} – ${rep.week_end})` : `Representative Policy Articles Recorded During the Week (${rep.week_start} – ${rep.week_end})`}</span>
            <span style="font-weight:600;color:var(--ink-muted);">${isVi ? "Liên kết trực tiếp tới đầu báo xuất bản gốc" : "Direct links to original national publishers"}</span>
          </div>
          <div class="rep-sig-grid">
            ${wkSigs
              .map((s) => {
                const catTxt = isVi ? s.category_vi : s.category_en;
                const hlTxt = isVi ? s.headline_vi : s.theme_en.charAt(0).toUpperCase() + s.theme_en.slice(1);
                const outTxt = isVi ? s.outlet_vi : s.outlet_en;
                const bCls = s.is_daru ? "badge-red" : s.is_vn_reg ? "badge-phase" : "badge-orange";
                return `<div class="rep-sig-pill">
                  <div class="rep-sig-meta">
                    <span><strong>${escHtml(outTxt)}</strong> • ${escHtml(s.pub_date)}</span>
                    <span class="${bCls}">${escHtml(catTxt)}</span>
                  </div>
                  <a class="rep-sig-link" href="${escHtml(s.url)}" target="_blank" rel="noopener">${escHtml(hlTxt)} ↗</a>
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
            <td><strong>${isVi ? o.name_vi : o.name_en}</strong> <span style="color:var(--ink-muted);font-size:12px;">(${o.code})</span></td>
            <td class="num">${o.tot_raw.toLocaleString()}</td>
            <td class="num">${o.dara}</td>
            <td class="num" style="font-weight:700;color:${o.daru > 0 ? "var(--crimson)" : "var(--ink-muted)"}">${o.daru}</td>
          </tr>`
        )
        .join("");
    }
  }

  /* --- Interactive 5-Mode Canvas Chart Engine (Light/Dark + Crosshair + Mode 5 ASEAN) --- */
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
      renderSpilloverBars(ctx, W, H, d.spillovers, isDark);
      return;
    }

    const wk = d.weekly;
    let startIdx = 0;
    if (STATE.range === "pilot") {
      startIdx = Math.max(0, wk.week.findIndex((w) => w >= "2025-01-06"));
    } else if (STATE.range === "3y") {
      startIdx = Math.max(0, wk.week.findIndex((w) => w >= "2024-01-01"));
    }

    const weeks = wk.week.slice(startIdx);
    const useMA = document.getElementById("chkMA").checked;
    const win = useMA ? 4 : 1;

    let series = [];
    let bandLo = null, bandHi = null;
    let isAseanMode = STATE.mode === "asean_backlog";
    const activeDaru = wk.active_daru || wk.bbd;
    const hasRealtimeTail = Array.isArray(wk.realtime_onesided) && wk.bbd.some((v, idx) => v === null && wk.realtime_onesided[idx] !== null);

    if (STATE.mode === "headline") {
      bandLo = rollingMeanNullable(wk.ci_lo, win).slice(startIdx);
      bandHi = rollingMeanNullable(wk.ci_hi, win).slice(startIdx);
      series = [
        {
          label: STATE.lang === "vi" ? "VN-DARU Hàng tuần (Quan sát)" : "Weekly Observed VN-DARU",
          color: isDark ? "#64748b" : "#94a3b8",
          width: 1.05,
          values: activeDaru.slice(startIdx),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU (Trung bình trượt 4 tuần)" : "VN-DARU (4-Week Moving Avg)",
          color: isDark ? "#38bdf8" : "#0b2545",
          width: 2.35,
          values: rollingMeanNullable(activeDaru, 4).slice(startIdx),
        },
      ];
      if (hasRealtimeTail) {
        const rtOnly = wk.bbd.map((v, idx) => (v === null ? wk.realtime_onesided[idx] : null));
        series.push({
          label: STATE.lang === "vi" ? "Nối tiếp Một phía Thứ Hai (Realtime)" : "Monday One-Sided Extension (Realtime)",
          color: "#14b8a6",
          width: 2.1,
          values: rollingMeanNullable(rtOnly, win).slice(startIdx),
        });
      }
    } else if (STATE.mode === "compare") {
      series = [
        { label: "Observed VN-DARU (10 Outlets)", color: isDark ? "#38bdf8" : "#0b2545", width: 2.2, values: rollingMeanNullable(activeDaru, win).slice(startIdx) },
        { label: "VN-DARA Regulatory Attention", color: "#f59e0b", width: 1.85, values: rollingMeanNullable(wk.dara, win).slice(startIdx) },
        { label: "Domain-Matched Non-10-Outlet GDELT", color: "#14b8a6", width: 1.75, values: rollingMeanNullable(wk.gdelt_excl10, win).slice(startIdx) },
      ];
    } else if (STATE.mode === "subindices") {
      series = [
        { label: STATE.lang === "vi" ? "Cấp phép Ngoại sinh (Exo-Lic)" : "Exogenous Licensing (Exo-Lic)", color: "#3b82f6", width: 2.2, values: rollingMeanNullable(wk.sub_lic, win).slice(startIdx) },
        { label: "AML / FATF & Supervision", color: "#a78bfa", width: 1.85, values: rollingMeanNullable(wk.sub_aml, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Thuế & Kế toán*" : "Tax & Accounting*", color: "#f59e0b", width: 1.55, values: rollingMeanNullable(wk.sub_tax, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Tài sản & Thanh toán*" : "Property & Payment*", color: "#14b8a6", width: 1.55, values: rollingMeanNullable(wk.sub_prop, win).slice(startIdx) },
      ];
    } else if (isAseanMode && wk.asean_backlog) {
      const ab = wk.asean_backlog;
      const sgThMy = (ab.open_q_SG || []).map((v, i) => {
        if (v === null || v === undefined) return null;
        return +(((v + (ab.open_q_TH[i] || 0) + (ab.open_q_MY[i] || 0)) / 3).toFixed(2));
      });
      series = [
        { label: STATE.lang === "vi" ? "Việt Nam (VN — Sổ cái 6 trụ cột)" : "Vietnam (VN — 6-Pillar Backlog)", color: "#ef4444", width: 2.5, values: (ab.open_q_VN || []).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Philippines (PH — Đóng băng VASP)" : "Philippines (PH — BSP Moratorium)", color: "#f59e0b", width: 1.9, values: (ab.open_q_PH || []).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Indonesia (ID — Bappebti sang OJK)" : "Indonesia (ID — Bappebti to OJK)", color: "#14b8a6", width: 1.9, values: (ab.open_q_ID || []).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Trung bình SG / TH / MY (Đã cấp phép)" : "SG / TH / MY Mean (Licensed DAXs)", color: "#3b82f6", width: 2.0, values: sgThMy.slice(startIdx) },
      ];
    }

    const pad = { l: 54, r: 22, t: 24, b: 34 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    let yMin = 0, yMax = isAseanMode ? 6.3 : 120;
    if (!isAseanMode) {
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
    const nTicks = isAseanMode ? 6 : 5;
    for (let g = 0; g <= nTicks; g++) {
      const val = isAseanMode ? g : yMin + (g / nTicks) * (yMax - yMin);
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
      ctx.fillStyle = isDark ? "rgba(56, 189, 248, 0.16)" : "rgba(147, 197, 253, 0.35)";
      ctx.fill();
    }

    if (!isAseanMode) {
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
    d.events.forEach((ev) => {
      const idx = weeks.indexOf(ev.week);
      if (idx >= 0) {
        evMap[idx] = ev;
        const xx = xOf(idx);
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = isDark ? "rgba(248, 113, 113, 0.45)" : "rgba(185, 28, 28, 0.45)";
        ctx.beginPath();
        ctx.moveTo(xx, pad.t);
        ctx.lineTo(xx, pad.t + ph);
        ctx.stroke();
        ctx.fillStyle = isDark ? "#fca5a5" : "#991b1b";
        ctx.font = "bold 10px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(ev.code, xx, pad.t - 6);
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

    // Interactive Hover Crosshair & Highlight Dots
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
    ctx.textAlign = "center";
    const step = Math.max(1, Math.floor(weeks.length / 8));
    for (let i = 0; i < weeks.length; i += step) {
      ctx.fillText(weeks[i].slice(0, 7), xOf(i), H - 10);
    }

    let legHtml = "";
    if (bandLo) {
      legHtml += `<span class="legend-item"><span class="legend-swatch" style="background:#38bdf8"></span>${STATE.lang === "vi" ? "Dải tin cậy Jeffreys 95%" : "Jeffreys 95% Credible Band"}</span>`;
    }
    legHtml += series
      .map((s) => `<span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${escHtml(s.label)}</span>`)
      .join("");
    document.getElementById("chartLegend").innerHTML = legHtml;

    CHART_GEOM = { pad, pw, ph, weeks, series, evMap, openQ: wk.open_q.slice(startIdx), isAseanMode };
  };

  function renderSpilloverBars(ctx, W, H, rows, isDark) {
    const pad = { l: 290, r: 125, t: 28, b: 36 };
    const pw = Math.max(120, W - pad.l - pad.r);
    const ph = H - pad.t - pad.b;
    const xMin = -0.20, xMax = 0.50;
    const xOf = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * pw;
    const rowH = ph / rows.length;

    // Shaded ±0.10 SD ROPE Band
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
    [-0.1, 0, 0.1, 0.2, 0.3, 0.4].forEach((v) => {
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
      const pRope = r.p_rope !== undefined ? r.p_rope : 0.5;
      ctx.fillStyle = isDark ? "#f1f5f9" : "#0f172a";
      ctx.font = pDir >= 0.975 ? "bold 11.3px sans-serif" : "11.3px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(lbl, pad.l - 12, cy + 4);

      const col = pDir >= 0.975 ? "#ef4444" : pDir >= 0.90 ? "#3b82f6" : "#64748b";
      const x0 = xOf(0);
      const x1 = xOf(r.beta);
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.86;
      ctx.fillRect(Math.min(x0, x1), cy - 8, Math.max(2, Math.abs(x1 - x0)), 16);
      ctx.globalAlpha = 1;

      const ciL = xOf(r.beta - 1.96 * r.se);
      const ciR = xOf(r.beta + 1.96 * r.se);
      ctx.strokeStyle = isDark ? "#e2e8f0" : "#0f172a";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(ciL, cy);
      ctx.lineTo(ciR, cy);
      ctx.stroke();

      ctx.fillStyle = col;
      ctx.font = "bold 10.8px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(`Med=${r.beta.toFixed(3)} (P>0:${pDir.toFixed(2)}, ROPE:${pRope.toFixed(2)})`, Math.max(ciR, x1) + 6, cy + 4);
    });

    document.getElementById("chartLegend").innerHTML =
      STATE.lang === "vi"
        ? `<span><strong>Ghi chú (v2.3.5 Bayes):</strong> Dải nền xanh lá biểu thị vùng tương đương thực tiễn ROPE ±0,10 SD; thanh đỏ biểu thị bằng chứng định hướng mạnh P(β > 0) ≥ 0,975.</span>`
        : `<span><strong>Note (v2.3.5 Bayes):</strong> Shaded teal band marks the pre-committed ±0.10 SD ROPE; red bars denote strong directional evidence P(β > 0) ≥ 0.975.</span>`;
    CHART_GEOM = null;
  }

  function setupHover() {
    const canvas = document.getElementById("mainChart");
    const tip = document.getElementById("chartTooltip");
    if (!canvas || !tip) return;
    canvas.addEventListener("mousemove", (e) => {
      if (!CHART_GEOM) {
        tip.style.display = "none";
        return;
      }
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { pad, pw, weeks, series, evMap, openQ, isAseanMode } = CHART_GEOM;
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
      let html = `<div style="font-weight:700;margin-bottom:4px;color:#38bdf8;">ISO Week: ${weeks[idx]}</div>`;
      series.forEach((s) => {
        const val = s.values[idx];
        const vStr = val === null || val === undefined ? "NaN" : isAseanMode ? `${val} / 6` : val.toFixed(2);
        html += `<div>${escHtml(s.label)}: <strong>${vStr}</strong></div>`;
      });
      if (!isAseanMode && openQ && openQ[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;margin-top:2px;">VN Open Statutory Questions: <strong>${openQ[idx]}/19</strong></div>`;
      }
      if (evMap[idx]) {
        const evTxt = STATE.lang === "vi" ? evMap[idx].vi : evMap[idx].en;
        html += `<div style="margin-top:5px;padding-top:4px;border-top:1px solid #334155;color:#fde68a;">★ ${escHtml(evTxt)}</div>`;
      }
      tip.innerHTML = html;
      tip.style.display = "block";
      const leftPos = mx + 18 + 275 > rect.width ? mx - 280 : mx + 16;
      tip.style.left = Math.max(8, leftPos) + "px";
      tip.style.top = Math.max(8, Math.min(rect.height - 130, my - 20)) + "px";
    });
    canvas.addEventListener("mouseleave", () => {
      STATE.hoverIdx = null;
      tip.style.display = "none";
      renderChart();
    });
    window.addEventListener("resize", () => { renderChart(); renderPbiTrendVisual(); });
  }

  /* =========================================================================
     POWER BI INTERACTIVE STUDIO & SLIDE-OVER DRILL-THROUGH ENGINE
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
    { key: "Licensing_Sandbox", wkCol: "sub_lic", vi: "Cấp phép & Sandbox", en: "Licensing & Sandbox", col: "#2563eb" },
    { key: "AML_FATF", wkCol: "sub_aml", vi: "AML / FATF & Giám sát", en: "AML / FATF & Supervision", col: "#7c3aed" },
    { key: "Tax_Accounting", wkCol: "sub_tax", vi: "Thuế & Kế toán", en: "Tax & Accounting", col: "#f59e0b" },
    { key: "Property_Payment", wkCol: "sub_prop", vi: "Tài sản & Thanh toán", en: "Property & Payment", col: "#14b8a6" },
  ];

  const PBI_REGIMES = [
    { code: "ALL", vi: "Tất cả", en: "All", fn: () => true },
    { code: "PRE24", vi: "Tiền Luật (21–23)", en: "Pre-Draft (21–23)", fn: (w) => w < "2024-01-01" },
    { code: "DRAFT24", vi: "Khởi thảo (2024)", en: "Drafting (2024)", fn: (w) => w >= "2024-01-01" && w < "2025-01-01" },
    { code: "PILOT25", vi: "Thí điểm NQ05 (2025)", en: "Pilot Launch (2025)", fn: (w) => w >= "2025-01-01" && w < "2026-01-01" },
    { code: "CLAR26", vi: "Thông tư 15/32 (2026)", en: "2026 Circulars", fn: (w) => w >= "2026-01-01" },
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
    if (STATE.pbi.pillar) openPillarDrawer(pkey);
  };

  window.setPbiMatrixTab = function (tab) {
    STATE.pbi.matTab = tab;
    ["Led", "Jur", "Firms", "News"].forEach((s) => {
      const m = { Led: "ledger", Jur: "jur", Firms: "firms", News: "news" }[s];
      document.getElementById("pbiMatTab" + s)?.classList.toggle("active", m === tab);
    });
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

    // 1. Slicers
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

    // 2. Active Breadcrumb Chips
    const chips = [];
    if (STATE.pbi.year !== "ALL") chips.push(`<span class="pbi-chip" onclick="clearPbiDim('year')">${isVi ? "Năm" : "Year"}: ${STATE.pbi.year} ✕</span>`);
    if (STATE.pbi.regime !== "ALL") {
      const ro = PBI_REGIMES.find((x) => x.code === STATE.pbi.regime);
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('regime')">${ro ? (isVi ? ro.vi : ro.en) : STATE.pbi.regime} ✕</span>`);
    }
    if (STATE.pbi.lockedPeriod) chips.push(`<span class="pbi-chip" onclick="clearPbiDim('period')">${isVi ? "Kỳ khóa" : "Locked"}: ${STATE.pbi.lockedPeriod} ✕</span>`);
    if (STATE.pbi.outlet) {
      const onm = OUTLET_NAMES[STATE.pbi.outlet]?.[isVi ? "vi" : "en"] || STATE.pbi.outlet;
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('outlet')">${isVi ? "Báo" : "Outlet"}: ${onm} ✕</span>`);
    }
    if (STATE.pbi.pillar) {
      const po = PILLAR_SPECS.find((x) => x.key === STATE.pbi.pillar);
      chips.push(`<span class="pbi-chip" onclick="clearPbiDim('pillar')">${po ? (isVi ? po.vi : po.en) : STATE.pbi.pillar} ✕</span>`);
    }
    const chipWrap = document.getElementById("pbiActiveChips");
    if (chipWrap) chipWrap.innerHTML = chips.join("");

    // 3. Compute Cross-Filtered Metrics
    const idxs = getFilteredWeekIndices();
    const wk = d.weekly;
    const cube = d.outlets_10_cube || {};
    const activeSeries = STATE.pbi.pillar
      ? wk[PILLAR_SPECS.find((p) => p.key === STATE.pbi.pillar).wkCol]
      : wk.active_daru || wk.bbd;

    let sumVal = 0, cntVal = 0, peakVal = -1, peakWk = "--";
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
    const condShare = sumDaraStories > 0 ? (100 * sumDaruStories) / sumDaraStories : 0;
    const ledPool = (d.ledger_19 || []).filter((r) => !STATE.pbi.pillar || r.pillar === STATE.pbi.pillar);
    const nOpen = ledPool.filter((r) => r.adjudicated_status === "OPEN").length;
    const nRes = ledPool.length - nOpen;

    const kpiRow = document.getElementById("pbiKpiRow");
    if (kpiRow) {
      const diff100 = meanVal - 100;
      const sign = diff100 >= 0 ? "+" : "";
      kpiRow.innerHTML = `
        <div class="pbi-kpi-tile" onclick="openSummaryKpiDrawer()">
          <div class="pbi-kpi-t-lbl">${isVi ? "Chỉ số Trung bình (Kỳ lọc)" : "Filtered Mean Index"}</div>
          <div class="pbi-kpi-t-val">${meanVal.toFixed(1)}</div>
          <div class="pbi-kpi-t-sub">${sign}${diff100.toFixed(1)} ${isVi ? "so với chuẩn 100" : "vs. Base 100"} (${idxs.length}w)</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#ef4444;" onclick="openSummaryKpiDrawer()">
          <div class="pbi-kpi-t-lbl">${isVi ? "Số Tin Bất Định (VN-DARU)" : "Classified DARU Stories"}</div>
          <div class="pbi-kpi-t-val">${sumDaruStories.toLocaleString()}</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Tỷ trọng" : "Share"} π = ${condShare.toFixed(1)}% ${isVi ? "trên" : "of"} ${sumDaraStories.toLocaleString()} DARA</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#f59e0b;" onclick="openWeekDrawer('${peakWk}')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Đỉnh Trong Vùng Đang Lọc" : "Peak in Active Slice"}</div>
          <div class="pbi-kpi-t-val">${peakVal >= 0 ? peakVal.toFixed(1) : "--"}</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Tuần" : "ISO Week"} ${peakWk} (${isVi ? "Click xem" : "Click to inspect"})</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#14b8a6;" onclick="setPbiMatrixTab('ledger')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Sổ Cái Pháp Lý (Trụ cột lọc)" : "Statutory Ledger Status"}</div>
          <div class="pbi-kpi-t-val">${nOpen} Open / ${nRes} Res</div>
          <div class="pbi-kpi-t-sub">${sumRawUrls.toLocaleString()} ${isVi ? "URL Sitemap đã quét" : "Sitemap URLs scanned"}</div>
        </div>
        <div class="pbi-kpi-tile" style="border-left-color:#7c3aed;" onclick="setPbiMatrixTab('news')">
          <div class="pbi-kpi-t-lbl">${isVi ? "Danh Mục Báo Chí Chính Sách" : "Policy Press Digest"}</div>
          <div class="pbi-kpi-t-val">${(STATE.report?.recent_signals || []).length || 18} ${isVi ? "bài" : "items"}</div>
          <div class="pbi-kpi-t-sub">${isVi ? "Tra cứu danh mục bài viết ↗" : "Examine press digest ↗"}</div>
        </div>`;
    }

    renderPbiTrendVisual(idxs);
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
      if (outObj) suffix += ` • [${outObj[isVi ? "vi" : "en"]}]`;
      if (pilObj) suffix += ` • [${pilObj[isVi ? "vi" : "en"]}]`;
      tTitle.textContent =
        (isVi ? "1. Xu Hướng Bất Định & Chú Ý Pháp Lý" : "1. Regulatory Uncertainty & Attention Trend") + suffix;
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
        return { key: wk.week[i], val: +v.toFixed(1), line: +a.toFixed(1), repWeek: wk.week[i] };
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

    // Secondary Attention Line
    ctx.beginPath();
    buckets.forEach((b, idx) => {
      const cx = pad.l + idx * slotW + slotW * 0.5;
      const yy = yOf(b.line || 0);
      if (idx === 0) ctx.moveTo(cx, yy);
      else ctx.lineTo(cx, yy);
    });
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 1.9;
    ctx.stroke();

    // Baseline 100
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
    ctx.textAlign = "center";
    const step = Math.max(1, Math.ceil(buckets.length / 7));
    for (let i = 0; i < buckets.length; i += step) {
      const lbl = STATE.pbi.gran === "quarter" ? buckets[i].key : buckets[i].key.slice(0, 7);
      ctx.fillText(lbl, pad.l + i * slotW + slotW * 0.5, H - 8);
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
      tip.innerHTML = `
        <div style="font-weight:700;color:#fde047;">${escHtml(b.key)}</div>
        <div>${isVi ? "Chỉ số Cột" : "Primary Bar"}: <strong>${b.val.toFixed(1)}</strong></div>
        <div>${isVi ? "Đường Chú ý (DARA)" : "Attention Line"}: <strong>${b.line.toFixed(1)}</strong></div>
        <div style="font-size:11px;color:#94a3b8;margin-top:3px;">${isVi ? "Chọn cột để lọc chéo & mở hồ sơ chi tiết" : "Select bar to cross-filter & inspect"}</div>`;
      tip.style.display = "block";
      tip.style.left = Math.max(8, Math.min(rect.width - 220, mx + 12)) + "px";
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
          <div class="pbi-ob-num">${it.u} DARU <span style="color:var(--ink-muted);font-weight:400;">/${it.a}</span></div>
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

    const centerLbl = STATE.pbi.pillar
      ? PILLAR_SPECS.find((x) => x.key === STATE.pbi.pillar)?.[isVi ? "vi" : "en"].split(" ")[0]
      : isVi ? "4 Trụ cột" : "4 Pillars";

    svgWrap.innerHTML = `<svg viewBox="0 0 180 180">
      ${paths}
      <text x="90" y="86" text-anchor="middle" fill="var(--ink)" font-size="11.5" font-weight="800">${escHtml(centerLbl)}</text>
      <text x="90" y="103" text-anchor="middle" fill="var(--ink-muted)" font-size="10">${isVi ? "Click lát cắt" : "Click slice"}</text>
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
          <span style="font-variant-numeric:tabular-nums;font-weight:800;">${v.avg.toFixed(1)} <span style="color:var(--ink-muted);font-weight:500;">(${share}%)</span></span>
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
        <thead><tr><th>ID</th><th>${isVi ? "Câu hỏi pháp lý (Click mở chi tiết)" : "Statutory Question (Click to inspect)"}</th><th>${isVi ? "Trụ cột" : "Pillar"}</th><th class="num">${isVi ? "Trạng thái" : "Status"}</th></tr></thead>
        <tbody>${rows
          .map(
            (r) => `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
            <td><strong>${escHtml(r.question_id)}</strong></td>
            <td>${escHtml(r.sub_question)}</td>
            <td><span class="badge-phase">${escHtml(r.pillar)}</span></td>
            <td class="num"><span class="${r.adjudicated_status === "OPEN" ? "badge-red" : "badge-pass"}">${escHtml(r.adjudicated_status)}</span></td>
          </tr>`
          )
          .join("")}</tbody></table>`;
    } else if (tab === "jur") {
      box.innerHTML = `<table class="data-table">
        <thead><tr><th>${isVi ? "Vùng tài phán (Click xem)" : "Jurisdiction"}</th><th class="num">${isVi ? "Vốn sàn" : "Min Capital"}</th><th class="num">vs. MiCA</th><th class="num">${isVi ? "Rủi ro" : "Risk"}</th></tr></thead>
        <tbody>${(d.asean_capital_7 || [])
          .map((r) => {
            const sc = Number(r.risk_score_1_25);
            const cls = sc >= 16 ? "badge-red" : sc >= 10 ? "badge-orange" : "badge-yellow";
            const usd = Number(r.min_capital_usd_m);
            return `<tr class="pbi-click-row" onclick="openJurDrawer('${escHtml(r.jurisdiction_code)}')">
              <td><strong>${escHtml(r.jurisdiction_name)}</strong></td>
              <td class="num"><strong>${usd >= 1 ? "$" + usd.toFixed(1) + "M" : "$" + (usd * 1000).toFixed(0) + "k"}</strong></td>
              <td class="num">${Number(r.multiple_vs_eu_mica_class3).toLocaleString()}x</td>
              <td class="num"><span class="${cls}">${sc}/25</span></td>
            </tr>`;
          })
          .join("")}</tbody></table>`;
    } else if (tab === "firms") {
      const topFirms = (d.firms_85 || [])
        .filter((f) => f.verified_pilot_consortium_note || Number(f.Expected_Exposure) === 1)
        .sort((a, b) => Number(b.eq_2024q3_bn) - Number(a.eq_2024q3_bn))
        .slice(0, 18);
      box.innerHTML = `<table class="data-table">
        <thead><tr><th>Ticker</th><th>Sector</th><th class="num">${isVi ? "Vốn CSH 24Q3" : "24Q3 Equity"}</th><th>${isVi ? "Liên minh VASP" : "Consortium Note"}</th></tr></thead>
        <tbody>${topFirms
          .map(
            (f) => `<tr class="pbi-click-row" onclick="openFirmDrawer('${escHtml(f.ticker)}')">
            <td><strong>${escHtml(f.ticker)}</strong></td>
            <td><span class="badge-phase">${escHtml(f.sector_group)}</span></td>
            <td class="num">${Number(f.eq_2024q3_bn).toLocaleString(undefined, { maximumFractionDigits: 0 })} tỷ</td>
            <td>${escHtml(f.verified_pilot_consortium_note || f.name_en)}</td>
          </tr>`
          )
          .join("")}</tbody></table>`;
    } else {
      const sigPool = (STATE.report?.recent_signals || []).filter(
        (s) => !STATE.pbi.outlet || s.outlet_code === STATE.pbi.outlet
      );
      if (!sigPool.length) {
        box.innerHTML = `<div style="padding:14px;color:var(--ink-muted);">${isVi ? "Chưa có tín hiệu báo chí khớp bộ lọc đầu báo đang chọn." : "No recent media signals match the active outlet filter."}</div>`;
      } else {
        box.innerHTML = `<table class="data-table">
          <thead><tr><th>${isVi ? "Ngày" : "Date"}</th><th>${isVi ? "Đầu báo" : "Outlet"}</th><th>${isVi ? "Chủ đề chính sách ghi nhận (Click xem)" : "Policy Signal Digest (Click to inspect)"}</th><th class="num">${isVi ? "Nguồn" : "Link"}</th></tr></thead>
          <tbody>${sigPool
            .map((s, idx) => {
              const hl = isVi ? s.headline_vi : s.theme_en.charAt(0).toUpperCase() + s.theme_en.slice(1);
              const outNm = isVi ? s.outlet_vi : s.outlet_en;
              const bCls = s.is_daru ? "badge-red" : s.is_vn_reg ? "badge-phase" : "badge-orange";
              return `<tr class="pbi-click-row" onclick="openSignalDrawer(${idx})">
                <td style="white-space:nowrap;"><strong>${escHtml(s.pub_date)}</strong></td>
                <td><span class="${bCls}">${escHtml(outNm)}</span></td>
                <td>${escHtml(hl)}</td>
                <td class="num"><a href="${escHtml(s.url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">↗</a></td>
              </tr>`;
            })
            .join("")}</tbody></table>`;
      }
    }
  }

  /* --- Slide-Over Power BI Drill-Through Drawer Openers --- */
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
    const ev = d.events.find((e) => e.week === wkStr);

    const outRows = Object.keys(OUTLET_NAMES)
      .map((c) => ({
        name: OUTLET_NAMES[c][isVi ? "vi" : "en"],
        tot: cube[c]?.tot[idx] || 0,
        dara: cube[c]?.dara[idx] || 0,
        daru: cube[c]?.daru[idx] || 0,
      }))
      .sort((a, b) => b.daru - a.daru || b.dara - a.dara);

    openDrawer(
      isVi ? "PHÂN RÃ KỲ THỜI GIAN (TIME DRILL-THROUGH)" : "TIME-SLICE DRILL-THROUGH",
      `${periodLbl ? periodLbl + " • " : ""}${isVi ? "Tuần đại diện" : "Representative ISO Week"} ${wkStr}`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Observed VN-DARU</span><strong>${valU !== null ? valU.toFixed(2) : "NaN"}</strong></div>
        <div class="pbi-d-box"><span>Jeffreys 95% CI</span><strong>[${(wk.ci_lo[idx] || 0).toFixed(1)}, ${(wk.ci_hi[idx] || 0).toFixed(1)}]</strong></div>
        <div class="pbi-d-box"><span>VN-DARA Attention</span><strong>${(valA || 0).toFixed(2)}</strong></div>
        <div class="pbi-d-box"><span>Open Statutory Questions</span><strong>${wk.open_q[idx]}/19</strong></div>
      </div>
      ${ev ? `<div style="background:var(--primary-soft);border-left:4px solid var(--primary);padding:9px 12px;border-radius:6px;margin-bottom:12px;"><strong>★ ${escHtml(ev.code)}:</strong> ${escHtml(isVi ? ev.vi : ev.en)}</div>` : ""}
      <div class="pbi-d-sec">${isVi ? "Chỉ Số Con 4 Trụ Cột Trong Tuần" : "Statutory Pillar Sub-Indices"}</div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Exogenous Licensing</span><strong>${(wk.sub_lic[idx] || 0).toFixed(1)}</strong></div>
        <div class="pbi-d-box"><span>AML / FATF</span><strong>${(wk.sub_aml[idx] || 0).toFixed(1)}</strong></div>
        <div class="pbi-d-box"><span>Tax & Accounting</span><strong>${(wk.sub_tax[idx] || 0).toFixed(1)}</strong></div>
        <div class="pbi-d-box"><span>Property & Payment</span><strong>${(wk.sub_prop[idx] || 0).toFixed(1)}</strong></div>
      </div>
      <div class="pbi-d-sec">${isVi ? "Hoạt Động 10 Đầu Báo Quốc Gia Tuần " + wkStr : "10-Outlet Activity in Week " + wkStr}</div>
      <table class="data-table"><thead><tr><th>Outlet</th><th class="num">Sitemap</th><th class="num">DARA</th><th class="num">DARU</th></tr></thead>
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
      isVi ? "HỒ SƠ ĐẦU BÁO QUỐC GIA (OUTLET DRILL-THROUGH)" : "NATIONAL OUTLET DRILL-THROUGH",
      `${OUTLET_NAMES[code][isVi ? "vi" : "en"]} (${code})`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>${isVi ? "Tổng URL Sitemap (308w)" : "Total Sitemap URLs"}</span><strong>${totRaw.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tổng tin VN-DARA" : "Total VN-DARA Stories"}</span><strong>${totA.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tổng tin VN-DARU" : "Total VN-DARU Stories"}</span><strong>${totU.toLocaleString()}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tỷ trọng DARU / DARA" : "Conditional Share π"}</span><strong>${totA > 0 ? ((100 * totU) / totA).toFixed(1) : "0.0"}%</strong></div>
      </div>
      <p style="color:var(--ink-secondary);">${isVi ? "Toàn bộ biểu đồ Power BI Studio phía sau đã được lọc chéo sang riêng luồng tin của đầu báo này. Bấm lại thanh đầu báo hoặc nút 'Xóa bộ lọc' để quay về tổng hợp 10 báo." : "All Power BI Studio visuals are now cross-filtered to this newspaper's 308-week stream. Click the bar again or 'Reset Filters' to restore the 10-outlet aggregate."}</p>`
    );
  };

  window.openPillarDrawer = function (pkey) {
    const d = STATE.data;
    if (!d) return;
    const isVi = STATE.lang === "vi";
    const p = PILLAR_SPECS.find((x) => x.key === pkey);
    const qs = (d.ledger_19 || []).filter((r) => r.pillar === pkey);
    openDrawer(
      isVi ? "PHÂN RÃ TRỤ CỘT PHÁP LÝ (PILLAR DRILL-THROUGH)" : "STATUTORY PILLAR DRILL-THROUGH",
      p ? (isVi ? p.vi : p.en) : pkey,
      `<p style="margin-bottom:12px;color:var(--ink-secondary);">${isVi ? "Biểu đồ xu hướng đã chuyển sang chuỗi chỉ số con của trụ cột này. Dưới đây là các câu hỏi pháp lý nguyên tử thuộc trụ cột:" : "Trend visual switched to this statutory sub-index. Atomic statutory questions in this pillar:"}</p>
      <table class="data-table"><thead><tr><th>ID</th><th>Question</th><th class="num">Status</th></tr></thead>
      <tbody>${qs.map((q) => `<tr class="pbi-click-row" onclick="openQuestionDrawer('${escHtml(q.question_id)}')"><td><strong>${escHtml(q.question_id)}</strong></td><td>${escHtml(q.sub_question)}</td><td class="num"><span class="${q.adjudicated_status === "OPEN" ? "badge-red" : "badge-pass"}">${q.adjudicated_status}</span></td></tr>`).join("")}</tbody></table>`
    );
  };

  window.openQuestionDrawer = function (qid) {
    const d = STATE.data;
    const r = (d?.ledger_19 || []).find((x) => x.question_id === qid);
    if (!r) return;
    openDrawer(
      "ATOMIC STATUTORY QUESTION INSPECTOR",
      `${r.question_id} — ${r.adjudicated_status}`,
      `<div style="font-weight:700;font-size:14.5px;margin-bottom:10px;">${escHtml(r.sub_question)}</div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Pillar</span><strong>${escHtml(r.pillar)}</strong></div>
        <div class="pbi-d-box"><span>Affected Actor</span><strong style="font-size:13px;">${escHtml(r.affected_actor)}</strong></div>
        <div class="pbi-d-box"><span>Opened</span><strong style="font-size:13px;">${escHtml(r.open_date)} (${escHtml(r.open_source)})</strong></div>
        <div class="pbi-d-box"><span>Resolved</span><strong style="font-size:13px;">${r.resolved_date ? escHtml(r.resolved_date + " • " + r.resolved_doc_clause) : "UNRESOLVED (OPEN)"}</strong></div>
      </div>
      <div class="pbi-d-sec">Implementation &amp; Scope Note</div>
      <p>${escHtml(r.scope_note)}</p>`
    );
  };

  window.openJurDrawer = function (jcode) {
    const d = STATE.data;
    const r = (d?.asean_capital_7 || []).find((x) => x.jurisdiction_code === jcode);
    if (!r) return;
    openDrawer(
      "CROSS-BORDER LEGAL & PRUDENTIAL INSPECTOR",
      `${r.jurisdiction_name} — Risk ${r.risk_score_1_25}/25 (${r.risk_level})`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>Min Paid-In Capital</span><strong style="font-size:13.5px;">${escHtml(r.min_capital_local)}</strong></div>
        <div class="pbi-d-box"><span>USD &amp; Multiple vs. MiCA</span><strong>$${Number(r.min_capital_usd_m).toFixed(2)}M (${r.multiple_vs_eu_mica_class3}x)</strong></div>
      </div>
      <div class="pbi-d-sec">Primary Regulator &amp; Verified Statute</div>
      <p><strong>${escHtml(r.primary_regulator)}</strong><br/>${r.flagship_url ? `<a href="${escHtml(r.flagship_url)}" target="_blank" rel="noopener">${escHtml(r.flagship_statute)} ↗</a>` : escHtml(r.flagship_statute)} <code>${escHtml(r.verification_tag)}</code></p>
      <div class="pbi-d-sec">Ownership &amp; Consortium Constraint</div>
      <p>${escHtml(r.consortium_ownership_constraint)}</p>
      <div class="pbi-d-sec">Client Custody Segregation &amp; Insolvency</div>
      <p>${escHtml(r.client_custody_segregation)} ${r.custody_url ? `(<a href="${escHtml(r.custody_url)}" target="_blank" rel="noopener">Verified Source ↗</a>)` : ""}</p>
      <div class="pbi-d-sec">Taxation, Travel Rule &amp; Enforcement Risk</div>
      <p><strong>Tax:</strong> ${escHtml(r.tax_regime)}<br/><strong>AML:</strong> ${escHtml(r.travel_rule_and_aml)}<br/><strong>Sanctions:</strong> ${escHtml(r.unlicensed_sanctions)}<br/><strong>Risk Rationale:</strong> ${escHtml(r.risk_rationale)}</p>`
    );
  };

  window.openFirmDrawer = function (ticker) {
    const d = STATE.data;
    const f = (d?.firms_85 || []).find((x) => x.ticker === ticker);
    if (!f) return;
    const passSummary = SIM_REGIMES.map((rg) => {
      const ok = firmPassesRegime(f, rg);
      return `<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid var(--border);"><span>${escHtml(STATE.lang === "vi" ? rg.vi : rg.en)}</span><span class="${f.sector_group === "CONTROL" ? "badge-neutral" : ok ? "badge-pass" : "badge-fail"}">${f.sector_group === "CONTROL" ? "CTRL" : ok ? "PASS" : "BELOW"}</span></div>`;
    }).join("");

    openDrawer(
      "INSTITUTIONAL BALANCE-SHEET DOSSIER (2024Q3 PIT VAS)",
      `${f.ticker} (${f.exchange}) — ${f.name_en}`,
      `<div class="pbi-d-kv">
        <div class="pbi-d-box"><span>2024Q3 Owner's Equity</span><strong>${Number(f.eq_2024q3_bn).toLocaleString()} Bn VND</strong></div>
        <div class="pbi-d-box"><span>2024Q3 Charter Capital</span><strong>${Number(f.charter_2024q3_bn).toLocaleString()} Bn VND</strong></div>
        <div class="pbi-d-box"><span>Total Assets (2024Q3)</span><strong>${Number(f.assets_2024q3_bn).toLocaleString()} Bn VND</strong></div>
        <div class="pbi-d-box"><span>Trailing 4Q Net Profit</span><strong>${Number(f.trailing_profit_2024q3_bn).toLocaleString()} Bn VND</strong></div>
      </div>
      ${f.verified_pilot_consortium_note ? `<div style="background:var(--teal-soft);border-left:4px solid var(--teal);padding:9px 12px;border-radius:6px;margin-bottom:12px;"><strong>Consortium Dossier:</strong> ${escHtml(f.verified_pilot_consortium_note)}</div>` : ""}
      <div class="pbi-d-sec">Cross-Border Statutory Capital Simulation</div>
      <div>${passSummary}</div>`
    );
  };

  /* --- Section 7: Policy Press Digest & 8-Milestone Institutional Codification Timeline --- */
  const POLICY_SHOCKWAVES_8 = [
    {
      date: "2023-06-23",
      week: "2023-06-19",
      badge_vi: "Cam kết Đa phương FATF",
      badge_en: "FATF Multilateral Mandate",
      cls: "intl-sig",
      title_vi: "1. Việt Nam vào Danh sách Giám sát Tăng cường của FATF",
      title_en: "1. FATF Enhanced-Monitoring Placement Establishes VASP & AML Mandate",
      impact_vi: "Đặt ra yêu cầu nội luật hóa quy định quản lý tổ chức cung ứng dịch vụ tài sản ảo (VASP), định danh khách hàng và chuẩn trao đổi thông tin Travel Rule.",
      impact_en: "Established formal commitments to regulate Virtual Asset Service Providers (VASPs), customer due diligence, and Travel Rule compliance.",
    },
    {
      date: "2024-11-18",
      week: "2024-11-18",
      badge_vi: "Chuyển dịch Cấu trúc (3,61x)",
      badge_en: "Structural Shift (3.61x)",
      cls: "daru-hot",
      title_vi: "2. Kỳ họp thứ 8 Quốc hội khóa XV thảo luận Dự thảo Luật Công nghiệp Công nghệ số",
      title_en: "2. 8th Session of the 15th National Assembly Debates Draft Digital Tech Law",
      impact_vi: "Ghi nhận bước chuyển cấu trúc trên báo chí quốc gia: tần suất bài viết phản ánh bất định pháp lý tài sản số tăng gấp 3,61 lần so với giai đoạn 2021–giữa 2024.",
      impact_en: "Marked a structural regime shift in national press coverage (3.61x higher weekly uncertainty rate relative to 2021–mid-2024).",
    },
    {
      date: "2025-03-01",
      week: "2025-03-03",
      badge_vi: "Chỉ đạo Điều hành",
      badge_en: "Executive Directive",
      cls: "daru-hot",
      title_vi: "3. Chỉ thị 05/CT-TTg: Giao Bộ Tài chính và NHNN trình khung pháp lý thí điểm",
      title_en: "3. PM Directive 05/CT-TTg Mandates Inter-Ministerial Pilot Framework",
      impact_vi: "Chuyển trọng tâm chính sách sang giai đoạn xây dựng văn bản quy phạm liên ngành giữa Bộ Tài chính, UBCKNN và Ngân hàng Nhà nước.",
      impact_en: "Transitioned policy formulation into formal inter-ministerial drafting led by the Ministry of Finance, SSC, and State Bank of Vietnam.",
    },
    {
      date: "2025-06-14",
      week: "2025-06-09",
      badge_vi: "Nội luật hóa Dân sự",
      badge_en: "Statutory Recognition",
      cls: "resolved-ms",
      title_vi: "4. Quốc hội thông qua Luật Công nghiệp Công nghệ số 71/2025/QH15",
      title_en: "4. Law No. 71/2025/QH15 Codifies Digital & Crypto Assets as Civil Property",
      impact_vi: "Khắc phục khoảng trống pháp lý dân sự khi chính thức công nhận tài sản số và tài sản mã hóa là tài sản được pháp luật bảo hộ.",
      impact_en: "Resolved long-standing civil-law ambiguity by recognizing digital and crypto assets as statutorily protected property rights.",
    },
    {
      date: "2025-09-09",
      week: "2025-09-08",
      badge_vi: "Đỉnh Chuỗi Chỉ số (1.448,1)",
      badge_en: "Series Peak (1,448.1)",
      cls: "daru-hot",
      title_vi: "5. Nghị quyết 05/2025/NQ-CP: Cơ chế thí điểm 5 năm & ngưỡng vốn 10.000 tỷ VND",
      title_en: "5. Resolution 05/2025/NQ-CP Establishes 5-Year Pilot & VND 10,000B Capital Floor",
      impact_vi: "Quy định vốn điều lệ tối thiểu 10.000 tỷ VND (gấp 2.469 lần chuẩn Class 3 của EU MiCA) và tỷ lệ góp vốn định chế tối thiểu 65%, định hình mô hình liên danh Ngân hàng – Công ty Chứng khoán.",
      impact_en: "Set a USD 400M paid-in capital requirement (2,469x EU MiCA Class 3) and ≥65% institutional equity rule, structuring participation around bank-brokerage consortia.",
    },
    {
      date: "2026-03-27",
      week: "2026-03-23",
      badge_vi: "Hướng dẫn Kế toán & Thuế",
      badge_en: "Tax & Custody Rules",
      cls: "resolved-ms",
      title_vi: "6. Thông tư 15, 32 & 41/2026/TT-BTC: Hạch toán lưu ký ngoại bảng & thuế 0,1%",
      title_en: "6. Circulars 15, 32 & 41/2026 Codify Custody Segregation & 0.1% Transfer Tax",
      impact_vi: "Quy định tách biệt tài sản khách hàng ngoại bảng khỏi tài sản tự doanh của tổ chức cung ứng dịch vụ, miễn thuế GTGT và áp mức thuế chuyển nhượng 0,1%.",
      impact_en: "Mandated off-balance-sheet client asset segregation, VAT exemption, and a 0.1% gross transfer withholding tax.",
    },
    {
      date: "2026-07-16",
      week: "2026-07-13",
      badge_vi: "Chế tài Hành chính",
      badge_en: "Administrative Sanctions",
      cls: "resolved-ms",
      title_vi: "7. Nghị định 284/2026/NĐ-CP: Khung xử phạt vi phạm hành chính tài sản mã hóa",
      title_en: "7. Decree 284/2026/ND-CP Promulgates Administrative Sanctions Schedule",
      impact_vi: "Thiết lập hệ thống chế tài hành chính đối với hành vi cung cấp dịch vụ không phép, vi phạm nghĩa vụ công bố thông tin và an toàn hệ thống lưu ký.",
      impact_en: "Established administrative penalties governing unlicensed service provision, disclosure violations, and custody operational breaches.",
    },
    {
      date: "2026-Q4+",
      week: "2026-11-23",
      badge_vi: "Đang mở (Mã Q07)",
      badge_en: "Pending (Item Q07)",
      cls: "daru-hot",
      title_vi: "8. Cấp giấy phép vận hành sàn thí điểm đầu tiên & thời hạn chuyển tiếp 6 tháng",
      title_en: "8. First Pilot Exchange Operating License & 6-Month Offshore Transition Window",
      impact_vi: "Quyết định cấp phép tổ chức vận hành sàn giao dịch đầu tiên sẽ chính thức kích hoạt thời hạn chuyển tiếp 6 tháng đối với giao dịch qua nền tảng nước ngoài.",
      impact_en: "Grant of the first domestic exchange license legally initiates the 6-month retail transition period away from unlicensed offshore platforms.",
    },
  ];

  window.setRadarTab = function (tab, btn) {
    STATE.radarTab = tab;
    document.querySelectorAll("#radarTabs .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderPolicyRadar();
  };

  window.jumpToChartWeek = function (wkStr) {
    const d = STATE.data;
    if (!d) return;
    STATE.range = "all";
    document.querySelectorAll(".range-btn").forEach((b) => b.classList.remove("active"));
    const allBtn = document.querySelector(".range-btn:last-child");
    if (allBtn) allBtn.classList.add("active");
    const idx = d.weekly.week.indexOf(wkStr);
    if (idx >= 0) {
      STATE.hoverIdx = idx;
      renderChart();
      document.getElementById("explorer")?.scrollIntoView({ behavior: "smooth", block: "center" });
      openWeekDrawer(wkStr);
    }
  };

  window.openSignalDrawer = function (idx) {
    const sigPool = (STATE.report?.recent_signals || []).filter(
      (s) => !STATE.pbi.outlet || s.outlet_code === STATE.pbi.outlet
    );
    const s = sigPool[idx] || (STATE.report?.recent_signals || [])[idx];
    if (!s) return;
    const isVi = STATE.lang === "vi";
    const hl = isVi ? s.headline_vi : s.theme_en.charAt(0).toUpperCase() + s.theme_en.slice(1);
    openDrawer(
      isVi ? "CHI TIẾT TÍN HIỆU BÁO CHÍ QUỐC GIA" : "NATIONAL MEDIA SIGNAL INSPECTOR",
      `${isVi ? s.outlet_vi : s.outlet_en} (${s.pub_date})`,
      `<div style="font-weight:700;font-size:15px;margin-bottom:12px;line-height:1.42;">${escHtml(hl)}</div>
      <div class="pbi-d-kv">
        <div class="pbi-d-box"><span>${isVi ? "Nhóm chủ đề" : "Policy Category"}</span><strong style="font-size:13px;">${escHtml(isVi ? s.category_vi : s.category_en)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Tuần ISO" : "ISO Week"}</span><strong>${escHtml(s.week)}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Phân loại VN-DARU" : "Strict Uncertainty"}</span><strong>${s.is_daru ? (isVi ? "Có (Bất định mở)" : "Yes (Active DARU)") : (isVi ? "Tin Chú ý / Quốc tế" : "Policy Attention")}</strong></div>
        <div class="pbi-d-box"><span>${isVi ? "Điểm xác suất bất định" : "Calibrated P(DARU)"}</span><strong>${(Number(s.prob_u || 0) * 100).toFixed(0)}%</strong></div>
      </div>
      <p style="margin-bottom:14px;color:var(--ink-secondary);">${isVi ? "Hệ thống chỉ trích xuất siêu dữ liệu chủ đề và liên kết gốc để tuân thủ 100% bản quyền báo chí. Bấm nút bên dưới để đọc toàn văn trên trang báo gốc:" : "Metadata synthesized from prose-free public manifest in strict copyright compliance. Read the full article directly at the publisher:"}</p>
      <a href="${escHtml(s.url)}" target="_blank" rel="noopener" class="btn btn-primary" style="display:inline-block;">${isVi ? "Mở bài viết gốc trên " + s.outlet_vi + " ↗" : "Open Original Article at " + s.outlet_en + " ↗"}</a>`
    );
  };

  function renderPolicyRadar() {
    const wrap = document.getElementById("policyRadarBody");
    if (!wrap) return;
    const isVi = STATE.lang === "vi";
    const tab = STATE.radarTab || "signals";

    if (tab === "signals") {
      const sigs = (STATE.report?.recent_signals || []).slice(0, 12);
      if (!sigs.length) {
        wrap.innerHTML = `<div style="padding:14px;color:var(--ink-muted);">${isVi ? "Đang tải danh mục bài viết chính sách..." : "Loading policy press digest..."}</div>`;
        return;
      }
      wrap.innerHTML = sigs
        .map((s, idx) => {
          const outNm = isVi ? s.outlet_vi : s.outlet_en;
          const catNm = isVi ? s.category_vi : s.category_en;
          const hl = isVi ? s.headline_vi : s.theme_en.charAt(0).toUpperCase() + s.theme_en.slice(1);
          const pPct = Math.min(100, Math.max(6, Math.round((Number(s.prob_u) || 0.08) * 100)));
          const cCls = s.is_daru ? "daru-hot" : s.is_vn_reg ? "" : "intl-sig";
          const bCls = s.is_daru ? "badge-red" : s.is_vn_reg ? "badge-phase" : "badge-orange";
          const barCol = s.is_daru ? "#ef4444" : s.is_vn_reg ? "#2563eb" : "#f59e0b";
          return `<div class="rad-card ${cCls}" onclick="openSignalDrawer(${idx})">
            <div class="rad-top">
              <span><strong>${escHtml(outNm)}</strong> • <span style="color:var(--ink-muted);">${escHtml(s.pub_date)}</span></span>
              <span class="${bCls}">${escHtml(catNm)}</span>
            </div>
            <div class="rad-title">${escHtml(hl)}</div>
            <div class="rad-foot">
              <span class="rad-meter-wrap">
                <span>${isVi ? "Xác suất P(DARU)" : "Calibrated P(DARU)"}: <strong>${(Number(s.prob_u || 0) * 100).toFixed(0)}%</strong></span>
                <span class="rad-meter"><span style="width:${pPct}%;background:${barCol};"></span></span>
              </span>
              <a href="${escHtml(s.url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()" style="color:var(--primary);font-weight:700;text-decoration:none;">${isVi ? "Nguồn gốc ↗" : "Source ↗"}</a>
            </div>
          </div>`;
        })
        .join("");
    } else if (tab === "journey") {
      wrap.innerHTML = POLICY_SHOCKWAVES_8.map((m) => {
        const bCls = m.cls === "daru-hot" ? "badge-red" : m.cls === "resolved-ms" ? "badge-pass" : "badge-orange";
        return `<div class="rad-card ${m.cls}" onclick="jumpToChartWeek('${m.week}')">
          <div class="rad-top">
            <span><strong>${escHtml(m.date)}</strong></span>
            <span class="${bCls}">${escHtml(isVi ? m.badge_vi : m.badge_en)}</span>
          </div>
          <div class="rad-title">${escHtml(isVi ? m.title_vi : m.title_en)}</div>
          <div class="rad-sub">${escHtml(isVi ? m.impact_vi : m.impact_en)}</div>
        </div>`;
      }).join("");
    } else {
      const open7 = (STATE.data?.ledger_19 || []).filter((r) => r.adjudicated_status === "OPEN");
      wrap.innerHTML = open7
        .map(
          (r) => `<div class="rad-card daru-hot" onclick="openQuestionDrawer('${escHtml(r.question_id)}')">
          <div class="rad-top">
            <span><strong>${escHtml(r.question_id)}</strong> • <span style="color:var(--ink-muted);">${escHtml(r.affected_actor)}</span></span>
            <span class="badge-red">${escHtml(r.pillar)}</span>
          </div>
          <div class="rad-title">${escHtml(r.sub_question)}</div>
          <div class="rad-sub">${escHtml(r.scope_note)}</div>
        </div>`
        )
        .join("");
    }
  }

  window.openSummaryKpiDrawer = function () {
    const d = STATE.data;
    const isVi = STATE.lang === "vi";
    if (!d) return;
    openDrawer(
      isVi ? "TỔNG QUAN PHƯƠNG PHÁP ĐO LƯỜNG & VẬN HÀNH TỰ ĐỘNG" : "INDEX METHODOLOGY & AUTOMATED MONDAY PIPELINE",
      isVi ? "Cấu Trúc Chỉ Số VN-DARU & Quy Trình Cập Nhật Thứ Hai" : "VN-DARU Index Architecture & Monday Pipeline",
      `<div class="pbi-d-sec">1. Chuẩn Hóa Chuỗi Quan Sát (2021–2026, Mean = 100)</div>
      <p>Chỉ số <code>VN-DARU</code> đo lường tỷ suất bài báo phản ánh bất định pháp lý tài sản số nội địa trên 10 đầu báo quốc gia (chuẩn hóa bằng mẫu số trung vị trượt 13 tuần và dải tin cậy đều Jeffreys 95%), đối chứng chéo độc lập với 13,77 triệu bản ghi GDELT (<code>r = 0,885</code> theo tháng) và Sổ cái 19 câu hỏi pháp lý.</p>
      <div class="pbi-d-sec">2. Tự Động Hóa 08:00 Sáng Thứ Hai Hàng Tuần</div>
      <p>Mỗi sáng Thứ Hai (<code>08:00 ICT</code>), GitHub Actions tự động quét XML Sitemap của 10 báo quốc gia, trích ngày xuất bản thực từ siêu dữ liệu bài viết (<code>article:published_time</code>), phân loại đa nhiệm cục bộ theo 4 trụ cột pháp lý, nối tiếp chuỗi thời gian thực một phía và xuất bản tin phân tích song ngữ VI–EN (Web &amp; PDF 2 trang).</p>`
    );
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePbiDrawer();
  });

  function renderAll() {
    populateMetaAndTables();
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
    if (!STATE.report) {
      fetch("data/vndaru_weekly_report.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((rep) => {
          if (rep) {
            STATE.report = rep;
            renderWeeklyReport();
            renderPolicyRadar();
            renderPbiStudio();
          }
        })
        .catch(() => {});
    }
    if (STATE.data) {
      renderAll();
    } else {
      fetch("data/vndaru_portal_data.json")
        .then((r) => r.json())
        .then((json) => {
          STATE.data = json;
          renderAll();
        });
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
