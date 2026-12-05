/* VN-DARU / ASEAN-DARU Interactive Bilingual Portal Engine v2.1.0 (Zero External Dependencies) */
(function () {
  let STATE = {
    lang: "vi",
    mode: "headline",
    range: "all",
    citeFmt: "bibtex",
    data: window.VNDARU_DATA || null,
    report: window.VNDARU_WEEKLY_REPORT || null,
  };

  const I18N = {
    vi: {
      site_title: "Cổng Dữ Liệu Mở Bất Định Pháp Lý Tài Sản Số Việt Nam (v2.3.5)",
      site_sub: "Chu kỳ Thí điểm 2025–2030 • Chuỗi Quan sát Chính (Mean=100) • Tách VN-DARU & VN-DARA • Dải Jeffreys 95%",
      nav_chart: "Biểu đồ",
      nav_report: "Báo cáo Tuần",
      nav_data: "Tải CSV",
      nav_brief: "Policy Brief",
      nav_cite: "Trích dẫn",
      cron_badge: "Tự động 08:00 Thứ Hai (v2.3.5)",
      hero_eyebrow: "Hạ tầng Dữ liệu Mở Học thuật & Pháp lý Tài chính (CC-BY 4.0 • Release v2.3.5 Observed-Primary)",
      hero_h1: "VN-DARU (v2.3.5): Bất định Pháp lý Tài sản số (Chuỗi Quan sát Chuẩn 100), Chú ý Pháp lý (VN-DARA) & Kiểm định Độc lập",
      hero_desc: "Chuẩn hóa trên <strong>308 tuần ISO đầy đủ</strong> (2021–2026) trên <strong>3.573.983 mục XML Sitemap</strong> của mẫu 10 đầu báo quốc gia được chọn: chuỗi chính <code>VN-DARU</code> là tỷ lệ gộp quan sát (<code>Mean = 100.00</code>), đối chiếu GDELT khớp tên miền (<code>r = 0,702</code> trên <code>N = 301</code> tuần; <code>r = 0,885</code> tháng), sổ cái 19 câu hỏi pháp lý và cập nhật tự động sáng Thứ Hai hàng tuần.",
      btn_dl_csv: "⬇ Tải Chuỗi Tuần CSV v2.3.5 (2021–2026+)",
      btn_weekly_rep: "📊 Báo Cáo Tuần Tự Động (Thứ Hai)",
      btn_dl_brief: "📄 Đọc Policy Brief Số 01 (PDF v2.3.5)",
      btn_how_cite: "❝ How to Cite (BibTeX / APA)",
      auth_heading: "Nhóm Tác Giả Sáng Lập & Quản Trị Chỉ Số",
      corr_badge: "Tác giả liên hệ",
      brand_note: "Thương hiệu thống nhất: <strong>VN-DARU</strong> (Quốc gia) & <strong>ASEAN-DARU</strong> (Đông Nam Á). Bản quyền dữ liệu mở CC-BY 4.0, không phân phối lại văn bản báo chí gốc.",
      kpi1_lbl: "VN-DARU Tuần Đầy Đủ Gần Nhất",
      kpi2_lbl: "Đỉnh Lịch Sử (Chỉ thị 05 / NQ 05)",
      kpi3_lbl: "Điểm Gãy Bayes (Nhị thức Âm Quan sát)",
      kpi4_lbl: "Panel 85 DN (Mundlak Bayes, 25.479 obs)",
      kpi4_sub: "P(β > 0) ≥ 0,99 • Hiệu ứng nhỏ trong ROPE ±0,10 SD",
      kpi5_lbl: "Đối Chiếu GDELT Khớp Tên Miền & Sổ Cái",
      kpi5_sub: "GDELT khớp miền (N=301 tuần, 71 tháng) • Sổ cái 19 Q",
      chart_title: "Biểu Đồ Tương Tác Chuỗi Thời Gian VN-DARU v2.3.5 & Đối Chiếu Độc Lập (2021–2026)",
      chart_sub: "Di chuột lên biểu đồ để xem tỷ lệ bài phân loại quan sát từng tuần ISO, dải tin cậy Jeffreys 95% và sổ cái 19 câu hỏi pháp lý mở.",
      rng_pilot: "Giai đoạn Chuyển đổi (2025–2026)",
      rng_all: "Toàn bộ 308 Tuần (2021–2026)",
      tab_head: "1. VN-DARU (Chuỗi Quan sát) & Dải Jeffreys 95%",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. GDELT Khớp Miền",
      tab_sub: "3. Cấp phép (Loại trừ DN) & Chỉ số Con",
      tab_spill: "4. Hậu nghiệm Danh mục & Panel 85 DN",
      lbl_ma4: "Làm mượt Trung bình trượt 4 tuần (4W-MA)",
      dl_title: "Trung Tâm Tải Dữ Liệu Mở v2.3.5 (Open Data & SHA-256)",
      dl_sub: "Định dạng CSV chuẩn UTF-8 (.gitattributes khóa byte), kèm Kế hoạch Phân tích Bayes tuần tự & Bảng sai lệch, Sổ cái 19 câu hỏi và mã băm SHA-256.",
      dl1_desc: "308 tuần ISO đầy đủ: VN-DARU v2.3.5 (tỷ lệ bài phân loại quan sát chuẩn 100 & dải Jeffreys 95%), chuỗi một phía thời gian thực, VN-DARA, GDELT khớp miền (N=301) & sổ cái 19 câu hỏi.",
      dl2_desc: "Bảng cấp đầu báo (mẫu 10 báo được chọn × 308 tuần): tổng bài thô, mẫu số trung vị 13 tuần (hai phía & một phía), số tin VN-DARA & VN-DARU.",
      dl3_desc: "38.089 URL ứng viên kèm phân tầng nội dung, xác suất hiệu chuẩn Platt & 0 cột văn bản báo chí bản quyền.",
      dl4_title: "4. Bản Tin VN-DARU Policy Brief (Số 01 — Phiên bản v2.3.5)",
      dl4_desc: "Báo cáo 2 trang PDF song ngữ (v2.3.5): Điểm gãy Bayes trên chuỗi quan sát, sổ cái 19 câu hỏi pháp lý & chênh lệch danh mục CTCK.",
      dl_btn_csv: "⬇ Tải CSV Chuỗi Tuần",
      dl_btn_panel: "⬇ Tải Bảng 10 Báo CSV",
      dl_btn_man: "⬇ Tải Manifest CSV",
      dl_btn_brief: "📄 Tải Policy Brief PDF",
      q_title: "Bảng Theo Dõi Theo Quý (2025Q1–2026Q4*) & Mở Rộng ASEAN-DARU",
      q_sub: "Toàn bộ chuỗi chuẩn hóa đồng nhất trung bình 2021–2026 = 100 (v2.3.5 Observed-Primary).",
      th_q: "Quý",
      th_lic: "Lic-Excl",
      th_tax: "Thuế*",
      th_country: "Hệ sinh thái ASEAN-DARU",
      th_regime: "Khung pháp lý trọng tâm",
      th_status: "Trạng thái",
      cite_title: "Khung Trích Dẫn Chuẩn — \"How to Cite VN-DARU Open Dataset (v2.3.5)\"",
      cite_sub: "Trích dẫn trực tiếp bộ dữ liệu mở công khai, mã nguồn tái lập GitHub và Policy Brief trực tuyến.",
      btn_copy: "📋 Sao chép trích dẫn",
      cite_tab_press: "Trích dẫn Báo chí & Policy Brief",
      rep_title: "Báo Cáo Giám Sát Tuần Tự Động (Cập Nhật 08:00 Sáng Thứ Hai Hàng Tuần)",
      rep_btn_html: "🌐 Mở Bản In Web Song Ngữ",
      rep_btn_pdf: "⬇ Tải Báo Cáo Tuần PDF (2 Trang)",
      rep_outlets_toggle: "Xem bảng phân rã hoạt động 10 đầu báo quốc gia trong tuần hoàn chỉnh gần nhất",
      rep_th_outlet: "Đầu báo Quốc gia",
      rep_th_raw: "Tổng mục XML Sitemap",
      rep_th_dara: "Số tin VN-DARA (Chú ý)",
      rep_th_daru: "Số tin VN-DARU (Bất định)",
      cl_title: "Nhật Ký Phiên Bản & Kiểm Toán Phương Pháp (Changelog)",
      cl_sub: "Mọi kỳ cào dữ liệu sáng Thứ Hai (08:00 ICT) qua GitHub Actions, bản xuất báo cáo tuần và mã băm SHA-256 đều được ghi nhận tại đây.",
      footer_lic: "Dữ liệu phát hành theo giấy phép Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
    en: {
      site_title: "VN-DARU Open Data Observatory (v2.3.5) — Vietnam Digital-Asset Regulatory Uncertainty",
      site_sub: "2025–2030 Pilot Cycle • Observed-Primary Series (Mean=100) • VN-DARU vs. VN-DARA • Jeffreys 95% Band",
      nav_chart: "Interactive Chart",
      nav_report: "Weekly Report",
      nav_data: "Download CSV",
      nav_brief: "Policy Brief",
      nav_cite: "How to Cite",
      cron_badge: "Auto Monday 08:00 ICT (v2.3.5)",
      hero_eyebrow: "Open Academic & Macroprudential Data Infrastructure (CC-BY 4.0 • Release v2.3.5 Observed-Primary)",
      hero_h1: "VN-DARU (v2.3.5): Observed-Primary Regulatory Uncertainty, Regulatory Attention (VN-DARA) & Multi-Archive Benchmarks",
      hero_desc: "Built across <strong>308 complete ISO weeks</strong> (2021–2026) over <strong>3,573,983 XML sitemap entries</strong> from a selected panel of 10 national outlets: primary observed <code>VN-DARU</code> (<code>Mean = 100.00</code>), domain-matched GDELT benchmarking (<code>r = 0.702</code> across <code>N = 301</code> non-missing weeks; <code>r = 0.885</code> monthly), a 19-question statutory ledger, and automated Monday monitoring.",
      btn_dl_csv: "⬇ Download Weekly CSV v2.3.5 (2021–2026+)",
      btn_weekly_rep: "📊 Automated Monday Report",
      btn_dl_brief: "📄 Read Policy Brief No. 01 (v2.3.5 PDF)",
      btn_how_cite: "❝ How to Cite (BibTeX / APA)",
      auth_heading: "Founding Authors & Index Curators",
      corr_badge: "Corresponding Author",
      brand_note: "Unified Identifier: <strong>VN-DARU</strong> (Vietnam Benchmark) & <strong>ASEAN-DARU</strong> (Southeast Asia Series). Open CC-BY 4.0 data; zero copyrighted news prose redistributed.",
      kpi1_lbl: "Latest Complete ISO Week",
      kpi2_lbl: "All-Time Peak",
      kpi3_lbl: "Bayesian Change-Point (Observed NB)",
      kpi4_lbl: "85-Firm Panel (Bayesian Mundlak, 25,479 obs)",
      kpi4_sub: "P(β > 0) ≥ 0.99 • Small magnitude inside ±0.10 SD ROPE",
      kpi5_lbl: "Domain-Matched GDELT & Legal Ledger",
      kpi5_sub: "Matched GDELT (N=301 wks, 71 mos) • 19-question ledger",
      chart_title: "Interactive Explorer: VN-DARU v2.3.5, 95% Credible Intervals & Independent Benchmarks (2021–2026)",
      chart_sub: "Hover to inspect weekly observed article rates, Jeffreys 95% credible bounds, and open official statutory questions.",
      rng_pilot: "Transition Window (2025–2026)",
      rng_all: "All 308 Weeks (2021–2026)",
      tab_head: "1. VN-DARU (Observed Primary) & Jeffreys 95%",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. Matched GDELT",
      tab_sub: "3. Firm-Excluded Licensing & Sub-Indices",
      tab_spill: "4. Portfolio & 85-Firm Posterior Estimates",
      lbl_ma4: "4-Week Moving Average Smoothing (4W-MA)",
      dl_title: "Open Data Download Center v2.3.5 (CSV & SHA-256 Checksums)",
      dl_sub: "Byte-locked UTF-8 CSV releases, Sequential Bayesian Plan & Deviations Log, 19-question legal ledger, and SHA-256 integrity hashes.",
      dl1_desc: "308 complete ISO weeks: primary observed VN-DARU (Mean=100 & Jeffreys 95% bounds), real-time one-sided series, VN-DARA, domain-matched GDELT (N=301) & 19-question ledger.",
      dl2_desc: "Outlet-level weekly panel (selected panel of 10 outlets × 308 weeks): raw sitemap counts, centered & one-sided 13w medians, VN-DARA & VN-DARU counts.",
      dl3_desc: "38,089 candidate URLs with content_tier flags, calibrated Platt probabilities & zero copyrighted newspaper prose.",
      dl4_title: "4. VN-DARU Policy Brief (Issue No. 01 — v2.3.5 Edition)",
      dl4_desc: "2-page bilingual brief covering observed-count Bayesian break dating, the 19-question legal ledger, and brokerage–control spread evidence.",
      dl_btn_csv: "⬇ Download Weekly CSV",
      dl_btn_panel: "⬇ Download 10-Outlet Panel",
      dl_btn_man: "⬇ Download Manifest CSV",
      dl_btn_brief: "📄 Download Policy Brief PDF",
      q_title: "Quarterly Monitor (2025Q1–2026Q4*) & ASEAN-DARU Expansion",
      q_sub: "All series standardized to uniform 2021–2026 Mean = 100 (v2.3.5 Observed-Primary).",
      th_q: "Quarter",
      th_lic: "Lic-Excl",
      th_tax: "Tax*",
      th_country: "ASEAN-DARU Node",
      th_regime: "Core Regulatory Framework",
      th_status: "Status",
      cite_title: "How to Cite VN-DARU (Open Dataset v2.3.5 & Live Observatory)",
      cite_sub: "Cite the live public dataset, GitHub replication repository, and bilingual Policy Brief below.",
      btn_copy: "📋 Copy Citation",
      cite_tab_press: "Media & Policy Brief Citation",
      rep_title: "Automated Weekly Monitoring Report (Updated Every Monday at 08:00 ICT)",
      rep_btn_html: "🌐 Open Printable Bilingual Web Report",
      rep_btn_pdf: "⬇ Download Weekly Report PDF (2 Pages)",
      rep_outlets_toggle: "View disaggregated 10-outlet sitemap & classification counts for the latest completed week",
      rep_th_outlet: "National Newspaper",
      rep_th_raw: "Raw Sitemap URLs",
      rep_th_dara: "VN-DARA Stories (Attention)",
      rep_th_daru: "VN-DARU Stories (Uncertainty)",
      cl_title: "Release History & Methodological Changelog",
      cl_sub: "Documents Release v2.3.5, .nc posterior archives, scheduled Monday 08:00 ICT updates, and automated SHA-256 verification.",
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

@techreport{HuynhTran2026_VNDARU_Brief01,
  author      = {Huynh, Tan Toi and Tran, Thi My Huong},
  title       = {From Pre-Legislative Consultation to Pilot Execution: Bayesian Digital-Asset Regulatory Uncertainty in Vietnam ({VN-DARU} Policy Brief No. 01, v2.3.5)},
  institution = {VN-DARU / ASEAN-DARU Open Data Observatory},
  year        = {2026},
  url         = {https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf}
}`,
    apa: `1. Open Dataset on Zenodo (Release v2.3.5):
Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (v2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725

2. Bilingual Policy Brief:
Huynh, T. T., & Tran, T. M. H. (2026). From pre-legislative consultation to pilot execution: Bayesian digital-asset regulatory uncertainty in Vietnam (VN-DARU Policy Brief No. 01, v2.3.5). https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`,
    policy: `[VN] Nguồn dữ liệu: Bộ dữ liệu mở Chỉ số Bất định Pháp lý Tài sản số Việt Nam (VN-DARU v2.3.5), xây dựng bởi Huỳnh Tấn Tới (Agribank) & Trần Thị Mỹ Hướng* (Trường Đại học Ngân hàng TP.HCM), truy cập tại https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).

[EN] Source: Vietnam Digital-Asset Regulatory Uncertainty Index Open Dataset (VN-DARU v2.3.5), developed by Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City), available at https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).`,
  };

  function rollingMeanNullable(arr, win) {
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
        ? `95% CI: 15/07 đến 25/11/2024`
        : `95% CI: 15 Jul to 25 Nov 2024`;

    if (m.sha256_checksums) {
      document.getElementById("hashWeekly").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_Weekly_Index.csv"] || "").slice(0, 28) + "...";
      document.getElementById("hashPanel").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_10Papers_Panel.csv"] || "").slice(0, 28) + "...";
      document.getElementById("hashManifest").textContent = "SHA-256: " + (m.sha256_checksums["VN_DARU_Article_Manifest_Public.csv"] || "").slice(0, 28) + "...";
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
    renderWeeklyReport();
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
        ? `Kỳ báo cáo: Tuần ISO ${rep.week_start} đến ${rep.week_end} (Tổng N = ${rep.n_total_weeks} tuần) • Xuất tự động: ${rep.generated_at_ict} • Văn phong chuẩn hóa theo Paper 1A`
        : `Reporting window: ISO Week ${rep.week_start} to ${rep.week_end} (Total N = ${rep.n_total_weeks} weeks) • Auto-generated: ${rep.generated_at_ict} • Aligned with revised Paper 1A`;
    }
    const hlEl = document.getElementById("repHeadline");
    if (hlEl) {
      hlEl.textContent = nar.headline;
    }

    const cards = isVi
      ? [
          { tag: "1. Diễn biến tuần hoàn chỉnh gần nhất", body: nar.p1_exec },
          { tag: "2. Chỉ số thành phần & Sổ cái 19 câu hỏi pháp lý", body: nar.p2_sub_and_ledger },
          { tag: "3. Đối chiếu điểm gãy năm 2024 & Biến động thị trường (Paper 1A)", body: nar.p3_regime_context },
          { tag: "4. Minh bạch sai số phân loại & Kiến trúc cập nhật Thứ Hai", body: nar.p4_method_guard },
        ]
      : [
          { tag: "1. Latest Completed ISO Week Summary", body: nar.p1_exec },
          { tag: "2. Statutory Sub-Indices & 19-Question Legal Ledger", body: nar.p2_sub_and_ledger },
          { tag: "3. 2024 Structural Break & Market Benchmarks (Paper 1A)", body: nar.p3_regime_context },
          { tag: "4. Classifier Error & Monday Update Architecture", body: nar.p4_method_guard },
        ];

    grid.innerHTML = cards
      .map(
        (c) => `<div class="rep-card">
          <div class="rep-card-tag">${c.tag}</div>
          <p>${c.body}</p>
        </div>`
      )
      .join("");

    const outBody = document.querySelector("#repOutletsTable tbody");
    if (outBody && Array.isArray(rep.outlets)) {
      outBody.innerHTML = rep.outlets
        .map(
          (o) => `<tr>
            <td><strong>${isVi ? o.name_vi : o.name_en}</strong> <span style="color:#64748b;font-size:12px;">(${o.code})</span></td>
            <td class="num">${o.tot_raw.toLocaleString()}</td>
            <td class="num">${o.dara}</td>
            <td class="num" style="font-weight:700;color:${o.daru > 0 ? "#b91c1c" : "#475569"}">${o.daru}</td>
          </tr>`
        )
        .join("");
    }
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
    let bandLo = null, bandHi = null;
    const activeDaru = wk.active_daru || wk.bbd;
    const hasRealtimeTail = Array.isArray(wk.realtime_onesided) && wk.bbd.some((v, idx) => v === null && wk.realtime_onesided[idx] !== null);
    if (STATE.mode === "headline") {
      bandLo = rollingMeanNullable(wk.ci_lo, win).slice(startIdx);
      bandHi = rollingMeanNullable(wk.ci_hi, win).slice(startIdx);
      series = [
        {
          label: STATE.lang === "vi" ? "VN-DARU Hàng tuần (Quan sát)" : "Weekly Observed VN-DARU",
          color: "#94a3b8",
          width: 1.0,
          values: activeDaru.slice(startIdx),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU (Trung bình trượt 4 tuần)" : "VN-DARU (4-Week Moving Avg)",
          color: "#0b2545",
          width: 2.3,
          values: rollingMeanNullable(activeDaru, 4).slice(startIdx),
        },
      ];
      if (hasRealtimeTail) {
        const rtOnly = wk.bbd.map((v, idx) => (v === null ? wk.realtime_onesided[idx] : null));
        series.push({
          label: STATE.lang === "vi" ? "Nối tiếp Một phía Thứ Hai (Realtime)" : "Monday One-Sided Extension (Realtime)",
          color: "#0f766e",
          width: 2.1,
          values: rollingMeanNullable(rtOnly, win).slice(startIdx),
        });
      }
    } else if (STATE.mode === "compare") {
      series = [
        { label: "Observed VN-DARU (10 Outlets)", color: "#0b2545", width: 2.2, values: rollingMeanNullable(activeDaru, win).slice(startIdx) },
        { label: "VN-DARA Regulatory Attention", color: "#d97706", width: 1.85, values: rollingMeanNullable(wk.dara, win).slice(startIdx) },
        { label: "Domain-Matched Non-10-Outlet GDELT", color: "#0f766e", width: 1.75, values: rollingMeanNullable(wk.gdelt_excl10, win).slice(startIdx) },
      ];
    } else if (STATE.mode === "subindices") {
      series = [
        { label: STATE.lang === "vi" ? "Cấp phép Ngoại sinh (Exo-Lic)" : "Exogenous Licensing (Exo-Lic)", color: "#1d4ed8", width: 2.2, values: rollingMeanNullable(wk.sub_lic, win).slice(startIdx) },
        { label: "AML / FATF & Supervision", color: "#7c3aed", width: 1.85, values: rollingMeanNullable(wk.sub_aml, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Thuế & Kế toán*" : "Tax & Accounting*", color: "#d97706", width: 1.5, values: rollingMeanNullable(wk.sub_tax, win).slice(startIdx) },
        { label: STATE.lang === "vi" ? "Tài sản & Thanh toán*" : "Property & Payment*", color: "#0f766e", width: 1.5, values: rollingMeanNullable(wk.sub_prop, win).slice(startIdx) },
      ];
    }

    const pad = { l: 54, r: 22, t: 24, b: 34 };
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;

    let yMin = 0, yMax = 120;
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

    const xOf = (i) => pad.l + (i / Math.max(1, weeks.length - 1)) * pw;
    const yOf = (v) => pad.t + ph - ((v - yMin) / Math.max(1e-6, yMax - yMin)) * ph;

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
      ctx.fillText(val.toFixed(0), pad.l - 7, yy + 4);
    }

    // 95% Bootstrap Confidence Band in Headline mode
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
      ctx.fillStyle = "rgba(147, 197, 253, 0.35)";
      ctx.fill();
    }

    const y100 = yOf(100);
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = "#dc2626";
    ctx.beginPath();
    ctx.moveTo(pad.l, y100);
    ctx.lineTo(W - pad.r, y100);
    ctx.stroke();
    ctx.restore();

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

    ctx.fillStyle = "#475569";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    const step = Math.max(1, Math.floor(weeks.length / 8));
    for (let i = 0; i < weeks.length; i += step) {
      ctx.fillText(weeks[i].slice(0, 7), xOf(i), H - 10);
    }

    let legHtml = "";
    if (bandLo) {
      legHtml += `<span class="legend-item"><span class="legend-swatch" style="background:#93c5fd"></span>${STATE.lang === "vi" ? "Dải tin cậy Jeffreys 95%" : "Jeffreys 95% Credible Band"}</span>`;
    }
    legHtml += series
      .map((s) => `<span class="legend-item"><span class="legend-swatch" style="background:${s.color}"></span>${s.label}</span>`)
      .join("");
    document.getElementById("chartLegend").innerHTML = legHtml;

    CHART_GEOM = { pad, pw, ph, weeks, series, evMap, openQ: wk.open_q.slice(startIdx) };
  };

  function renderSpilloverBars(ctx, W, H, rows) {
    const pad = { l: 280, r: 110, t: 28, b: 36 };
    const pw = Math.max(120, W - pad.l - pad.r);
    const ph = H - pad.t - pad.b;
    const xMin = -0.20, xMax = 0.50;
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

    ctx.strokeStyle = "#0f172a";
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
      ctx.fillStyle = "#0f172a";
      ctx.font = pDir >= 0.975 ? "bold 11.5px sans-serif" : "11.5px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(lbl, pad.l - 12, cy + 4);

      const col = pDir >= 0.975 ? "#b91c1c" : pDir >= 0.90 ? "#1d4ed8" : "#64748b";
      const x0 = xOf(0);
      const x1 = xOf(r.beta);
      ctx.fillStyle = col;
      ctx.globalAlpha = 0.85;
      ctx.fillRect(Math.min(x0, x1), cy - 8, Math.max(2, Math.abs(x1 - x0)), 16);
      ctx.globalAlpha = 1;

      const ciL = xOf(r.beta - 1.96 * r.se);
      const ciR = xOf(r.beta + 1.96 * r.se);
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      ctx.moveTo(ciL, cy);
      ctx.lineTo(ciR, cy);
      ctx.stroke();

      ctx.fillStyle = col;
      ctx.font = "bold 11px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(`Med=${r.beta.toFixed(3)} (P(>0)=${pDir.toFixed(2)}, P(ROPE)=${pRope.toFixed(2)})`, Math.max(ciR, x1) + 6, cy + 4);
    });

    document.getElementById("chartLegend").innerHTML =
      STATE.lang === "vi"
        ? `<span><strong>Ghi chú (v2.3.5 Bayes):</strong> Trung vị hậu nghiệm (95% ETI) trên chuỗi cấp phép quan sát loại trừ tên doanh nghiệp (SUB_licensing_Exo), kèm P(β > 0) và xác suất nằm trong vùng ROPE chính ±0,10 SD.</span>`
        : `<span><strong>Note (v2.3.5 Bayes):</strong> Posterior median (95% ETI) on observed firm-excluded licensing coverage (SUB_licensing_Exo), reporting P(β > 0) and primary ±0.10 SD ROPE probability.</span>`;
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
      const { pad, pw, weeks, series, evMap, openQ } = CHART_GEOM;
      if (mx < pad.l || mx > pad.l + pw) {
        tip.style.display = "none";
        return;
      }
      const idx = Math.round(((mx - pad.l) / pw) * (weeks.length - 1));
      if (idx < 0 || idx >= weeks.length) return;
      let html = `<div style="font-weight:700;margin-bottom:4px;color:#38bdf8;">ISO Week: ${weeks[idx]}</div>`;
      series.forEach((s) => {
        const val = s.values[idx];
        const vStr = val === null || val === undefined ? "NaN (GDELT Outage)" : val.toFixed(2);
        html += `<div>${s.label}: <strong>${vStr}</strong></div>`;
      });
      if (openQ && openQ[idx] !== undefined) {
        html += `<div style="color:#cbd5e1;font-size:11px;margin-top:2px;">Open Statutory Questions: <strong>${openQ[idx]}/19</strong></div>`;
      }
      if (evMap[idx]) {
        const evTxt = STATE.lang === "vi" ? evMap[idx].vi : evMap[idx].en;
        html += `<div style="margin-top:5px;padding-top:4px;border-top:1px solid #334155;color:#fde68a;">★ ${evTxt}</div>`;
      }
      tip.innerHTML = html;
      tip.style.display = "block";
      const leftPos = mx + 18 + 260 > rect.width ? mx - 265 : mx + 16;
      tip.style.left = Math.max(8, leftPos) + "px";
      tip.style.top = Math.max(8, Math.min(rect.height - 120, my - 20)) + "px";
    });
    canvas.addEventListener("mouseleave", () => {
      tip.style.display = "none";
    });
    window.addEventListener("resize", () => renderChart());
  }

  function init() {
    if (!STATE.report) {
      fetch("data/vndaru_weekly_report.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((rep) => {
          if (rep) {
            STATE.report = rep;
            renderWeeklyReport();
          }
        })
        .catch(() => {});
    }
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
