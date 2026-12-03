window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.exams = async function (container) {
  const role = BPS.state.user.role;
  const isAdmin = ["super_admin", "school_admin"].includes(role);
  const canEnterMarks = ["super_admin", "school_admin", "teacher"].includes(role);
  const state = {
    tab: "exams",
    exams: [],
    classes: [],
    subjects: [],
    selectedExamId: "",
    selectedClassId: "",
    selectedSubjectId: "",
    marksDraft: {},
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Exams & Result System</h2>
        <p>Create exams & schedules, enter marks with auto-grading, view class result sheets, and print report cards</p>
      </div>
      ${isAdmin ? `<button class="btn btn-primary" id="btn-create-exam">+ Create Exam</button>` : ""}
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="exams">Exams & Schedules</button>
      ${canEnterMarks ? `<button class="tab-btn" data-tab="marks">Enter Marks</button>` : ""}
      ${canEnterMarks ? `<button class="tab-btn" data-tab="results">Class Result Sheets & Report Cards</button>` : ""}
    </div>

    <div id="exam-tab-body">Loading...</div>
  `;

  async function loadReference() {
    const [exRes, clsRes, subRes] = await Promise.all([
      BPS.api("/api/exams"),
      BPS.api("/api/classes"),
      BPS.api("/api/subjects"),
    ]);
    state.exams = exRes.exams || [];
    state.classes = clsRes.classes || [];
    state.subjects = subRes.subjects || [];
    if (!state.selectedExamId && state.exams.length) state.selectedExamId = String(state.exams[0].id);
    if (!state.selectedClassId && state.classes.length) state.selectedClassId = String(state.classes[0].id);
    if (!state.selectedSubjectId && state.subjects.length) state.selectedSubjectId = String(state.subjects[0].id);
  }

  function calcLiveGrade(marks, max, isAbsent) {
    if (isAbsent) return "AB";
    const pct = max > 0 ? (marks / max) * 100 : 0;
    if (pct >= 90) return "A+";
    if (pct >= 80) return "A";
    if (pct >= 70) return "B+";
    if (pct >= 60) return "B";
    if (pct >= 50) return "C";
    if (pct >= 33) return "D";
    return "F";
  }

  async function renderTab() {
    await loadReference();
    const body = document.getElementById("exam-tab-body");

    if (state.tab === "exams") {
      const schedRes = state.selectedExamId ? await BPS.api(`/api/exams/${state.selectedExamId}/schedules`) : { schedules: [] };
      body.innerHTML = `
        <div class="card">
          <div class="card-header"><h3 class="card-title">Examinations</h3></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Exam Name</th><th>Type</th><th>Dates</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                ${state.exams
                  .map(
                    (ex) => `
                  <tr>
                    <td><strong>${BPS.esc(ex.name)}</strong><div style="font-size:12px;color:var(--text-muted);">${BPS.esc(ex.description || "")}</div></td>
                    <td>${BPS.esc(ex.exam_type)}</td>
                    <td>${BPS.esc(ex.start_date)} to ${BPS.esc(ex.end_date)}</td>
                    <td>${BPS.ui.badge(ex.status)}</td>
                    <td>
                      <div style="display:flex;gap:6px;flex-wrap:wrap;">
                        <button class="btn btn-outline btn-sm" onclick="BPS.modules._selectExamSched(${ex.id})">View Schedule</button>
                        ${isAdmin ? `<button class="btn btn-secondary btn-sm" onclick="BPS.modules._examStatus(${ex.id}, '${BPS.esc(ex.name)}', '${BPS.esc(ex.exam_type)}', '${BPS.esc(ex.start_date)}', '${BPS.esc(ex.end_date)}', '${BPS.esc(ex.status)}')">Edit</button>` : ""}
                      </div>
                    </td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Exam Subject Schedules</h3>
            <div style="display:flex;gap:8px;align-items:center;">
              <select class="form-control" id="sched-exam-sel">
                ${state.exams.map((ex) => `<option value="${ex.id}" ${String(ex.id) === String(state.selectedExamId) ? "selected" : ""}>${BPS.esc(ex.name)}</option>`).join("")}
              </select>
              ${canEnterMarks ? `<button class="btn btn-primary btn-sm" id="btn-add-sched">+ Schedule Subject</button>` : ""}
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Class</th><th>Subject</th><th>Exam Date</th><th>Max Marks</th><th>Pass Marks</th><th>Room</th></tr></thead>
              <tbody>
                ${schedRes.schedules
                  .map(
                    (sc) => `
                  <tr>
                    <td><strong>${BPS.esc(sc.class_name)}</strong></td>
                    <td>${BPS.esc(sc.subject_name)} (${BPS.esc(sc.subject_code)})</td>
                    <td>${BPS.esc(sc.exam_date)}</td>
                    <td>${sc.max_marks}</td>
                    <td>${sc.pass_marks}</td>
                    <td>${BPS.esc(sc.room_number || "-")}</td>
                  </tr>`
                  )
                  .join("") || `<tr><td colspan="6">No subjects scheduled for this exam yet.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      `;

      document.getElementById("sched-exam-sel").onchange = (e) => { state.selectedExamId = e.target.value; renderTab(); };
      const addSched = document.getElementById("btn-add-sched");
      if (addSched) addSched.onclick = openAddScheduleModal;
    } else if (state.tab === "marks") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <select class="form-control" id="mk-exam">${state.exams.map((ex) => `<option value="${ex.id}" ${String(ex.id) === String(state.selectedExamId) ? "selected" : ""}>${BPS.esc(ex.name)}</option>`).join("")}</select>
            <select class="form-control" id="mk-class">${state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === String(state.selectedClassId) ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}</select>
            <select class="form-control" id="mk-subject">${state.subjects.map((s) => `<option value="${s.id}" ${String(s.id) === String(state.selectedSubjectId) ? "selected" : ""}>${BPS.esc(s.name)}</option>`).join("")}</select>
            <button class="btn btn-primary" id="btn-save-marks">Save Marks & Auto-Grade</button>
          </div>
          <div id="mk-meta" style="margin-bottom:10px;font-size:13px;color:var(--blue-800);font-weight:600;"></div>
          <div class="table-wrap" id="mk-grid">Loading marks sheet...</div>
        </div>
      `;

      async function loadMarksGrid() {
        if (!state.selectedExamId || !state.selectedClassId || !state.selectedSubjectId) return;
        const qs = BPS.buildQuery({ class_id: state.selectedClassId, subject_id: state.selectedSubjectId });
        const data = await BPS.api(`/api/exams/${state.selectedExamId}/marks${qs}`);
        state.maxMarks = data.max_marks;
        state.marksDraft = {};
        document.getElementById("mk-meta").textContent = `Maximum Marks: ${data.max_marks} | Passing Marks: ${data.pass_marks}`;

        const wrap = document.getElementById("mk-grid");
        if (!data.students.length) {
          wrap.innerHTML = `<p style="padding:16px;color:var(--text-muted);">No active students in this class.</p>`;
          return;
        }
        data.students.forEach((st) => {
          state.marksDraft[st.student_id] = {
            student_id: st.student_id,
            marks_obtained: st.marks_obtained ?? 0,
            is_absent: Boolean(st.is_absent),
            remarks: st.remarks || "",
          };
        });

        wrap.innerHTML = `
          <table class="data-table">
            <thead><tr><th>Roll</th><th>Student</th><th>Section</th><th>Absent</th><th>Marks (/${data.max_marks})</th><th>Auto Grade</th><th>Remarks</th></tr></thead>
            <tbody>
              ${data.students
                .map((st) => {
                  const d = state.marksDraft[st.student_id];
                  const g = calcLiveGrade(d.marks_obtained, data.max_marks, d.is_absent);
                  return `
                    <tr>
                      <td>#${BPS.esc(st.roll_number)}</td>
                      <td><strong>${BPS.esc(st.full_name)}</strong> (${BPS.esc(st.admission_no)})</td>
                      <td>Sec ${BPS.esc(st.section_name)}</td>
                      <td><input type="checkbox" class="mk-abs" data-sid="${st.student_id}" ${d.is_absent ? "checked" : ""} /></td>
                      <td><input type="number" step="0.5" min="0" max="${data.max_marks}" class="form-control mk-val" data-sid="${st.student_id}" value="${d.marks_obtained}" ${d.is_absent ? "disabled" : ""} style="width:105px;padding:5px 8px;" /></td>
                      <td class="mk-grade-cell" data-sid="${st.student_id}">${BPS.ui.badge(g)}</td>
                      <td><input class="form-control mk-rem" data-sid="${st.student_id}" value="${BPS.esc(d.remarks)}" placeholder="Optional..." style="padding:5px 8px;" /></td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;

        wrap.querySelectorAll(".mk-val").forEach((inp) => {
          inp.oninput = () => {
            const sid = inp.dataset.sid;
            const val = Number(inp.value || 0);
            state.marksDraft[sid].marks_obtained = val;
            const grade = calcLiveGrade(val, state.maxMarks, state.marksDraft[sid].is_absent);
            wrap.querySelector(`.mk-grade-cell[data-sid="${sid}"]`).innerHTML = BPS.ui.badge(grade);
          };
        });
        wrap.querySelectorAll(".mk-abs").forEach((chk) => {
          chk.onchange = () => {
            const sid = chk.dataset.sid;
            state.marksDraft[sid].is_absent = chk.checked;
            const valInp = wrap.querySelector(`.mk-val[data-sid="${sid}"]`);
            valInp.disabled = chk.checked;
            const grade = calcLiveGrade(state.marksDraft[sid].marks_obtained, state.maxMarks, chk.checked);
            wrap.querySelector(`.mk-grade-cell[data-sid="${sid}"]`).innerHTML = BPS.ui.badge(grade);
          };
        });
        wrap.querySelectorAll(".mk-rem").forEach((inp) => {
          inp.oninput = () => { state.marksDraft[inp.dataset.sid].remarks = inp.value; };
        });
      }

      document.getElementById("mk-exam").onchange = (e) => { state.selectedExamId = e.target.value; loadMarksGrid(); };
      document.getElementById("mk-class").onchange = (e) => { state.selectedClassId = e.target.value; loadMarksGrid(); };
      document.getElementById("mk-subject").onchange = (e) => { state.selectedSubjectId = e.target.value; loadMarksGrid(); };
      document.getElementById("btn-save-marks").onclick = async () => {
        try {
          const res = await BPS.api(`/api/exams/${state.selectedExamId}/marks`, {
            method: "POST",
            body: {
              subject_id: Number(state.selectedSubjectId),
              max_marks: state.maxMarks,
              records: Object.values(state.marksDraft),
            },
          });
          BPS.toast(res.message, "success");
          loadMarksGrid();
        } catch (err) { BPS.toast(err.message, "error"); }
      };
      await loadMarksGrid();
    } else if (state.tab === "results") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <select class="form-control" id="res-exam">${state.exams.map((ex) => `<option value="${ex.id}" ${String(ex.id) === String(state.selectedExamId) ? "selected" : ""}>${BPS.esc(ex.name)}</option>`).join("")}</select>
            <select class="form-control" id="res-class"><option value="">All Classes</option>${state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === String(state.selectedClassId) ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}</select>
          </div>
          <div class="table-wrap" id="res-table">Loading result sheet...</div>
        </div>
      `;

      async function loadResults() {
        const qs = BPS.buildQuery({ class_id: document.getElementById("res-class").value });
        const { results } = await BPS.api(`/api/exams/${state.selectedExamId}/results${qs}`);
        const wrap = document.getElementById("res-table");
        if (!results.length) {
          wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No marks entered for this exam & class yet.</p>`;
          return;
        }
        wrap.innerHTML = `
          <table class="data-table">
            <thead><tr><th>Rank</th><th>Roll</th><th>Student</th><th>Class</th><th>Obtained</th><th>Total</th><th>%</th><th>Grade</th><th>Status</th><th>Report Card</th></tr></thead>
            <tbody>
              ${results
                .map(
                  (r) => `
                <tr>
                  <td><span class="badge badge-blue">#${r.rank}</span></td>
                  <td>#${BPS.esc(r.roll_number)}</td>
                  <td><strong>${BPS.esc(r.full_name)}</strong> (${BPS.esc(r.admission_no)})</td>
                  <td>${BPS.esc(r.class_name)} - ${BPS.esc(r.section_name)}</td>
                  <td><strong>${r.total_obtained}</strong></td>
                  <td>${r.total_max}</td>
                  <td><strong>${r.percentage}%</strong></td>
                  <td>${BPS.ui.badge(r.overall_grade)}</td>
                  <td>${BPS.ui.badge(r.result_status)}</td>
                  <td><button class="btn btn-secondary btn-sm" onclick="BPS.ui.showReportCardModal(${state.selectedExamId}, ${r.student_id})">Report Card</button></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }
      document.getElementById("res-exam").onchange = (e) => { state.selectedExamId = e.target.value; loadResults(); };
      document.getElementById("res-class").onchange = (e) => { state.selectedClassId = e.target.value; loadResults(); };
      await loadResults();
    }
  }

  function openAddScheduleModal() {
    BPS.ui.openModal({
      title: "Schedule Exam Subject",
      bodyHtml: `
        <form id="sched-form">
          <div class="form-group"><label>Class *</label><select class="form-control" name="class_id">${state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("")}</select></div>
          <div class="form-group"><label>Subject *</label><select class="form-control" name="subject_id">${state.subjects.map((s) => `<option value="${s.id}">${BPS.esc(s.name)}</option>`).join("")}</select></div>
          <div class="form-group"><label>Exam Date *</label><input type="date" class="form-control" name="exam_date" required value="${BPS.today()}" /></div>
          <div class="form-grid">
            <div class="form-group"><label>Max Marks *</label><input type="number" class="form-control" name="max_marks" required value="100" /></div>
            <div class="form-group"><label>Pass Marks *</label><input type="number" class="form-control" name="pass_marks" required value="33" /></div>
          </div>
          <div class="form-group"><label>Room / Hall</label><input class="form-control" name="room_number" placeholder="e.g. Hall A" /></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-sched">Save Schedule</button>`,
    });
    document.getElementById("btn-save-sched").onclick = async () => {
      const form = document.getElementById("sched-form");
      if (!form.reportValidity()) return;
      try {
        await BPS.api(`/api/exams/${state.selectedExamId}/schedules`, {
          method: "POST",
          body: Object.fromEntries(new FormData(form).entries()),
        });
        BPS.toast("Exam subject scheduled!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  }

  BPS.modules._selectExamSched = (exId) => { state.selectedExamId = String(exId); renderTab(); };
  BPS.modules._examStatus = (id, name, type, start, end, status) => {
    BPS.ui.openModal({
      title: `Edit Exam — ${name}`,
      bodyHtml: `
        <form id="exam-edit-form">
          <div class="form-group"><label>Exam Name *</label><input class="form-control" name="name" required value="${BPS.esc(name)}" /></div>
          <div class="form-group"><label>Type</label><select class="form-control" name="exam_type">${["Unit Test", "Mid-Term", "Final", "Practical", "Term"].map((t) => `<option ${t === type ? "selected" : ""}>${t}</option>`).join("")}</select></div>
          <div class="form-grid">
            <div class="form-group"><label>Start Date</label><input type="date" class="form-control" name="start_date" value="${start}" /></div>
            <div class="form-group"><label>End Date</label><input type="date" class="form-control" name="end_date" value="${end}" /></div>
          </div>
          <div class="form-group"><label>Status</label><select class="form-control" name="status">${["Upcoming", "Ongoing", "Completed", "Published"].map((s) => `<option ${s === status ? "selected" : ""}>${s}</option>`).join("")}</select></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-upd-exam">Update</button>`,
    });
    document.getElementById("btn-upd-exam").onclick = async () => {
      try {
        await BPS.api(`/api/exams/${id}`, { method: "PUT", body: Object.fromEntries(new FormData(document.getElementById("exam-edit-form")).entries()) });
        BPS.toast("Exam updated!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  };

  if (isAdmin) {
    document.getElementById("btn-create-exam").onclick = () => {
      BPS.ui.openModal({
        title: "Create New Exam",
        bodyHtml: `
          <form id="exam-create-form">
            <div class="form-group"><label>Exam Name *</label><input class="form-control" name="name" required placeholder="e.g. First Unit Test 2026" /></div>
            <div class="form-group"><label>Exam Type</label><select class="form-control" name="exam_type"><option>Term</option><option>Unit Test</option><option>Mid-Term</option><option>Final</option><option>Practical</option></select></div>
            <div class="form-grid">
              <div class="form-group"><label>Start Date *</label><input type="date" class="form-control" name="start_date" required value="${BPS.today()}" /></div>
              <div class="form-group"><label>End Date *</label><input type="date" class="form-control" name="end_date" required value="${BPS.today()}" /></div>
            </div>
            <div class="form-group"><label>Description</label><input class="form-control" name="description" /></div>
          </form>
        `,
        footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-new-exam">Create Exam</button>`,
      });
      document.getElementById("btn-save-new-exam").onclick = async () => {
        const form = document.getElementById("exam-create-form");
        if (!form.reportValidity()) return;
        try {
          await BPS.api("/api/exams", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
          BPS.toast("Exam created!", "success");
          BPS.ui.closeModal();
          renderTab();
        } catch (err) { BPS.toast(err.message, "error"); }
      };
    };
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
