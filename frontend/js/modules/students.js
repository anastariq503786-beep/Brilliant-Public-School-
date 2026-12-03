window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.students = async function (container) {
  const canEdit = ["super_admin", "school_admin"].includes(BPS.state.user.role);
  const state = { search: "", class_id: "", section_id: "", status: "Active", classes: [] };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Student Management</h2>
        <p>Manage admissions, profiles, guardian records, and student ID cards</p>
      </div>
      ${canEdit ? `<button class="btn btn-primary" id="btn-new-student">+ New Student Admission</button>` : ""}
    </div>

    <div class="card">
      <div class="filter-bar">
        <input type="text" class="form-control search-input" id="stu-search" placeholder="Search by name, admission no, roll no, guardian..." />
        <select class="form-control" id="stu-filter-class"><option value="">All Classes</option></select>
        <select class="form-control" id="stu-filter-section"><option value="">All Sections</option></select>
        <select class="form-control" id="stu-filter-status">
          <option value="Active">Active</option>
          <option value="">All Statuses</option>
          <option value="Promoted">Promoted</option>
          <option value="Graduated">Graduated</option>
          <option value="Inactive">Inactive</option>
        </select>
      </div>
      <div class="table-wrap" id="stu-table-wrap">Loading students...</div>
    </div>
  `;

  async function initFilters() {
    const res = await BPS.api("/api/classes");
    state.classes = res.classes || [];
    const clsSel = document.getElementById("stu-filter-class");
    clsSel.innerHTML =
      `<option value="">All Classes</option>` +
      state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("");
  }

  function populateSectionFilter(classId) {
    const secSel = document.getElementById("stu-filter-section");
    const cls = state.classes.find((c) => String(c.id) === String(classId));
    secSel.innerHTML =
      `<option value="">All Sections</option>` +
      (cls ? cls.sections.map((s) => `<option value="${s.id}">Section ${BPS.esc(s.name)}</option>`).join("") : "");
  }

  async function loadStudents() {
    const wrap = document.getElementById("stu-table-wrap");
    try {
      const qs = BPS.buildQuery({
        search: state.search,
        class_id: state.class_id,
        section_id: state.section_id,
        status: state.status,
      });
      const { students } = await BPS.api(`/api/students${qs}`);
      if (!students.length) {
        wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No students match the selected filters.</p>`;
        return;
      }
      wrap.innerHTML = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Student</th>
              <th>Admission No</th>
              <th>Class / Section</th>
              <th>Roll No</th>
              <th>Guardian & Contact</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${students
              .map(
                (s) => `
              <tr>
                <td>
                  <div style="display:flex;align-items:center;gap:10px;">
                    ${BPS.ui.avatar(s.full_name, s.photo_url)}
                    <div>
                      <strong>${BPS.esc(s.full_name)}</strong>
                      <div style="font-size:11.5px;color:var(--text-muted);">${BPS.esc(s.gender)} • DOB: ${BPS.esc(s.dob)}</div>
                    </div>
                  </div>
                </td>
                <td><span class="badge badge-blue">${BPS.esc(s.admission_no)}</span></td>
                <td>${BPS.esc(s.class_name)} — Sec ${BPS.esc(s.section_name)}</td>
                <td><strong>#${BPS.esc(s.roll_number)}</strong></td>
                <td>
                  <div>${BPS.esc(s.guardian_name)} (${BPS.esc(s.guardian_relation)})</div>
                  <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(s.guardian_phone)}</div>
                </td>
                <td>${BPS.ui.badge(s.status)}</td>
                <td>
                  <div style="display:flex;gap:5px;flex-wrap:wrap;">
                    <button class="btn btn-outline btn-sm" onclick="BPS.modules._stuView(${s.id})">Profile</button>
                    <button class="btn btn-secondary btn-sm" onclick="BPS.ui.showStudentIdCard(${s.id})">ID Card</button>
                    ${canEdit ? `<button class="btn btn-outline btn-sm" onclick="BPS.modules._stuForm(${s.id})">Edit</button>` : ""}
                    ${canEdit ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._stuDelete(${s.id}, '${BPS.esc(s.full_name)}')">Delete</button>` : ""}
                  </div>
                </td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      `;
    } catch (err) {
      wrap.innerHTML = `<p style="color:var(--danger);">${BPS.esc(err.message)}</p>`;
    }
  }

  BPS.modules._stuView = async function (id) {
    try {
      const { student: s } = await BPS.api(`/api/students/${id}`);
      BPS.ui.openModal({
        title: `Student Profile — ${s.full_name}`,
        wide: true,
        bodyHtml: `
          <div style="display:flex;gap:18px;align-items:center;margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid var(--border);flex-wrap:wrap;">
            ${BPS.ui.avatar(s.full_name, s.photo_url)}
            <div style="flex:1;">
              <h3 style="margin:0;color:var(--blue-900);">${BPS.esc(s.full_name)}</h3>
              <div style="color:var(--text-muted);font-size:13px;">Admission No: <strong>${BPS.esc(s.admission_no)}</strong> • Class: <strong>${BPS.esc(s.class_name)} - ${BPS.esc(s.section_name)}</strong> • Roll #${BPS.esc(s.roll_number)}</div>
            </div>
            ${BPS.ui.badge(s.status)}
          </div>
          <div class="grid-2" style="font-size:13.5px;">
            <div>
              <h4 style="margin:0 0 8px;color:var(--blue-800);">Personal & Academic</h4>
              <p><strong>Gender:</strong> ${BPS.esc(s.gender)}</p>
              <p><strong>Date of Birth:</strong> ${BPS.esc(s.dob)}</p>
              <p><strong>Blood Group:</strong> ${BPS.esc(s.blood_group || "N/A")}</p>
              <p><strong>Admission Date:</strong> ${BPS.esc(s.admission_date)}</p>
              <p><strong>Class Teacher:</strong> ${BPS.esc(s.class_teacher_name || "Unassigned")}</p>
              <p><strong>Previous School:</strong> ${BPS.esc(s.previous_school || "N/A")}</p>
            </div>
            <div>
              <h4 style="margin:0 0 8px;color:var(--blue-800);">Guardian & Address</h4>
              <p><strong>Guardian:</strong> ${BPS.esc(s.guardian_name)} (${BPS.esc(s.guardian_relation)})</p>
              <p><strong>Phone:</strong> ${BPS.esc(s.guardian_phone)}</p>
              <p><strong>Email:</strong> ${BPS.esc(s.guardian_email || "N/A")}</p>
              <p><strong>Emergency Contact:</strong> ${BPS.esc(s.emergency_contact || s.guardian_phone)}</p>
              <p><strong>Address:</strong> ${BPS.esc(s.address)}</p>
              <p><strong>Medical Notes:</strong> ${BPS.esc(s.medical_notes || "None")}</p>
            </div>
          </div>
        `,
        footerHtml: `
          <button class="btn btn-secondary" onclick="BPS.ui.showStudentIdCard(${s.id})">Generate ID Card</button>
          <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Close</button>
        `,
      });
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  };

  BPS.modules._stuForm = async function (studentId = null) {
    let s = {};
    if (studentId) {
      const res = await BPS.api(`/api/students/${studentId}`);
      s = res.student;
    }
    const defaultClsId = s.class_id || (state.classes[0] ? state.classes[0].id : "");
    let photoDataUrl = "";

    BPS.ui.openModal({
      title: studentId ? `Edit Student — ${s.full_name}` : "Student Admission Form",
      wide: true,
      bodyHtml: `
        <form id="student-admission-form">
          <div class="form-grid">
            <div class="form-group">
              <label>Full Name *</label>
              <input class="form-control" name="full_name" required value="${BPS.esc(s.full_name || "")}" />
            </div>
            <div class="form-group">
              <label>Admission Number (auto if blank)</label>
              <input class="form-control" name="admission_no" ${studentId ? "readonly" : ""} value="${BPS.esc(s.admission_no || "")}" placeholder="e.g. BPS-2026-099" />
            </div>
            <div class="form-group">
              <label>Class *</label>
              <select class="form-control" name="class_id" id="form-stu-class" required>
                ${state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === String(defaultClsId) ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Section *</label>
              <select class="form-control" name="section_id" id="form-stu-section" required></select>
            </div>
            <div class="form-group">
              <label>Roll Number *</label>
              <input class="form-control" name="roll_number" required value="${BPS.esc(s.roll_number || "")}" />
            </div>
            <div class="form-group">
              <label>Gender *</label>
              <select class="form-control" name="gender" required>
                ${["Male", "Female", "Other"].map((g) => `<option ${s.gender === g ? "selected" : ""}>${g}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Date of Birth *</label>
              <input type="date" class="form-control" name="dob" required value="${BPS.esc(s.dob || "2014-01-01")}" />
            </div>
            <div class="form-group">
              <label>Blood Group</label>
              <input class="form-control" name="blood_group" value="${BPS.esc(s.blood_group || "")}" placeholder="e.g. O+" />
            </div>
            <div class="form-group">
              <label>Guardian Name *</label>
              <input class="form-control" name="guardian_name" required value="${BPS.esc(s.guardian_name || "")}" />
            </div>
            <div class="form-group">
              <label>Relation</label>
              <select class="form-control" name="guardian_relation">
                ${["Father", "Mother", "Guardian"].map((r) => `<option ${s.guardian_relation === r ? "selected" : ""}>${r}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Guardian Phone *</label>
              <input class="form-control" name="guardian_phone" required value="${BPS.esc(s.guardian_phone || "")}" />
            </div>
            <div class="form-group">
              <label>Guardian Email</label>
              <input type="email" class="form-control" name="guardian_email" value="${BPS.esc(s.guardian_email || "")}" />
            </div>
            <div class="form-group">
              <label>Admission Date</label>
              <input type="date" class="form-control" name="admission_date" value="${BPS.esc(s.admission_date || BPS.today())}" />
            </div>
            <div class="form-group">
              <label>Status</label>
              <select class="form-control" name="status">
                ${["Active", "Promoted", "Graduated", "Inactive", "Transferred"].map((st) => `<option ${s.status === st ? "selected" : ""}>${st}</option>`).join("")}
              </select>
            </div>
            <div class="form-group full">
              <label>Residential Address *</label>
              <input class="form-control" name="address" required value="${BPS.esc(s.address || "")}" />
            </div>
            <div class="form-group">
              <label>Previous School</label>
              <input class="form-control" name="previous_school" value="${BPS.esc(s.previous_school || "")}" />
            </div>
            <div class="form-group">
              <label>Student Photo (PNG/JPG)</label>
              <input type="file" class="form-control" id="stu-photo-file" accept="image/png,image/jpeg,image/webp" />
            </div>
            ${!studentId ? `
              <div class="form-group full" style="background:var(--blue-50);padding:10px;border-radius:8px;">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
                  <input type="checkbox" id="chk-create-stu-acct" /> Create Student Portal Login Account
                </label>
                <div id="stu-acct-fields" style="display:none;margin-top:8px;" class="form-grid">
                  <input class="form-control" name="student_username" placeholder="Student username" />
                  <input class="form-control" name="student_password" type="password" placeholder="Password (min 6 chars)" />
                </div>
              </div>
            ` : ""}
          </div>
          <div id="stu-form-err" style="color:var(--danger);font-size:13px;margin-top:6px;"></div>
        </form>
      `,
      footerHtml: `
        <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button>
        <button class="btn btn-primary" id="btn-save-student">${studentId ? "Save Changes" : "Complete Admission"}</button>
      `,
    });

    function syncFormSections(clsId) {
      const cls = state.classes.find((c) => String(c.id) === String(clsId));
      const secSel = document.getElementById("form-stu-section");
      secSel.innerHTML = (cls ? cls.sections : [])
        .map((sec) => `<option value="${sec.id}" ${String(sec.id) === String(s.section_id) ? "selected" : ""}>Section ${BPS.esc(sec.name)}</option>`)
        .join("");
    }
    syncFormSections(defaultClsId);
    document.getElementById("form-stu-class").onchange = (e) => syncFormSections(e.target.value);

    const chkAcct = document.getElementById("chk-create-stu-acct");
    if (chkAcct) {
      chkAcct.onchange = (e) => {
        document.getElementById("stu-acct-fields").style.display = e.target.checked ? "grid" : "none";
      };
    }

    document.getElementById("stu-photo-file").onchange = (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => { photoDataUrl = reader.result; };
      reader.readAsDataURL(file);
    };

    document.getElementById("btn-save-student").onclick = async () => {
      const form = document.getElementById("student-admission-form");
      const errBox = document.getElementById("stu-form-err");
      errBox.textContent = "";
      if (!form.reportValidity()) return;
      const fd = new FormData(form);
      const payload = Object.fromEntries(fd.entries());
      if (photoDataUrl) payload.photo_data = photoDataUrl;
      if (chkAcct && chkAcct.checked) payload.create_student_account = true;

      try {
        if (studentId) {
          await BPS.api(`/api/students/${studentId}`, { method: "PUT", body: payload });
          BPS.toast("Student profile updated!", "success");
        } else {
          await BPS.api("/api/students", { method: "POST", body: payload });
          BPS.toast("New student admitted successfully!", "success");
        }
        BPS.ui.closeModal();
        loadStudents();
      } catch (err) {
        errBox.textContent = err.message;
      }
    };
  };

  BPS.modules._stuDelete = async function (id, name) {
    if (!confirm(`Are you sure you want to delete student "${name}"? This will also remove their attendance, marks, and invoices.`)) {
      return;
    }
    try {
      await BPS.api(`/api/students/${id}`, { method: "DELETE" });
      BPS.toast("Student deleted.", "success");
      loadStudents();
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  };

  if (canEdit) {
    document.getElementById("btn-new-student").onclick = () => BPS.modules._stuForm(null);
  }
  document.getElementById("stu-search").oninput = (e) => {
    state.search = e.target.value;
    loadStudents();
  };
  document.getElementById("stu-filter-class").onchange = (e) => {
    state.class_id = e.target.value;
    state.section_id = "";
    populateSectionFilter(state.class_id);
    loadStudents();
  };
  document.getElementById("stu-filter-section").onchange = (e) => {
    state.section_id = e.target.value;
    loadStudents();
  };
  document.getElementById("stu-filter-status").onchange = (e) => {
    state.status = e.target.value;
    loadStudents();
  };

  await initFilters();
  await loadStudents();
};
