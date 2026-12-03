window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.dashboard = async function (container) {
  container.innerHTML = `<div class="card">Loading Brilliant Public School dashboard...</div>`;
  try {
    const data = await BPS.api("/api/dashboard");
    const k = data.kpis;
    const role = data.role;

    if (role === "parent" || role === "student") {
      const stuList = (data.students || [])
        .map(
          (s) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
            <div>
              <strong>${BPS.esc(s.full_name)}</strong>
              <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(s.class_name)} - Section ${BPS.esc(s.section_name)} • Adm: ${BPS.esc(s.admission_no)}</div>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="BPS.navigate('portal')">Open Portal →</button>
          </div>`
        )
        .join("");

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h2>Welcome, ${BPS.esc(BPS.state.user.full_name)}</h2>
            <p>Brilliant Public School • ${BPS.esc(BPS.state.user.role_label)} Overview</p>
          </div>
          <button class="btn btn-primary" onclick="BPS.navigate('portal')">View Full ${role === "parent" ? "Parent" : "Student"} Portal</button>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <span class="kpi-label">${role === "parent" ? "Linked Children" : "My Enrollment"}</span>
            <span class="kpi-value">${k.linked_students}</span>
            <span class="kpi-sub">Active Academic Year 2026-2027</span>
          </div>
          <div class="kpi-card green">
            <span class="kpi-label">Attendance Recorded</span>
            <span class="kpi-value">${k.present_days} / ${k.total_att_days}</span>
            <span class="kpi-sub">${k.absent_days} absent day(s)</span>
          </div>
          <div class="kpi-card">
            <span class="kpi-label">Fees Paid</span>
            <span class="kpi-value">${BPS.money(k.fee_collected)}</span>
            <span class="kpi-sub">Cleared invoices</span>
          </div>
          <div class="kpi-card ${k.fee_pending > 0 ? "amber" : "green"}">
            <span class="kpi-label">Pending Fee Balance</span>
            <span class="kpi-value">${BPS.money(k.fee_pending)}</span>
            <span class="kpi-sub">${k.fee_pending > 0 ? "Due for payment" : "All dues cleared"}</span>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">${role === "parent" ? "My Children" : "Student Profile"}</h3></div>
            ${stuList || "<p>No linked student record found.</p>"}
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Fee Invoice Breakdown</h3></div>
            <div id="dash-fee-chart"></div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Upcoming Exams</h3></div>
            ${renderExamList(data.upcoming_exams)}
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Latest Notices</h3></div>
            ${renderNoticeList(data.notices)}
          </div>
        </div>
      `;
      BPS.charts.renderFeeDonut(document.getElementById("dash-fee-chart"), data.fee_breakdown);
      return;
    }

    const feeCard = data.fee_summary
      ? `
        <div class="kpi-card green">
          <span class="kpi-label">Fee Collected</span>
          <span class="kpi-value">${BPS.money(data.fee_summary.total_collected)}</span>
          <span class="kpi-sub">Out of ${BPS.money(data.fee_summary.total_billed)} billed</span>
        </div>
        <div class="kpi-card red">
          <span class="kpi-label">Pending / Overdue Fees</span>
          <span class="kpi-value">${BPS.money(data.fee_summary.total_unpaid + data.fee_summary.total_overdue)}</span>
          <span class="kpi-sub">${BPS.money(data.fee_summary.total_overdue)} overdue</span>
        </div>`
      : `
        <div class="kpi-card green">
          <span class="kpi-label">Teachers Present Today</span>
          <span class="kpi-value">${k.teachers_present_today}</span>
          <span class="kpi-sub">${k.teachers_absent_today} on leave / absent</span>
        </div>
        <div class="kpi-card amber">
          <span class="kpi-label">Upcoming Exams</span>
          <span class="kpi-value">${(data.upcoming_exams || []).length}</span>
          <span class="kpi-sub">Scheduled assessments</span>
        </div>`;

    const classBars = (data.class_strength || [])
      .map((c) => {
        const pct = Math.min(100, Math.round((c.student_count / Math.max(1, k.total_students)) * 100 * 2.2));
        return `
          <div style="margin-bottom:10px;">
            <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px;">
              <strong>${BPS.esc(c.class_name)}</strong>
              <span>${c.student_count} students</span>
            </div>
            <div style="height:8px;background:var(--blue-50);border-radius:999px;overflow:hidden;">
              <div style="height:100%;width:${pct}%;background:var(--blue-600);border-radius:999px;"></div>
            </div>
          </div>`;
      })
      .join("");

    container.innerHTML = `
      <div class="page-header">
        <div>
          <h2>School Overview Dashboard</h2>
          <p>Brilliant Public School • Academic Year 2026-2027 • Today: ${BPS.today()}</p>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          ${["super_admin", "school_admin"].includes(role) ? `<button class="btn btn-primary" onclick="BPS.navigate('students')">+ Admit Student</button>` : ""}
          ${["super_admin", "school_admin", "teacher"].includes(role) ? `<button class="btn btn-secondary" onclick="BPS.navigate('attendance')">Mark Attendance</button>` : ""}
          ${["super_admin", "school_admin", "accountant"].includes(role) ? `<button class="btn btn-secondary" onclick="BPS.navigate('fees')">Collect Fees</button>` : ""}
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <span class="kpi-label">Total Students</span>
          <span class="kpi-value">${k.total_students}</span>
          <span class="kpi-sub">Active across ${k.total_classes} classes (${k.total_sections} sections)</span>
        </div>
        <div class="kpi-card">
          <span class="kpi-label">Total Teachers</span>
          <span class="kpi-value">${k.total_teachers}</span>
          <span class="kpi-sub">${k.teachers_present_today} present today</span>
        </div>
        <div class="kpi-card green">
          <span class="kpi-label">Students Present Today</span>
          <span class="kpi-value">${k.present_today}</span>
          <span class="kpi-sub">${k.absent_today} absent • ${k.late_today} late</span>
        </div>
        ${feeCard}
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">7-Day Student Attendance Trend</h3>
            <span class="badge badge-blue">Live</span>
          </div>
          <div id="dash-att-chart"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">${data.fee_summary ? "Fee Collection Status" : "Class-Wise Student Strength"}</h3>
          </div>
          ${data.fee_summary ? `<div id="dash-fee-chart"></div>` : classBars}
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Upcoming Exams</h3>
            <button class="btn btn-outline btn-sm" onclick="BPS.navigate('exams')">View All</button>
          </div>
          ${renderExamList(data.upcoming_exams)}
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Recent Notices & Announcements</h3>
            <button class="btn btn-outline btn-sm" onclick="BPS.navigate('notices')">Notice Board</button>
          </div>
          ${renderNoticeList(data.notices)}
        </div>
      </div>

      ${data.fee_summary ? `<div class="card"><div class="card-header"><h3 class="card-title">Class-Wise Enrollment Strength</h3></div><div class="grid-3">${classBars}</div></div>` : ""}
    `;

    BPS.charts.renderAttendanceChart(document.getElementById("dash-att-chart"), data.attendance_trend);
    if (data.fee_summary) {
      BPS.charts.renderFeeDonut(document.getElementById("dash-fee-chart"), data.fee_breakdown);
    }
  } catch (err) {
    container.innerHTML = `<div class="card" style="color:var(--danger);">${BPS.esc(err.message)}</div>`;
  }
};

function renderExamList(exams) {
  if (!exams || !exams.length) {
    return `<p style="color:var(--text-muted);">No upcoming exams scheduled.</p>`;
  }
  return exams
    .map(
      (ex) => `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
        <div>
          <strong>${BPS.esc(ex.name)}</strong>
          <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(ex.exam_type)} • ${BPS.esc(ex.start_date)} to ${BPS.esc(ex.end_date)}</div>
        </div>
        ${BPS.ui.badge(ex.status)}
      </div>`
    )
    .join("");
}

function renderNoticeList(notices) {
  if (!notices || !notices.length) {
    return `<p style="color:var(--text-muted);">No notices posted.</p>`;
  }
  return notices
    .map(
      (n) => `
      <div style="padding:10px 0;border-bottom:1px solid var(--border);">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong>${n.is_pinned ? "📌 " : ""}${BPS.esc(n.title)}</strong>
          ${BPS.ui.badge(n.priority)}
        </div>
        <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${BPS.esc(n.content.slice(0, 120))}${n.content.length > 120 ? "..." : ""}</div>
        <div style="font-size:11px;color:var(--blue-700);margin-top:3px;">Audience: ${BPS.esc(n.target_audience)} • ${BPS.esc(n.publish_date)}</div>
      </div>`
    )
    .join("");
}
