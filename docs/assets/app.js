/* VN-DARU / ASEAN-DARU Interactive Bilingual Portal Engine v2.1.0 (Zero External Dependencies) */
(function () {
  let STATE = {
    lang: "vi",
    mode: "headline",
    range: "all",
    citeFmt: "bibtex",
    data: window.VNDARU_DATA || null,
  };

  const I18N = {
    vi: {
      site_title: "Cổng Dữ Liệu Mở Bất Định Pháp Lý Tài Sản Số Việt Nam (v2.3)",
      site_sub: "Chu kỳ Thí điểm 2025–2030 • Mô hình Bayes Sai số Đo lường (Mean=100) • Tách VN-DARU (D×R×U) & VN-DARA • 95% ETI",
      nav_chart: "Biểu đồ",
      nav_data: "Tải CSV",
      nav_brief: "Policy Brief",
      nav_cite: "Trích dẫn",
      cron_badge: "Cập nhật kiểm định MCMC (v2.3.2)",
      hero_eyebrow: "Hạ tầng Dữ liệu Mở Học thuật & Chính sách Tài chính (CC-BY 4.0 • Release v2.3.2 Bayes-ME)",
      hero_h1: "VN-DARU (v2.3.2): Bất định Chính sách Tài sản số (Bayes Sai số Đo lường), Chú ý Pháp lý (VN-DARA) & Chỉ số Cấp phép",
      hero_desc: "Chuẩn hóa trên <strong>308 tuần ISO đầy đủ</strong> (2021–2026) trên <strong>3.573.983 mục XML Sitemap</strong> của mẫu 10 đầu báo quốc gia được chọn: kiểm toán độ phủ HTML trực tiếp & giao thoa GDELT, mô hình Bayes truyền tải sai số bộ phân loại (<code>Se, g</code> trên <code>D_t</code>) vào chuỗi tiềm ẩn <code>VN-DARU v2.3.2</code> (<code>Mean = 100.00</code>, 95% ETI), đối chiếu GDELT khớp tên miền (<code>r = 0,702</code> tuần; <code>r = 0,885</code> tháng) và sổ cái 19 câu hỏi pháp lý.",
      btn_dl_csv: "⬇ Tải Chuỗi Tuần CSV v2.3 (308 Tuần)",
      btn_dl_brief: "📄 Đọc Policy Brief Số 01 (PDF v2.3)",
      btn_how_cite: "❝ How to Cite (BibTeX / APA)",
      auth_heading: "Nhóm Tác Giả Sáng Lập & Quản Trị Chỉ Số",
      corr_badge: "Tác giả liên hệ",
      brand_note: "Thương hiệu thống nhất: <strong>VN-DARU</strong> (Quốc gia) & <strong>ASEAN-DARU</strong> (Đông Nam Á). Bản quyền dữ liệu mở CC-BY 4.0, không phân phối lại văn bản báo chí gốc.",
      kpi1_lbl: "VN-DARU Tuần Đầy Đủ Gần Nhất",
      kpi2_lbl: "Đỉnh Lịch Sử (NQ 05 / Chỉ thị 05)",
      kpi3_lbl: "Điểm Gãy Bayes (Nhị thức Âm + ME)",
      kpi4_lbl: "Panel 85 DN (Mundlak Bayes, 25.479 obs)",
      kpi4_sub: "P(β > 0) ≥ 0,99 • Hiệu ứng nhỏ trong ROPE ±0,10 SD",
      kpi5_lbl: "Đối Chiếu GDELT Khớp Tên Miền & Sổ Cái",
      kpi5_sub: "GDELT khớp miền (tháng) • Sổ cái 19 câu hỏi pháp lý",
      chart_title: "Biểu Đồ Tương Tác Chuỗi Thời Gian VN-DARU v2.3 & Đối Chiếu Độc Lập (2021–2026)",
      chart_sub: "Di chuột lên biểu đồ để xem trung vị hậu nghiệm từng tuần ISO, dải hậu nghiệm 95% ETI và sổ cái 19 câu hỏi pháp lý mở.",
      rng_pilot: "Giai đoạn Chuyển đổi (2025–2026)",
      rng_all: "Toàn bộ 308 Tuần (2021–2026)",
      tab_head: "1. VN-DARU (Bayes ME) & Dải 95% ETI",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. GDELT Khớp Miền",
      tab_sub: "3. Cấp phép (ME) & Chỉ số Con",
      tab_spill: "4. Hậu nghiệm Danh mục & Panel 85 DN",
      lbl_ma4: "Làm mượt Trung bình trượt 4 tuần (4W-MA)",
      dl_title: "Trung Tâm Tải Dữ Liệu Mở v2.3 (Open Data & SHA-256)",
      dl_sub: "Định dạng CSV chuẩn UTF-8 (.gitattributes khóa byte), kèm Kế hoạch Phân tích Bayes đăng ký trước, Sổ cái 19 câu hỏi và mã băm SHA-256.",
      dl1_desc: "308 tuần ISO đầy đủ: VN-DARU v2.3 (trung vị hậu nghiệm ME chuẩn 100 & 95% ETI), trung vị một phía thời gian thực, VN-DARA, GDELT khớp tên miền & sổ cái 19 câu hỏi.",
      dl2_desc: "Bảng cấp đầu báo (mẫu 10 báo được chọn × 308 tuần): tổng bài thô, mẫu số trung vị 13 tuần (hai phía & một phía), số tin VN-DARA & VN-DARU.",
      dl3_desc: "38.089 URL ứng viên kèm phân tầng nội dung, xác suất hiệu chuẩn Platt & 0 cột văn bản báo chí bản quyền.",
      dl4_title: "4. Bản Tin VN-DARU Policy Brief (Số 01 — Phiên bản v2.3)",
      dl4_desc: "Báo cáo 2 trang PDF song ngữ (v2.3): Điểm gãy Bayes nhị thức âm sai số đo lường, sổ cái 19 câu hỏi pháp lý & gộp phân cấp 85 DN.",
      dl_btn_csv: "⬇ Tải CSV Chuỗi Tuần",
      dl_btn_panel: "⬇ Tải Bảng 10 Báo CSV",
      dl_btn_man: "⬇ Tải Manifest CSV",
      dl_btn_brief: "📄 Tải Policy Brief PDF",
      q_title: "Bảng Theo Dõi Theo Quý (2025Q1–2026Q4*) & Mở Rộng ASEAN-DARU",
      q_sub: "Toàn bộ chuỗi chuẩn hóa đồng nhất trung bình 2021–2026 = 100 (v2.3 Bayes-ME).",
      th_q: "Quý",
      th_lic: "Lic-Excl",
      th_tax: "Thuế*",
      th_country: "Hệ sinh thái ASEAN-DARU",
      th_regime: "Khung pháp lý trọng tâm",
      th_status: "Trạng thái",
      cite_title: "Khung Trích Dẫn Chuẩn — \"How to Cite VN-DARU Open Dataset (v2.3)\"",
      cite_sub: "Trích dẫn trực tiếp bộ dữ liệu mở công khai, mã nguồn tái lập GitHub và Policy Brief trực tuyến.",
      btn_copy: "📋 Sao chép trích dẫn",
      cite_tab_press: "Trích dẫn Báo chí & Policy Brief",
      cl_title: "Nhật Ký Phiên Bản & Kiểm Toán Phương Pháp (Changelog)",
      cl_sub: "Ghi nhận đầy đủ nâng cấp Bayes v2.3, lưu trữ hậu nghiệm .nc và lịch trình cập nhật tự động sáng Thứ Hai.",
      footer_lic: "Dữ liệu phát hành theo giấy phép Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
    en: {
      site_title: "VN-DARU Open Data Observatory (v2.3) — Vietnam Digital-Asset Regulatory Uncertainty",
      site_sub: "2025–2030 Pilot Cycle • Bayesian Measurement-Error Model (Mean=100) • VN-DARU vs. VN-DARA • 95% ETI",
      nav_chart: "Interactive Chart",
      nav_data: "Download CSV",
      nav_brief: "Policy Brief",
      nav_cite: "How to Cite",
      cron_badge: "Periodic MCMC Release (v2.3.2)",
      hero_eyebrow: "Open Academic & Macroprudential Data Infrastructure (CC-BY 4.0 • Release v2.3.2 Bayes-ME)",
      hero_h1: "VN-DARU (v2.3.2): Bayesian Measurement-Error Policy Uncertainty, Regulatory Attention (VN-DARA) & Firm-Excluded Sub-Indices",
      hero_desc: "Validated across <strong>308 complete ISO weeks</strong> (2021–2026) over <strong>3,573,983 XML sitemap entries</strong> from a selected panel of 10 national outlets: HTML & GDELT-overlap recall audits, DARA-conditioned Bayesian measurement-error propagation (<code>Se, g</code> on <code>D_t</code>) into latent <code>VN-DARU v2.3.2</code> (<code>Mean = 100.00</code>, 95% ETI), domain-matched GDELT benchmarking (<code>r = 0.702</code> weekly; <code>r = 0.885</code> monthly), and a 19-question statutory ledger.",
      btn_dl_csv: "⬇ Download Weekly CSV v2.3 (308 Wks)",
      btn_dl_brief: "📄 Read Policy Brief No. 01 (v2.3 PDF)",
      btn_how_cite: "❝ How to Cite (BibTeX / APA)",
      auth_heading: "Founding Authors & Index Curators",
      corr_badge: "Corresponding Author",
      brand_note: "Unified Identifier: <strong>VN-DARU</strong> (Vietnam Benchmark) & <strong>ASEAN-DARU</strong> (Southeast Asia Series). Open CC-BY 4.0 data; zero copyrighted news prose redistributed.",
      kpi1_lbl: "Latest Complete ISO Week",
      kpi2_lbl: "All-Time Peak",
      kpi3_lbl: "Bayesian Change-Point (NB + ME)",
      kpi4_lbl: "85-Firm Panel (Bayesian Mundlak, 25,479 obs)",
      kpi4_sub: "P(β > 0) ≥ 0.99 • Small magnitude inside ±0.10 SD ROPE",
      kpi5_lbl: "Domain-Matched GDELT & Legal Ledger",
      kpi5_sub: "Matched monthly GDELT • 19-question statutory ledger",
      chart_title: "Interactive Explorer: VN-DARU v2.3, 95% Credible Intervals & Independent Benchmarks (2021–2026)",
      chart_sub: "Hover to inspect weekly posterior medians, 95% equal-tailed credible intervals, and open official statutory questions.",
      rng_pilot: "Transition Window (2025–2026)",
      rng_all: "All 308 Weeks (2021–2026)",
      tab_head: "1. VN-DARU (Bayes ME) & 95% ETI",
      tab_cmp: "2. VN-DARU vs. VN-DARA vs. Matched GDELT",
      tab_sub: "3. Firm-Excluded ME Licensing & Sub-Indices",
      tab_spill: "4. Portfolio & 85-Firm Posterior Estimates",
      lbl_ma4: "4-Week Moving Average Smoothing (4W-MA)",
      dl_title: "Open Data Download Center v2.3 (CSV & SHA-256 Checksums)",
      dl_sub: "Byte-locked UTF-8 CSV releases, Pre-Registered Bayesian Plan, 19-question legal ledger, and SHA-256 integrity hashes.",
      dl1_desc: "308 complete ISO weeks: Bayesian ME VN-DARU (Mean=100 & 95% ETI), real-time one-sided series, VN-DARA, domain-matched GDELT & 19-question ledger.",
      dl2_desc: "Outlet-level weekly panel (selected panel of 10 outlets × 308 weeks): raw sitemap counts, centered & one-sided 13w medians, VN-DARA & VN-DARU counts.",
      dl3_desc: "38,089 candidate URLs with content_tier flags, calibrated Platt probabilities & zero copyrighted newspaper prose.",
      dl4_title: "4. VN-DARU Policy Brief (Issue No. 01 — v2.3 Edition)",
      dl4_desc: "2-page bilingual brief covering Bayesian measurement-error break dating, the 19-question legal ledger, and 85-firm partial-pooling evidence.",
      dl_btn_csv: "⬇ Download Weekly CSV",
      dl_btn_panel: "⬇ Download 10-Outlet Panel",
      dl_btn_man: "⬇ Download Manifest CSV",
      dl_btn_brief: "📄 Download Policy Brief PDF",
      q_title: "Quarterly Monitor (2025Q1–2026Q4*) & ASEAN-DARU Expansion",
      q_sub: "All series standardized to uniform 2021–2026 Mean = 100 (v2.3 Bayes-ME).",
      th_q: "Quarter",
      th_lic: "Lic-Excl",
      th_tax: "Tax*",
      th_country: "ASEAN-DARU Node",
      th_regime: "Core Regulatory Framework",
      th_status: "Status",
      cite_title: "How to Cite VN-DARU (Open Dataset v2.3 & Live Observatory)",
      cite_sub: "Cite the live public dataset, GitHub replication repository, and bilingual Policy Brief below.",
      btn_copy: "📋 Copy Citation",
      cite_tab_press: "Media & Policy Brief Citation",
      cl_title: "Release History & Methodological Changelog",
      cl_sub: "Documents the v2.3 pre-registered Bayesian upgrade, .nc posterior archive, and automated SHA-256 verification.",
      footer_lic: "Licensed under Creative Commons Attribution 4.0 International (CC-BY 4.0).",
    },
  };

  const CITATIONS = {
    bibtex: `@misc{HuynhTran2026_VNDARU_Dataset,
  author       = {Huynh, Tan Toi and Tran, Thi My Huong},
  title        = {{VN-DARU}: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.0)},
  year         = {2026},
  publisher    = {GitHub / VN-DARU Open Data Observatory},
  howpublished = {\\url{https://github.com/VHM43564H/VN-DARU-2}},
  note         = {Interactive portal: https://vhm43564h.github.io/VN-DARU-2/ (CC-BY 4.0)}
}

@techreport{HuynhTran2026_VNDARU_Brief01,
  author      = {Huynh, Tan Toi and Tran, Thi My Huong},
  title       = {From Drafting Onset to Pilot Execution: Digital-Asset Regulatory Uncertainty in Vietnam ({VN-DARU} Policy Brief No. 01, v2.3)},
  institution = {VN-DARU / ASEAN-DARU Open Data Observatory},
  year        = {2026},
  url         = {https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf}
}`,
    apa: `1. Open Dataset & Live Observatory (Release v2.3.0):
Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.0) [Data set]. VN-DARU Open Data Observatory / GitHub. https://github.com/VHM43564H/VN-DARU-2

2. Bilingual Policy Brief:
Huynh, T. T., & Tran, T. M. H. (2026). From drafting onset to pilot execution: Digital-asset regulatory uncertainty in Vietnam (VN-DARU Policy Brief No. 01, v2.3). https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`,
    policy: `[VN] Nguồn dữ liệu: Bộ dữ liệu mở Chỉ số Bất định Pháp lý Tài sản số Việt Nam (VN-DARU v2.3), xây dựng bởi Huỳnh Tấn Tới (Agribank) & Trần Thị Mỹ Hương (Trường Đại học Ngân hàng TP.HCM), truy cập tại https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).

[EN] Source: Vietnam Digital-Asset Regulatory Uncertainty Index Open Dataset (VN-DARU v2.3), developed by Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City), available at https://vhm43564h.github.io/VN-DARU-2/ (GitHub: https://github.com/VHM43564H/VN-DARU-2).`,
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
        ? `95% ETI: 2024-07 đến 2024-11`
        : `95% ETI: 2024-07 to 2024-11`;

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
    if (STATE.mode === "headline") {
      bandLo = rollingMeanNullable(wk.ci_lo, win).slice(startIdx);
      bandHi = rollingMeanNullable(wk.ci_hi, win).slice(startIdx);
      series = [
        {
          label: STATE.lang === "vi" ? "VN-DARU Hàng tuần (D×R×U)" : "Weekly Strict VN-DARU (D×R×U)",
          color: "#94a3b8",
          width: 1.0,
          values: wk.bbd.slice(startIdx),
        },
        {
          label: STATE.lang === "vi" ? "VN-DARU (Trung bình trượt 4 tuần)" : "VN-DARU (4-Week Moving Avg)",
          color: "#0b2545",
          width: 2.3,
          values: rollingMeanNullable(wk.bbd, 4).slice(startIdx),
        },
      ];
    } else if (STATE.mode === "compare") {
      series = [
        { label: "Strict VN-DARU (10 Papers)", color: "#0b2545", width: 2.2, values: rollingMeanNullable(wk.bbd, win).slice(startIdx) },
        { label: "VN-DARA Regulatory Attention", color: "#d97706", width: 1.85, values: rollingMeanNullable(wk.dara, win).slice(startIdx) },
        { label: "Disjoint Non-10-Paper GDELT", color: "#0f766e", width: 1.75, values: rollingMeanNullable(wk.gdelt_excl10, win).slice(startIdx) },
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
      legHtml += `<span class="legend-item"><span class="legend-swatch" style="background:#93c5fd"></span>${STATE.lang === "vi" ? "Dải hậu nghiệm 95% ETI" : "95% Posterior ETI"}</span>`;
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
        ? `<span><strong>Ghi chú (v2.3 Bayes):</strong> Trung vị hậu nghiệm (95% ETI) của chuỗi cấp phép đã hiệu chỉnh sai số đo lường (SUB_licensing_Exo_ME), kèm P(β > 0) và xác suất nằm trong vùng hiệu ứng nhỏ ROPE (±0,10 SD; ±0,20 SD cho VN-Index).</span>`
        : `<span><strong>Note (v2.3 Bayes):</strong> Posterior median (95% ETI) of measurement-error-adjusted firm-excluded licensing news (SUB_licensing_Exo_ME), reporting P(β > 0) and ROPE probability (±0.10 SD; ±0.20 SD for VN-Index).</span>`;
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
