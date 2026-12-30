/* ==========================================================================
   VeriFin Dark Terminal SVG Charting Engine (Zero External Dependencies)
   Institutional Emerald (IDX) + Warm Terminal Brass (US SEC) on Carbon Dark
   ========================================================================== */

(function (global) {
  const SVG_NS = 'http://www.w3.org/2000/svg';

  const COLORS = {
    idx: '#22B588',
    us: '#D9A441',
    neg: '#E05252',
    grid: 'rgba(255, 255, 255, 0.065)',
    axis: 'rgba(255, 255, 255, 0.18)',
    ink: '#ECEFF4',
    sub: '#98A2B3',
    muted: '#667085',
    selectedRow: 'rgba(34, 181, 136, 0.11)',
    quadrant: 'rgba(34, 181, 136, 0.065)',
    dotStroke: '#14181F',
  };

  const SHORT_SECTOR_MAP = {
    Telecommunications: 'Telecom',
    'Automotive & Industrial': 'Automotive',
    'Automotive & EV': 'EV & Auto',
    'Semiconductors & AI': 'Semiconductors',
    'E-Commerce & Cloud': 'E-Commerce',
    'Financial Services': 'FinTech',
    'Consumer Goods': 'Consumer Goods',
    'Consumer Retail': 'Retail',
    'Energy & Mining': 'Energy & Mining',
    'Property & Real Estate': 'Property',
    'Media & Entertainment': 'Media',
    Healthcare: 'Healthcare',
    Banking: 'Banking',
    Technology: 'Technology',
  };

  function shortSectorLabel(sector) {
    const raw = String(sector || '').trim();
    if (SHORT_SECTOR_MAP[raw]) return SHORT_SECTOR_MAP[raw];
    return raw.length > 15 ? `${raw.slice(0, 14)}…` : raw;
  }

  function el(tag, attrs = {}, text = null) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      node.setAttribute(k, String(v));
    }
    if (text !== null) node.textContent = text;
    return node;
  }

  function formatCompactMoney(val, currency) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
    const num = Number(val);
    if (currency === 'USD') {
      const abs = Math.abs(num);
      if (abs >= 1e9) return `USD ${(num / 1e9).toFixed(1)}B`;
      if (abs >= 1e6) return `USD ${(num / 1e6).toFixed(1)}M`;
      return `USD ${num.toLocaleString('id-ID')}`;
    }
    return `Rp ${num.toLocaleString('id-ID', { maximumFractionDigits: 1 })} T`;
  }

  function formatMetricValue(val, metricKey, currency) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
    const n = Number(val);
    if (metricKey === 'revenue' || metricKey === 'net_income') {
      return formatCompactMoney(n, currency);
    }
    if (metricKey === 'debt_to_equity_ratio') {
      return `${n.toFixed(2)}x`;
    }
    const sign = metricKey.includes('yoy') && n > 0 ? '+' : '';
    return `${sign}${n.toFixed(2)}%`;
  }

  function showTooltip(tooltipEl, evt, html) {
    if (!tooltipEl) return;
    tooltipEl.innerHTML = html;
    tooltipEl.classList.add('is-visible');
    moveTooltip(tooltipEl, evt);
  }

  function moveTooltip(tooltipEl, evt) {
    if (!tooltipEl) return;
    const pad = 14;
    let x = evt.clientX + pad;
    let y = evt.clientY + pad;
    const rect = tooltipEl.getBoundingClientRect();
    if (x + rect.width > window.innerWidth - 12) {
      x = evt.clientX - rect.width - pad;
    }
    if (y + rect.height > window.innerHeight - 12) {
      y = evt.clientY - rect.height - pad;
    }
    tooltipEl.style.left = `${Math.max(8, x)}px`;
    tooltipEl.style.top = `${Math.max(8, y)}px`;
  }

  function hideTooltip(tooltipEl) {
    if (!tooltipEl) return;
    tooltipEl.classList.remove('is-visible');
  }

  /**
   * 1. Ranked Horizontal Bar Chart
   */
  function renderRankedBarChart(container, rows, options) {
    const { metricKey, tooltipEl, onSelectCompany, selectedCompany } = options;
    container.innerHTML = '';

    const valid = rows
      .filter((r) => r[metricKey] !== null && r[metricKey] !== undefined && !Number.isNaN(Number(r[metricKey])))
      .sort((a, b) => Number(b[metricKey]) - Number(a[metricKey]));

    if (!valid.length) {
      container.innerHTML = '<div class="empty-state">Tidak ada data untuk filter yang dipilih.</div>';
      return;
    }

    const rowHeight = 36;
    const padTop = 12;
    const padBottom = 26;
    const padLeft = 118;
    const padRight = 96;
    const width = 620;
    const height = padTop + padBottom + valid.length * rowHeight;
    const plotW = width - padLeft - padRight;

    const values = valid.map((r) => Number(r[metricKey]));
    const minVal = Math.min(0, ...values);
    const maxVal = Math.max(0, ...values);
    const span = maxVal - minVal || 1;
    const xOf = (v) => padLeft + ((v - minVal) / span) * plotW;
    const zeroX = xOf(0);

    const svg = el('svg', {
      viewBox: `0 0 ${width} ${height}`,
      role: 'img',
      'aria-label': `Grafik peringkat ${metricKey}`,
    });

    const steps = 4;
    for (let i = 0; i <= steps; i++) {
      const v = minVal + (span * i) / steps;
      const x = xOf(v);
      svg.appendChild(
        el('line', {
          x1: x,
          y1: padTop - 4,
          x2: x,
          y2: height - padBottom,
          stroke: v === 0 ? COLORS.axis : COLORS.grid,
          'stroke-width': v === 0 ? 1.2 : 1,
          'stroke-dasharray': v === 0 ? '' : '3 3',
        })
      );
      const tickLabel =
        metricKey === 'revenue' || metricKey === 'net_income'
          ? valid[0].currency === 'USD'
            ? `${(v / 1e9).toFixed(0)}B`
            : `${v.toFixed(0)}T`
          : metricKey === 'debt_to_equity_ratio'
          ? `${v.toFixed(1)}x`
          : `${v.toFixed(0)}%`;
      svg.appendChild(
        el(
          'text',
          {
            x,
            y: height - 8,
            'text-anchor': 'middle',
            fill: COLORS.muted,
            'font-size': 10.5,
            'font-family': 'JetBrains Mono, monospace',
          },
          tickLabel
        )
      );
    }

    valid.forEach((row, idx) => {
      const val = Number(row[metricKey]);
      const yCenter = padTop + idx * rowHeight + rowHeight / 2;
      const barH = 19;
      const barY = yCenter - barH / 2;
      const x1 = Math.min(zeroX, xOf(val));
      const barW = Math.max(3, Math.abs(xOf(val) - zeroX));

      const isUS = row.exchange !== 'IDX';
      const fill = val < 0 ? COLORS.neg : isUS ? COLORS.us : COLORS.idx;
      const isSelected = selectedCompany && selectedCompany === row.company;

      const g = el('g', { style: 'cursor:pointer' });

      if (isSelected) {
        g.appendChild(
          el('rect', {
            x: 2,
            y: yCenter - rowHeight / 2 + 2,
            width: width - 4,
            height: rowHeight - 4,
            rx: 5,
            fill: COLORS.selectedRow,
          })
        );
      }

      g.appendChild(
        el(
          'text',
          {
            x: padLeft - 12,
            y: yCenter - 2,
            'text-anchor': 'end',
            fill: COLORS.ink,
            'font-size': 12.2,
            'font-weight': 700,
            'font-family': 'JetBrains Mono, monospace',
          },
          row.company
        )
      );
      g.appendChild(
        el(
          'text',
          {
            x: padLeft - 12,
            y: yCenter + 10,
            'text-anchor': 'end',
            fill: COLORS.muted,
            'font-size': 9.8,
            'font-family': 'Inter, sans-serif',
          },
          shortSectorLabel(row.sector)
        )
      );

      const rect = el('rect', {
        x: x1,
        y: barY,
        width: barW,
        height: barH,
        rx: 3,
        fill,
        opacity: isSelected ? 1 : 0.88,
      });
      g.appendChild(rect);

      const formatted = formatMetricValue(val, metricKey, row.currency);
      const labelX = val >= 0 ? x1 + barW + 8 : x1 - 8;
      const anchor = val >= 0 ? 'start' : 'end';
      g.appendChild(
        el(
          'text',
          {
            x: labelX,
            y: yCenter + 4,
            'text-anchor': anchor,
            fill: val < 0 ? COLORS.neg : COLORS.ink,
            'font-size': 11.5,
            'font-weight': 600,
            'font-family': 'JetBrains Mono, monospace',
          },
          formatted
        )
      );

      const tipHtml = `
        <strong>${row.company}</strong> — ${row.company_name}<br/>
        <span style="color:#98A2B3">${row.sector} · ${row.exchange} · FY${row.fiscal_year}</span><br/>
        Nilai: <strong style="color:${fill}">${formatted}</strong><br/>
        ROE: ${formatMetricValue(row.roe_pct, 'roe_pct')} · NPM: ${formatMetricValue(
        row.net_profit_margin_pct,
        'net_profit_margin_pct'
      )}
      `;

      g.addEventListener('mouseenter', (evt) => {
        rect.setAttribute('opacity', '1');
        showTooltip(tooltipEl, evt, tipHtml);
      });
      g.addEventListener('mousemove', (evt) => moveTooltip(tooltipEl, evt));
      g.addEventListener('mouseleave', () => {
        rect.setAttribute('opacity', isSelected ? '1' : '0.88');
        hideTooltip(tooltipEl);
      });
      g.addEventListener('click', () => {
        if (onSelectCompany) onSelectCompany(row.company);
      });

      svg.appendChild(g);
    });

    container.appendChild(svg);
  }

  /**
   * 2. Sebaran Profitabilitas (Net Profit Margin % vs ROE %)
   */
  function renderScatterMatrix(container, rows, options) {
    const { tooltipEl, onSelectCompany, selectedCompany } = options;
    container.innerHTML = '';

    const valid = rows.filter(
      (r) =>
        r.net_profit_margin_pct !== null &&
        r.roe_pct !== null &&
        !Number.isNaN(Number(r.net_profit_margin_pct)) &&
        !Number.isNaN(Number(r.roe_pct))
    );

    if (!valid.length) {
      container.innerHTML = '<div class="empty-state">Data ROE dan Net Margin belum tersedia.</div>';
      return;
    }

    const width = 560;
    const height = 315;
    const padLeft = 56;
    const padRight = 28;
    const padTop = 24;
    const padBottom = 46;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const xs = valid.map((r) => Number(r.net_profit_margin_pct));
    const ys = valid.map((r) => Number(r.roe_pct));
    const minX = Math.max(0, Math.floor(Math.min(...xs) - 4));
    const maxX = Math.ceil(Math.max(...xs) + 6);
    const minY = Math.max(0, Math.floor(Math.min(...ys) - 4));
    const maxY = Math.ceil(Math.max(...ys) + 6);

    const spanX = maxX - minX || 1;
    const spanY = maxY - minY || 1;
    const xOf = (v) => padLeft + ((v - minX) / spanX) * plotW;
    const yOf = (v) => padTop + plotH - ((v - minY) / spanY) * plotH;

    const avgX = xs.reduce((a, b) => a + b, 0) / xs.length;
    const avgY = ys.reduce((a, b) => a + b, 0) / ys.length;

    const svg = el('svg', {
      viewBox: `0 0 ${width} ${height}`,
      role: 'img',
      'aria-label': 'Sebaran Net Profit Margin vs ROE',
    });

    const cx = xOf(avgX);
    const cy = yOf(avgY);
    svg.appendChild(
      el('rect', {
        x: cx,
        y: padTop,
        width: Math.max(0, padLeft + plotW - cx),
        height: Math.max(0, cy - padTop),
        fill: COLORS.quadrant,
      })
    );

    for (let i = 0; i <= 4; i++) {
      const gx = minX + (spanX * i) / 4;
      const px = xOf(gx);
      svg.appendChild(
        el('line', { x1: px, y1: padTop, x2: px, y2: padTop + plotH, stroke: COLORS.grid })
      );
      svg.appendChild(
        el(
          'text',
          {
            x: px,
            y: padTop + plotH + 17,
            'text-anchor': 'middle',
            fill: COLORS.muted,
            'font-size': 10.5,
            'font-family': 'JetBrains Mono, monospace',
          },
          `${gx.toFixed(0)}%`
        )
      );

      const gy = minY + (spanY * i) / 4;
      const py = yOf(gy);
      svg.appendChild(
        el('line', { x1: padLeft, y1: py, x2: padLeft + plotW, y2: py, stroke: COLORS.grid })
      );
      svg.appendChild(
        el(
          'text',
          {
            x: padLeft - 8,
            y: py + 4,
            'text-anchor': 'end',
            fill: COLORS.muted,
            'font-size': 10.5,
            'font-family': 'JetBrains Mono, monospace',
          },
          `${gy.toFixed(0)}%`
        )
      );
    }

    svg.appendChild(
      el('line', {
        x1: cx,
        y1: padTop,
        x2: cx,
        y2: padTop + plotH,
        stroke: COLORS.axis,
        'stroke-dasharray': '4 4',
      })
    );
    svg.appendChild(
      el('line', {
        x1: padLeft,
        y1: cy,
        x2: padLeft + plotW,
        y2: cy,
        stroke: COLORS.axis,
        'stroke-dasharray': '4 4',
      })
    );

    svg.appendChild(
      el(
        'text',
        {
          x: padLeft + plotW - 6,
          y: padTop + 14,
          'text-anchor': 'end',
          fill: COLORS.idx,
          'font-size': 9.8,
          'font-weight': 600,
          'font-family': 'JetBrains Mono, monospace',
        },
        'DI ATAS RATA-RATA'
      )
    );

    svg.appendChild(
      el(
        'text',
        {
          x: padLeft + plotW / 2,
          y: height - 8,
          'text-anchor': 'middle',
          fill: COLORS.sub,
          'font-size': 11,
          'font-weight': 500,
        },
        'Net Profit Margin (%)'
      )
    );
    svg.appendChild(
      el(
        'text',
        {
          x: 15,
          y: padTop + plotH / 2,
          'text-anchor': 'middle',
          fill: COLORS.sub,
          'font-size': 11,
          'font-weight': 500,
          transform: `rotate(-90 15 ${padTop + plotH / 2})`,
        },
        'Return on Equity (%)'
      )
    );

    valid.forEach((row) => {
      const x = xOf(Number(row.net_profit_margin_pct));
      const y = yOf(Number(row.roe_pct));
      const isUS = row.exchange !== 'IDX';
      const color = isUS ? COLORS.us : COLORS.idx;
      const isSelected = selectedCompany === row.company;

      const g = el('g', { style: 'cursor:pointer' });

      if (isSelected) {
        g.appendChild(
          el('circle', {
            cx: x,
            cy: y,
            r: 11.5,
            fill: 'none',
            stroke: color,
            'stroke-width': 1.6,
            opacity: 0.65,
          })
        );
      }

      const dot = el('circle', {
        cx: x,
        cy: y,
        r: isSelected ? 6.8 : 5.5,
        fill: color,
        stroke: COLORS.dotStroke,
        'stroke-width': 1.8,
      });
      g.appendChild(dot);

      const labelOffset = x > padLeft + plotW - 60 ? -10 : 10;
      const anchor = x > padLeft + plotW - 60 ? 'end' : 'start';
      g.appendChild(
        el(
          'text',
          {
            x: x + labelOffset,
            y: y + 4,
            'text-anchor': anchor,
            fill: COLORS.ink,
            'font-size': 11,
            'font-weight': 700,
            'font-family': 'JetBrains Mono, monospace',
          },
          row.company
        )
      );

      const tipHtml = `
        <strong>${row.company}</strong> — ${row.company_name}<br/>
        <span style="color:#98A2B3">${row.sector} · ${row.exchange}</span><br/>
        Net Margin: <strong>${Number(row.net_profit_margin_pct).toFixed(2)}%</strong><br/>
        ROE: <strong>${Number(row.roe_pct).toFixed(2)}%</strong><br/>
        DER: ${formatMetricValue(row.debt_to_equity_ratio, 'debt_to_equity_ratio')}
      `;

      g.addEventListener('mouseenter', (evt) => {
        dot.setAttribute('r', '8');
        showTooltip(tooltipEl, evt, tipHtml);
      });
      g.addEventListener('mousemove', (evt) => moveTooltip(tooltipEl, evt));
      g.addEventListener('mouseleave', () => {
        dot.setAttribute('r', isSelected ? '6.8' : '5.5');
        hideTooltip(tooltipEl);
      });
      g.addEventListener('click', () => {
        if (onSelectCompany) onSelectCompany(row.company);
      });

      svg.appendChild(g);
    });

    container.appendChild(svg);
  }

  /**
   * 3. Multi-Year Revenue vs Net Income Bar Chart
   */
  function renderCompanyTrendChart(container, companyRows, options) {
    const { tooltipEl } = options;
    container.innerHTML = '';

    const sorted = [...companyRows].sort((a, b) => Number(a.fiscal_year) - Number(b.fiscal_year));
    if (!sorted.length) {
      container.innerHTML = '<div class="empty-state">Tidak ada riwayat multi-tahun.</div>';
      return;
    }

    const currency = sorted[0].currency || 'IDR';
    const width = 460;
    const height = 215;
    const padLeft = 58;
    const padRight = 18;
    const padTop = 18;
    const padBottom = 34;
    const plotW = width - padLeft - padRight;
    const plotH = height - padTop - padBottom;

    const maxVal = Math.max(
      1,
      ...sorted.flatMap((r) => [Number(r.revenue || 0), Number(r.net_income || 0)])
    );
    const yOf = (v) => padTop + plotH - (Math.max(0, v) / maxVal) * plotH;

    const svg = el('svg', {
      viewBox: `0 0 ${width} ${height}`,
      role: 'img',
      'aria-label': 'Tren pendapatan dan laba bersih tahunan',
    });

    for (let i = 0; i <= 3; i++) {
      const v = (maxVal * i) / 3;
      const y = yOf(v);
      svg.appendChild(
        el('line', { x1: padLeft, y1: y, x2: padLeft + plotW, y2: y, stroke: COLORS.grid })
      );
      const tick = currency === 'USD' ? `${(v / 1e9).toFixed(0)}B` : `${v.toFixed(0)}T`;
      svg.appendChild(
        el(
          'text',
          {
            x: padLeft - 8,
            y: y + 4,
            'text-anchor': 'end',
            fill: COLORS.muted,
            'font-size': 10,
            'font-family': 'JetBrains Mono, monospace',
          },
          tick
        )
      );
    }

    const slotW = plotW / sorted.length;
    const barW = Math.min(28, slotW * 0.28);

    sorted.forEach((row, idx) => {
      const centerX = padLeft + idx * slotW + slotW / 2;
      const rev = Number(row.revenue || 0);
      const ni = Number(row.net_income || 0);

      const g = el('g');

      const revY = yOf(rev);
      const revH = Math.max(2, padTop + plotH - revY);
      g.appendChild(
        el('rect', {
          x: centerX - barW - 3,
          y: revY,
          width: barW,
          height: revH,
          rx: 3,
          fill: COLORS.us,
        })
      );

      const niY = yOf(ni);
      const niH = Math.max(2, padTop + plotH - niY);
      g.appendChild(
        el('rect', {
          x: centerX + 3,
          y: niY,
          width: barW,
          height: niH,
          rx: 3,
          fill: COLORS.idx,
        })
      );

      g.appendChild(
        el(
          'text',
          {
            x: centerX,
            y: height - 10,
            'text-anchor': 'middle',
            fill: COLORS.ink,
            'font-size': 11,
            'font-weight': 600,
            'font-family': 'JetBrains Mono, monospace',
          },
          `FY${row.fiscal_year}`
        )
      );

      const tipHtml = `
        <strong>${row.company} · FY${row.fiscal_year}</strong><br/>
        Revenue: <strong style="color:${COLORS.us}">${formatCompactMoney(rev, currency)}</strong><br/>
        Net Income: <strong style="color:${COLORS.idx}">${formatCompactMoney(ni, currency)}</strong><br/>
        NPM: ${formatMetricValue(row.net_profit_margin_pct, 'net_profit_margin_pct')} · ROE: ${formatMetricValue(
        row.roe_pct,
        'roe_pct'
      )}
      `;
      g.addEventListener('mouseenter', (evt) => showTooltip(tooltipEl, evt, tipHtml));
      g.addEventListener('mousemove', (evt) => moveTooltip(tooltipEl, evt));
      g.addEventListener('mouseleave', () => hideTooltip(tooltipEl));

      svg.appendChild(g);
    });

    container.appendChild(svg);
  }

  /**
   * 4. Eval Progression Bars
   */
  function renderEvalMilestonesChart(container, milestones) {
    container.innerHTML = '';
    if (!milestones || !milestones.length) return;

    const wrap = document.createElement('div');
    wrap.className = 'waterfall-list';
    milestones.forEach((m) => {
      const row = document.createElement('div');
      row.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:5px;gap:12px;">
          <div>
            <strong>${m.version}</strong>
            <span style="color:var(--ink-secondary);font-size:12px;margin-left:8px;">${m.note}</span>
          </div>
          <span class="mono" style="font-weight:700;color:var(--accent-emerald);white-space:nowrap;">${m.passed} (${m.pass_rate_pct.toFixed(
        2
      )}%)</span>
        </div>
        <div class="waterfall-track">
          <div class="waterfall-bar" style="width:${Math.min(100, m.pass_rate_pct)}%;"></div>
        </div>
      `;
      wrap.appendChild(row);
    });
    container.appendChild(wrap);
  }

  global.VeriFinCharts = {
    formatCompactMoney,
    formatMetricValue,
    renderRankedBarChart,
    renderScatterMatrix,
    renderCompanyTrendChart,
    renderEvalMilestonesChart,
  };
})(window);
