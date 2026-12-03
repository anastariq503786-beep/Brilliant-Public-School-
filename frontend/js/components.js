window.BPS = window.BPS || {};

BPS.ui = {
  schoolCrest(size = 34) {
    return `
      <svg width="${size}" height="${size}" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M24 4L42 11V23C42 33.5 34.3 41.9 24 44C13.7 41.9 6 33.5 6 23V11L24 4Z" fill="#2563EB" stroke="#FFFFFF" stroke-width="2.5"/>
        <path d="M15 20L24 15L33 20L24 25L15 20Z" fill="#FFFFFF"/>
        <path d="M18 23.5V29.5C18 31 20.7 32.5 24 32.5C27.3 32.5 30 31 30 29.5V23.5" stroke="#DBEAFE" stroke-width="2.2" stroke-linecap="round"/>
      </svg>
    `;
  },

  badge(status) {
    const s = String(status || "");
    let cls = "badge-gray";
    if (["Paid", "Present", "Pass", "Active", "Published", "Completed"].includes(s)) cls = "badge-green";
    else if (["Partial", "Late", "Upcoming", "Ongoing", "Important", "On Leave"].includes(s)) cls = "badge-amber";
    else if (["Overdue", "Absent", "Fail", "Urgent", "Inactive", "AB", "F"].includes(s)) cls = "badge-red";
    else if (["Excused", "Leave", "Normal", "Promoted"].includes(s)) cls = "badge-blue";
    return `<span class="badge ${cls}">${BPS.esc(s)}</span>`;
  },

  avatar(name, photoUrl) {
    if (photoUrl) {
      return `<span class="avatar-circle"><img src="${BPS.esc(photoUrl)}" alt="${BPS.esc(name)}"/></span>`;
    }
    const initials = String(name || "?")
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => p[0] || "")
      .join("")
      .toUpperCase();
    return `<span class="avatar-circle">${BPS.esc(initials || "?")}</span>`;
  },

  openModal({ title, bodyHtml, footerHtml = "", wide = false }) {
    const root = document.getElementById("modal-root");
    root.innerHTML = `
      <div class="modal-backdrop" id="bps-modal-backdrop">
        <div class="modal-box ${wide ? "wide" : ""}">
          <div class="modal-header no-print">
            <h3>${BPS.esc(title)}</h3>
            <button class="btn btn-outline btn-sm" id="bps-modal-close">✕ Close</button>
          </div>
          <div class="modal-body">${bodyHtml}</div>
          ${footerHtml ? `<div class="modal-footer no-print">${footerHtml}</div>` : ""}
        </div>
      </div>
    `;
    document.getElementById("bps-modal-close").onclick = BPS.ui.closeModal;
    document.getElementById("bps-modal-backdrop").onclick = (e) => {
      if (e.target.id === "bps-modal-backdrop") BPS.ui.closeModal();
    };
  },

  closeModal() {
    const root = document.getElementById("modal-root");
    if (root) root.innerHTML = "";
  },

  async showStudentIdCard(studentId) {
    try {
      const { student: s } = await BPS.api(`/api/students/${studentId}`);
      const initials = (s.full_name || "S").split(/\s+/).slice(0, 2).map((x) => x[0]).join("").toUpperCase();
      const photoHtml = s.photo_url
        ? `<img src="${BPS.esc(s.photo_url)}" alt="${BPS.esc(s.full_name)}"/>`
        : BPS.esc(initials);

      BPS.ui.openModal({
        title: "Student Identity Card",
        bodyHtml: `
          <div class="printable-area">
            <div class="id-card-preview">
              <div class="id-card-top">
                <div style="display:flex;align-items:center;justify-content:center;gap:8px;margin-bottom:4px;">
                  ${BPS.ui.schoolCrest(26)}
                  <h4>BRILLIANT PUBLIC SCHOOL</h4>
                </div>
                <small>Official Student Identity Card • 2026-2027</small>
              </div>
              <div class="id-card-body">
                <div class="id-card-photo">${photoHtml}</div>
                <h3 style="margin:4px 0 2px;color:var(--blue-900);">${BPS.esc(s.full_name)}</h3>
                <div style="color:var(--blue-600);font-weight:700;font-size:13px;">${BPS.esc(s.class_name)} — Section ${BPS.esc(s.section_name)}</div>
                <div class="id-card-meta">
                  <div><span>Admission No:</span><strong>${BPS.esc(s.admission_no)}</strong></div>
                  <div><span>Roll Number:</span><strong>${BPS.esc(s.roll_number)}</strong></div>
                  <div><span>Date of Birth:</span><strong>${BPS.esc(s.dob)}</strong></div>
                  <div><span>Blood Group:</span><strong>${BPS.esc(s.blood_group || "N/A")}</strong></div>
                  <div><span>Guardian:</span><strong>${BPS.esc(s.guardian_name)}</strong></div>
                  <div><span>Emergency Ph:</span><strong>${BPS.esc(s.guardian_phone)}</strong></div>
                </div>
              </div>
              <div style="background:var(--blue-50);padding:8px 14px;display:flex;justify-content:space-between;font-size:11px;color:var(--blue-900);border-top:1px solid var(--blue-100);">
                <span>Valid: 2026-2027</span>
                <strong>Principal Signature</strong>
              </div>
            </div>
          </div>
        `,
        footerHtml: `
          <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Close</button>
          <button class="btn btn-primary" onclick="window.print()">Print ID Card</button>
        `,
      });
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  },

  async showReceiptModal(paymentId) {
    try {
      const { receipt: r, school } = await BPS.api(`/api/fees/receipt/${paymentId}`);
      const remaining = Math.max(0, (r.net_amount || 0) - (r.total_paid_on_invoice || 0));
      BPS.ui.openModal({
        title: `Fee Receipt — ${r.receipt_no}`,
        wide: true,
        bodyHtml: `
          <div class="printable-area">
            <div class="doc-sheet">
              <div class="doc-banner">
                <div style="display:flex;align-items:center;gap:12px;">
                  ${BPS.ui.schoolCrest(42)}
                  <div>
                    <h3>${BPS.esc(school.name)}</h3>
                    <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(school.address)} • ${BPS.esc(school.phone)}</div>
                  </div>
                </div>
                <div style="text-align:right;">
                  <div style="font-size:16px;font-weight:700;color:var(--blue-700);">FEE PAYMENT RECEIPT</div>
                  <div style="font-size:13px;">Receipt #: <strong>${BPS.esc(r.receipt_no)}</strong></div>
                  <div style="font-size:12px;color:var(--text-muted);">Date: ${BPS.esc(r.payment_date)}</div>
                </div>
              </div>

              <div class="grid-2" style="margin-bottom:16px;font-size:13px;">
                <div>
                  <div><strong>Student Name:</strong> ${BPS.esc(r.student_name)}</div>
                  <div><strong>Admission No:</strong> ${BPS.esc(r.admission_no)}</div>
                  <div><strong>Class / Section:</strong> ${BPS.esc(r.class_name)} - ${BPS.esc(r.section_name)} (Roll #${BPS.esc(r.roll_number)})</div>
                </div>
                <div>
                  <div><strong>Guardian:</strong> ${BPS.esc(r.guardian_name)}</div>
                  <div><strong>Invoice No:</strong> ${BPS.esc(r.invoice_no)}</div>
                  <div><strong>Payment Method:</strong> ${BPS.esc(r.payment_method)} ${r.reference_no ? "(" + BPS.esc(r.reference_no) + ")" : ""}</div>
                </div>
              </div>

              <table class="data-table" style="margin-bottom:16px;">
                <thead>
                  <tr>
                    <th>Description</th>
                    <th style="text-align:right;">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td>${BPS.esc(r.invoice_title)} (Base Fee)</td><td style="text-align:right;">${BPS.money(r.base_amount)}</td></tr>
                  ${r.discount_amount > 0 ? `<tr><td>Concession / Discount (${BPS.esc(r.discount_reason || "Approved")})</td><td style="text-align:right;color:var(--success);">- ${BPS.money(r.discount_amount)}</td></tr>` : ""}
                  ${r.late_fine > 0 ? `<tr><td>Late Fine</td><td style="text-align:right;color:var(--danger);">+ ${BPS.money(r.late_fine)}</td></tr>` : ""}
                  <tr><td><strong>Net Invoice Total</strong></td><td style="text-align:right;"><strong>${BPS.money(r.net_amount)}</strong></td></tr>
                  <tr style="background:var(--blue-50);"><td><strong>Amount Paid (This Receipt)</strong></td><td style="text-align:right;color:var(--blue-800);font-size:15px;"><strong>${BPS.money(r.amount_paid)}</strong></td></tr>
                  <tr><td>Remaining Balance on Invoice</td><td style="text-align:right;">${BPS.money(remaining)}</td></tr>
                </tbody>
              </table>

              <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:var(--text-muted);margin-top:20px;">
                <span>Collected By: ${BPS.esc(r.collected_by_name || "Accounts Office")}</span>
                <span>Authorized Stamp & Signature</span>
              </div>
            </div>
          </div>
        `,
        footerHtml: `
          <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Close</button>
          <button class="btn btn-primary" onclick="window.print()">Print Receipt</button>
        `,
      });
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  },

  async showReportCardModal(examId, studentId) {
    try {
      const data = await BPS.api(`/api/exams/${examId}/report-card/${studentId}`);
      const { school, exam, student: s, marks, summary } = data;
      const rowsHtml = marks.length
        ? marks
            .map(
              (m) => `
            <tr>
              <td>${BPS.esc(m.subject_code)}</td>
              <td><strong>${BPS.esc(m.subject_name)}</strong></td>
              <td>${m.max_marks}</td>
              <td>${m.pass_marks}</td>
              <td><strong>${m.is_absent ? "AB" : m.marks_obtained}</strong></td>
              <td>${BPS.ui.badge(m.grade)}</td>
              <td>${BPS.esc(m.remarks || "-")}</td>
            </tr>`
            )
            .join("")
        : `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);">No marks entered for this exam yet.</td></tr>`;

      BPS.ui.openModal({
        title: `Report Card — ${s.full_name}`,
        wide: true,
        bodyHtml: `
          <div class="printable-area">
            <div class="doc-sheet">
              <div class="doc-banner">
                <div style="display:flex;align-items:center;gap:12px;">
                  ${BPS.ui.schoolCrest(44)}
                  <div>
                    <h3>${BPS.esc(school.name)}</h3>
                    <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(school.motto)}</div>
                  </div>
                </div>
                <div style="text-align:right;">
                  <div style="font-size:16px;font-weight:700;color:var(--blue-700);">ACADEMIC REPORT CARD</div>
                  <div style="font-size:13px;"><strong>${BPS.esc(exam.name)}</strong></div>
                  <div style="font-size:12px;color:var(--text-muted);">Academic Year: ${BPS.esc(exam.academic_year)}</div>
                </div>
              </div>

              <div class="grid-2" style="margin-bottom:16px;font-size:13px;background:var(--blue-50);padding:12px;border-radius:8px;">
                <div>
                  <div><strong>Student Name:</strong> ${BPS.esc(s.full_name)}</div>
                  <div><strong>Admission No:</strong> ${BPS.esc(s.admission_no)}</div>
                  <div><strong>Class & Section:</strong> ${BPS.esc(s.class_name)} - ${BPS.esc(s.section_name)}</div>
                </div>
                <div>
                  <div><strong>Roll Number:</strong> ${BPS.esc(s.roll_number)}</div>
                  <div><strong>Guardian:</strong> ${BPS.esc(s.guardian_name)}</div>
                  <div><strong>Attendance:</strong> ${summary.attendance_present} / ${summary.attendance_total} Days</div>
                </div>
              </div>

              <table class="data-table" style="margin-bottom:16px;">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Subject</th>
                    <th>Max</th>
                    <th>Pass</th>
                    <th>Obtained</th>
                    <th>Grade</th>
                    <th>Remarks</th>
                  </tr>
                </thead>
                <tbody>${rowsHtml}</tbody>
              </table>

              <div class="grid-3" style="background:#f8fafc;border:1px solid var(--border);border-radius:8px;padding:12px;text-align:center;">
                <div><div style="font-size:11px;color:var(--text-muted);">TOTAL MARKS</div><strong style="font-size:18px;color:var(--blue-900);">${summary.total_obtained} / ${summary.total_max}</strong></div>
                <div><div style="font-size:11px;color:var(--text-muted);">PERCENTAGE & GRADE</div><strong style="font-size:18px;color:var(--blue-700);">${summary.percentage}% (${BPS.esc(summary.overall_grade)})</strong></div>
                <div><div style="font-size:11px;color:var(--text-muted);">FINAL RESULT</div><div style="margin-top:3px;">${BPS.ui.badge(summary.result_status)}</div></div>
              </div>

              <div style="display:flex;justify-content:space-between;margin-top:32px;font-size:12px;color:var(--text-muted);">
                <span>Class Teacher: ${BPS.esc(s.class_teacher_name || "Class Teacher")}</span>
                <span>Controller of Examinations</span>
                <span>Principal — Brilliant Public School</span>
              </div>
            </div>
          </div>
        `,
        footerHtml: `
          <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Close</button>
          <button class="btn btn-primary" onclick="window.print()">Print Report Card</button>
        `,
      });
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  },
};
