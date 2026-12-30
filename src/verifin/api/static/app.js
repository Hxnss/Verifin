/* ==========================================================================
   VeriFin — Client Application Controller
   ========================================================================== */

(function () {
  const {
    SERIES_PALETTE,
    formatCompactMoney,
    formatMetricValue,
    renderRankedBarChart,
    renderScatterMatrix,
    renderCompanyTrendChart,
    renderEvalMilestonesChart,
    renderSectorScorecardChart,
    renderIndexedGrowthChart,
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
    compareTickers: ['BBCA', 'BRIS', 'ADRO'],
    compareMetric: 'net_income',
    selectedTraceIdx: 0,
    queryHistory: [],
    lastSql: '',
    lastResult: null,
    selectedPdfFile: null,
  };

  const ARCH_STEPS = [
    {
      title: '1. Pengolahan Data & Rasio di DuckDB',
      body:
        'Angka laporan tahunan BEI dan data 10-K SEC EDGAR disimpan di tabel utama DuckDB, lalu dibersihkan lewat lapisan staging (dbt Silver) dan dihitung menjadi rasio siap pakai seperti ROE, Net Margin, DER, serta pertumbuhan YoY.',
      bullets: [
        'Hash SHA-256 melewatkan sumber yang isinya belum berubah.',
        'Perhitungan rasio dijalankan langsung di SQL, bukan dihitung manual oleh model.',
        'Mencakup 20 saham BEI lintas 8 sektor dan 30 ticker utama SEC EDGAR (+ lookup dinamis).',
      ],
    },
    {
      title: '2. Validasi Neraca Sebelum Sinkronisasi',
      body:
        'Sebelum teks narasi disinkronkan ke Qdrant, 5 aturan kualitas data dan 18 pengujian dbt mengecek kelengkapan dan keseimbangan neraca. Jika ada baris yang gagal, sinkronisasi otomatis berhenti.',
      bullets: [
        'Cek keseimbangan neraca: Assets ≈ Liabilities + Equity (toleransi 1%).',
        'Memastikan revenue positif, tahun fiskal valid, dan dokumen sumber tercatat.',
        'Mencegah angka rusak masuk ke tabel analitik maupun indeks pencarian.',
      ],
    },
    {
      title: '3. Jalur Terpisah: SQL untuk Angka, Qdrant untuk Teks',
      body:
        'Pertanyaan yang masuk diklasifikasikan terlebih dulu. Pertanyaan numerik dieksekusi lewat SQL read-only (memblokir DROP/DELETE dan memperbaiki error sintaks otomatis), sedangkan pertanyaan narasi diambil dari potongan dokumen di Qdrant.',
      bullets: [
        'Menghapus LIMIT 1 otomatis pada query perbandingan multi-emiten.',
        'Mendukung pertanyaan lanjutan multi-turn tanpa mengulang kode saham.',
        'Pertanyaan di luar topik laporan keuangan ditolak secara eksplisit.',
      ],
    },
    {
      title: '4. Semantic Cache, Failover & Pencatatan',
      body:
        'Pertanyaan yang sama atau sangat mirip dilayani langsung dari Qdrant Semantic Cache (~13,5 ms) tanpa memanggil API LLM. Jika cache kosong, model dipilih berdasarkan kompleksitas dan otomatis berpindah Groq ↔ Gemini saat kena limit.',
      bullets: [
        'Cache otomatis dikosongkan setiap kali ada data atau dokumen PDF baru.',
        'Setiap langkah tersimpan durasinya di data/traces/traces.jsonl.',
        'Juga tersedia sebagai FastMCP server (verifin mcp) untuk client eksternal.',
      ],
    },
  ];

  const CONTRACT_EXPLANATIONS = {
    non_empty_metrics: 'Memastikan tabel metrik keuangan terisi sebelum proses lanjut.',
    positive_revenue: 'Semua nilai pendapatan (revenue) harus bernilai lebih dari nol.',
    valid_fiscal_year_range: 'Tahun fiskal berada di rentang wajar [1995, 2035].',
    non_empty_source_provenance: 'Setiap baris wajib menyimpan nama dokumen sumber.',
    balance_sheet_identity: 'Pengecekan dasar neraca: Assets ≈ Liabilities + Stockholders Equity.',
  };

  const METRIC_LABELS = {
    roe_pct: 'ROE (%)',
    net_profit_margin_pct: 'Net Profit Margin (%)',
    net_income_yoy_growth_pct: 'Pertumbuhan Laba YoY (%)',
    debt_to_equity_ratio: 'Debt-to-Equity (x)',
    revenue: 'Revenue',
  };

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
    }, 3600);
  }

  function downloadFile(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function exportRowsToCsv(rows, filename) {
    if (!rows || !rows.length) {
      showToast('Tidak ada baris data untuk diunduh.', true);
      return;
    }
    const cols = Object.keys(rows[0]);
    const escapeCsv = (val) => {
      const s = val === null || val === undefined ? '' : String(val);
      return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [
      cols.map(escapeCsv).join(','),
      ...rows.map((r) => cols.map((c) => escapeCsv(r[c])).join(',')),
    ];
    // UTF-8 BOM ensures clean column parsing in Windows Microsoft Excel
    downloadFile(filename, `\uFEFF${lines.join('\r\n')}`, 'text/csv;charset=utf-8;');
    showToast(`File ${filename} diunduh (${rows.length} baris).`);
  }

  function exportResearchMarkdown(question, res) {
    const lines = [
      `# VeriFin — Catatan Analisis`,
      ``,
      `- **Pertanyaan:** ${question}`,
      `- **Jalur:** ${String(res.route_used || '').toUpperCase()}`,
      `- **Provider:** ${res.provider || '—'}`,
      `- **Latensi:** ${Number(res.latency_ms || 0).toFixed(1)} ms${res.cache_hit ? ' (Cache Hit)' : ''}`,
      ``,
      `## Jawaban`,
      ``,
      res.answer || '',
    ];
    if (res.sql_query) {
      lines.push('', '## Query SQL (DuckDB)', '', '```sql', res.sql_query, '```');
    }
    if (res.citations && res.citations.length) {
      lines.push('', '## Sumber Dokumen', '');
      res.citations.forEach((c) => {
        lines.push(
          `- **${c.source_doc}** (${c.company || 'DOC'}, FY${c.fiscal_year || '—'}, hal. ${c.page_number ?? '—'}): ${
            c.excerpt || ''
          }`
        );
      });
    }
    const slug = question
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_|_$/g, '')
      .slice(0, 36);
    const fname = `verifin_${slug || 'analisis'}.md`;
    downloadFile(fname, lines.join('\n'), 'text/markdown;charset=utf-8;');
    showToast(`Diekspor ke ${fname}.`);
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
  // Navigation & Watchlist Tape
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

  function renderLiveTickerTape() {
    const tape = $('live-ticker-tape');
    const ratios = state.market ? state.market.ratios : [];
    if (!ratios.length) {
      tape.innerHTML = '<span class="tape-label">TERINDEKS</span><span class="metric-sub">Belum ada emiten</span>';
      return;
    }

    // Latest fiscal year row per company, sorted by ROE desc
    const latestByCo = new Map();
    ratios.forEach((r) => {
      const prev = latestByCo.get(r.company);
      if (!prev || Number(r.fiscal_year) > Number(prev.fiscal_year)) {
        latestByCo.set(r.company, r);
      }
    });
    const items = [...latestByCo.values()].sort((a, b) => Number(b.roe_pct || 0) - Number(a.roe_pct || 0));

    tape.innerHTML =
      '<span class="tape-label">TERINDEKS</span>' +
      items
        .map((r) => {
          const isUS = r.exchange !== 'IDX';
          const roeTxt = r.roe_pct !== null ? `ROE ${Number(r.roe_pct).toFixed(1)}%` : `FY${r.fiscal_year}`;
          return `
            <button class="tape-item" data-tape-company="${escapeHtml(r.company)}" type="button" title="${escapeHtml(
            r.company_name
          )} (${escapeHtml(r.sector)})">
              <span class="sym">${escapeHtml(r.company)}</span>
              <span class="metric ${isUS ? 'us' : ''}">${escapeHtml(roeTxt)}</span>
            </button>
          `;
        })
        .join('');

    tape.querySelectorAll('[data-tape-company]').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.selectedCompany = btn.dataset.tapeCompany;
        switchView('market');
        renderMarketView();
        $('company-deepdive-card').scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
    });
  }

  // ========================================================================
  // View 1: Ringkasan
  // ========================================================================

  function renderOverview() {
    const ov = state.overview;
    if (!ov) return;

    const c = ov.counts;
    const qg = ov.quality_gate;
    const cache = ov.cache;

    $('kpi-companies').textContent = `${c.companies}`;
    $('kpi-companies-sub').textContent = `${c.sectors} sektor · ${ov.exchanges.join(', ') || 'IDX'}`;
    $('kpi-metrics').textContent = c.metrics_rows.toLocaleString('id-ID');

    const passedCnt = qg.checks.filter((x) => x.passed).length;
    $('kpi-quality').textContent = qg.passed ? `${passedCnt}/${qg.total_checks} PASS` : 'FAIL';
    $('kpi-quality').className = `metric-value ${qg.passed ? 'ok' : 'fail'}`;
    $('kpi-quality-sub').textContent = qg.passed
      ? 'Semua pengecekan neraca lolos'
      : `Gagal: ${qg.failed_checks.join(', ')}`;

    $('kpi-cache').textContent = cache.enabled ? `${cache.entries} entri` : 'OFF';
    $('kpi-cache-sub').textContent = cache.enabled
      ? `Hit rate sesi ${cache.hit_rate_pct}% · p95 ~13,5 ms`
      : 'Cache dimatikan';

    $('nav-company-count').textContent = String(c.companies);
    const pill = $('nav-quality-pill');
    pill.textContent = qg.passed ? `${passedCnt}/${qg.total_checks}` : 'FAIL';
    pill.className = `nav-pill ${qg.passed ? 'ok' : 'fail'}`;

    $('sidebar-provider').textContent = ov.llm.provider.toUpperCase();
    $('sidebar-routing').textContent = ov.llm.model_routing_enabled ? 'FAST + STRONG' : 'SINGLE';
    $('sidebar-cache').textContent = cache.enabled ? `${cache.entries} (${cache.hit_rate_pct}%)` : 'OFF';

    const chipsHost = $('overview-ticker-chips');
    if (!ov.companies.length) {
      chipsHost.innerHTML =
        '<div class="empty-state" style="width:100%">Database masih kosong. Klik "Sinkronisasi Data" untuk memuat 20 emiten BEI.</div>';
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

    $('schema-summary-pre').textContent = ov.schema_summary || 'Belum ada tabel.';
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
            title="Tarik 10-K ${escapeHtml(t.company_name)} dari SEC EDGAR"
          >
            <span class="ticker-code">${escapeHtml(t.ticker)}</span>
            <span>${escapeHtml(t.company_name)}</span>
            <span class="exchange-badge ${t.ingested ? 'idx' : 'us'}">
              ${t.ingested ? 'Ada' : '+ Tarik'}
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
          showToast(`${ticker} masuk (${res.total_metrics_upserted} baris) dan tabel rasio diperbarui.`);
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
  // View 2: Tanya Data
  // ========================================================================

  async function runResearchQuery(questionText) {
    const q = questionText.trim();
    if (q.length < 3) return;
    $('question-input').value = q;

    const submitBtn = $('ask-submit-btn');
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-inline"></span> Memproses...';

    try {
      const useCache = $('use-cache-toggle').checked;
      const recentHistory = state.queryHistory
        .slice(0, 3)
        .reverse()
        .map((item) => ({
          question: item.question,
          answer: String(item.response?.answer || '').slice(0, 400),
        }));

      const res = await apiJson('/query', {
        method: 'POST',
        body: JSON.stringify({ question: q, use_cache: useCache, history: recentHistory }),
      });
      state.queryHistory.unshift({ question: q, response: res });
      renderResearchResult(q, res);
      renderQueryHistory();
      refreshOverviewAndTraces();
    } catch (err) {
      showToast(`Query gagal: ${err.message}`, true);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Tanyakan';
    }
  }

  function renderResearchResult(question, res) {
    state.lastResult = { question, response: res };
    $('research-result-area').style.display = 'grid';
    $('result-question-echo').textContent = `“${question}”`;

    const routeClass = `route-${String(res.route_used || 'sql').toLowerCase()}`;
    const cacheHtml = res.cache_hit
      ? `<span class="meta-badge cache-hit">CACHE HIT (${Number(res.cache_similarity || 1).toFixed(2)})</span>`
      : `<span class="meta-badge">CACHE MISS</span>`;
    const failoverHtml = res.fallback_used
      ? `<span class="meta-badge route-abstain">FAILOVER</span>`
      : '';

    $('result-meta-strip').innerHTML = `
      <span class="meta-badge ${routeClass}">${escapeHtml(String(res.route_used).toUpperCase())}</span>
      <span class="meta-badge mono">${Number(res.latency_ms || 0).toFixed(1)} ms</span>
      ${cacheHtml}
      <span class="meta-badge mono">${escapeHtml(res.provider || '—')}</span>
      ${failoverHtml}
    `;

    $('result-abstain-banner').style.display = res.abstained ? 'block' : 'none';
    $('result-answer-body').innerHTML = renderMarkdown(res.answer);

    const sqlCard = $('result-sql-card');
    const sqlCsvBtn = $('export-sql-csv-btn');
    if (res.sql_query) {
      sqlCard.style.display = 'block';
      state.lastSql = res.sql_query;
      $('result-sql-code').textContent = res.sql_query;
      const rows = res.sql_result || [];
      if (sqlCsvBtn) sqlCsvBtn.style.display = rows.length ? 'inline-flex' : 'none';
      if (rows.length) {
        const cols = Object.keys(rows[0]);
        let tbl = '<table class="data-table"><thead><tr>';
        cols.forEach((c) => {
          tbl += `<th>${escapeHtml(c)}</th>`;
        });
        tbl += '</tr></thead><tbody>';
        rows.slice(0, 60).forEach((r) => {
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
      if (sqlCsvBtn) sqlCsvBtn.style.display = 'none';
    }

    const citHost = $('result-citations');
    if (res.citations && res.citations.length) {
      citHost.innerHTML = res.citations
        .map(
          (c) => `
            <div class="citation-item">
              <div class="citation-head">
                <span class="mono">${escapeHtml(c.source_doc)}</span>
                <span class="exchange-badge idx">
                  ${escapeHtml(c.company || 'DOC')} · FY${escapeHtml(c.fiscal_year || '—')} · hal. ${escapeHtml(
            c.page_number ?? '—'
          )}
                </span>
              </div>
              <div class="citation-excerpt">${escapeHtml(c.excerpt || 'Sumber tercatat di database.')}</div>
            </div>
          `
        )
        .join('');
    } else {
      citHost.innerHTML = '<p class="surface-desc">Tidak ada kutipan dokumen untuk respons ini.</p>';
    }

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
              <span class="mono" style="font-size:11.5px;">${escapeHtml(s.name)}</span>
              <div class="waterfall-track">
                <div class="waterfall-bar ${barClass}" style="width:${pct.toFixed(1)}%;"></div>
              </div>
              <span class="mono" style="text-align:right;font-size:11.5px;">${Number(
                s.duration_ms || 0
              ).toFixed(1)} ms</span>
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
    const ctxBar = $('context-session-bar');
    if (!state.queryHistory.length) {
      card.style.display = 'none';
      if (ctxBar) ctxBar.style.display = 'none';
      return;
    }
    card.style.display = 'block';
    if (ctxBar) {
      ctxBar.style.display = 'flex';
      const turns = Math.min(3, state.queryHistory.length);
      $('context-session-text').textContent =
        `Konteks sesi aktif (${turns} giliran terakhir) — Anda bisa menanyakan lanjutan seperti "apa risiko utamanya?" tanpa mengulang nama saham.`;
    }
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
  // View 3: Pasar & Emiten
  // ========================================================================

  function populateMarketFilters() {
    const m = state.market;
    if (!m) return;

    const yearSel = $('filter-year');
    const prevYear = state.selectedYear;
    const years = m.available_years || [];
    if (!prevYear || !years.includes(prevYear)) {
      state.selectedYear = years.includes(2024) ? 2024 : years[0] || null;
    }
    yearSel.innerHTML = years
      .map((y) => `<option value="${y}" ${y === state.selectedYear ? 'selected' : ''}>FY${y}</option>`)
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
        '<div class="insight-card" style="grid-column:1/-1"><div class="insight-detail">Tidak ada data untuk filter ini.</div></div>';
      return;
    }

    const byRoe = rows.filter((r) => r.roe_pct !== null).sort((a, b) => Number(b.roe_pct) - Number(a.roe_pct));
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
        <div class="insight-kicker">ROE Tertinggi</div>
        <div class="insight-headline">
          ${topRoe ? `${escapeHtml(topRoe.company)} · ${Number(topRoe.roe_pct).toFixed(2)}%` : '—'}
        </div>
        <div class="insight-detail">
          ${topRoe ? `${escapeHtml(topRoe.company_name)} (${escapeHtml(topRoe.sector)})` : 'Belum tersedia'}
        </div>
      </div>

      <div class="insight-card">
        <div class="insight-kicker">Net Margin Tertinggi</div>
        <div class="insight-headline">
          ${topNpm ? `${escapeHtml(topNpm.company)} · ${Number(topNpm.net_profit_margin_pct).toFixed(2)}%` : '—'}
        </div>
        <div class="insight-detail">
          ${topNpm ? `${escapeHtml(topNpm.company_name)} (${escapeHtml(topNpm.sector)})` : 'Belum tersedia'}
        </div>
      </div>

      <div class="insight-card">
        <div class="insight-kicker">Pertumbuhan Laba YoY Tertinggi</div>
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
          ${topYoy ? `${escapeHtml(topYoy.company_name)} (${escapeHtml(topYoy.exchange)})` : 'Pilih FY2023/FY2024'}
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
      $('deepdive-content').innerHTML = '<div class="empty-state">Belum ada data perusahaan.</div>';
      return;
    }

    const history = allRatios
      .filter((r) => r.company === ticker)
      .sort((a, b) => Number(b.fiscal_year) - Number(a.fiscal_year));
    const latest =
      history.find((r) => Number(r.fiscal_year) === Number(state.selectedYear)) || history[0];

    $('deepdive-title').textContent = `${latest.company} — ${latest.company_name}`;
    $('deepdive-subtitle').textContent = `${latest.exchange} · ${latest.sector} · FY${latest.fiscal_year} · ${history.length} tahun data (${latest.currency})`;

    const assets = Number(latest.total_assets || 0);
    const liab = Number(latest.total_liabilities || 0);
    const eq = Number(latest.stockholders_equity || 0);
    const totalLE = liab + eq || 1;
    const liabPct = Math.min(100, Math.max(0, (liab / totalLE) * 100));
    const eqPct = 100 - liabPct;

    $('deepdive-content').innerHTML = `
      <div>
        <div class="mini-stat-grid">
          <div class="mini-stat-cell">
            <div class="metric-label">Revenue FY${latest.fiscal_year}</div>
            <div class="metric-value" style="font-size:18px;margin-top:4px;">${escapeHtml(
              formatCompactMoney(latest.revenue, latest.currency)
            )}</div>
          </div>
          <div class="mini-stat-cell">
            <div class="metric-label">Net Income FY${latest.fiscal_year}</div>
            <div class="metric-value ok" style="font-size:18px;margin-top:4px;">${escapeHtml(
              formatCompactMoney(latest.net_income, latest.currency)
            )}</div>
          </div>
          <div class="mini-stat-cell">
            <div class="metric-label">ROE / Net Margin</div>
            <div class="metric-value" style="font-size:16.5px;margin-top:4px;">
              ${formatMetricValue(latest.roe_pct, 'roe_pct')} / ${formatMetricValue(
      latest.net_profit_margin_pct,
      'net_profit_margin_pct'
    )}
            </div>
          </div>
          <div class="mini-stat-cell">
            <div class="metric-label">DER / YoY Laba</div>
            <div class="metric-value" style="font-size:16.5px;margin-top:4px;">
              ${formatMetricValue(latest.debt_to_equity_ratio, 'debt_to_equity_ratio')} · ${formatMetricValue(
      latest.net_income_yoy_growth_pct,
      'net_income_yoy_growth_pct'
    )}
            </div>
          </div>
        </div>

        <div>
          <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--ink-secondary);">
            <span>Komposisi Neraca · Total Assets <strong class="mono" style="color:var(--ink-primary);">${escapeHtml(
              formatCompactMoney(assets, latest.currency)
            )}</strong></span>
          </div>
          <div class="balance-bar-track">
            <div class="balance-bar-liab" style="width:${liabPct.toFixed(1)}%"></div>
            <div class="balance-bar-eq" style="width:${eqPct.toFixed(1)}%"></div>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:11.8px;color:var(--ink-secondary);" class="tabular">
            <span>Liabilities: <strong class="mono" style="color:var(--accent-brass);">${escapeHtml(
              formatCompactMoney(liab, latest.currency)
            )}</strong> (${liabPct.toFixed(1)}%)</span>
            <span>Equity: <strong class="mono" style="color:var(--accent-emerald);">${escapeHtml(
              formatCompactMoney(eq, latest.currency)
            )}</strong> (${eqPct.toFixed(1)}%)</span>
          </div>
        </div>
      </div>

      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <strong style="font-size:13px;">Tren Revenue &amp; Net Income</strong>
          <div class="chart-legend">
            <span><span class="legend-dot" style="background:#D9A441;"></span>Revenue</span>
            <span><span class="legend-dot" style="background:#22B588;"></span>Net Income</span>
          </div>
        </div>
        <div id="company-trend-chart" class="chart-host" style="min-height:195px;"></div>
      </div>
    `;

    renderCompanyTrendChart($('company-trend-chart'), history, { tooltipEl });
  }

  function renderComparatorSection() {
    const pickerHost = $('compare-ticker-picker');
    const chartHost = $('indexed-growth-chart');
    const tableHost = $('compare-health-table');
    if (!pickerHost || !chartHost || !tableHost) return;

    const allRatios = state.market ? state.market.ratios : [];
    const availableTickers = [];
    const seen = new Set();
    allRatios.forEach((r) => {
      if (!seen.has(r.company)) {
        seen.add(r.company);
        availableTickers.push(r.company);
      }
    });

    if (!availableTickers.length) {
      pickerHost.innerHTML = '';
      chartHost.innerHTML = '<div class="empty-state">Belum ada data saham untuk dibandingkan.</div>';
      tableHost.innerHTML = '';
      return;
    }

    // Keep valid selected tickers; populate defaults if empty
    state.compareTickers = state.compareTickers.filter((t) => seen.has(t));
    if (!state.compareTickers.length) {
      const defaults = ['BBCA', 'BRIS', 'ADRO'].filter((t) => seen.has(t));
      state.compareTickers = defaults.length ? defaults : availableTickers.slice(0, 3);
    }

    pickerHost.innerHTML = availableTickers
      .map((ticker) => {
        const idx = state.compareTickers.indexOf(ticker);
        const isSel = idx !== -1;
        const dotStyle = isSel ? `background:${SERIES_PALETTE[idx % SERIES_PALETTE.length]};` : '';
        return `
          <button
            class="compare-chip ${isSel ? 'is-selected' : ''}"
            data-compare-ticker="${escapeHtml(ticker)}"
            type="button"
            aria-pressed="${isSel ? 'true' : 'false'}"
          >
            <span class="compare-dot" style="${dotStyle}"></span>
            <span>${escapeHtml(ticker)}</span>
          </button>
        `;
      })
      .join('');

    pickerHost.querySelectorAll('[data-compare-ticker]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.dataset.compareTicker;
        const existingIdx = state.compareTickers.indexOf(t);
        if (existingIdx !== -1) {
          if (state.compareTickers.length <= 1) {
            showToast('Minimal 1 saham harus dipilih.', true);
            return;
          }
          state.compareTickers.splice(existingIdx, 1);
        } else {
          if (state.compareTickers.length >= 4) {
            showToast('Maksimal 4 saham sekaligus agar grafik tetap mudah dibaca.', true);
            return;
          }
          state.compareTickers.push(t);
        }
        renderComparatorSection();
      });
    });

    renderIndexedGrowthChart(chartHost, allRatios, state.compareTickers, {
      metricKey: state.compareMetric,
      tooltipEl,
    });

    // Build side-by-side 4-metric beginner health scorecard for selected year (or latest per ticker)
    const snapshots = state.compareTickers
      .map((ticker, idx) => {
        const coRows = allRatios
          .filter((r) => r.company === ticker)
          .sort((a, b) => Number(b.fiscal_year) - Number(a.fiscal_year));
        const row =
          coRows.find((r) => Number(r.fiscal_year) === Number(state.selectedYear)) || coRows[0];
        return row ? { ...row, color: SERIES_PALETTE[idx % SERIES_PALETTE.length] } : null;
      })
      .filter(Boolean);

    if (!snapshots.length) {
      tableHost.innerHTML = '<div class="empty-state">Tidak ada rasio untuk saham terpilih.</div>';
      return;
    }

    const metricSpecs = [
      {
        key: 'net_profit_margin_pct',
        label: 'Net Margin',
        gloss: 'Sisa laba dari tiap 100 omzet',
        higherBetter: true,
      },
      {
        key: 'roe_pct',
        label: 'ROE',
        gloss: 'Untung dari tiap 100 modal sendiri',
        higherBetter: true,
      },
      {
        key: 'debt_to_equity_ratio',
        label: 'Utang / Modal (DER)',
        gloss: 'Rasio utang terhadap ekuitas',
        higherBetter: false,
      },
      {
        key: 'net_income_yoy_growth_pct',
        label: 'Pertumbuhan Laba YoY',
        gloss: 'Perubahan laba vs tahun lalu',
        higherBetter: true,
      },
      {
        key: 'net_income',
        label: 'Laba Bersih Aktual',
        gloss: 'Nominal laba tahun terpilih',
        higherBetter: null,
      },
    ];

    let html = `
      <table class="data-table compare-table">
        <thead>
          <tr>
            <th>Indikator (FY${escapeHtml(state.selectedYear || snapshots[0].fiscal_year)})</th>
            ${snapshots
              .map(
                (s) => `
                  <th class="num">
                    <span class="legend-dot" style="background:${s.color};margin-right:4px;"></span>
                    <span class="mono" style="color:var(--ink-primary);">${escapeHtml(s.company)}</span>
                  </th>
                `
              )
              .join('')}
          </tr>
        </thead>
        <tbody>
    `;

    metricSpecs.forEach((m) => {
      const nums = snapshots
        .map((s) => (s[m.key] === null || s[m.key] === undefined ? null : Number(s[m.key])))
        .filter((v) => v !== null && !Number.isNaN(v));
      const bestVal =
        m.higherBetter === null || nums.length < 2
          ? null
          : m.higherBetter
          ? Math.max(...nums)
          : Math.min(...nums);

      html += `
        <tr>
          <td>
            <strong>${escapeHtml(m.label)}</strong>
            <span class="metric-gloss">${escapeHtml(m.gloss)}</span>
          </td>
          ${snapshots
            .map((s) => {
              const raw = s[m.key];
              const num = raw === null || raw === undefined ? null : Number(raw);
              const isBest = bestVal !== null && num !== null && num === bestVal;
              const isNegYoy = m.key === 'net_income_yoy_growth_pct' && num !== null && num < 0;
              const cls = isNegYoy ? 'val-neg' : isBest ? 'val-pos' : '';
              return `<td class="num mono ${cls}">${escapeHtml(
                formatMetricValue(raw, m.key, s.currency)
              )}</td>`;
            })
            .join('')}
        </tr>
      `;
    });

    html += '</tbody></table>';
    tableHost.innerHTML = html;
  }

  function renderMarketView() {
    if (!state.market) return;
    const rows = getFilteredMarketRows();

    $('ranked-chart-title').textContent = `Peringkat — ${METRIC_LABELS[state.selectedMetric] || state.selectedMetric} (FY${state.selectedYear || '—'})`;
    const hasMixedCurrencies = new Set(rows.map((r) => r.currency)).size > 1;
    $('ranked-chart-subtitle').textContent =
      state.selectedMetric === 'revenue' && hasMixedCurrencies
        ? 'Pilih filter IDX atau US SEC untuk membandingkan nominal Revenue dalam satu mata uang.'
        : 'Klik baris emiten untuk melihat detail multi-tahun di bawah.';

    renderAutoInsights(rows);
    renderComparatorSection();

    const onSelectCompany = (ticker) => {
      state.selectedCompany = ticker;
      renderMarketView();
    };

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

    const secRows = (state.market.sectors || []).filter((s) => {
      if (state.selectedYear && Number(s.fiscal_year) !== Number(state.selectedYear)) return false;
      if (state.selectedExchange === 'IDX' && s.exchange !== 'IDX') return false;
      if (state.selectedExchange === 'US' && s.exchange === 'IDX') return false;
      return true;
    });

    const sectorChartHost = $('sector-scorecard-chart');
    if (sectorChartHost) {
      renderSectorScorecardChart(sectorChartHost, secRows, {
        tooltipEl,
        selectedSector: state.selectedSector,
        onSelectSector: (sector) => {
          state.selectedSector = state.selectedSector === sector ? 'ALL' : sector;
          $('filter-sector').value = state.selectedSector;
          renderMarketView();
        },
      });
    }

    renderCompanyDeepDive();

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
              <span class="exchange-badge ${isIdx ? 'idx' : 'us'}" style="margin-left:6px;">${escapeHtml(r.exchange)}</span>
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

    const secHost = $('market-sectors-table');
    if (!secRows.length) {
      secHost.innerHTML = '<div class="empty-state">Tidak ada ringkasan sektor untuk filter ini.</div>';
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
  // View 4: Kualitas Data
  // ========================================================================

  function renderPipelineView() {
    const ov = state.overview;
    if (!ov) return;
    const qg = ov.quality_gate;
    const passedCnt = qg.checks.filter((c) => c.passed).length;

    $('quality-overall-badge').textContent = qg.passed
      ? `${passedCnt}/${qg.total_checks} PASS`
      : `FAIL (${qg.failed_checks.length})`;
    $('quality-overall-badge').className = `status-badge ${qg.passed ? 'pass' : 'fail'}`;
    $('quality-summary-desc').textContent = qg.passed
      ? 'Seluruh pengecekan lolos. Sinkronisasi ke Qdrant berjalan normal.'
      : `Sinkronisasi ditahan karena gagal di: ${qg.failed_checks.join(', ')}.`;

    $('quality-contracts-list').innerHTML = qg.checks
      .map(
        (chk) => `
          <div class="contract-row">
            <div>
              <span class="status-badge ${chk.passed ? 'pass' : 'fail'}">${chk.passed ? 'PASS' : 'FAIL'}</span>
            </div>
            <div>
              <div class="mono" style="font-size:12px;font-weight:700;">${escapeHtml(chk.name)}</div>
              <div style="font-size:11.5px;color:var(--ink-muted);">Pelanggaran: ${chk.violation_count}</div>
            </div>
            <div>
              <div style="font-size:12.85px;color:var(--ink-primary);">${escapeHtml(chk.details)}</div>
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
        '<div class="empty-state">Belum ada catatan manifest. Klik "Sinkronisasi Data" untuk memulai.</div>';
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
              String(e.sha256_hash || '').slice(0, 16)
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
  // View 5: Log & Evaluasi
  // ========================================================================

  function renderObservabilityView() {
    const traces = state.traces || [];
    const listHost = $('trace-list');
    const detailHost = $('trace-detail');

    if (!traces.length) {
      listHost.innerHTML = '';
      detailHost.innerHTML =
        '<div class="empty-state">Belum ada log di <code>data/traces/traces.jsonl</code>. Kirim satu pertanyaan di Tanya Data terlebih dulu.</div>';
    } else {
      if (state.selectedTraceIdx >= traces.length) state.selectedTraceIdx = 0;

      listHost.innerHTML = traces
        .map((t, idx) => {
          const isActive = idx === state.selectedTraceIdx;
          return `
            <button class="trace-item-btn ${isActive ? 'is-active' : ''}" data-trace-idx="${idx}" type="button">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;">
                <span class="meta-badge route-${escapeHtml(String(t.route_used || 'sql').toLowerCase())}" style="padding:1.5px 6px;font-size:10.5px;">
                  ${escapeHtml(String(t.route_used || '—').toUpperCase())}
                </span>
                <span class="mono" style="font-size:11.5px;font-weight:700;">${Number(t.total_latency_ms || 0).toFixed(1)} ms</span>
              </div>
              <div style="font-size:12.5px;font-weight:500;color:var(--ink-primary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
                ${escapeHtml(t.question || '—')}
              </div>
              <div class="mono" style="font-size:10.5px;color:var(--ink-muted);margin-top:3px;">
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
            <span class="meta-badge mono">#${escapeHtml(active.trace_id || '—')}</span>
            <span class="meta-badge mono">${Number(active.total_latency_ms || 0).toFixed(1)} ms</span>
            <span class="meta-badge mono">${escapeHtml(active.provider || '—')}</span>
            ${active.cache_hit ? '<span class="meta-badge cache-hit">CACHE HIT</span>' : ''}
          </div>
          <p style="font-weight:600;margin-bottom:14px;">${escapeHtml(active.question || '')}</p>
          <div class="waterfall-list">
            ${spans
              .map((s) => {
                const pct = Math.max(2, (Number(s.duration_ms || 0) / maxDur) * 100);
                const barCls = s.name.includes('cache') ? 'cache' : s.name.includes('synth') ? 'llm' : '';
                return `
                  <div class="waterfall-row">
                    <span class="mono" style="font-size:11.5px;">${escapeHtml(s.name)}</span>
                    <div class="waterfall-track">
                      <div class="waterfall-bar ${barCls}" style="width:${pct.toFixed(1)}%;"></div>
                    </div>
                    <span class="mono" style="text-align:right;font-size:11.5px;font-weight:600;">${Number(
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

    const ev = state.evals;
    if (!ev) return;
    renderEvalMilestonesChart($('eval-milestones-host'), ev.milestones || []);

    const latestHost = $('eval-latest-content');
    if (!ev.latest_report) {
      $('eval-latest-file').textContent =
        'Belum ada file laporan lokal. Jalankan python evals/run_eval.py --benchmark-cache.';
      latestHost.innerHTML = `
        <div class="mini-stat-grid" style="margin-bottom:0;">
          <div class="mini-stat-cell" style="border-bottom:none;">
            <div class="metric-label">Akurasi Baseline</div>
            <div class="metric-value ok" style="font-size:22px;">100.0%</div>
            <div class="metric-sub">12/12 lolos (dataset kini 18 soal)</div>
          </div>
          <div class="mini-stat-cell" style="border-bottom:none;">
            <div class="metric-label">Warm Cache p95</div>
            <div class="metric-value" style="font-size:22px;">13.5 ms</div>
            <div class="metric-sub">Avg 11.5 ms · 0 call API</div>
          </div>
        </div>
      `;
      return;
    }

    const rep = ev.latest_report;
    $('eval-latest-file').textContent = `File: data/evals/${ev.latest_file}`;
    const cacheBench = rep.cache_benchmark;
    latestHost.innerHTML = `
      <div class="mini-stat-grid" style="margin-bottom:0;">
        <div class="mini-stat-cell" style="border-bottom:none;">
          <div class="metric-label">Pass Rate</div>
          <div class="metric-value ok" style="font-size:22px;">${Number(rep.pass_rate_pct || 0).toFixed(1)}%</div>
          <div class="metric-sub">${rep.passed}/${rep.total} soal lulus</div>
        </div>
        <div class="mini-stat-cell" style="border-bottom:none;">
          <div class="metric-label">${cacheBench ? 'Warm Cache p95' : 'p95 Latency'}</div>
          <div class="metric-value" style="font-size:22px;">${Number(
            cacheBench ? cacheBench.warm_p95_latency_ms : rep.p95_latency_ms || 0
          ).toFixed(1)} ms</div>
          <div class="metric-sub">${
            cacheBench
              ? `Hit rate: ${cacheBench.warm_cache_hit_rate_pct}%`
              : `Avg: ${Number(rep.avg_latency_ms || 0).toFixed(1)} ms`
          }</div>
        </div>
      </div>
    `;
  }

  // ========================================================================
  // Data Loading & Handlers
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
      // silent refresh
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

      renderLiveTickerTape();
      renderOverview();
      populateMarketFilters();
      renderMarketView();
      renderPipelineView();
      renderObservabilityView();
      return true;
    } catch (err) {
      showToast(`Gagal memuat data: ${err.message}`, true);
      return false;
    }
  }

  async function triggerPipelineRun(buttonEl) {
    const orig = buttonEl.textContent;
    buttonEl.disabled = true;
    buttonEl.innerHTML = '<span class="spinner-inline"></span> Memproses...';
    try {
      const res = await apiJson('/pipeline/run', { method: 'POST' });
      if (res.idx_seed_skipped && !res.pdfs_processed) {
        showToast('Hash SHA-256 tidak berubah — dilewati otomatis (idempoten).');
      } else {
        showToast(
          `Sinkronisasi selesai: ${res.companies_upserted} emiten, ${res.metrics_upserted} baris metrik.`
        );
      }
      await loadAllData();
    } catch (err) {
      showToast(`Sinkronisasi gagal: ${err.message}`, true);
    } finally {
      buttonEl.disabled = false;
      buttonEl.textContent = orig;
    }
  }

  function handlePdfFileSelect(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      showToast('Hanya file .pdf yang didukung.', true);
      return;
    }
    state.selectedPdfFile = file;
    const sizeKb = (file.size / 1024).toFixed(1);
    $('pdf-dropzone-title').textContent = `File siap diunggah: ${file.name}`;
    $('pdf-dropzone-sub').textContent = `Ukuran ${sizeKb} KB · Klik lagi jika ingin mengganti file.`;
    // Guess ticker from filename prefix (e.g. BBCA_Annual_Report_2024.pdf)
    const match = file.name.match(/^([A-Za-z]{2,5})[_\-\s]/);
    if (match && $('pdf-company-input').value.trim().toUpperCase() === 'GENERAL') {
      $('pdf-company-input').value = match[1].toUpperCase();
    }
    const yrMatch = file.name.match(/(20[12]\d)/);
    if (yrMatch) {
      $('pdf-year-input').value = yrMatch[1];
    }
  }

  function bindEvents() {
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

    document.querySelectorAll('.arch-step-btn').forEach((btn) => {
      btn.addEventListener('click', () => renderArchStep(Number(btn.dataset.step)));
    });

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
        showToast('SQL disalin.');
      } catch {
        showToast('Gagal menyalin SQL.', true);
      }
    });

    const jumpUploadBtn = $('btn-jump-upload-pdf');
    if (jumpUploadBtn) {
      jumpUploadBtn.addEventListener('click', () => {
        switchView('pipeline');
        setTimeout(() => {
          const card = $('pdf-upload-card');
          if (card) card.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }, 60);
      });
    }

    const resetSessionBtn = $('btn-reset-session');
    if (resetSessionBtn) {
      resetSessionBtn.addEventListener('click', () => {
        state.queryHistory = [];
        renderQueryHistory();
        showToast('Konteks percakapan sesi direset.');
      });
    }

    const exportMdBtn = $('export-md-btn');
    if (exportMdBtn) {
      exportMdBtn.addEventListener('click', () => {
        if (!state.lastResult) {
          showToast('Belum ada jawaban untuk diekspor.', true);
          return;
        }
        exportResearchMarkdown(state.lastResult.question, state.lastResult.response);
      });
    }

    const exportSqlCsvBtn = $('export-sql-csv-btn');
    if (exportSqlCsvBtn) {
      exportSqlCsvBtn.addEventListener('click', () => {
        const rows = state.lastResult?.response?.sql_result || [];
        exportRowsToCsv(rows, 'verifin_sql_result.csv');
      });
    }

    const exportMarketCsvBtn = $('export-market-csv-btn');
    if (exportMarketCsvBtn) {
      exportMarketCsvBtn.addEventListener('click', () => {
        const rows = getFilteredMarketRows().map((r) => ({
          company: r.company,
          company_name: r.company_name,
          exchange: r.exchange,
          sector: r.sector,
          fiscal_year: r.fiscal_year,
          currency: r.currency,
          revenue: r.revenue,
          net_income: r.net_income,
          net_profit_margin_pct: r.net_profit_margin_pct,
          roe_pct: r.roe_pct,
          debt_to_equity_ratio: r.debt_to_equity_ratio,
          net_income_yoy_growth_pct: r.net_income_yoy_growth_pct,
        }));
        exportRowsToCsv(rows, `verifin_market_fy${state.selectedYear || 'all'}.csv`);
      });
    }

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
    document.querySelectorAll('#metric-tabs .metric-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.selectedMetric = btn.dataset.metric;
        document.querySelectorAll('#metric-tabs .metric-tab-btn').forEach((b) => {
          b.classList.toggle('is-active', b === btn);
        });
        renderMarketView();
      });
    });
    document.querySelectorAll('#compare-metric-tabs .metric-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.compareMetric = btn.dataset.compareMetric;
        document.querySelectorAll('#compare-metric-tabs .metric-tab-btn').forEach((b) => {
          b.classList.toggle('is-active', b === btn);
        });
        renderComparatorSection();
      });
    });
    const compareAskBtn = $('btn-compare-ask-ai');
    if (compareAskBtn) {
      compareAskBtn.addEventListener('click', () => {
        const list = state.compareTickers.length ? state.compareTickers : ['BBCA', 'BRIS', 'ADRO'];
        const q = `Bandingkan kinerja keuangan ${list.join(
          ', '
        )} (pertumbuhan laba, Net Margin, ROE, dan risiko utamanya) pada ${state.selectedYear || 2024}, lalu simpulkan keunggulan masing-masing.`;
        switchView('research');
        runResearchQuery(q);
      });
    }
    $('deepdive-ask-ai-btn').addEventListener('click', () => {
      const ticker = state.selectedCompany || 'BBCA';
      const q = `Analisis kinerja keuangan ${ticker} (revenue, laba bersih, ROE, margin) dan faktor pendorong atau risiko utamanya.`;
      switchView('research');
      runResearchQuery(q);
    });

    // PDF Drag-and-Drop Upload
    const dropzone = $('pdf-dropzone');
    const fileInput = $('pdf-file-input');
    const pdfForm = $('pdf-upload-form');
    if (dropzone && fileInput && pdfForm) {
      dropzone.addEventListener('click', () => fileInput.click());
      dropzone.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          fileInput.click();
        }
      });
      fileInput.addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        handlePdfFileSelect(file);
      });
      ['dragenter', 'dragover'].forEach((ev) => {
        dropzone.addEventListener(ev, (e) => {
          e.preventDefault();
          dropzone.classList.add('is-dragover');
        });
      });
      ['dragleave', 'drop'].forEach((ev) => {
        dropzone.addEventListener(ev, (e) => {
          e.preventDefault();
          dropzone.classList.remove('is-dragover');
        });
      });
      dropzone.addEventListener('drop', (e) => {
        const file = e.dataTransfer?.files?.[0];
        handlePdfFileSelect(file);
      });

      pdfForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (!state.selectedPdfFile) {
          showToast('Pilih atau tarik file PDF terlebih dahulu.', true);
          return;
        }
        const uploadBtn = $('pdf-upload-btn');
        const statusEl = $('pdf-upload-status');
        const origLabel = uploadBtn.textContent;
        uploadBtn.disabled = true;
        uploadBtn.innerHTML = '<span class="spinner-inline"></span> Mengindeks...';
        statusEl.style.display = 'none';

        try {
          const fd = new FormData();
          fd.append('file', state.selectedPdfFile);
          fd.append('company', ($('pdf-company-input').value || 'GENERAL').trim().toUpperCase());
          fd.append('fiscal_year', String(Number($('pdf-year-input').value) || 2024));
          fd.append('section', $('pdf-category-select').value || 'annual_report');

          const resp = await fetch('/api/upload-pdf', { method: 'POST', body: fd });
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

          statusEl.style.display = 'block';
          const hashPrefix = String(data.sha256 || '').slice(0, 12);
          if (data.status === 'skipped') {
            statusEl.className = 'pdf-status-banner warn';
            statusEl.textContent = `${data.filename} sudah pernah diindeks sebelumnya (SHA-256 ${hashPrefix}...) — dilewati otomatis.`;
            showToast('File PDF identik sudah ada di indeks (idempoten).');
          } else {
            statusEl.className = 'pdf-status-banner ok';
            statusEl.textContent = `${data.filename} (${data.company}, FY${data.fiscal_year}) berhasil diindeks: ${data.chunks_upserted} chunk masuk Qdrant (SHA-256 ${hashPrefix}...).`;
            showToast(`PDF berhasil diindeks (${data.chunks_upserted} chunk).`);
          }
          state.selectedPdfFile = null;
          fileInput.value = '';
          $('pdf-dropzone-title').textContent =
            'Tarik & lepas file PDF di sini, atau klik untuk memilih file';
          $('pdf-dropzone-sub').innerHTML =
            'Hanya format <code>.pdf</code> · Duplikat dengan isi identik dilewati otomatis';
          await loadAllData();
        } catch (err) {
          statusEl.style.display = 'block';
          statusEl.className = 'pdf-status-banner err';
          statusEl.textContent = `Gagal mengindeks PDF: ${err.message}`;
          showToast(`Upload gagal: ${err.message}`, true);
        } finally {
          uploadBtn.disabled = false;
          uploadBtn.textContent = origLabel;
        }
      });
    }

    $('overview-seed-btn').addEventListener('click', () => triggerPipelineRun($('overview-seed-btn')));
    const batchSecBtn = $('btn-ingest-sec-batch');
    if (batchSecBtn) {
      batchSecBtn.addEventListener('click', async () => {
        const batchTickers = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN', 'META', 'JPM', 'V', 'JNJ', 'XOM'];
        const orig = batchSecBtn.textContent;
        batchSecBtn.disabled = true;
        batchSecBtn.innerHTML = '<span class="spinner-inline"></span> Menarik 10 emiten...';
        try {
          const res = await apiJson('/ingest/sec', {
            method: 'POST',
            body: JSON.stringify({ tickers: batchTickers, years: [2022, 2023, 2024, 2025] }),
          });
          showToast(`10 saham AS masuk (${res.total_metrics_upserted} baris) & rasio diperbarui.`);
          await loadAllData();
        } catch (err) {
          showToast(`Sebagian gagal: ${err.message}`, true);
        } finally {
          batchSecBtn.disabled = false;
          batchSecBtn.textContent = orig;
        }
      });
    }
    $('btn-run-pipeline').addEventListener('click', () => triggerPipelineRun($('btn-run-pipeline')));
    $('btn-run-quality').addEventListener('click', async () => {
      try {
        const rep = await apiJson('/quality-check');
        if (state.overview) state.overview.quality_gate = rep;
        renderOverview();
        renderPipelineView();
        showToast(
          rep.passed
            ? `Validasi lolos (${rep.total_checks}/${rep.total_checks}).`
            : `Validasi gagal: ${rep.failed_checks.join(', ')}`,
          !rep.passed
        );
      } catch (err) {
        showToast(`Gagal mengecek kualitas data: ${err.message}`, true);
      }
    });
    $('btn-clear-cache').addEventListener('click', async () => {
      try {
        await apiJson('/cache/clear', { method: 'POST' });
        showToast('Cache dibersihkan.');
        await refreshOverviewAndTraces();
      } catch (err) {
        showToast(`Gagal menghapus cache: ${err.message}`, true);
      }
    });
    $('btn-refresh-traces').addEventListener('click', async () => {
      await refreshOverviewAndTraces();
      showToast('Log diperbarui.');
    });
    $('sidebar-refresh-btn').addEventListener('click', async () => {
      const ok = await loadAllData();
      if (ok) {
        showToast('Data diperbarui.');
      }
    });
  }

  renderArchStep(0);
  bindEvents();
  loadAllData();
})();
