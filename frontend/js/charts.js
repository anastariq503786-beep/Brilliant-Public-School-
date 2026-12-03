window.BPS = window.BPS || {};

BPS.charts = {
  renderAttendanceChart(container, trend) {
    if (!container) return;
    if (!trend || !trend.length) {
      container.innerHTML = `<div style="padding:24px;color:var(--text-muted);text-align:center;">No attendance data yet.</div>`;
      return;
    }
    const maxVal = Math.max(
      1,
      ...trend.map((d) => (d.present || 0) + (d.absent || 0) + (d.late || 0))
    );
    const w = 540;
    const h = 210;
    const padL = 34;
    const padB = 34;
    const padT = 16;
    const chartH = h - padB - padT;
    const groupW = (w - padL - 20) / trend.length;

    let bars = "";
    trend.forEach((d, idx) => {
      const gx = padL + idx * groupW + groupW * 0.2;
      const bw = Math.max(8, groupW * 0.22);
      const pH = ((d.present || 0) / maxVal) * chartH;
      const aH = ((d.absent || 0) / maxVal) * chartH;
      const lH = ((d.late || 0) / maxVal) * chartH;

      bars += `
        <rect x="${gx}" y="${padT + chartH - pH}" width="${bw}" height="${pH}" rx="3" fill="#2563eb">
          <title>${BPS.esc(d.label)}: ${d.present} Present</title>
        </rect>
        <rect x="${gx + bw + 3}" y="${padT + chartH - aH}" width="${bw}" height="${aH}" rx="3" fill="#dc2626">
          <title>${BPS.esc(d.label)}: ${d.absent} Absent</title>
        </rect>
        <rect x="${gx + (bw + 3) * 2}" y="${padT + chartH - lH}" width="${bw}" height="${lH}" rx="3" fill="#d97706">
          <title>${BPS.esc(d.label)}: ${d.late} Late</title>
        </rect>
        <text x="${gx + bw * 1.4}" y="${h - 10}" text-anchor="middle" font-size="11" fill="#64748b">${BPS.esc(d.label)}</text>
      `;
    });

    container.innerHTML = `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;">
        <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + chartH}" stroke="#e2e8f0" />
        <line x1="${padL}" y1="${padT + chartH}" x2="${w - 10}" y2="${padT + chartH}" stroke="#cbd5e1" />
        <text x="${padL - 6}" y="${padT + 8}" text-anchor="end" font-size="10" fill="#64748b">${maxVal}</text>
        <text x="${padL - 6}" y="${padT + chartH}" text-anchor="end" font-size="10" fill="#64748b">0</text>
        ${bars}
      </svg>
      <div style="display:flex;gap:16px;justify-content:center;font-size:12px;margin-top:6px;">
        <span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:#2563eb;margin-right:4px;"></span>Present</span>
        <span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:#dc2626;margin-right:4px;"></span>Absent</span>
        <span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:#d97706;margin-right:4px;"></span>Late</span>
      </div>
    `;
  },

  renderFeeDonut(container, breakdown) {
    if (!container) return;
    const colors = {
      Paid: "#16a34a",
      Partial: "#2563eb",
      Unpaid: "#d97706",
      Overdue: "#dc2626",
    };
    const items = (breakdown || []).filter((x) => x.count > 0);
    const total = items.reduce((acc, x) => acc + (x.count || 0), 0);
    if (!total) {
      container.innerHTML = `<div style="padding:24px;color:var(--text-muted);text-align:center;">No fee invoices generated yet.</div>`;
      return;
    }

    const r = 58;
    const c = 2 * Math.PI * r;
    let offset = 0;
    let segments = "";
    items.forEach((item) => {
      const frac = item.count / total;
      const dash = frac * c;
      const col = colors[item.status] || "#64748b";
      segments += `
        <circle cx="80" cy="80" r="${r}" fill="transparent" stroke="${col}" stroke-width="22"
          stroke-dasharray="${dash} ${c - dash}" stroke-dashoffset="${-offset}" transform="rotate(-90 80 80)">
          <title>${BPS.esc(item.status)}: ${item.count} invoices</title>
        </circle>
      `;
      offset += dash;
    });

    const legend = items
      .map(
        (item) => `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:4px 0;font-size:13px;">
          <span style="display:flex;align-items:center;gap:7px;">
            <span style="width:10px;height:10px;border-radius:50%;background:${colors[item.status] || "#64748b"};"></span>
            <strong>${BPS.esc(item.status)}</strong>
          </span>
          <span>${item.count} inv (${BPS.money(item.total_amount ?? item.amount ?? 0)})</span>
        </div>`
      )
      .join("");

    container.innerHTML = `
      <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:24px;">
        <svg width="160" height="160" viewBox="0 0 160 160">
          ${segments}
          <text x="80" y="76" text-anchor="middle" font-size="22" font-weight="700" fill="#0f2454">${total}</text>
          <text x="80" y="94" text-anchor="middle" font-size="11" fill="#64748b">Invoices</text>
        </svg>
        <div style="flex:1;min-width:190px;">${legend}</div>
      </div>
    `;
  },
};
