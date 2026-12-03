window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.portal = async function (container) {
  const role = BPS.state.user.role;
  const state = { selectedStudentId: "", tab: "attendance" };

  async function loadPortal() {
    container.innerHTML = `<div class="card">Loading ${role === "parent" ? "Parent" : "Student"} Portal...</div>`;
    try {
      const qs = BPS.buildQuery({ student_id: state.selectedStudentId });
      const data = await BPS.api(`/api/portal/overview${qs}`);
      if (!data.selected) {
        container.innerHTML = `<div class="card"><p>No linked student profile found for this account. Please contact School Admin.</p></div>`;
        return;
      }

      const { children, selected } = data;
      const st = selected.student;
      state.selectedStudentId = String(st.id);

      const childSwitcher =
        children.length > 1
          ? `
            <div style="display:flex;align-items:center;gap:8px;">
              <label style="font-weight:600;font-size:13px;">Select Child:</label>
              <select class="form-control" id="portal-child-sel">
                ${children.map((ch) => `<option value="${ch.id}" ${ch.id === st.id ? "selected" : ""}>${BPS.esc(ch.full_name)} (${BPS.esc(ch.class_name)}-${BPS.esc(ch.section_name)})</option>`).join("")}
              </select>
            </div>`
          : "";

      container.innerHTML = `
        <div class="page-header">
          <div>
            <h2>${role === "parent" ? "Parent Portal" : "Student Portal"}</h2>
            <p>View attendance, fee invoices & receipts, exam results, timetable, and school notices</p>
          </div>
          ${childSwitcher}
        </div>

        <div class="card" style="background:linear-gradient(135deg, var(--blue-900), var(--blue-700));color:var(--white);border:none;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px;">
            <div style="display:flex;align-items:center;gap:14px;">
              ${BPS.ui.avatar(st.full_name, st.photo_url)}
              <div>
                <h3 style="margin:0;font-size:20px;">${BPS.esc(st.full_name)}</h3>
                <div style="opacity:0.88;font-size:13px;">
                  ${BPS.esc(st.class_name)} — Section ${BPS.esc(st.section_name)} • Roll #${BPS.esc(st.roll_number)} • Adm: ${BPS.esc(st.admission_no)}
                </div>
                <div style="opacity:0.82;font-size:12px;">Class Teacher: ${BPS.esc(st.class_teacher_name || "Assigned")}</div>
              </div>
            </div>
            <div style="display:flex;gap:16px;flex-wrap:wrap;">
              <div style="background:rgba(255,255,255,0.14);padding:10px 16px;border-radius:10px;text-align:center;">
                <div style="font-size:11px;opacity:0.85;">ATTENDANCE</div>
                <strong style="font-size:20px;">${selected.attendance_summary.percentage}%</strong>
              </div>
              <div style="background:rgba(255,255,255,0.14);padding:10px 16px;border-radius:10px;text-align:center;">
                <div style="font-size:11px;opacity:0.85;">PENDING FEES</div>
                <strong style="font-size:20px;">${BPS.money(selected.invoices.reduce((a, i) => a + Math.max(0, i.net_amount - i.paid_amount), 0))}</strong>
              </div>
              <button class="btn btn-outline" style="background:#fff;color:var(--blue-900);" onclick="BPS.ui.showStudentIdCard(${st.id})">View ID Card</button>
            </div>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${state.tab === "attendance" ? "active" : ""}" data-tab="attendance">Attendance (${selected.attendance_summary.present_days}/${selected.attendance_summary.total_days})</button>
          <button class="tab-btn ${state.tab === "fees" ? "active" : ""}" data-tab="fees">Fees & Receipts</button>
          <button class="tab-btn ${state.tab === "results" ? "active" : ""}" data-tab="results">Exam Results & Report Cards</button>
          <button class="tab-btn ${state.tab === "timetable" ? "active" : ""}" data-tab="timetable">Class Timetable</button>
          <button class="tab-btn ${state.tab === "notices" ? "active" : ""}" data-tab="notices">Notices</button>
        </div>

        <div id="portal-tab-content"></div>
      `;

      const childSel = document.getElementById("portal-child-sel");
      if (childSel) {
        childSel.onchange = (e) => { state.selectedStudentId = e.target.value; loadPortal(); };
      }

      const content = document.getElementById("portal-tab-content");
      function renderPortalTab() {
        if (state.tab === "attendance") {
          content.innerHTML = `
            <div class="card">
              <div class="card-header">
                <h3 class="card-title">Recent Attendance Log</h3>
                <span>Present: <strong>${selected.attendance_summary.present_days}</strong> • Absent: <strong style="color:var(--danger);">${selected.attendance_summary.absent_days}</strong> • Late: <strong>${selected.attendance_summary.late_days}</strong></span>
              </div>
              <table class="data-table">
                <thead><tr><th>Date</th><th>Status</th><th>Remarks</th></tr></thead>
                <tbody>
                  ${selected.attendance_records
                    .map((a) => `<tr><td>${BPS.esc(a.attendance_date)}</td><td>${BPS.ui.badge(a.status)}</td><td>${BPS.esc(a.remarks || "-")}</td></tr>`)
                    .join("") || `<tr><td colspan="3">No attendance records yet.</td></tr>`}
                </tbody>
              </table>
            </div>
          `;
        } else if (state.tab === "fees") {
          content.innerHTML = `
            <div class="card">
              <div class="card-header"><h3 class="card-title">Fee Invoices</h3></div>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Invoice No</th><th>Title</th><th>Net Amount</th><th>Paid</th><th>Balance</th><th>Due Date</th><th>Status</th></tr></thead>
                  <tbody>
                    ${selected.invoices
                      .map((inv) => {
                        const bal = Math.max(0, inv.net_amount - inv.paid_amount);
                        return `
                          <tr>
                            <td><strong>${BPS.esc(inv.invoice_no)}</strong></td>
                            <td>${BPS.esc(inv.title)}</td>
                            <td>${BPS.money(inv.net_amount)}</td>
                            <td>${BPS.money(inv.paid_amount)}</td>
                            <td style="color:${bal > 0 ? "var(--danger)" : "var(--success)"};font-weight:700;">${BPS.money(bal)}</td>
                            <td>${BPS.esc(inv.due_date)}</td>
                            <td>${BPS.ui.badge(inv.status)}</td>
                          </tr>`;
                      })
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Payment Receipts</h3></div>
              <table class="data-table">
                <thead><tr><th>Receipt No</th><th>Date</th><th>Invoice</th><th>Method</th><th>Amount</th><th>Receipt</th></tr></thead>
                <tbody>
                  ${selected.payments
                    .map(
                      (p) => `
                    <tr>
                      <td><span class="badge badge-blue">${BPS.esc(p.receipt_no)}</span></td>
                      <td>${BPS.esc(p.payment_date)}</td>
                      <td>${BPS.esc(p.invoice_title)}</td>
                      <td>${BPS.esc(p.payment_method)}</td>
                      <td><strong>${BPS.money(p.amount_paid)}</strong></td>
                      <td><button class="btn btn-secondary btn-sm" onclick="BPS.ui.showReceiptModal(${p.id})">View / Print</button></td>
                    </tr>`
                    )
                    .join("") || `<tr><td colspan="6">No receipts recorded yet.</td></tr>`}
                </tbody>
              </table>
            </div>
          `;
        } else if (state.tab === "results") {
          content.innerHTML = selected.exam_results.length
            ? selected.exam_results
                .map(
                  (ex) => `
                <div class="card">
                  <div class="card-header">
                    <div>
                      <h3 class="card-title">${BPS.esc(ex.exam_name)}</h3>
                      <small style="color:var(--text-muted);">${BPS.esc(ex.exam_type)} • ${BPS.esc(ex.start_date)}</small>
                    </div>
                    <div style="display:flex;gap:10px;align-items:center;">
                      <span class="badge badge-green">${ex.percentage}% (${BPS.esc(ex.overall_grade)})</span>
                      <button class="btn btn-primary btn-sm" onclick="BPS.ui.showReportCardModal(${ex.exam_id}, ${st.id})">Official Report Card</button>
                    </div>
                  </div>
                  <table class="data-table">
                    <thead><tr><th>Subject</th><th>Obtained</th><th>Max</th><th>Grade</th><th>Remarks</th></tr></thead>
                    <tbody>
                      ${ex.subjects
                        .map(
                          (sub) => `
                        <tr>
                          <td><strong>${BPS.esc(sub.subject_name)}</strong> (${BPS.esc(sub.subject_code)})</td>
                          <td>${sub.is_absent ? "AB" : sub.marks_obtained}</td>
                          <td>${sub.max_marks}</td>
                          <td>${BPS.ui.badge(sub.grade)}</td>
                          <td>${BPS.esc(sub.remarks || "-")}</td>
                        </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>`
                )
                .join("")
            : `<div class="card"><p style="color:var(--text-muted);">No exam results published yet.</p></div>`;
        } else if (state.tab === "timetable") {
          const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
          const periods = [...new Set(selected.timetable.map((t) => t.period_number))].sort((a, b) => a - b);
          content.innerHTML = `
            <div class="card">
              <div class="card-header"><h3 class="card-title">Weekly Class Timetable (${BPS.esc(st.class_name)} - ${BPS.esc(st.section_name)})</h3></div>
              <div class="table-wrap">
                <table class="data-table">
                  <thead><tr><th>Period</th>${days.map((d) => `<th>${d}</th>`).join("")}</tr></thead>
                  <tbody>
                    ${periods
                      .map((p) => {
                        const samp = selected.timetable.find((x) => x.period_number === p);
                        return `
                          <tr>
                            <td><strong>Period ${p}</strong><div style="font-size:11px;color:var(--text-muted);">${samp ? `${samp.start_time}-${samp.end_time}` : ""}</div></td>
                            ${days
                              .map((d) => {
                                const slot = selected.timetable.find((x) => x.day_of_week === d && x.period_number === p);
                                return slot
                                  ? `<td><strong>${BPS.esc(slot.subject_name)}</strong><div style="font-size:11px;color:var(--text-muted);">${BPS.esc(slot.teacher_name || "")}</div></td>`
                                  : `<td style="color:#cbd5e1;">—</td>`;
                              })
                              .join("")}
                          </tr>`;
                      })
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
          `;
        } else if (state.tab === "notices") {
          content.innerHTML = selected.notices
            .map(
              (n) => `
              <div class="card" style="border-left:4px solid var(--blue-600);">
                <div style="display:flex;justify-content:space-between;">
                  <h3 style="margin:0;font-size:16px;color:var(--blue-900);">${BPS.esc(n.title)}</h3>
                  ${BPS.ui.badge(n.priority)}
                </div>
                <div style="font-size:12px;color:var(--text-muted);margin:4px 0 8px;">${BPS.esc(n.publish_date)} • Audience: ${BPS.esc(n.target_audience)}</div>
                <p style="margin:0;white-space:pre-line;">${BPS.esc(n.content)}</p>
              </div>`
            )
            .join("");
        }
      }

      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.onclick = () => {
          document.querySelectorAll(".tab-btn").forEach((x) => x.classList.remove("active"));
          b.classList.add("active");
          state.tab = b.dataset.tab;
          renderPortalTab();
        };
      });

      renderPortalTab();
    } catch (err) {
      container.innerHTML = `<div class="card" style="color:var(--danger);">${BPS.esc(err.message)}</div>`;
    }
  }

  await loadPortal();
};
