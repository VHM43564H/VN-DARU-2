/* VN-DARU / ASEAN-DARU Interactive Bilingual Portal Engine (Zero External Dependencies) */
(function () {
  let STATE = {
    lang: "vi",
    mode: "headline",
    range: "all",
    citeFmt: "bibtex",
    data: window.VNDARU_DATA || null,
    hoverIdx: -1,
  };

  const I18N = {
    vi: {
      site_title: "VN-DARU 2: Cổng Dữ Liệu Mở Bất Định Pháp Lý Tài Sản Số Việt Nam",
      site_sub: "Kiến trúc Big Data Đa kho lưu trữ khắc phục triệt để hạn chế Version 1 • Chu kỳ Thí điểm 2025–2030",
      nav_chart: "Biểu đồ",
      nav_v2: "Big Data vs Ver 1",
      nav_data: "Tải CSV",
      nav_brief: "Báo cáo PDF",
      nav_cite: "Trích dẫn",
      cron_badge: "Tự động cập nhật: Thứ Hai 08:00 ICT",
      hero_eyebrow: "Phiên Bản VN-DARU 2 (Big Data Edition) • Dữ Liệu Mở CC-BY 4.0",
      hero_h1: "VN-DARU 2: Chỉ Số Bất Định Pháp Lý Tài Sản Số Việt Nam (Nâng Cấp Big Data Đa Kho Lưu Trữ)",
      hero_desc: "Khắc phục triệt để hạn chế dữ liệu metadata đơn nguồn của Version 1 bằng cách tích hợp <strong>3.578.216 bài báo</strong> (100% XML Sitemap gốc của 10 báo chủ lực, 0 tuần khuyết) với <strong>14.257.610 bản ghi GDELT toàn quốc</strong> (165 tên miền), bóc tách <code>&lt;article&gt;</code> toàn văn và mô hình học máy (<code>ROC-AUC = 0,9354</code>) khử 36,4% nhiễu tin quốc tế.",
      btn_dl_csv: "⬇ Tải Chuỗi Tuần CSV (2021–2026+)",
      btn_dl_brief: "📄 Mở Báo Cáo PDF Song Ngữ Mới Nhất",
      v2_title: "Vì Sao Nâng Cấp Lên VN-DARU 2? — Kiến Trúc Big Data Khắc Phục Hạn Chế Version 1",
      v2_sub: "Giải quyết tận gốc 4 sai lệch đo lường của dữ liệu đếm bài metadata thế hệ đầu tại thị trường Việt Nam.",
      v2_th1: "Tiêu chí kỹ thuật",
      v2_th2: "Hạn chế của Version 1 (Metadata GDELT đơn nguồn)",
      v2_th3: "Giải pháp Big Data trong VN-DARU 2",
      v2_r1c1: "1. Độ phủ & Lấp khuyết hệ thống",
      v2_r1c2: "Mất trắng 5 tuần sập hệ thống GDELT tháng 6/2025 (đúng kỳ thông qua Luật 71 & NQ 222) và sụt giảm -12,5% số tên miền .vn sau T7/2025.",
      v2_r1c3: "Quét <strong>3.578.216 bài báo</strong> từ 100% XML Sitemap gốc của 10 báo chủ lực + <strong>14.257.610 bản ghi GDELT toàn quốc</strong> (165 tên miền), đạt <strong>309+ tuần liên tục, 0 tuần khuyết</strong>, chuẩn hóa mẫu số theo Baker–Bloom–Davis (2016).",
      v2_r2c1: "2. Nhiễu bảng giá thanh bên",
      v2_r2c2: "Widget \"Giá Bitcoin hôm nay\" ở cột bên báo điện tử làm trình thu thập gắn nhầm nhãn tài sản số cho tin kinh tế thông thường (r = 0,249).",
      v2_r2c3: "Tải HTML trực tiếp và <strong>tách riêng khối nội dung &lt;article&gt; sạch</strong> (loại bỏ toàn bộ aside, nav, footer, widget giá) trên 38.099 URL ứng viên.",
      v2_r3c1: "3. Rò rỉ tin quốc tế (SEC/MiCA)",
      v2_r3c2: "Lọc theo URL slug tiếng Việt không tách được bài dịch về Mỹ/SEC/ETF/MiCA (chiếm tới 36,4% tổng tin pháp lý).",
      v2_r3c3: "Tổ hợp <strong>Học máy Toàn văn TF-IDF + Từ điển Pháp lý</strong> kiểm định mù (N = 240, <strong>ROC-AUC = 0,9354</strong>, κ = 0,644) lọc thuần túy chính sách nội địa Việt Nam.",
      v2_r4c1: "4. Phân rã chuyên sâu & Tự động hóa",
      v2_r4c2: "Chỉ có 1 chuỗi gộp tĩnh, lẫn tin bắt lừa đảo hình sự nhỏ lẻ với tin lập pháp.",
      v2_r4c3: "Tách riêng <strong>PolicyPure</strong>, chiều hướng Tạo/Giải tỏa bất định, <strong>4 chỉ số thành phần luật định</strong>, và tự động cập nhật CSV + Báo cáo PDF mỗi sáng Thứ Hai qua GitHub Actions.",
      auth_heading: "Nhóm Tác Giả Sáng Lập & Quản Trị Chỉ Số",
      corr_badge: "Tác giả liên hệ",
      brand_note: "Thương hiệu thống nhất: <strong>VN-DARU</strong> (Quốc gia) & <strong>ASEAN-DARU</strong> (Khu vực Đông Nam Á). Bản quyền dữ liệu mở CC-BY 4.0, không phân phối lại văn bản báo chí gốc.",
      kpi1_lbl: "VN-DARU Tuần Gần Nhất",
      kpi2_lbl: "Đỉnh Lịch Sử (NQ 05/2025/NQ-CP)",
      kpi3_lbl: "Nhảy Bậc Chế Độ Hậu Luật 71",
      kpi4_lbl: "Lan Tỏa Vào CTCK & Ngân Hàng Đủ Chuẩn",
      kpi4_sub: "23.903 tuần-DN (PolicyPure BF₁₀ = 796,4)",
      kpi5_lbl: "Quy Mô Kho Lưu Trữ Đã Quét",
      kpi5_sub: "3,58M Sitemap (10 báo) + 14,26M GDELT",
      chart_title: "Biểu Đồ Tương Tác Chuỗi Thời Gian VN-DARU & Các Trụ Cột Pháp Lý (2021–2026+)",
      chart_sub: "Di chuột lên biểu đồ để xem điểm số chi tiết từng tuần ISO và các mốc ban hành Luật 71, Nghị quyết 05, Quyết định 96/QĐ-BTC.",
      rng_pilot: "Kỷ nguyên Thí điểm (2025–2026)",
      rng_all: "Toàn bộ (2021–2026)",
      tab_head: "1. VN-DARU Tổng hợp (Mean = 100)",
      tab_cmp: "2. Đối chiếu: 10 Báo vs. 165 Báo vs. PolicyPure",
      tab_sub: "3. Bộ 4 Chỉ số Thành phần Luật định",
      tab_spill: "4. Lan tỏa Cổ phiếu Ngân hàng – Chứng khoán",
      lbl_ma4: "Làm mượt Trung bình trượt 4 tuần (4W-MA)",
      dl_title: "Trung Tâm Tải Dữ Liệu Mở (Open Data & SHA-256)",
      dl_sub: "Định dạng CSV chuẩn UTF-8, 0 giá trị khuyết (NaN), kiểm chứng mã băm SHA-256 tự động mỗi Thứ Hai.",
      dl1_desc: "309+ tuần liên tục × 29 biến số: VN-DARU BBD, Nationwide (165 báo), PolicyPure, VN-DAAI, Tạo/Giải tỏa bất định & 4 chỉ số con.",
      dl2_desc: "Bảng dữ liệu cấp đầu báo (10 báo chủ lực × 309+ tuần): mẫu số tổng bài xuất bản thực tế & số bài pháp lý tài sản số.",
      dl3_desc: "38.099 URL bài báo (165 tên miền) kèm xác suất học máy liên tục (ml_prob_vn_reg), nhãn 4 trụ cột & mã băm tiêu đề SHA-256.",
      dl4_title: "4. Bản Tin VN-DARU Policy Brief (Số 01 — H2/2026)",
      dl4_desc: "Báo cáo điều hành 2 trang PDF song ngữ Việt–Anh: Giải phẫu động lực Thuế, Cấp phép & AML quý vừa qua và hàm ý cho Ngân hàng – CTCK.",
      dl_btn_csv: "⬇ Tải CSV Chuỗi Tuần",
      dl_btn_panel: "⬇ Tải Bảng 10 Báo CSV",
      dl_btn_man: "⬇ Tải Manifest (8.6 MB)",
      dl_btn_brief: "📄 Tải Policy Brief PDF",
      q_title: "Bảng Theo Dõi Theo Quý (2025Q1–2026Q4) & Mở Rộng ASEAN-DARU",
      q_sub: "Điểm trung bình quý của VN-DARU (chuẩn 100) và lộ trình đồng bộ 6 quốc gia Đông Nam Á.",
      th_q: "Quý",
      th_lic: "Cấp phép",
      th_tax: "Thuế/KT",
      th_country: "Hệ sinh thái ASEAN-DARU",
      th_regime: "Khung pháp lý trọng tâm",
      th_status: "Trạng thái",
      cite_title: "Khung Trích Dẫn Chuẩn — \"How to Cite VN-DARU\"",
      cite_sub: "Sử dụng thống nhất tên gọi VN-DARU / ASEAN-DARU để đồng bộ chỉ mục Google Scholar, SSRN và Zenodo.",
      btn_copy: "📋 Sao chép trích dẫn",
      cite_tab_press: "Trích dẫn Báo chí & Policy Brief",
      cl_title: "Nhật Ký Phiên Bản & Cập Nhật Hàng Tuần (Changelog)",
      cl_sub: "Mọi bản cập nhật tự động sáng Thứ Hai qua GitHub Actions đều được ghi dấu kiểm toán tại đây.",
      footer_lic: "Dữ liệu phát hành theo giấy phép Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
    en: {
      site_title: "VN-DARU 2: Vietnam Digital-Asset Regulatory Uncertainty Open Observatory",
      site_sub: "Multi-Archive Big Data Architecture Overcoming Version 1 Limitations • 2025–2030 Pilot Cycle",
      nav_chart: "Interactive Chart",
      nav_v2: "Big Data vs Ver 1",
      nav_data: "Download CSV",
      nav_brief: "PDF Brief",
      nav_cite: "How to Cite",
      cron_badge: "Auto-Updated: Mondays 08:00 ICT",
      hero_eyebrow: "VN-DARU 2 (Big Data Edition) • Open Data Infrastructure (CC-BY 4.0)",
      hero_h1: "VN-DARU 2: Vietnam Digital-Asset Regulatory Uncertainty Index (Multi-Archive Big Data Upgrade)",
      hero_desc: "Overcoming Version 1 single-archive metadata limitations by integrating <strong>3,578,216 published articles</strong> (complete XML sitemaps across 10 flagship national newspapers, zero outage) with <strong>14,257,610 nationwide GDELT records</strong> (165 domains), clean <code>&lt;article&gt;</code> body extraction, and full-text ML calibration (<code>ROC-AUC = 0.9354</code>) purging 36.4% foreign-news leakage.",
      btn_dl_csv: "⬇ Download Weekly CSV (2021–2026+)",
      btn_dl_brief: "📄 Open Latest Bilingual PDF Brief",
      v2_title: "Why Upgrade to VN-DARU 2? — How Multi-Archive Big Data Overcomes Version 1 Limitations",
      v2_sub: "Eliminating four structural distortions of first-generation metadata-only indices in emerging markets.",
      v2_th1: "Technical Dimension",
      v2_th2: "Version 1 Limitation (Single-Source GDELT Metadata)",
      v2_th3: "VN-DARU 2 Big Data Solution",
      v2_r1c1: "1. Archive Continuity & Scaling",
      v2_r1c2: "Lost 5 weeks during GDELT's June 2025 blackout (coinciding with Law 71 & Res 222) and suffered a -12.5% post-July 2025 drop in active .vn crawlers.",
      v2_r1c3: "Scans <strong>3,578,216 articles</strong> from 100% publisher XML sitemaps (10 flagship papers) + <strong>14,257,610 nationwide GDELT records</strong> (165 domains), achieving <strong>309+ unbroken weeks (0 NaNs)</strong> with exact Baker–Bloom–Davis (2016) outlet scaling.",
      v2_r2c1: "2. Sidebar Widget Contamination",
      v2_r2c2: "Persistent \"Bitcoin Price Today\" sidebar widgets triggered false-positive crypto tags on unrelated macro/real-estate articles (r = 0.249).",
      v2_r2c3: "Fetches live HTML and <strong>isolates clean &lt;article&gt; editorial bodies</strong> (stripping aside, nav, footer, and price tickers) across 38,099 candidate URLs.",
      v2_r3c1: "3. Foreign-News Leakage (SEC/MiCA)",
      v2_r3c2: "Vietnamese URL slugs mixed domestic rules with translated U.S. SEC, ETF, and EU MiCA news (36.4% of regulatory hits).",
      v2_r3c3: "Supervised <strong>Word/Char TF-IDF + Structural Lexicon Ensemble</strong> audited on N = 240 blind gold articles (<strong>ROC-AUC = 0.9354</strong>, κ = 0.644) isolates domestic Vietnam policy.",
      v2_r4c1: "4. Statutory Sub-Indices & Automation",
      v2_r4c2: "Single static aggregate series conflating retail scam arrests with statutory rulemaking.",
      v2_r4c3: "Separates <strong>PolicyPure</strong>, Creating vs. Resolving direction, <strong>4 statutory sub-indices</strong>, and auto-generates weekly CSVs + 2-page Bilingual PDF Briefs every Monday via GitHub Actions.",
      auth_heading: "Founding Authors & Index Curators",
      corr_badge: "Corresponding Author",
      brand_note: "Unified Brand: <strong>VN-DARU</strong> (Vietnam Benchmark) & <strong>ASEAN-DARU</strong> (Southeast Asia Regional Series). Open CC-BY 4.0 data; zero copyrighted news text redistributed.",
      kpi1_lbl: "Latest Weekly VN-DARU",
      kpi2_lbl: "All-Time Peak (Resolution 05/2025)",
      kpi3_lbl: "Post-Law 71 Regime Shift",
      kpi4_lbl: "Eligible Brokerage & Bank Spillover",
      kpi4_sub: "23,903 firm-weeks (PolicyPure BF₁₀ = 796.4)",
      kpi5_lbl: "Total News Records Indexed",
      kpi5_sub: "3.58M Sitemaps (10 papers) + 14.26M GDELT",
      chart_title: "Interactive Time-Series Explorer: VN-DARU & Statutory Sub-Indices (2021–2026+)",
      chart_sub: "Hover over the chart to inspect weekly values, 4-week moving averages, and statutory milestones (Law 71, Resolution 05, Decision 96/QD-BTC).",
      rng_pilot: "Pilot Era (2025–2026)",
      rng_all: "Full Sample (2021–2026)",
      tab_head: "1. Headline VN-DARU (Mean = 100)",
      tab_cmp: "2. 10-Paper vs. 165-Domain vs. PolicyPure",
      tab_sub: "3. Four Statutory Sub-Indices",
      tab_spill: "4. Bank & Brokerage Equity Spillovers",
      lbl_ma4: "4-Week Moving Average Smoothing (4W-MA)",
      dl_title: "Open Data Download Center (CSV & SHA-256 Checksums)",
      dl_sub: "UTF-8 CSV tables with zero missing values (0 NaNs), cryptographically checksummed every Monday.",
      dl1_desc: "309+ continuous ISO weeks × 29 series: VN-DARU BBD, 165-domain Nationwide, PolicyPure, VN-DAAI, Creating/Resolving & 4 sub-indices.",
      dl2_desc: "Outlet-level weekly panel (10 flagship newspapers × 309+ weeks): exact total published articles and verified regulatory counts.",
      dl3_desc: "38,099 candidate URLs (165 domains) with continuous ML probabilities (ml_prob_vn_reg), topic flags & SHA-256 title hashes.",
      dl4_title: "4. VN-DARU Policy Brief (Issue No. 01 — H2 2026)",
      dl4_desc: "2-page bilingual executive brief dissecting recent Tax, Licensing & AML drivers and strategic capital takeaways for banks & brokerages.",
      dl_btn_csv: "⬇ Download Weekly CSV",
      dl_btn_panel: "⬇ Download 10-Paper Panel",
      dl_btn_man: "⬇ Download Manifest (8.6 MB)",
      dl_btn_brief: "📄 Download Policy Brief PDF",
      q_title: "Quarterly Monitor (2025Q1–2026Q4) & ASEAN-DARU Regional Expansion",
      q_sub: "Quarterly averages of VN-DARU (Mean = 100) and 6-country Southeast Asian harmonization status.",
      th_q: "Quarter",
      th_lic: "Licensing",
      th_tax: "Tax/Acct",
      th_country: "ASEAN-DARU Node",
      th_regime: "Core Regulatory Framework",
      th_status: "Status",
      cite_title: "How to Cite VN-DARU (Unified Citation Cluster)",
      cite_sub: "Use the canonical VN-DARU / ASEAN-DARU identifiers below across journal papers, SSRN preprints, and policy reports.",
      btn_copy: "📋 Copy Citation",
      cite_tab_press: "Media & Policy Brief Citation",
      cl_title: "Release History & Automated Weekly Changelog",
      cl_sub: "Every automated Monday update via GitHub Actions is recorded and checksum-verified here.",
      footer_lic: "Licensed under Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
  };

  const CITATIONS = {
    bibtex: `@misc{HuynhTran2026_VNDARU2,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {{VN-DARU 2} (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices},
  year         = {2026},
  howpublished = {Open Dataset and Automated Weekly Observatory},
  url          = {https://github.com/VHM43564H/VN-DARU-2},
  note         = {Live portal: https://vhm43564h.github.io/VN-DARU-2/}
}

@techreport{HuynhTran2026_VNDARU2_Brief,
  author      = {Huynh, Tan Toi and Tran, Thi My Huong},
  title       = {{VN-DARU 2} Policy Brief: Vietnam Digital-Asset Regulatory Uncertainty Monitor (Big Data Edition)},
  institution = {VN-DARU 2 Open Data Observatory},
  year        = {2026},
  url         = {https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_2_Policy_Brief_Latest.pdf}
}`,
    apa: `1. Bộ dữ liệu mở & Hệ thống tự động hóa (Open Dataset & Automated Pipeline):
Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU 2 (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices [Open dataset & software]. GitHub. https://github.com/VHM43564H/VN-DARU-2

2. Báo cáo định kỳ công bố mở (Bilingual Policy Brief Series):
Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU 2 Policy Brief: Vietnam Digital-Asset Regulatory Uncertainty Monitor (Big Data Edition). VN-DARU 2 Open Data Observatory. https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_2_Policy_Brief_Latest.pdf`,
    policy: `[VN] Nguồn dữ liệu: Chỉ số Bất định Pháp lý Tài sản số Việt Nam — Phiên bản Big Data (VN-DARU 2), xây dựng bởi Huỳnh Tấn Tới (Agribank) & Trần Thị Mỹ Hương (Trường Đại học Ngân hàng TP.HCM), cập nhật tự động hàng tuần tại https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).

[EN] Source: Vietnam Digital-Asset Regulatory Uncertainty Index — Big Data Edition (VN-DARU 2), developed by Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City), updated weekly at https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).`,
  };

  function rollingMean(arr, win) {
    const out = new Array(arr.length);
    for (let i = 0; i < arr.length; i++) {
      let s = 0, c = 0;
      for (let j = Math.max(0, i - win + 1); j <= i; j++) {
        s += arr[j];
        c++;
      }
      out[i] = +(s / c).toFixed(2);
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
    populateMetaAndTables();
    renderChart();
  };

  window.setChartMode = function (mode, btn) {
    STATE.mode = mode;
    document.querySelectorAll(".controls-row .tab-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    document.getElementById("maToggleWrap").style.visibility = mode === "spillover" ? "hidden" : "visible";
    renderChart();
  };

  window.setRange = function (rng, btn) {
    STATE.range = rng;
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
      STATE.lang === "vi"
        ? `TB tăng từ ${m.pre_law71_mean.toFixed(1)} lên ${m.post_law71_mean.toFixed(1)}`
        : `Mean rose from ${m.pre_law71_mean.toFixed(1)} to ${m.post_law71_mean.toFixed(1)}`;

    if (m.sha256_checksums) {
      document.getElementById("hashWeekly").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_Weekly_Index.csv"] || "").slice(0, 28) + "...";
      document.getElementById("hashPanel").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_10Papers_Panel.csv"] || "").slice(0, 28) + "...";
      document.getElementById("hashManifest").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_Article_Manifest_Public.csv"] || "").slice(0, 28) + "...";
    }

    // Quarterly Table (2025Q1+)
    const qBody = document.querySelector("#quarterlyTable tbody");
    const qRows = d.quarterly.filter((r) => r.yq >= "2025Q1");
    qBody.innerHTML = qRows
      .map(
        (r) => `<tr>
          <td><strong>${r.yq}</strong></td>
          <td class="num"><strong>${r.bbd.toFixed(1)}</strong></td>
          <td class="num">${r.sub_lic.toFixed(2)}</td>
          <td class="num">${r.sub_tax.toFixed(2)}</td>
          <td class="num">${r.sub_aml.toFixed(2)}</td>
        </tr>`
      )
      .join("");

    // ASEAN-DARU Table
    const aBody = document.querySelector("#aseanTable tbody");
    aBody.innerHTML = d.asean_daru
      .map((a) => {
        const nm = STATE.lang === "vi" ? a.name_vi : a.name_en;
        const cls = a.iso === "VN" ? "badge-live" : "badge-phase";
        return `<tr>
          <td><strong>${nm}</strong></td>
          <td>${a.regime}</td>
          <td><span class="${cls}">${a.status}</span></td>
        </tr>`;
      })
      .join("");

    // Changelog
    const clDiv = document.getElementById("changelogList");
    clDiv.innerHTML = d.changelog
      .map((c) => {
        const t = STATE.lang === "vi" ? c.title_vi : c.title_en;
        const b = STATE.lang === "vi" ? c.details_vi : c.details_en;
        return `<div class="cl-item">
          <div class="cl-head">${c.version} — ${t} <span class="cl-date">(${c.date})</span></div>
          <div class="cl-body">${b}</div>
        </div>`;
      })
      .join("");

    document.getElementById("citeBox").textContent = CITATIONS[STATE.citeFmt];
  }

  let CHART_GEOM = null;

  window.renderChart = function () {
    const d = STATE.data;
    if (!d) return;
    const canvas = document.getElementById("mainChart");
    const wrap = canvas.parentElement;
    const dpr = window.devicePixelRatio || 1;
    const W = wrap.clientWidth - 16;
    const H = wrap.clientHeight - 16;
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, W, H);

    if (STATE.mode === "spillover") {
      renderSpilloverBars(ctx, W, H, d.spillovers);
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
    if (STATE.mode === "headline") {
      series = [
        {
          label: STATE.lang === "vi" ? "VN-DARU Hàng tuần (Raw)" : "Weekly VN-DARU (Raw)",
          color: "#93c5fd",
          width: 1.15,
          fill: "rgba(147, 197, 253, 0.22)",
          values: wk.bbd.slice(startIdx),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU (Trung bình trượt 4 tuần)" : "VN-DARU (4-Week Moving Avg)",
          color: "#0b2545",
          width: 2.3,
          values: rollingMean(wk.bbd, 4).slice(startIdx),
        },
      ];
    } else if (STATE.mode === "compare") {
      series = [
        { label: "10-Paper BBD (100±SD)", color: "#0b2545", width: 2.1, values: rollingMean(wk.bbd_ucry, win).slice(startIdx) },
        { label: "165-Domain Nationwide", color: "#d97706", width: 1.85, values: rollingMean(wk.nationwide, win).slice(startIdx) },
        { label: "Crime-Free PolicyPure", color: "#0f766e", width: 1.85, values: rollingMean(wk.policy_pure, win).slice(startIdx) },
      ];
    } else if (STATE.mode === "subindices") {
      series = [
        { label: STATE.lang === "vi" ? "Thí điểm & Cấp phép" : "Licensing & Sandbox", color: "#1d4ed8", width: 2.1, values: rollingMean(wk.sub_lic, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Thuế & Kế toán" : "Tax & Accounting", color: "#d97706", width: 1.8, values: rollingMean(wk.sub_tax, win).slice(startIdx) },
        { label: "AML / FATF & KYC", color: "#7c3aed", width: 1.8, values: rollingMean(wk.sub_aml, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Tài sản & Thanh toán" : "Property & Payment", color: "#0f766e", width: 1.7, values: rollingMean(wk.sub_prop, win).slice(startIdx) },
      ];
    }

    const pad = { l: 54, r: 22, t: 24, b: 34 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    let yMin = Infinity, yMax = -Infinity;
    series.forEach((s) => {
      s.values.forEach((v) => {
        if (v < yMin) yMin = v;
        if (v > yMax) yMax = v;
      });
    });
    if (STATE.mode === "headline") yMin = 0;
    else yMin = Math.floor(yMin - 0.5);
    yMax = yMax + (yMax - yMin) * 0.12;

    const xOf = (i) => pad.l + (i / Math.max(1, weeks.length - 1)) * pw;
    const yOf = (v) => pad.t + ph - ((v - yMin) / Math.max(1e-6, yMax - yMin)) * ph;

    // Horizontal gridlines
    ctx.strokeStyle = "#e2e8f0";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    for (let g = 0; g <= 5; g++) {
      const val = yMin + (g / 5) * (yMax - yMin);
      const yy = yOf(val);
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(W - pad.r, yy);
      ctx.stroke();
      ctx.fillText(val.toFixed(STATE.mode === "headline" ? 0 : 1), pad.l - 7, yy + 4);
    }

    // Baseline 100 dashed line
    if (100 >= yMin && 100 <= yMax) {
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

    // Event vertical markers
    const evMap = {};
    d.events.forEach((ev) => {
      const idx = weeks.indexOf(ev.week);
      if (idx >= 0) {
        evMap[idx] = ev;
        const xx = xOf(idx);
        ctx.save();
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = "rgba(185, 28, 28, 0.5)";
        ctx.beginPath();
        ctx.moveTo(xx, pad.t);
        ctx.lineTo(xx, pad.t + ph);
        ctx.stroke();
        ctx.fillStyle = "#991b1b";
        ctx.font = "bold 10.5px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(ev.code, xx, pad.t - 6);
        ctx.restore();
      }
    });

    // Series lines & fills
    series.forEach((s) => {
      if (s.fill) {
        ctx.beginPath();
        ctx.moveTo(xOf(0), yOf(yMin));
        s.values.forEach((v, i) => ctx.lineTo(xOf(i), yOf(v)));
        ctx.lineTo(xOf(s.values.length - 1), yOf(yMin));
        ctx.closePath();
        ctx.fillStyle = s.fill;
        ctx.fill();
      }
      ctx.beginPath();
      s.values.forEach((v, i) => {
        if (i === 0) ctx.moveTo(xOf(i), yOf(v));
        else ctx.lineTo(xOf(i), yOf(v));
      });
      ctx.strokeStyle = s.color;
      ctx.lineWidth = s.width;
      ctx.stroke();
    });

    // X-axis year/quarter ticks
    ctx.fillStyle = "#475569";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    const step = Math.max(1, Math.floor(weeks.length / 8));
    for (let i = 0; i < weeks.length; i += step) {
      ctx.fillText(weeks[i].slice(0, 7), xOf(i), H - 10);
    }

    // Legend
    document.getElementById("chartLegend").innerHTML = series
      .map((s) => `<span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${s.label}</span>`)
      .join("");

    CHART_GEOM = { pad, pw, ph, weeks, series, evMap, xOf, yOf, W, H };
  };

  function renderSpilloverBars(ctx, W, H, rows) {
    const pad = { l: 270, r: 95, t: 28, b: 36 };
    const pw = Math.max(120, W - pad.l - pad.r);
    const ph = H - pad.t - pad.b;
    const xMin = -0.15, xMax = 0.45;
    const xOf = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * pw;
    const rowH = ph / rows.length;

    ctx.strokeStyle = "#e2e8f0";
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    [-0.1, 0, 0.1, 0.2, 0.3, 0.4].forEach((v) => {
      const xx = xOf(v);
      ctx.beginPath();
      ctx.moveTo(xx, pad.t);
      ctx.lineTo(xx, pad.t + ph);
      ctx.stroke();
      ctx.fillText(v.toFixed(1), xx, H - 10);
    });

    // Zero vertical line
    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(xOf(0), pad.t);
    ctx.lineTo(xOf(0), pad.t + ph);
    ctx.stroke();

    rows.forEach((r, idx) => {
      const cy = pad.t + idx * rowH + rowH * 0.5;
      const lbl = STATE.lang === "vi" ? r.tier_vi : r.tier_en;
      ctx.fillStyle = "#0f172a";
      ctx.font = r.bf10 >= 3 ? "bold 12px sans-serif" : "12px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(lbl, pad.l - 12, cy + 4);

      const col = r.bf10 >= 10 ? "#b91c1c" : r.bf10 >= 3 ? "#1d4ed8" : "#64748b";
      const x0 = xOf(0);
      const x1 = xOf(r.beta);
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.85;
      ctx.fillRect(Math.min(x0, x1), cy - 9, Math.abs(x1 - x0), 18);
      ctx.globalAlpha = 1;

      // 95% HAC CI whisker
      const ciL = xOf(r.beta - 1.96 * r.se);
      const ciR = xOf(r.beta + 1.96 * r.se);
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(ciL, cy);
      ctx.lineTo(ciR, cy);
      ctx.stroke();

      ctx.fillStyle = col;
      ctx.font = "bold 11.5px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(`β=${r.beta.toFixed(3)} (BF₁₀=${r.bf10})`, Math.max(ciR, x1) + 6, cy + 4);
    });

    document.getElementById("chartLegend").innerHTML =
      STATE.lang === "vi"
        ? `<span><strong>Giải thích:</strong> Hệ số chuẩn hóa β (±1,96 HAC SE) của Chỉ số Cấp phép &amp; Sandbox lên biến động thực tế các nhóm cổ phiếu (2025–2026, kiểm soát độ trễ &amp; Bitcoin RV). Đỏ: Bằng chứng Bayes Mạnh (BF₁₀ &gt; 10).</span>`
        : `<span><strong>Note:</strong> Standardized slope β (±1.96 HAC SE) of Licensing &amp; Sandbox Uncertainty on portfolio realized volatility (2025–2026, controlling for lagged RV &amp; Bitcoin RV). Red: Strong Bayesian evidence (BF₁₀ &gt; 10).</span>`;
    CHART_GEOM = null;
  }

  function setupHover() {
    const canvas = document.getElementById("mainChart");
    const tip = document.getElementById("chartTooltip");
    canvas.addEventListener("mousemove", (e) => {
      if (!CHART_GEOM) {
        tip.style.display = "none";
        return;
      }
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;
      const { pad, pw, weeks, series, evMap } = CHART_GEOM;
      if (mx < pad.l || mx > pad.l + pw) {
        tip.style.display = "none";
        return;
      }
      const idx = Math.round(((mx - pad.l) / pw) * (weeks.length - 1));
      if (idx < 0 || idx >= weeks.length) return;
      let html = `<div style="font-weight:700;margin-bottom:4px;color:#38bdf8;">ISO Week: ${weeks[idx]}</div>`;
      series.forEach((s) => {
        html += `<div>${s.label}: <strong>${s.values[idx].toFixed(2)}</strong></div>`;
      });
      if (evMap[idx]) {
        const evTxt = STATE.lang === "vi" ? evMap[idx].vi : evMap[idx].en;
        html += `<div style="margin-top:5px;padding-top:4px;border-top:1px solid #334155;color:#fde68a;">★ ${evTxt}</div>`;
      }
      tip.innerHTML = html;
      tip.style.display = "block";
      const leftPos = mx + 18 + 260 > rect.width ? mx - 265 : mx + 16;
      tip.style.left = Math.max(8, leftPos) + "px";
      tip.style.top = Math.max(8, Math.min(rect.height - 110, my - 20)) + "px";
    });
    canvas.addEventListener("mouseleave", () => {
      tip.style.display = "none";
    });
    window.addEventListener("resize", () => renderChart());
  }

  function init() {
    if (STATE.data) {
      populateMetaAndTables();
      renderChart();
      setupHover();
    } else {
      fetch("data/vndaru_portal_data.json")
        .then((r) => r.json())
        .then((json) => {
          STATE.data = json;
          populateMetaAndTables();
          renderChart();
          setupHover();
        });
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
