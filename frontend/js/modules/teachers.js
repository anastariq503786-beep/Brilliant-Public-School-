window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.teachers = async function (container) {
  const canEdit = ["super_admin", "school_admin"].includes(BPS.state.user.role);
  const state = { search: "", status: "" };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Teacher Management</h2>
        <p>Manage faculty profiles, subject assignments, and teacher attendance</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        ${canEdit ? `<button class="btn btn-secondary" onclick="BPS.navigate('attendance')">Teacher Attendance</button>` : ""}
        ${canEdit ? `<button class="btn btn-primary" id="btn-new-teacher">+ Add Teacher</button>` : ""}
      </div>
    </div>

    <div class="card">
      <div class="filter-bar">
        <input type="text" class="form-control search-input" id="tch-search" placeholder="Search by name, employee code, specialization, phone..." />
        <select class="form-control" id="tch-filter-status">
          <option value="">All Statuses</option>
          <option value="Active">Active</option>
          <option value="On Leave">On Leave</option>
          <option value="Inactive">Inactive</option>
        </select>
      </div>
      <div class="table-wrap" id="tch-table-wrap">Loading teachers...</div>
    </div>
  `;

  async function loadTeachers() {
    const wrap = document.getElementById("tch-table-wrap");
    try {
      const qs = BPS.buildQuery({ search: state.search, status: state.status });
      const { teachers } = await BPS.api(`/api/teachers${qs}`);
      if (!teachers.length) {
        wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No teachers found.</p>`;
        return;
      }
      wrap.innerHTML = `
        <table class="data-table">
          <thead>
            <tr>
              <th>Teacher</th>
              <th>Emp Code</th>
              <th>Specialization</th>
              <th>Assigned Classes & Subjects</th>
              <th>Contact</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${teachers
              .map(
                (t) => `
              <tr>
                <td>
                  <div style="display:flex;align-items:center;gap:10px;">
                    ${BPS.ui.avatar(t.full_name, t.photo_url)}
                    <div>
                      <strong>${BPS.esc(t.full_name)}</strong>
                      <div style="font-size:11.5px;color:var(--text-muted);">${BPS.esc(t.qualification || "")}</div>
                    </div>
                  </div>
                </td>
                <td><span class="badge badge-blue">${BPS.esc(t.employee_code)}</span></td>
                <td>${BPS.esc(t.specialization || "-")}</td>
                <td style="max-width:260px;">
                  ${t.class_teacher_of.length ? `<div style="font-size:12px;"><strong>Class Teacher:</strong> ${BPS.esc(t.class_teacher_of.join(", "))}</div>` : ""}
                  <div style="font-size:12px;color:var(--text-muted);">${BPS.esc(t.subjects_assigned.slice(0, 3).join(", ") || "No subjects assigned")}</div>
                </td>
                <td>
                  <div>${BPS.esc(t.phone)}</div>
                  <div style="font-size:11.5px;color:var(--text-muted);">${BPS.esc(t.email || "")}</div>
                </td>
                <td>${BPS.ui.badge(t.status)}</td>
                <td>
                  <div style="display:flex;gap:5px;flex-wrap:wrap;">
                    <button class="btn btn-outline btn-sm" onclick="BPS.modules._tchView(${t.id})">Profile</button>
                    ${canEdit ? `<button class="btn btn-outline btn-sm" onclick="BPS.modules._tchForm(${t.id})">Edit</button>` : ""}
                    ${canEdit ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._tchDelete(${t.id}, '${BPS.esc(t.full_name)}')">Delete</button>` : ""}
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

  BPS.modules._tchView = async function (id) {
    try {
      const { teacher: t } = await BPS.api(`/api/teachers/${id}`);
      const clsRows = t.class_teacher_of.map((c) => `<li>${BPS.esc(c.class_name)} - Section ${BPS.esc(c.section_name)} (${BPS.esc(c.room_number || "")})</li>`).join("") || "<li>None assigned</li>";
      const subRows = t.subjects_assigned.map((s) => `<li>${BPS.esc(s.subject_name)} (${BPS.esc(s.class_name)})</li>`).join("") || "<li>None assigned</li>";
      const attRows = t.recent_attendance
        .map((a) => `<tr><td>${BPS.esc(a.attendance_date)}</td><td>${BPS.ui.badge(a.status)}</td><td>${BPS.esc(a.check_in_time || "-")}</td></tr>`)
        .join("") || `<tr><td colspan="3">No attendance logs yet.</td></tr>`;

      BPS.ui.openModal({
        title: `Teacher Profile — ${t.full_name}`,
        wide: true,
        bodyHtml: `
          <div style="display:flex;gap:16px;align-items:center;margin-bottom:16px;padding-bottom:14px;border-bottom:1px solid var(--border);">
            ${BPS.ui.avatar(t.full_name, t.photo_url)}
            <div style="flex:1;">
              <h3 style="margin:0;color:var(--blue-900);">${BPS.esc(t.full_name)}</h3>
              <div style="font-size:13px;color:var(--text-muted);">${BPS.esc(t.employee_code)} • ${BPS.esc(t.specialization)} • Joined ${BPS.esc(t.joining_date)}</div>
            </div>
            ${BPS.ui.badge(t.status)}
          </div>
          <div class="grid-2" style="margin-bottom:14px;">
            <div>
              <h4 style="margin:0 0 6px;color:var(--blue-800);">Contact & Qualifications</h4>
              <p><strong>Qualification:</strong> ${BPS.esc(t.qualification || "-")}</p>
              <p><strong>Phone:</strong> ${BPS.esc(t.phone)}</p>
              <p><strong>Email:</strong> ${BPS.esc(t.email || "-")}</p>
              <p><strong>Address:</strong> ${BPS.esc(t.address || "-")}</p>
            </div>
            <div>
              <h4 style="margin:0 0 6px;color:var(--blue-800);">Class Teacher & Subjects</h4>
              <strong>Class Teacher Of:</strong>
              <ul style="margin:4px 0 10px;padding-left:18px;">${clsRows}</ul>
              <strong>Subjects Taught:</strong>
              <ul style="margin:4px 0;padding-left:18px;">${subRows}</ul>
            </div>
          </div>
          <h4 style="margin:8px 0;color:var(--blue-800);">Recent Attendance</h4>
          <table class="data-table"><thead><tr><th>Date</th><th>Status</th><th>Check-In</th></tr></thead><tbody>${attRows}</tbody></table>
        `,
        footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Close</button>`,
      });
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  };

  BPS.modules._tchForm = async function (teacherId = null) {
    let t = {};
    if (teacherId) {
      const res = await BPS.api(`/api/teachers/${teacherId}`);
      t = res.teacher;
    }
    let photoData = "";
    BPS.ui.openModal({
      title: teacherId ? `Edit Teacher — ${t.full_name}` : "Add New Teacher",
      wide: true,
      bodyHtml: `
        <form id="teacher-form">
          <div class="form-grid">
            <div class="form-group">
              <label>Full Name *</label>
              <input class="form-control" name="full_name" required value="${BPS.esc(t.full_name || "")}" />
            </div>
            <div class="form-group">
              <label>Employee Code (auto if blank)</label>
              <input class="form-control" name="employee_code" ${teacherId ? "readonly" : ""} value="${BPS.esc(t.employee_code || "")}" placeholder="e.g. BPS-T-009" />
            </div>
            <div class="form-group">
              <label>Specialization / Subject *</label>
              <input class="form-control" name="specialization" required value="${BPS.esc(t.specialization || "")}" placeholder="e.g. Physics" />
            </div>
            <div class="form-group">
              <label>Qualification</label>
              <input class="form-control" name="qualification" value="${BPS.esc(t.qualification || "")}" placeholder="e.g. M.Sc., B.Ed." />
            </div>
            <div class="form-group">
              <label>Phone *</label>
              <input class="form-control" name="phone" required value="${BPS.esc(t.phone || "")}" />
            </div>
            <div class="form-group">
              <label>Email</label>
              <input type="email" class="form-control" name="email" value="${BPS.esc(t.email || "")}" />
            </div>
            <div class="form-group">
              <label>Gender</label>
              <select class="form-control" name="gender">
                ${["Male", "Female", "Other"].map((g) => `<option ${t.gender === g ? "selected" : ""}>${g}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Joining Date</label>
              <input type="date" class="form-control" name="joining_date" value="${BPS.esc(t.joining_date || BPS.today())}" />
            </div>
            <div class="form-group">
              <label>Monthly Salary ($)</label>
              <input type="number" step="0.01" min="0" class="form-control" name="salary" value="${BPS.esc(t.salary ?? 4500)}" />
            </div>
            <div class="form-group">
              <label>Status</label>
              <select class="form-control" name="status">
                ${["Active", "On Leave", "Inactive"].map((s) => `<option ${t.status === s ? "selected" : ""}>${s}</option>`).join("")}
              </select>
            </div>
            <div class="form-group full">
              <label>Address</label>
              <input class="form-control" name="address" value="${BPS.esc(t.address || "")}" />
            </div>
            <div class="form-group full">
              <label>Photo (PNG/JPG)</label>
              <input type="file" class="form-control" id="tch-photo-file" accept="image/png,image/jpeg,image/webp" />
            </div>
            ${!teacherId ? `
              <div class="form-group full" style="background:var(--blue-50);padding:10px;border-radius:8px;">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
                  <input type="checkbox" id="chk-tch-login" /> Create Teacher Login Account
                </label>
                <div id="tch-login-fields" style="display:none;margin-top:8px;" class="form-grid">
                  <input class="form-control" name="username" placeholder="Username (e.g. teacher2)" />
                  <input class="form-control" name="password" type="password" placeholder="Password (min 6 chars)" />
                </div>
              </div>
            ` : ""}
          </div>
          <div id="tch-form-err" style="color:var(--danger);font-size:13px;"></div>
        </form>
      `,
      footerHtml: `
        <button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button>
        <button class="btn btn-primary" id="btn-save-teacher">${teacherId ? "Save Changes" : "Add Teacher"}</button>
      `,
    });

    const chk = document.getElementById("chk-tch-login");
    if (chk) {
      chk.onchange = (e) => {
        document.getElementById("tch-login-fields").style.display = e.target.checked ? "grid" : "none";
      };
    }
    document.getElementById("tch-photo-file").onchange = (e) => {
      const f = e.target.files[0];
      if (!f) return;
      const r = new FileReader();
      r.onload = () => { photoData = r.result; };
      r.readAsDataURL(f);
    };
    document.getElementById("btn-save-teacher").onclick = async () => {
      const form = document.getElementById("teacher-form");
      const errBox = document.getElementById("tch-form-err");
      errBox.textContent = "";
      if (!form.reportValidity()) return;
      const payload = Object.fromEntries(new FormData(form).entries());
      if (photoData) payload.photo_data = photoData;
      if (chk && chk.checked) payload.create_login = true;
      try {
        if (teacherId) {
          await BPS.api(`/api/teachers/${teacherId}`, { method: "PUT", body: payload });
          BPS.toast("Teacher updated!", "success");
        } else {
          await BPS.api("/api/teachers", { method: "POST", body: payload });
          BPS.toast("Teacher added successfully!", "success");
        }
        BPS.ui.closeModal();
        loadTeachers();
      } catch (err) {
        errBox.textContent = err.message;
      }
    };
  };

  BPS.modules._tchDelete = async function (id, name) {
    if (!confirm(`Delete teacher "${name}"?`)) return;
    try {
      await BPS.api(`/api/teachers/${id}`, { method: "DELETE" });
      BPS.toast("Teacher deleted.", "success");
      loadTeachers();
    } catch (err) {
      BPS.toast(err.message, "error");
    }
  };

  if (canEdit) {
    document.getElementById("btn-new-teacher").onclick = () => BPS.modules._tchForm(null);
  }
  document.getElementById("tch-search").oninput = (e) => {
    state.search = e.target.value;
    loadTeachers();
  };
  document.getElementById("tch-filter-status").onchange = (e) => {
    state.status = e.target.value;
    loadTeachers();
  };
  await loadTeachers();
};
