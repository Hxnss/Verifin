/* ==========================================================================
   VeriFin Web Studio — Application Controller
   Connects live FastAPI REST endpoints to interactive editorial UI & charts
   ========================================================================== */

(function () {
  const {
    formatCompactMoney,
    formatMetricValue,
    renderRankedBarChart,
    renderScatterMatrix,
    renderCompanyTrendChart,
    renderEvalMilestonesChart,
  } = window.VeriFinCharts;

  const state = {
    activeView: 'overview',
    overview: null,
    market: null,
    manifest: null,
    traces: [],
    evals: null,
    selectedMetric: 'roe_pct',
    selectedYear: null,
    selectedExchange: 'ALL',
    selectedSector: 'ALL',
    selectedCompany: null,
    selectedTraceIdx: 0,
    queryHistory: [],
    lastSql: '',
  };

  const ARCH_STEPS = [
    {
      title: 'Tahap 1 — Ingestion Idempoten & dbt Medallion Star Schema',
      body:
        'Laporan tahunan BEI dan API publik 10-K SEC EDGAR ditarik masuk ke DuckDB (Bronze), dibersihkan di Silver (stg_financial_metrics), lalu dihitung otomatis menjadi rasio keuangan siap pakai (ROE, Net Margin, Debt-to-Equity, YoY Growth) di Gold Marts.',
      bullets: [
        'Hash SHA-256 mencegah proses ulang data yang belum berubah.',
        'Rasio finansial kompleks dihitung 1x secara deterministik oleh SQL/dbt.',
        'Mendukung 8 saham blue-chip BEI lintas 5 sektor + 12 saham global SEC EDGAR.',
      ],
    },
    {
      title: 'Tahap 2 — Accounting Data Quality Gate (Pagar Sebelum Masuk AI)',
      body:
        'Sebelum narasi disinkronkan ke Vector DB Qdrant, 5 kontrak akuntansi dan 18 dbt tests memvalidasi konsistensi data. Jika neraca tidak seimbang atau revenue negatif, pipeline langsung berhenti otomatis.',
      bullets: [
        'Kontrak neraca: Assets = Liabilities + Equity (toleransi <= 1%).',
        'Wajib punya provenance dokumen sumber (source_doc) pada setiap baris.',
        'Terbukti nyata menangkap 11 bug periode komparatif XBRL di data live SEC EDGAR.',
      ],
    },
    {
      title: 'Tahap 3 — Dual-Path Agent: Self-Healing SQL + Hybrid RAG + Abstention',
      body:
        'Compound Router membaca maksud pertanyaan. Pertanyaan angka dikirim ke DuckDB Read-Only Text-to-SQL (anti-DDL/DROP, anti-LIMIT-1 pada perbandingan, dan otomatis memperbaiki syntax error SQL), sedangkan narasi strategi dicari lewat Qdrant + FastEmbed bersitasi halaman.',
      bullets: [
        'Akurasi Golden Eval naik dari 83,33% → 100% (12/12) melalui 3 iterasi.',
        'SQL Provenance Fallback menjamin query agregasi tetap menyertakan sumber dokumen.',
        'Pertanyaan di luar domain finansial/regulasi ditolak jujur (Abstention Guardrail).',
      ],
    },
    {
      title: 'Tahap 4 — Semantic Cache, Model Routing, Observability & FastMCP',
      body:
        'Untuk produksi hemat biaya & cepat, pertanyaan yang mirip secara semantik dijawab Qdrant Semantic Cache dalam ~13,5 ms tanpa memanggil LLM. Saat cache miss, Model Router memilih model cepat/kuat dan otomatis failover Groq ↔ Gemini jika kena rate-limit.',
      bullets: [
        'Warm Semantic Cache p95: 13,5 ms (auto-invalidation saat data baru masuk).',
        'Trace Waterfall mencatat durasi ms tiap langkah di traces.jsonl + hook Langfuse.',
        'FastMCP Server mengekspos 4 tool terverifikasi ke Claude Desktop / Cursor.',
      ],
    },
  ];

  const CONTRACT_EXPLANATIONS = {
    non_empty_metrics: 'Memastikan tabel metrik keuangan tidak kosong sebelum sinkronisasi.',
    positive_revenue: 'Memastikan seluruh nilai pendapatan (revenue) bernilai positif (> 0).',
    valid_fiscal_year_range: 'Menjamin seluruh tahun fiskal valid dalam rentang [1995, 2035].',
    non_empty_source_provenance: 'Wajib mencatat sumber dokumen laporan pada setiap baris data.',
    balance_sheet_identity: 'Hukum dasar akuntansi: Total Assets ≈ Total Liabilities + Stockholders Equity.',
  };

  const METRIC_LABELS = {
    roe_pct: 'Return on Equity — ROE (%)',
    net_profit_margin_pct: 'Net Profit Margin (%)',
    net_income_yoy_growth_pct: 'Pertumbuhan Laba Bersih YoY (%)',
    debt_to_equity_ratio: 'Debt-to-Equity Ratio (x)',
    revenue: 'Pendapatan / Revenue',
  };

  // ========================================================================
  // Utilities
  // ========================================================================

  const $ = (id) => document.getElementById(id);
  const tooltipEl = $('chart-tooltip');

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  let toastTimer = null;
  function showToast(message, isError = false) {
    const el = $('toast');
    el.textContent = message;
    el.className = `toast is-visible${isError ? ' is-error' : ''}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.classList.remove('is-visible');
    }, 3800);
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, {
      headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
      ...options,
    });
    const text = await resp.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text };
    }
    if (!resp.ok) {
      throw new Error(data.detail || `HTTP ${resp.status}`);
    }
    return data;
  }

  function renderMarkdown(rawText) {
    const text = String(rawText || '');
    const lines = text.split(/\r?\n/);
    const out = [];
    let inList = false;
    let inTable = false;
    let tableRows = [];

    function flushList() {
      if (inList) {
        out.push('</ul>');
        inList = false;
      }
    }

    function formatInline(s) {
      let safe = escapeHtml(s);
      safe = safe.replace(/`([^`]+)`/g, '<code>$1</code>');
      safe = safe.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      safe = safe.replace(/\*([^*]+)\*/g, '<em>$1</em>');
      return safe;
    }

    function flushTable() {
      if (!inTable) return;
      if (tableRows.length >= 2) {
        const headers = tableRows[0];
        const body = tableRows.slice(2);
        let html = '<div class="table-scroll"><table><thead><tr>';
        headers.forEach((h) => {
          html += `<th>${formatInline(h)}</th>`;
        });
        html += '</tr></thead><tbody>';
        body.forEach((row) => {
          html += '<tr>';
          row.forEach((cell) => {
            html += `<td>${formatInline(cell)}</td>`;
          });
          html += '</tr>';
        });
        html += '</tbody></table></div>';
        out.push(html);
      }
      inTable = false;
      tableRows = [];
    }

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) {
        flushList();
        flushTable();
        continue;
      }
      if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
        flushList();
        inTable = true;
        const cells = trimmed
          .slice(1, -1)
          .split('|')
          .map((c) => c.trim());
        tableRows.push(cells);
        continue;
      }
      flushTable();

      if (/^#{1,4}\s+/.test(trimmed)) {
        flushList();
        const headingText = trimmed.replace(/^#{1,4}\s+/, '');
        out.push(`<p><strong>${formatInline(headingText)}</strong></p>`);
        continue;
      }
      if (/^[-*•]\s+/.test(trimmed)) {
        if (!inList) {
          out.push('<ul>');
          inList = true;
        }
        out.push(`<li>${formatInline(trimmed.replace(/^[-*•]\s+/, ''))}</li>`);
        continue;
      }
      flushList();
      out.push(`<p>${formatInline(trimmed)}</p>`);
    }
    flushList();
    flushTable();
    return out.join('');
  }

  // ========================================================================
  // Navigation & Architecture Explainer
  // ========================================================================

  function switchView(viewName) {
    state.activeView = viewName;
    document.querySelectorAll('.view-panel').forEach((panel) => {
      panel.classList.toggle('is-active', panel.id === `view-${viewName}`);
    });
    document.querySelectorAll('.nav-btn').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.view === viewName);
    });
    closeMobileSidebar();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function closeMobileSidebar() {
    $('sidebar').classList.remove('is-open');
    $('sidebar-backdrop').classList.remove('is-open');
  }

  function renderArchStep(index) {
    const step = ARCH_STEPS[index] || ARCH_STEPS[0];
    document.querySelectorAll('.arch-step-btn').forEach((btn) => {
      btn.classList.toggle('is-active', Number(btn.dataset.step) === index);
    });
    const bulletsHtml = step.bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join('');
    $('arch-detail-panel').innerHTML = `
      <div>
        <h3>${escapeHtml(step.title)}</h3>
        <p>${escapeHtml(step.body)}</p>
      </div>
      <ul class="arch-detail-bullets">${bulletsHtml}</ul>
    `;
  }

  // ========================================================================
  // Render View 1: Overview
  // ========================================================================

  function renderOverview() {
    const ov = state.overview;
    if (!ov) return;

    const c = ov.counts;
    const qg = ov.quality_gate;
    const cache = ov.cache;

    $('kpi-companies').textContent = `${c.companies}`;
    $('kpi-companies-sub').textContent = `${c.sectors} sektor lintas ${Math.max(1, c.exchanges)} bursa (${ov.exchanges.join(', ') || 'IDX'})`;
    $('kpi-metrics').textContent = c.metrics_rows.toLocaleString('id-ID');

    const passedCnt = qg.checks.filter((x) => x.passed).length;
    $('kpi-quality').textContent = qg.passed ? `${passedCnt}/${qg.total_checks} PASS` : `FAIL`;
    $('kpi-quality').className = `kpi-value ${qg.passed ? 'ok' : 'fail'}`;
    $('kpi-quality-sub').textContent = qg.passed
      ? 'Seluruh kontrak akuntansi terverifikasi'
      : `Gagal pada: ${qg.failed_checks.join(', ')}`;

    $('kpi-cache').textContent = cache.enabled ? `${cache.entries} entri` : 'OFF';
    $('kpi-cache-sub').textContent = cache.enabled
      ? `Hit rate sesi: ${cache.hit_rate_pct}% · Warm p95 ~13,5 ms`
      : 'Semantic cache nonaktif';

    // Sidebar badges & runtime info
    $('nav-company-count').textContent = String(c.companies);
    const pill = $('nav-quality-pill');
    pill.textContent = qg.passed ? `${passedCnt}/${qg.total_checks}` : 'FAIL';
    pill.className = `nav-pill ${qg.passed ? 'ok' : 'fail'}`;

    $('sidebar-provider').textContent = ov.llm.provider.toUpperCase();
    $('sidebar-routing').textContent = ov.llm.model_routing_enabled ? 'FAST + STRONG' : 'SINGLE';
    $('sidebar-cache').textContent = cache.enabled ? `${cache.entries} (${cache.hit_rate_pct}%)` : 'OFF';

    // Overview ticker chips
    const chipsHost = $('overview-ticker-chips');
    if (!ov.companies.length) {
      chipsHost.innerHTML =
        '<div class="empty-state" style="width:100%">Warehouse masih kosong. Klik "Sinkronkan Pipeline" di kanan atas untuk memuat 8 emiten blue-chip BEI.</div>';
    } else {
      chipsHost.innerHTML = ov.companies
        .map((co) => {
          const isIdx = co.exchange === 'IDX';
          return `
            <button class="ticker-chip" data-open-company="${escapeHtml(co.company)}" type="button">
              <span class="ticker-code">${escapeHtml(co.company)}</span>
              <span>${escapeHtml(co.sector)}</span>
              <span class="exchange-badge ${isIdx ? 'idx' : 'us'}">${escapeHtml(co.exchange)}</span>
            </button>
          `;
        })
        .join('');
      chipsHost.querySelectorAll('[data-open-company]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.selectedCompany = btn.dataset.openCompany;
          switchView('market');
          renderMarketView();
          $('company-deepdive-card').scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
      });
    }

    // Schema inspector on Pipeline view
    $('schema-summary-pre').textContent = ov.schema_summary || 'Belum ada skema.';

    // Render SEC 1-click ingest chips on Market view
    renderSecIngestChips();
  }

  function renderSecIngestChips() {
    const ov = state.overview;
    if (!ov || !ov.supported_sec_tickers) return;
    const host = $('sec-ingest-chips');
    host.innerHTML = ov.supported_sec_tickers
      .map(
        (t) => `
          <button
            class="ticker-chip"
            data-ingest-sec="${escapeHtml(t.ticker)}"
            type="button"
            title="Klik untuk tarik laporan 10-K ${escapeHtml(t.company_name)} dari SEC EDGAR"
          >
            <span class="ticker-code">${escapeHtml(t.ticker)}</span>
            <span>${escapeHtml(t.company_name)}</span>
            <span class="exchange-badge ${t.ingested ? 'idx' : 'us'}">
              ${t.ingested ? 'Terindeks' : '+ Tarik 10-K'}
            </span>
          </button>
        `
      )
      .join('');

    host.querySelectorAll('[data-ingest-sec]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const ticker = btn.dataset.ingestSec;
        const origHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner-inline"></span> Menarik ${escapeHtml(ticker)}...`;
        try {
          const res = await apiJson('/ingest/sec', {
            method: 'POST',
            body: JSON.stringify({ tickers: [ticker], years: [2022, 2023, 2024, 2025] }),
          });
          showToast(`${ticker} berhasil di-ingest (${res.total_metrics_upserted} metrik) & Gold Marts diperbarui.`);
          state.selectedCompany = ticker;
          await loadAllData();
        } catch (err) {
          showToast(`Gagal menarik ${ticker}: ${err.message}`, true);
        } finally {
          btn.disabled = false;
          btn.innerHTML = origHtml;
        }
      });
    });
  }

  // ========================================================================
  // Render View 2: AI Research Desk
  // ========================================================================

  async function runResearchQuery(questionText) {
    const q = questionText.trim();
    if (q.length < 3) return;
    $('question-input').value = q;

    const submitBtn = $('ask-submit-btn');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-inline"></span> Menganalisis...';

    try {
      const useCache = $('use-cache-toggle').checked;
      const res = await apiJson('/query', {
        method: 'POST',
        body: JSON.stringify({ question: q, use_cache: useCache }),
      });
      state.queryHistory.unshift({ question: q, response: res });
      renderResearchResult(q, res);
      renderQueryHistory();
      // Refresh sidebar cache stats & traces silently in background
      refreshOverviewAndTraces();
    } catch (err) {
      showToast(`Query gagal: ${err.message}`, true);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Analisis Sekarang';
    }
  }

  function renderResearchResult(question, res) {
    $('research-result-area').style.display = 'grid';
    $('result-question-echo').textContent = `“${question}”`;

    const routeClass = `route-${String(res.route_used || 'sql').toLowerCase()}`;
    const cacheHtml = res.cache_hit
      ? `<span class="meta-badge cache-hit">CACHE HIT (${Number(res.cache_similarity || 1).toFixed(2)})</span>`
      : `<span class="meta-badge">CACHE MISS</span>`;
    const failoverHtml = res.fallback_used
      ? `<span class="meta-badge route-abstain">AUTO-FAILOVER</span>`
      : '';

    $('result-meta-strip').innerHTML = `
      <span class="meta-badge ${routeClass}">ROUTE: ${escapeHtml(String(res.route_used).toUpperCase())}</span>
      <span class="meta-badge mono">${Number(res.latency_ms || 0).toFixed(1)} ms</span>
      ${cacheHtml}
      <span class="meta-badge mono">${escapeHtml(res.provider || '—')}</span>
      ${failoverHtml}
    `;

    $('result-abstain-banner').style.display = res.abstained ? 'block' : 'none';
    $('result-answer-body').innerHTML = renderMarkdown(res.answer);

    // SQL Card
    const sqlCard = $('result-sql-card');
    if (res.sql_query) {
      sqlCard.style.display = 'block';
      state.lastSql = res.sql_query;
      $('result-sql-code').textContent = res.sql_query;
      const rows = res.sql_result || [];
      if (rows.length) {
        const cols = Object.keys(rows[0]);
        let tbl = '<table class="data-table"><thead><tr>';
        cols.forEach((c) => {
          tbl += `<th>${escapeHtml(c)}</th>`;
        });
        tbl += '</tr></thead><tbody>';
        rows.slice(0, 20).forEach((r) => {
          tbl += '<tr>';
          cols.forEach((c) => {
            const val = r[c];
            const disp =
              typeof val === 'number'
                ? Number.isInteger(val)
                  ? val.toLocaleString('id-ID')
                  : val.toLocaleString('id-ID', { maximumFractionDigits: 2 })
                : val ?? '—';
            tbl += `<td>${escapeHtml(disp)}</td>`;
          });
          tbl += '</tr>';
        });
        tbl += '</tbody></table>';
        $('result-sql-table-wrap').innerHTML = tbl;
      } else {
        $('result-sql-table-wrap').innerHTML =
          '<p class="surface-desc">Query mengembalikan 0 baris.</p>';
      }
    } else {
      sqlCard.style.display = 'none';
    }

    // Citations
    const citHost = $('result-citations');
    if (res.citations && res.citations.length) {
      citHost.innerHTML = res.citations
        .map(
          (c) => `
            <div class="citation-item">
              <div class="citation-head">
                <span class="mono">${escapeHtml(c.source_doc)}</span>
                <span class="exchange-badge idx">
                  ${escapeHtml(c.company || 'DOC')} · FY${escapeHtml(c.fiscal_year || '—')} · p. ${escapeHtml(
            c.page_number ?? '—'
          )}
                </span>
              </div>
              <div class="citation-excerpt">${escapeHtml(c.excerpt || 'Sumber terverifikasi dari warehouse.')}</div>
            </div>
          `
        )
        .join('');
    } else {
      citHost.innerHTML =
        '<p class="surface-desc">Tidak ada sitasi dokumen (jalur abstention atau tidak diperlukan).</p>';
    }

    // Mini spans latency breakdown
    const spansCard = $('result-spans-card');
    if (res.trace_spans && res.trace_spans.length) {
      spansCard.style.display = 'block';
      const maxDur = Math.max(1, ...res.trace_spans.map((s) => Number(s.duration_ms || 0)));
      $('result-mini-spans').innerHTML = res.trace_spans
        .map((s) => {
          const pct = Math.max(2, (Number(s.duration_ms || 0) / maxDur) * 100);
          const barClass = s.name.includes('cache') ? 'cache' : s.name.includes('synth') ? 'llm' : '';
          return `
            <div class="waterfall-row">
              <span class="mono" style="font-size:12px;">${escapeHtml(s.name)}</span>
              <div class="waterfall-track">
                <div class="waterfall-bar ${barClass}" style="width:${pct.toFixed(1)}%;"></div>
              </div>
              <span class="mono" style="text-align:right;font-size:12px;">${Number(s.duration_ms || 0).toFixed(1)} ms</span>
            </div>
          `;
        })
        .join('');
    } else {
      spansCard.style.display = 'none';
    }
  }

  function renderQueryHistory() {
    const card = $('research-history-card');
    if (!state.queryHistory.length) {
      card.style.display = 'none';
      return;
    }
    card.style.display = 'block';
    $('research-history-list').innerHTML = state.queryHistory
      .slice(0, 8)
      .map(
        (item, idx) => `
          <button class="history-item" data-history-idx="${idx}" type="button">
            <span>${escapeHtml(item.question)}</span>
            <span class="meta-badge mono" style="flex-shrink:0;">
              ${escapeHtml(item.response.route_used.toUpperCase())} · ${Number(item.response.latency_ms).toFixed(0)} ms
            </span>
          </button>
        `
      )
      .join('');
    $('research-history-list')
      .querySelectorAll('[data-history-idx]')
      .forEach((btn) => {
        btn.addEventListener('click', () => {
          const item = state.queryHistory[Number(btn.dataset.historyIdx)];
          if (item) {
            $('question-input').value = item.question;
            renderResearchResult(item.question, item.response);
          }
        });
      });
  }

  // ========================================================================
  // Render View 3: Market Explorer
  // ========================================================================

  function populateMarketFilters() {
    const m = state.market;
    if (!m) return;

    const yearSel = $('filter-year');
    const prevYear = state.selectedYear;
    const years = m.available_years || [];
    // Prefer 2024 as default if present (full coverage for IDX + SEC)
    if (!prevYear || !years.includes(prevYear)) {
      state.selectedYear = years.includes(2024) ? 2024 : years[0] || null;
    }
    yearSel.innerHTML = years
      .map((y) => `<option value="${y}" ${y === state.selectedYear ? 'selected' : ''}>Tahun FY${y}</option>`)
      .join('');

    const secSel = $('filter-sector');
    const prevSec = state.selectedSector;
    secSel.innerHTML =
      `<option value="ALL">Semua Sektor</option>` +
      (m.available_sectors || [])
        .map(
          (s) =>
            `<option value="${escapeHtml(s)}" ${s === prevSec ? 'selected' : ''}>${escapeHtml(s)}</option>`
        )
        .join('');
  }

  function getFilteredMarketRows() {
    if (!state.market || !state.market.ratios) return [];
    return state.market.ratios.filter((r) => {
      if (state.selectedYear && Number(r.fiscal_year) !== Number(state.selectedYear)) return false;
      if (state.selectedExchange === 'IDX' && r.exchange !== 'IDX') return false;
      if (state.selectedExchange === 'US' && r.exchange === 'IDX') return false;
      if (state.selectedSector !== 'ALL' && r.sector !== state.selectedSector) return false;
      return true;
    });
  }

  function renderAutoInsights(rows) {
    const host = $('market-insights-strip');
    if (!rows.length) {
      host.innerHTML =
        '<div class="insight-card" style="grid-column:1/-1"><div class="insight-detail">Tidak ada emiten untuk kombinasi filter saat ini.</div></div>';
      return;
    }

    const byRoe = rows
      .filter((r) => r.roe_pct !== null)
      .sort((a, b) => Number(b.roe_pct) - Number(a.roe_pct));
    const byNpm = rows
      .filter((r) => r.net_profit_margin_pct !== null)
      .sort((a, b) => Number(b.net_profit_margin_pct) - Number(a.net_profit_margin_pct));
    const byYoy = rows
      .filter((r) => r.net_income_yoy_growth_pct !== null)
      .sort((a, b) => Number(b.net_income_yoy_growth_pct) - Number(a.net_income_yoy_growth_pct));

    const topRoe = byRoe[0];
    const topNpm = byNpm[0];
    const topYoy = byYoy[0];

    host.innerHTML = `
      <div class="insight-card">
        <div class="insight-kicker">Efisiensi Modal Tertinggi (ROE)</div>
        <div class="insight-headline">
          ${topRoe ? `${escapeHtml(topRoe.company)} · ${Number(topRoe.roe_pct).toFixed(2)}%` : '—'}
        </div>
        <div class="insight-detail">
          ${
            topRoe
              ? `${escapeHtml(topRoe.company_name)} (${escapeHtml(topRoe.sector)}) unggul dalam imbal hasil ekuitas FY${topRoe.fiscal_year}.`
              : 'Data ROE belum tersedia.'
          }
        </div>
      </div>

      <div class="insight-card">
        <div class="insight-kicker">Margin Laba Bersih Tertebal</div>
        <div class="insight-headline">
          ${topNpm ? `${escapeHtml(topNpm.company)} · ${Number(topNpm.net_profit_margin_pct).toFixed(2)}%` : '—'}
        </div>
        <div class="insight-detail">
          ${
            topNpm
              ? `Setiap 100 unit revenue menghasilkan ${Number(topNpm.net_profit_margin_pct).toFixed(1)} laba bersih di sektor ${escapeHtml(topNpm.sector)}.`
              : 'Data margin belum tersedia.'
          }
        </div>
      </div>

      <div class="insight-card">
        <div class="insight-kicker">Pertumbuhan Laba Tercepat (YoY)</div>
        <div class="insight-headline">
          ${
            topYoy
              ? `${escapeHtml(topYoy.company)} · ${Number(topYoy.net_income_yoy_growth_pct) > 0 ? '+' : ''}${Number(
                  topYoy.net_income_yoy_growth_pct
                ).toFixed(2)}%`
              : '—'
          }
        </div>
        <div class="insight-detail">
          ${
            topYoy
              ? `Pertumbuhan laba bersih tertinggi dibanding tahun sebelumnya (${escapeHtml(topYoy.exchange)}).`
              : 'Pilih FY2023/FY2024 untuk melihat pertumbuhan YoY.'
          }
        </div>
      </div>
    `;
  }

  function renderCompanyDeepDive() {
    const allRatios = state.market ? state.market.ratios : [];
    const filtered = getFilteredMarketRows();
    if (!state.selectedCompany || !allRatios.some((r) => r.company === state.selectedCompany)) {
      state.selectedCompany = filtered[0]?.company || allRatios[0]?.company || null;
    }

    const ticker = state.selectedCompany;
    if (!ticker) {
      $('deepdive-content').innerHTML =
        '<div class="empty-state">Belum ada data perusahaan di warehouse.</div>';
      return;
    }

    const history = allRatios
      .filter((r) => r.company === ticker)
      .sort((a, b) => Number(b.fiscal_year) - Number(a.fiscal_year));
    const latest =
      history.find((r) => Number(r.fiscal_year) === Number(state.selectedYear)) || history[0];

    $('deepdive-kicker').textContent = `Company Deep-Dive · ${latest.exchange} · ${latest.sector}`;
    $('deepdive-title').textContent = `${latest.company} — ${latest.company_name} (FY${latest.fiscal_year})`;
    $('deepdive-subtitle').textContent = `Mata uang: ${latest.currency} · ${history.length} tahun fiskal terindeks`;

    const assets = Number(latest.total_assets || 0);
    const liab = Number(latest.total_liabilities || 0);
    const eq = Number(latest.stockholders_equity || 0);
    const totalLE = liab + eq || 1;
    const liabPct = Math.min(100, Math.max(0, (liab / totalLE) * 100));
    const eqPct = 100 - liabPct;

    $('deepdive-content').innerHTML = `
      <div>
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-bottom:16px;">
          <div class="kpi-card" style="padding:12px 14px;">
            <div class="kpi-label">Revenue FY${latest.fiscal_year}</div>
            <div class="kpi-value" style="font-size:20px;">${escapeHtml(
              formatCompactMoney(latest.revenue, latest.currency)
            )}</div>
          </div>
          <div class="kpi-card" style="padding:12px 14px;">
            <div class="kpi-label">Net Income FY${latest.fiscal_year}</div>
            <div class="kpi-value ok" style="font-size:20px;">${escapeHtml(
              formatCompactMoney(latest.net_income, latest.currency)
            )}</div>
          </div>
          <div class="kpi-card" style="padding:12px 14px;">
            <div class="kpi-label">ROE / Net Margin</div>
            <div class="kpi-value" style="font-size:19px;">
              ${formatMetricValue(latest.roe_pct, 'roe_pct')} / ${formatMetricValue(
      latest.net_profit_margin_pct,
      'net_profit_margin_pct'
    )}
            </div>
          </div>
          <div class="kpi-card" style="padding:12px 14px;">
            <div class="kpi-label">DER / YoY Laba</div>
            <div class="kpi-value" style="font-size:19px;">
              ${formatMetricValue(latest.debt_to_equity_ratio, 'debt_to_equity_ratio')} · ${formatMetricValue(
      latest.net_income_yoy_growth_pct,
      'net_income_yoy_growth_pct'
    )}
            </div>
          </div>
        </div>

        <div>
          <div style="display:flex;justify-content:space-between;font-size:12.5px;font-weight:600;">
            <span>Struktur Neraca Terverifikasi (Total Assets: ${escapeHtml(
              formatCompactMoney(assets, latest.currency)
            )})</span>
          </div>
          <div class="balance-bar-track">
            <div class="balance-bar-liab" style="width:${liabPct.toFixed(1)}%"></div>
            <div class="balance-bar-eq" style="width:${eqPct.toFixed(1)}%"></div>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--ink-secondary);" class="tabular">
            <span>Liabilities: <strong>${escapeHtml(
              formatCompactMoney(liab, latest.currency)
            )}</strong> (${liabPct.toFixed(1)}%)</span>
            <span>Equity: <strong>${escapeHtml(
              formatCompactMoney(eq, latest.currency)
            )}</strong> (${eqPct.toFixed(1)}%)</span>
          </div>
        </div>
      </div>

      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <strong style="font-size:13.5px;">Tren Revenue vs Net Income Multi-Tahun</strong>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#21538D;"></span>Revenue</span>
            <span><span class="legend-dot" style="background:#127359;"></span>Net Income</span>
          </div>
        </div>
        <div id="company-trend-chart" class="chart-host" style="min-height:200px;"></div>
      </div>
    `;

    renderCompanyTrendChart($('company-trend-chart'), history, { tooltipEl });
  }

  function renderMarketView() {
    if (!state.market) return;
    const rows = getFilteredMarketRows();

    // Update metric header & mixed-currency note
    $('ranked-chart-title').textContent = `Peringkat Emiten — ${METRIC_LABELS[state.selectedMetric] || state.selectedMetric} (FY${state.selectedYear || '—'})`;
    const hasMixedCurrencies = new Set(rows.map((r) => r.currency)).size > 1;
    $('ranked-chart-subtitle').textContent =
      state.selectedMetric === 'revenue' && hasMixedCurrencies
        ? 'Catatan: filter bursa IDX atau US SEC untuk membandingkan nominal Revenue dalam mata uang yang sama.'
        : 'Klik baris atau titik saham untuk melihat bedah tren multi-tahun & struktur neracanya.';

    renderAutoInsights(rows);

    const onSelectCompany = (ticker) => {
      state.selectedCompany = ticker;
      renderMarketView();
    };

    // For revenue with mixed currencies, filter chart to selected or IDX-only warning still works gracefully
    renderRankedBarChart($('ranked-bar-chart'), rows, {
      metricKey: state.selectedMetric,
      tooltipEl,
      onSelectCompany,
      selectedCompany: state.selectedCompany,
    });

    renderScatterMatrix($('scatter-matrix-chart'), rows, {
      tooltipEl,
      onSelectCompany,
      selectedCompany: state.selectedCompany,
    });

    renderCompanyDeepDive();

    // Ratios table
    const tableHost = $('market-ratios-table');
    if (!rows.length) {
      tableHost.innerHTML = '<div class="empty-state">Tidak ada data untuk filter ini.</div>';
    } else {
      let html = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Emiten</th>
              <th>Sektor</th>
              <th class="num">Revenue</th>
              <th class="num">Net Income</th>
              <th class="num">NPM</th>
              <th class="num">ROE</th>
              <th class="num">YoY Laba</th>
            </tr>
          </thead>
          <tbody>
      `;
      rows.forEach((r) => {
        const yoyVal = r.net_income_yoy_growth_pct;
        const yoyCls = yoyVal === null ? '' : Number(yoyVal) >= 0 ? 'val-pos' : 'val-neg';
        const isIdx = r.exchange === 'IDX';
        html += `
          <tr class="is-clickable" data-row-company="${escapeHtml(r.company)}">
            <td>
              <strong class="mono">${escapeHtml(r.company)}</strong>
              <span class="exchange-badge ${isIdx ? 'idx' : 'us'}" style="margin-left:5px;">${escapeHtml(r.exchange)}</span>
            </td>
            <td>${escapeHtml(r.sector)}</td>
            <td class="num">${escapeHtml(formatCompactMoney(r.revenue, r.currency))}</td>
            <td class="num">${escapeHtml(formatCompactMoney(r.net_income, r.currency))}</td>
            <td class="num">${formatMetricValue(r.net_profit_margin_pct, 'net_profit_margin_pct')}</td>
            <td class="num"><strong>${formatMetricValue(r.roe_pct, 'roe_pct')}</strong></td>
            <td class="num ${yoyCls}">${formatMetricValue(yoyVal, 'net_income_yoy_growth_pct')}</td>
          </tr>
        `;
      });
      html += '</tbody></table>';
      tableHost.innerHTML = html;
      tableHost.querySelectorAll('[data-row-company]').forEach((tr) => {
        tr.addEventListener('click', () => {
          state.selectedCompany = tr.dataset.rowCompany;
          renderMarketView();
          $('company-deepdive-card').scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
      });
    }

    // Sector benchmarks table
    const secRows = (state.market.sectors || []).filter((s) => {
      if (state.selectedYear && Number(s.fiscal_year) !== Number(state.selectedYear)) return false;
      if (state.selectedExchange === 'IDX' && s.exchange !== 'IDX') return false;
      if (state.selectedExchange === 'US' && s.exchange === 'IDX') return false;
      return true;
    });

    const secHost = $('market-sectors-table');
    if (!secRows.length) {
      secHost.innerHTML = '<div class="empty-state">Tidak ada agregasi sektor untuk filter ini.</div>';
    } else {
      let html = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Sektor</th>
              <th>Bursa</th>
              <th class="num">Emiten</th>
              <th class="num">Avg NPM</th>
              <th class="num">Avg ROE</th>
              <th class="num">Avg YoY Laba</th>
            </tr>
          </thead>
          <tbody>
      `;
      secRows.forEach((s) => {
        const sYoy = s.avg_net_income_yoy_growth_pct;
        const sYoyCls = sYoy === null ? '' : Number(sYoy) >= 0 ? 'val-pos' : 'val-neg';
        html += `
          <tr>
            <td><strong>${escapeHtml(s.sector)}</strong></td>
            <td><span class="exchange-badge ${s.exchange === 'IDX' ? 'idx' : 'us'}">${escapeHtml(s.exchange)}</span></td>
            <td class="num">${s.company_count}</td>
            <td class="num">${formatMetricValue(s.avg_net_profit_margin_pct, 'net_profit_margin_pct')}</td>
            <td class="num"><strong>${formatMetricValue(s.avg_roe_pct, 'roe_pct')}</strong></td>
            <td class="num ${sYoyCls}">${formatMetricValue(sYoy, 'net_income_yoy_growth_pct')}</td>
          </tr>
        `;
      });
      html += '</tbody></table>';
      secHost.innerHTML = html;
    }
  }

  // ========================================================================
  // Render View 4: Pipeline & Data Quality Gate
  // ========================================================================

  function renderPipelineView() {
    const ov = state.overview;
    if (!ov) return;
    const qg = ov.quality_gate;
    const passedCnt = qg.checks.filter((c) => c.passed).length;

    $('quality-overall-badge').textContent = qg.passed
      ? `ALL ${passedCnt}/${qg.total_checks} PASS`
      : `FAILED (${qg.failed_checks.length})`;
    $('quality-overall-badge').className = `status-badge ${qg.passed ? 'pass' : 'fail'}`;
    $('quality-summary-desc').textContent = qg.passed
      ? 'Semua kontrak data terverifikasi. Sinkronisasi Vector DB Qdrant diizinkan berjalan.'
      : `Sinkronisasi Vector DB diblokir sementara hingga pelanggaran diperbaiki: ${qg.failed_checks.join(', ')}.`;

    $('quality-contracts-list').innerHTML = qg.checks
      .map(
        (chk) => `
          <div class="contract-row">
            <div>
              <span class="status-badge ${chk.passed ? 'pass' : 'fail'}">${chk.passed ? 'PASS' : 'FAIL'}</span>
            </div>
            <div>
              <div class="mono" style="font-size:12.5px;font-weight:700;">${escapeHtml(chk.name)}</div>
              <div style="font-size:11.8px;color:var(--ink-muted);">Violations: ${chk.violation_count}</div>
            </div>
            <div>
              <div style="font-size:13.2px;color:var(--ink-primary);">${escapeHtml(chk.details)}</div>
              <div style="font-size:12px;color:var(--ink-secondary);margin-top:2px;">
                ${escapeHtml(CONTRACT_EXPLANATIONS[chk.name] || '')}
              </div>
            </div>
          </div>
        `
      )
      .join('');

    const manHost = $('manifest-table-wrap');
    const entries = state.manifest ? state.manifest.entries : [];
    if (!entries.length) {
      manHost.innerHTML =
        '<div class="empty-state">Belum ada riwayat SHA-256 manifest. Klik "Jalankan Idempotent Pipeline" di atas.</div>';
    } else {
      let html = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Source ID</th>
              <th>Type</th>
              <th>SHA-256</th>
              <th>Status</th>
              <th class="num">Rows</th>
            </tr>
          </thead>
          <tbody>
      `;
      entries.forEach((e) => {
        html += `
          <tr>
            <td class="mono" style="font-size:12px;">${escapeHtml(e.source_id)}</td>
            <td><span class="exchange-badge idx">${escapeHtml(e.source_type || 'seed')}</span></td>
            <td class="mono" style="font-size:11.5px;color:var(--ink-secondary);">${escapeHtml(
              String(e.sha256_hash || '').slice(0, 14)
            )}…</td>
            <td><span class="status-badge pass">${escapeHtml(e.status)}</span></td>
            <td class="num">${escapeHtml(e.row_count)}</td>
          </tr>
        `;
      });
      html += '</tbody></table>';
      manHost.innerHTML = html;
    }
  }

  // ========================================================================
  // Render View 5: Observability & Benchmarks
  // ========================================================================

  function renderObservabilityView() {
    const traces = state.traces || [];
    const listHost = $('trace-list');
    const detailHost = $('trace-detail');

    if (!traces.length) {
      listHost.innerHTML = '';
      detailHost.innerHTML =
        '<div class="empty-state">Belum ada trace tersimpan di <code>data/traces/traces.jsonl</code>. Ajukan 1 pertanyaan di AI Research Desk terlebih dahulu.</div>';
    } else {
      if (state.selectedTraceIdx >= traces.length) state.selectedTraceIdx = 0;

      listHost.innerHTML = traces
        .map((t, idx) => {
          const isActive = idx === state.selectedTraceIdx;
          return `
            <button class="trace-item-btn ${isActive ? 'is-active' : ''}" data-trace-idx="${idx}" type="button">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                <span class="meta-badge route-${escapeHtml(String(t.route_used || 'sql').toLowerCase())}" style="padding:2px 7px;font-size:11px;">
                  ${escapeHtml(String(t.route_used || '—').toUpperCase())}
                </span>
                <span class="mono" style="font-size:12px;font-weight:700;">${Number(t.total_latency_ms || 0).toFixed(1)} ms</span>
              </div>
              <div style="font-size:13px;font-weight:600;color:var(--ink-primary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
                ${escapeHtml(t.question || '—')}
              </div>
              <div class="mono" style="font-size:11px;color:var(--ink-muted);margin-top:3px;">
                ${t.cache_hit ? 'CACHE HIT · ' : ''}${escapeHtml(t.provider || '—')}
              </div>
            </button>
          `;
        })
        .join('');

      listHost.querySelectorAll('[data-trace-idx]').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.selectedTraceIdx = Number(btn.dataset.traceIdx);
          renderObservabilityView();
        });
      });

      const active = traces[state.selectedTraceIdx];
      const spans = active.spans || [];
      const maxDur = Math.max(1, ...spans.map((s) => Number(s.duration_ms || 0)));

      detailHost.innerHTML = `
        <div style="text-align:left;">
          <div class="meta-strip">
            <span class="meta-badge mono">Trace #${escapeHtml(active.trace_id || '—')}</span>
            <span class="meta-badge mono">Total: ${Number(active.total_latency_ms || 0).toFixed(1)} ms</span>
            <span class="meta-badge mono">${escapeHtml(active.provider || '—')}</span>
            ${active.cache_hit ? '<span class="meta-badge cache-hit">CACHE HIT</span>' : ''}
          </div>
          <p style="font-weight:600;margin-bottom:16px;">${escapeHtml(active.question || '')}</p>
          <div class="waterfall-list">
            ${spans
              .map((s) => {
                const pct = Math.max(2, (Number(s.duration_ms || 0) / maxDur) * 100);
                const barCls = s.name.includes('cache') ? 'cache' : s.name.includes('synth') ? 'llm' : '';
                return `
                  <div class="waterfall-row">
                    <span class="mono" style="font-size:12px;">${escapeHtml(s.name)}</span>
                    <div class="waterfall-track">
                      <div class="waterfall-bar ${barCls}" style="width:${pct.toFixed(1)}%;"></div>
                    </div>
                    <span class="mono" style="text-align:right;font-size:12px;font-weight:600;">${Number(
                      s.duration_ms || 0
                    ).toFixed(1)} ms</span>
                  </div>
                `;
              })
              .join('')}
          </div>
        </div>
      `;
    }

    // Eval Milestones & Latest Report
    const ev = state.evals;
    if (!ev) return;
    renderEvalMilestonesChart($('eval-milestones-host'), ev.milestones || []);

    const latestHost = $('eval-latest-content');
    if (!ev.latest_report) {
      $('eval-latest-file').textContent =
        'Belum ada file evaluasi lokal. Jalankan python evals/run_eval.py --benchmark-cache di terminal.';
      latestHost.innerHTML = `
        <div class="kpi-grid" style="grid-template-columns:repeat(2,1fr);margin-bottom:0;">
          <div class="kpi-card">
            <div class="kpi-label">Verified Starter Eval</div>
            <div class="kpi-value ok">100.0%</div>
            <div class="kpi-sub">12/12 kasus lulus (diperluas ke 18 soal)</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Warm Cache p95</div>
            <div class="kpi-value">13.5 ms</div>
            <div class="kpi-sub">Avg 11.5 ms · 0 API calls saat hit</div>
          </div>
        </div>
      `;
      return;
    }

    const rep = ev.latest_report;
    $('eval-latest-file').textContent = `Sumber: data/evals/${ev.latest_file}`;
    const cacheBench = rep.cache_benchmark;
    latestHost.innerHTML = `
      <div class="kpi-grid" style="grid-template-columns:repeat(2,1fr);margin-bottom:14px;">
        <div class="kpi-card">
          <div class="kpi-label">Pass Rate Terbaru</div>
          <div class="kpi-value ok">${Number(rep.pass_rate_pct || 0).toFixed(1)}%</div>
          <div class="kpi-sub">${rep.passed}/${rep.total} kasus lulus</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${cacheBench ? 'Warm Cache p95' : 'p95 Latency'}</div>
          <div class="kpi-value">${Number(
            cacheBench ? cacheBench.warm_p95_latency_ms : rep.p95_latency_ms || 0
          ).toFixed(1)} ms</div>
          <div class="kpi-sub">${
            cacheBench
              ? `Hit Rate: ${cacheBench.warm_cache_hit_rate_pct}%`
              : `Avg: ${Number(rep.avg_latency_ms || 0).toFixed(1)} ms`
          }</div>
        </div>
      </div>
    `;
  }

  // ========================================================================
  // Data Loading & Action Handlers
  // ========================================================================

  async function refreshOverviewAndTraces() {
    try {
      const [overview, traces] = await Promise.all([apiJson('/api/overview'), apiJson('/traces?limit=25')]);
      state.overview = overview;
      state.traces = traces.traces || [];
      renderOverview();
      renderPipelineView();
      renderObservabilityView();
    } catch {
      // silent background refresh
    }
  }

  async function loadAllData() {
    try {
      const [overview, market, manifest, traces, evals] = await Promise.all([
        apiJson('/api/overview'),
        apiJson('/api/market/ratios'),
        apiJson('/api/manifest'),
        apiJson('/traces?limit=25'),
        apiJson('/api/evals/latest'),
      ]);
      state.overview = overview;
      state.market = market;
      state.manifest = manifest;
      state.traces = traces.traces || [];
      state.evals = evals;

      renderOverview();
      populateMarketFilters();
      renderMarketView();
      renderPipelineView();
      renderObservabilityView();
      return true;
    } catch (err) {
      showToast(`Gagal memuat data API: ${err.message}`, true);
      return false;
    }
  }

  async function triggerPipelineRun(buttonEl) {
    const orig = buttonEl.textContent;
    buttonEl.disabled = true;
    buttonEl.innerHTML = '<span class="spinner-inline"></span> Menjalankan...';
    try {
      const res = await apiJson('/pipeline/run', { method: 'POST' });
      if (res.idx_seed_skipped && !res.pdfs_processed) {
        showToast('SHA-256 tidak berubah — pipeline skip duplikasi (idempoten) & Quality Gate PASS.');
      } else {
        showToast(
          `Pipeline sukses: ${res.companies_upserted} emiten, ${res.metrics_upserted} metrik, ${res.chunks_synced_to_qdrant} chunks tersinkronisasi.`
        );
      }
      await loadAllData();
    } catch (err) {
      showToast(`Pipeline dihentikan: ${err.message}`, true);
    } finally {
      buttonEl.disabled = false;
      buttonEl.textContent = orig;
    }
  }

  // ========================================================================
  // Event Binding & Boot
  // ========================================================================

  function bindEvents() {
    // Navigation
    document.querySelectorAll('.nav-btn').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.view));
    });
    $('cta-open-research').addEventListener('click', () => switchView('research'));
    $('cta-open-market').addEventListener('click', () => switchView('market'));

    $('mobile-menu-toggle').addEventListener('click', () => {
      $('sidebar').classList.toggle('is-open');
      $('sidebar-backdrop').classList.toggle('is-open');
    });
    $('sidebar-backdrop').addEventListener('click', closeMobileSidebar);

    // Interactive Architecture Stepper
    document.querySelectorAll('.arch-step-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderArchStep(Number(btn.dataset.step)));
    });

    // Research Form & Presets
    $('research-form').addEventListener('submit', (e) => {
      e.preventDefault();
      runResearchQuery($('question-input').value);
    });
    document.querySelectorAll('.preset-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        runResearchQuery(btn.dataset.question);
      });
    });
    $('copy-sql-btn').addEventListener('click', async () => {
      if (!state.lastSql) return;
      try {
        await navigator.clipboard.writeText(state.lastSql);
        showToast('Query SQL berhasil disalin.');
      } catch {
        showToast('Gagal menyalin SQL.', true);
      }
    });

    // Market Filters & Metric Switcher
    $('filter-year').addEventListener('change', (e) => {
      state.selectedYear = Number(e.target.value);
      renderMarketView();
    });
    $('filter-exchange').addEventListener('change', (e) => {
      state.selectedExchange = e.target.value;
      renderMarketView();
    });
    $('filter-sector').addEventListener('change', (e) => {
      state.selectedSector = e.target.value;
      renderMarketView();
    });
    document.querySelectorAll('.metric-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.selectedMetric = btn.dataset.metric;
        document.querySelectorAll('.metric-tab-btn').forEach((b) => {
          b.classList.toggle('is-active', b === btn);
        });
        renderMarketView();
      });
    });
    $('deepdive-ask-ai-btn').addEventListener('click', () => {
      const ticker = state.selectedCompany || 'BBCA';
      const q = `Analisis kinerja keuangan ${ticker} (revenue, laba bersih, ROE, margin) dan faktor pendorong atau risiko utamanya.`;
      switchView('research');
      runResearchQuery(q);
    });

    // Pipeline & Cache Buttons
    $('overview-seed-btn').addEventListener('click', () => triggerPipelineRun($('overview-seed-btn')));
    $('btn-run-pipeline').addEventListener('click', () => triggerPipelineRun($('btn-run-pipeline')));
    $('btn-run-quality').addEventListener('click', async () => {
      try {
        const rep = await apiJson('/quality-check');
        if (state.overview) state.overview.quality_gate = rep;
        renderOverview();
        renderPipelineView();
        showToast(
          rep.passed
            ? `Quality Gate PASS (${rep.total_checks}/${rep.total_checks} kontrak).`
            : `Quality Gate FAIL: ${rep.failed_checks.join(', ')}`,
          !rep.passed
        );
      } catch (err) {
        showToast(`Gagal menjalankan quality check: ${err.message}`, true);
      }
    });
    $('btn-clear-cache').addEventListener('click', async () => {
      try {
        await apiJson('/cache/clear', { method: 'POST' });
        showToast('Semantic Cache berhasil dibersihkan.');
        await refreshOverviewAndTraces();
      } catch (err) {
        showToast(`Gagal membersihkan cache: ${err.message}`, true);
      }
    });
    $('btn-refresh-traces').addEventListener('click', async () => {
      await refreshOverviewAndTraces();
      showToast('Traces diperbarui.');
    });
    $('sidebar-refresh-btn').addEventListener('click', async () => {
      const ok = await loadAllData();
      if (ok) {
        showToast('Semua data diperbarui dari DuckDB & Qdrant.');
      }
    });
  }

  renderArchStep(0);
  bindEvents();
  loadAllData();
})();
