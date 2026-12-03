window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.reports = async function (container) {
  const role = BPS.state.user.role;
  const availableTypes = [];
  if (["super_admin", "school_admin", "teacher", "accountant"].includes(role)) {
    availableTypes.push({ value: "students", label: "Student Enrollment Report" });
  }
  if (["super_admin", "school_admin", "accountant"].includes(role)) {
    availableTypes.push({ value: "fees", label: "Fee Collection & Dues Report" });
  }
  if (["super_admin", "school_admin", "teacher"].includes(role)) {
    availableTypes.push({ value: "attendance", label: "Monthly Attendance Report" });
    availableTypes.push({ value: "results", label: "Exam Result Sheet Report" });
  }

  const state = {
    type: availableTypes[0] ? availableTypes[0].value : "students",
    class_id: "",
    month: BPS.currentMonth(),
    status: "",
    exam_id: "",
    classes: [],
    exams: [],
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Reports & Data Exports</h2>
        <p>Preview and export Brilliant Public School reports in PDF, Excel (.xlsx), or CSV format</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-danger" id="btn-exp-pdf">Export PDF</button>
        <button class="btn btn-success" id="btn-exp-xlsx">Export Excel (.xlsx)</button>
        <button class="btn btn-outline" id="btn-exp-csv">Export CSV</button>
      </div>
    </div>

    <div class="card">
      <div class="filter-bar">
        <select class="form-control" id="rep-type">
          ${availableTypes.map((t) => `<option value="${t.value}">${BPS.esc(t.label)}</option>`).join("")}
        </select>
        <select class="form-control" id="rep-cls"><option value="">All Classes</option></select>
        <input type="month" class="form-control" id="rep-month" value="${state.month}" />
        <select class="form-control" id="rep-status">
          <option value="">All Statuses</option>
          <option value="Active">Active (Students)</option>
          <option value="Paid">Paid (Fees)</option>
          <option value="Unpaid">Unpaid (Fees)</option>
          <option value="Overdue">Overdue (Fees)</option>
        </select>
        <select class="form-control" id="rep-exam" style="display:none;"></select>
        <button class="btn btn-primary" id="btn-rep-refresh">Generate Preview</button>
      </div>

      <div id="rep-meta" style="margin-bottom:10px;font-weight:600;color:var(--blue-900);"></div>
      <div class="table-wrap" id="rep-preview">Loading report preview...</div>
    </div>
  `;

  const [clsRes, exRes] = await Promise.all([BPS.api("/api/classes"), BPS.api("/api/exams")]);
  state.classes = clsRes.classes || [];
  state.exams = exRes.exams || [];

  document.getElementById("rep-cls").innerHTML =
    `<option value="">All Classes</option>` + state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("");
  document.getElementById("rep-exam").innerHTML =
    state.exams.map((ex) => `<option value="${ex.id}">${BPS.esc(ex.name)}</option>`).join("");
  if (state.exams.length) state.exam_id = String(state.exams[0].id);

  function syncFilterControls() {
    document.getElementById("rep-month").style.display = ["fees", "attendance"].includes(state.type) ? "inline-block" : "none";
    document.getElementById("rep-status").style.display = ["students", "fees"].includes(state.type) ? "inline-block" : "none";
    document.getElementById("rep-exam").style.display = state.type === "results" ? "inline-block" : "none";
  }

  function currentQueryParams() {
    const params = { type: state.type, class_id: state.class_id };
    if (["fees", "attendance"].includes(state.type)) params.month = state.month;
    if (["students", "fees"].includes(state.type)) params.status = state.status;
    if (state.type === "results") params.exam_id = state.exam_id;
    return params;
  }

  async function loadPreview() {
    syncFilterControls();
    const wrap = document.getElementById("rep-preview");
    const meta = document.getElementById("rep-meta");
    try {
      const qs = BPS.buildQuery(currentQueryParams());
      const data = await BPS.api(`/api/reports/data${qs}`);
      meta.textContent = `${data.title} — ${data.total} record(s)`;
      if (!data.rows.length) {
        wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No records found for this report filter.</p>`;
        return;
      }
      wrap.innerHTML = `
        <table class="data-table">
          <thead><tr>${data.headers.map((h) => `<th>${BPS.esc(h)}</th>`).join("")}</tr></thead>
          <tbody>
            ${data.rows.map((r) => `<tr>${r.map((cell) => `<td>${BPS.esc(cell)}</td>`).join("")}</tr>`).join("")}
          </tbody>
        </table>
      `;
    } catch (err) {
      wrap.innerHTML = `<p style="color:var(--danger);">${BPS.esc(err.message)}</p>`;
    }
  }

  function triggerExport(fmt) {
    const qs = BPS.buildQuery({ ...currentQueryParams(), format: fmt });
    window.location.href = `/api/reports/export${qs}`;
  }

  document.getElementById("rep-type").onchange = (e) => { state.type = e.target.value; loadPreview(); };
  document.getElementById("rep-cls").onchange = (e) => { state.class_id = e.target.value; loadPreview(); };
  document.getElementById("rep-month").onchange = (e) => { state.month = e.target.value; loadPreview(); };
  document.getElementById("rep-status").onchange = (e) => { state.status = e.target.value; loadPreview(); };
  document.getElementById("rep-exam").onchange = (e) => { state.exam_id = e.target.value; loadPreview(); };
  document.getElementById("btn-rep-refresh").onclick = loadPreview;

  document.getElementById("btn-exp-pdf").onclick = () => triggerExport("pdf");
  document.getElementById("btn-exp-xlsx").onclick = () => triggerExport("xlsx");
  document.getElementById("btn-exp-csv").onclick = () => triggerExport("csv");

  await loadPreview();
};
