window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.attendance = async function (container) {
  const isAdmin = ["super_admin", "school_admin"].includes(BPS.state.user.role);
  const state = {
    tab: "daily",
    date: BPS.today(),
    month: BPS.currentMonth(),
    class_id: "",
    section_id: "",
    classes: [],
    studentDraft: {},
    teacherDraft: {},
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Attendance Management</h2>
        <p>Track daily student & teacher attendance, absent alerts, and monthly summaries</p>
      </div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="daily">Daily Student Attendance</button>
      <button class="tab-btn" data-tab="absent">Absent Student List</button>
      <button class="tab-btn" data-tab="monthly">Monthly Attendance Report</button>
      <button class="tab-btn" data-tab="teachers">Teacher Attendance</button>
    </div>

    <div id="att-tab-body">Loading...</div>
  `;

  const clsRes = await BPS.api("/api/classes");
  state.classes = clsRes.classes || [];
  if (state.classes.length) {
    state.class_id = String(state.classes[0].id);
  }

  function classOptions(includeAll = false) {
    return (
      (includeAll ? `<option value="">All Classes</option>` : "") +
      state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === String(state.class_id) ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")
    );
  }

  function sectionOptions(classId) {
    const cls = state.classes.find((c) => String(c.id) === String(classId));
    return (
      `<option value="">All Sections</option>` +
      (cls ? cls.sections.map((s) => `<option value="${s.id}" ${String(s.id) === String(state.section_id) ? "selected" : ""}>Section ${BPS.esc(s.name)}</option>`).join("") : "")
    );
  }

  async function renderTab() {
    const body = document.getElementById("att-tab-body");

    if (state.tab === "daily") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input type="date" class="form-control" id="att-date" value="${state.date}" />
            <select class="form-control" id="att-cls">${classOptions(true)}</select>
            <select class="form-control" id="att-sec">${sectionOptions(state.class_id)}</select>
            <button class="btn btn-secondary" id="btn-mark-all-present">Mark All Present</button>
            <button class="btn btn-primary" id="btn-save-att">Save Attendance</button>
          </div>
          <div class="table-wrap" id="att-daily-table">Loading sheet...</div>
        </div>
      `;

      async function loadDailySheet() {
        const qs = BPS.buildQuery({ date: state.date, class_id: state.class_id, section_id: state.section_id });
        const { records } = await BPS.api(`/api/attendance/students${qs}`);
        state.studentDraft = {};
        records.forEach((r) => {
          state.studentDraft[r.student_id] = {
            student_id: r.student_id,
            status: r.status || "Present",
            remarks: r.remarks || "",
          };
        });

        const wrap = document.getElementById("att-daily-table");
        if (!records.length) {
          wrap.innerHTML = `<p style="color:var(--text-muted);padding:16px;">No active students in this class/section.</p>`;
          return;
        }
        wrap.innerHTML = `
          <table class="data-table">
            <thead>
              <tr><th>Roll No</th><th>Student</th><th>Class / Sec</th><th>Status</th><th>Remarks</th></tr>
            </thead>
            <tbody>
              ${records
                .map((r) => {
                  const st = state.studentDraft[r.student_id].status;
                  return `
                    <tr>
                      <td><strong>#${BPS.esc(r.roll_number)}</strong></td>
                      <td><strong>${BPS.esc(r.full_name)}</strong> <span style="color:var(--text-muted);font-size:12px;">(${BPS.esc(r.admission_no)})</span></td>
                      <td>${BPS.esc(r.class_name)} - ${BPS.esc(r.section_name)}</td>
                      <td>
                        <div class="att-pill-group" data-sid="${r.student_id}">
                          ${["Present", "Absent", "Late", "Excused"]
                            .map(
                              (opt) =>
                                `<button type="button" class="att-pill ${st === opt ? "active-" + opt : ""}" data-status="${opt}">${opt}</button>`
                            )
                            .join("")}
                        </div>
                      </td>
                      <td><input class="form-control att-rem-input" data-sid="${r.student_id}" value="${BPS.esc(r.remarks || "")}" placeholder="Optional note..." style="padding:5px 8px;" /></td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;

        wrap.querySelectorAll(".att-pill").forEach((btn) => {
          btn.onclick = () => {
            const group = btn.closest(".att-pill-group");
            const sid = group.dataset.sid;
            const status = btn.dataset.status;
            state.studentDraft[sid].status = status;
            group.querySelectorAll(".att-pill").forEach((b) => {
              b.className = "att-pill" + (b.dataset.status === status ? ` active-${status}` : "");
            });
          };
        });
        wrap.querySelectorAll(".att-rem-input").forEach((inp) => {
          inp.oninput = () => { state.studentDraft[inp.dataset.sid].remarks = inp.value; };
        });
      }

      document.getElementById("att-date").onchange = (e) => { state.date = e.target.value; loadDailySheet(); };
      document.getElementById("att-cls").onchange = (e) => {
        state.class_id = e.target.value;
        state.section_id = "";
        document.getElementById("att-sec").innerHTML = sectionOptions(state.class_id);
        loadDailySheet();
      };
      document.getElementById("att-sec").onchange = (e) => { state.section_id = e.target.value; loadDailySheet(); };
      document.getElementById("btn-mark-all-present").onclick = () => {
        Object.values(state.studentDraft).forEach((rec) => { rec.status = "Present"; });
        document.querySelectorAll(".att-pill-group").forEach((g) => {
          g.querySelectorAll(".att-pill").forEach((b) => {
            b.className = "att-pill" + (b.dataset.status === "Present" ? " active-Present" : "");
          });
        });
      };
      document.getElementById("btn-save-att").onclick = async () => {
        const records = Object.values(state.studentDraft);
        if (!records.length) return;
        try {
          const res = await BPS.api("/api/attendance/students", {
            method: "POST",
            body: { date: state.date, records },
          });
          BPS.toast(res.message, "success");
        } catch (err) {
          BPS.toast(err.message, "error");
        }
      };

      await loadDailySheet();
    } else if (state.tab === "absent") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input type="date" class="form-control" id="abs-date" value="${state.date}" />
            <select class="form-control" id="abs-cls">${classOptions(true)}</select>
            <input type="text" class="form-control search-input" id="abs-search" placeholder="Search absent student..." />
          </div>
          <div class="table-wrap" id="abs-table">Loading...</div>
        </div>
      `;
      async function loadAbsent() {
        const qs = BPS.buildQuery({
          date: state.date,
          class_id: state.class_id,
          search: document.getElementById("abs-search").value,
        });
        const { absent_students } = await BPS.api(`/api/attendance/absent${qs}`);
        const wrap = document.getElementById("abs-table");
        if (!absent_students.length) {
          wrap.innerHTML = `<p style="padding:20px;color:var(--success);text-align:center;font-weight:600;">Zero absent or late students recorded for ${BPS.esc(state.date)}.</p>`;
          return;
        }
        wrap.innerHTML = `
          <table class="data-table">
            <thead><tr><th>Student</th><th>Class</th><th>Status</th><th>Guardian</th><th>Guardian Phone</th><th>Remarks</th></tr></thead>
            <tbody>
              ${absent_students
                .map(
                  (a) => `
                <tr>
                  <td><strong>${BPS.esc(a.full_name)}</strong> (${BPS.esc(a.admission_no)})</td>
                  <td>${BPS.esc(a.class_name)} - ${BPS.esc(a.section_name)}</td>
                  <td>${BPS.ui.badge(a.status)}</td>
                  <td>${BPS.esc(a.guardian_name)}</td>
                  <td><strong>${BPS.esc(a.guardian_phone)}</strong></td>
                  <td>${BPS.esc(a.remarks || "-")}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }
      document.getElementById("abs-date").onchange = (e) => { state.date = e.target.value; loadAbsent(); };
      document.getElementById("abs-cls").onchange = (e) => { state.class_id = e.target.value; loadAbsent(); };
      document.getElementById("abs-search").oninput = loadAbsent;
      await loadAbsent();
    } else if (state.tab === "monthly") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input type="month" class="form-control" id="mon-month" value="${state.month}" />
            <select class="form-control" id="mon-cls">${classOptions(true)}</select>
          </div>
          <div class="table-wrap" id="mon-table">Loading...</div>
        </div>
      `;
      async function loadMonthly() {
        const qs = BPS.buildQuery({ month: state.month, class_id: state.class_id });
        const { summary } = await BPS.api(`/api/attendance/monthly${qs}`);
        const wrap = document.getElementById("mon-table");
        wrap.innerHTML = `
          <table class="data-table">
            <thead><tr><th>Roll</th><th>Student</th><th>Class</th><th>Total Days</th><th>Present</th><th>Absent</th><th>Late</th><th>Attendance %</th></tr></thead>
            <tbody>
              ${summary
                .map(
                  (r) => `
                <tr>
                  <td>#${BPS.esc(r.roll_number)}</td>
                  <td><strong>${BPS.esc(r.full_name)}</strong> (${BPS.esc(r.admission_no)})</td>
                  <td>${BPS.esc(r.class_name)} - ${BPS.esc(r.section_name)}</td>
                  <td>${r.total_marked}</td>
                  <td style="color:var(--success);font-weight:700;">${r.present_days}</td>
                  <td style="color:var(--danger);font-weight:700;">${r.absent_days}</td>
                  <td style="color:var(--warning);font-weight:700;">${r.late_days}</td>
                  <td><span class="badge ${r.percentage >= 75 ? "badge-green" : "badge-red"}">${r.percentage}%</span></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }
      document.getElementById("mon-month").onchange = (e) => { state.month = e.target.value; loadMonthly(); };
      document.getElementById("mon-cls").onchange = (e) => { state.class_id = e.target.value; loadMonthly(); };
      await loadMonthly();
    } else if (state.tab === "teachers") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input type="date" class="form-control" id="t-att-date" value="${state.date}" />
            ${isAdmin ? `<button class="btn btn-primary" id="btn-save-t-att">Save Teacher Attendance</button>` : ""}
          </div>
          <div class="table-wrap" id="t-att-table">Loading...</div>
        </div>
      `;
      async function loadTeacherAtt() {
        const { records } = await BPS.api(`/api/attendance/teachers?date=${state.date}`);
        state.teacherDraft = {};
        records.forEach((r) => {
          state.teacherDraft[r.teacher_id] = {
            teacher_id: r.teacher_id,
            status: r.status || "Present",
            check_in_time: r.check_in_time || "08:00",
            remarks: r.remarks || "",
          };
        });
        const wrap = document.getElementById("t-att-table");
        wrap.innerHTML = `
          <table class="data-table">
            <thead><tr><th>Emp Code</th><th>Teacher</th><th>Specialization</th><th>Status</th><th>Check-In</th><th>Remarks</th></tr></thead>
            <tbody>
              ${records
                .map((r) => {
                  const st = state.teacherDraft[r.teacher_id].status;
                  return `
                    <tr>
                      <td><span class="badge badge-blue">${BPS.esc(r.employee_code)}</span></td>
                      <td><strong>${BPS.esc(r.full_name)}</strong></td>
                      <td>${BPS.esc(r.specialization)}</td>
                      <td>
                        ${
                          isAdmin
                            ? `<div class="att-pill-group" data-tid="${r.teacher_id}">
                                ${["Present", "Absent", "Late", "Leave"]
                                  .map((opt) => `<button type="button" class="att-pill ${st === opt ? "active-" + opt : ""}" data-status="${opt}">${opt}</button>`)
                                  .join("")}
                              </div>`
                            : BPS.ui.badge(st)
                        }
                      </td>
                      <td><input type="time" class="form-control t-in-time" data-tid="${r.teacher_id}" value="${BPS.esc(state.teacherDraft[r.teacher_id].check_in_time)}" ${isAdmin ? "" : "disabled"} style="padding:5px 8px;" /></td>
                      <td><input class="form-control t-rem" data-tid="${r.teacher_id}" value="${BPS.esc(r.remarks || "")}" ${isAdmin ? "" : "disabled"} style="padding:5px 8px;" /></td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;
        if (isAdmin) {
          wrap.querySelectorAll(".att-pill").forEach((btn) => {
            btn.onclick = () => {
              const g = btn.closest(".att-pill-group");
              const tid = g.dataset.tid;
              const status = btn.dataset.status;
              state.teacherDraft[tid].status = status;
              g.querySelectorAll(".att-pill").forEach((b) => {
                b.className = "att-pill" + (b.dataset.status === status ? ` active-${status}` : "");
              });
            };
          });
          wrap.querySelectorAll(".t-in-time").forEach((i) => { i.onchange = () => { state.teacherDraft[i.dataset.tid].check_in_time = i.value; }; });
          wrap.querySelectorAll(".t-rem").forEach((i) => { i.oninput = () => { state.teacherDraft[i.dataset.tid].remarks = i.value; }; });
        }
      }
      document.getElementById("t-att-date").onchange = (e) => { state.date = e.target.value; loadTeacherAtt(); };
      if (isAdmin) {
        document.getElementById("btn-save-t-att").onclick = async () => {
          try {
            const res = await BPS.api("/api/attendance/teachers", {
              method: "POST",
              body: { date: state.date, records: Object.values(state.teacherDraft) },
            });
            BPS.toast(res.message, "success");
          } catch (err) { BPS.toast(err.message, "error"); }
        };
      }
      await loadTeacherAtt();
    }
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.tab = btn.dataset.tab;
      renderTab();
    };
  });

  await renderTab();
};
