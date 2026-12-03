window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.classes = async function (container) {
  const canEdit = ["super_admin", "school_admin"].includes(BPS.state.user.role);
  const state = { tab: "classes", classes: [], teachers: [], subjects: [], search: "" };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Class & Academic Structure</h2>
        <p>Create classes & sections, assign class teachers & subjects, and promote students</p>
      </div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="classes">Classes & Sections</button>
      <button class="tab-btn" data-tab="subjects">Subjects & Assignments</button>
      ${canEdit ? `<button class="tab-btn" data-tab="promotions">Student Promotion</button>` : ""}
    </div>

    <div id="classes-tab-body">Loading...</div>
  `;

  async function refreshBase() {
    const [clsRes, subRes, tchRes] = await Promise.all([
      BPS.api(`/api/classes${BPS.buildQuery({ search: state.search })}`),
      BPS.api("/api/subjects"),
      BPS.api("/api/teachers"),
    ]);
    state.classes = clsRes.classes || [];
    state.subjects = subRes.subjects || [];
    state.teachers = tchRes.teachers || [];
  }

  async function renderTab() {
    const body = document.getElementById("classes-tab-body");
    await refreshBase();

    if (state.tab === "classes") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input class="form-control search-input" id="cls-search" placeholder="Search classes..." value="${BPS.esc(state.search)}" />
            ${canEdit ? `<button class="btn btn-primary" id="btn-add-class">+ Create Class</button>` : ""}
            ${canEdit ? `<button class="btn btn-secondary" id="btn-add-section">+ Add Section</button>` : ""}
          </div>
          <div class="grid-2">
            ${state.classes
              .map(
                (c) => `
              <div class="card" style="margin-bottom:0;border-top:3px solid var(--blue-600);">
                <div class="card-header">
                  <div>
                    <h3 class="card-title">${BPS.esc(c.name)}</h3>
                    <small style="color:var(--text-muted);">${BPS.esc(c.description || "Academic Grade")} • ${c.total_students} Students</small>
                  </div>
                  ${canEdit ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._delClass(${c.id}, '${BPS.esc(c.name)}')">Delete</button>` : ""}
                </div>
                <table class="data-table">
                  <thead><tr><th>Section</th><th>Class Teacher</th><th>Room</th><th>Students</th>${canEdit ? "<th></th>" : ""}</tr></thead>
                  <tbody>
                    ${c.sections
                      .map(
                        (s) => `
                      <tr>
                        <td><strong>Section ${BPS.esc(s.name)}</strong></td>
                        <td>${BPS.esc(s.class_teacher_name || "Unassigned")}</td>
                        <td>${BPS.esc(s.room_number || "-")}</td>
                        <td>${s.student_count} / ${s.capacity}</td>
                        ${canEdit ? `<td><button class="btn btn-outline btn-sm" onclick="BPS.modules._editSec(${s.id}, '${BPS.esc(s.name)}', ${s.capacity}, ${s.class_teacher_id || "null"}, '${BPS.esc(s.room_number || "")}')">Assign</button></td>` : ""}
                      </tr>`
                      )
                      .join("") || `<tr><td colspan="5">No sections</td></tr>`}
                  </tbody>
                </table>
              </div>`
              )
              .join("")}
          </div>
        </div>
      `;

      document.getElementById("cls-search").oninput = (e) => {
        state.search = e.target.value;
        renderTab();
      };
      if (canEdit) {
        document.getElementById("btn-add-class").onclick = openCreateClassModal;
        document.getElementById("btn-add-section").onclick = openAddSectionModal;
      }
    } else if (state.tab === "subjects") {
      const { assignments } = await BPS.api("/api/class-subjects");
      body.innerHTML = `
        <div class="grid-2">
          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Subjects Catalog</h3>
              ${canEdit ? `<button class="btn btn-primary btn-sm" id="btn-add-subject">+ Add Subject</button>` : ""}
            </div>
            <table class="data-table">
              <thead><tr><th>Code</th><th>Subject Name</th>${canEdit ? "<th>Action</th>" : ""}</tr></thead>
              <tbody>
                ${state.subjects
                  .map(
                    (s) => `
                  <tr>
                    <td><span class="badge badge-blue">${BPS.esc(s.code)}</span></td>
                    <td><strong>${BPS.esc(s.name)}</strong></td>
                    ${canEdit ? `<td><button class="btn btn-danger btn-sm" onclick="BPS.modules._delSub(${s.id})">Remove</button></td>` : ""}
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Assign Subject & Teacher to Class</h3>
            </div>
            ${
              canEdit
                ? `
              <form id="assign-sub-form" class="filter-bar">
                <select class="form-control" name="class_id" required>
                  ${state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("")}
                </select>
                <select class="form-control" name="subject_id" required>
                  ${state.subjects.map((s) => `<option value="${s.id}">${BPS.esc(s.name)}</option>`).join("")}
                </select>
                <select class="form-control" name="teacher_id">
                  <option value="">Select Teacher</option>
                  ${state.teachers.map((t) => `<option value="${t.id}">${BPS.esc(t.full_name)}</option>`).join("")}
                </select>
                <button class="btn btn-primary" type="submit">Assign</button>
              </form>`
                : ""
            }
            <table class="data-table">
              <thead><tr><th>Class</th><th>Subject</th><th>Teacher</th>${canEdit ? "<th></th>" : ""}</tr></thead>
              <tbody>
                ${assignments
                  .map(
                    (a) => `
                  <tr>
                    <td>${BPS.esc(a.class_name)}</td>
                    <td><strong>${BPS.esc(a.subject_name)}</strong> (${BPS.esc(a.subject_code)})</td>
                    <td>${BPS.esc(a.teacher_name || "Unassigned")}</td>
                    ${canEdit ? `<td><button class="btn btn-danger btn-sm" onclick="BPS.modules._delAssign(${a.id})">✕</button></td>` : ""}
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;
      if (canEdit) {
        document.getElementById("btn-add-subject").onclick = openAddSubjectModal;
        document.getElementById("assign-sub-form").onsubmit = async (e) => {
          e.preventDefault();
          const payload = Object.fromEntries(new FormData(e.target).entries());
          try {
            await BPS.api("/api/class-subjects", { method: "POST", body: payload });
            BPS.toast("Subject assigned!", "success");
            renderTab();
          } catch (err) {
            BPS.toast(err.message, "error");
          }
        };
      }
    } else if (state.tab === "promotions") {
      const { promotions } = await BPS.api("/api/promotions");
      const firstCls = state.classes[0];
      const secCls = state.classes[1] || firstCls;

      body.innerHTML = `
        <div class="card">
          <div class="card-header"><h3 class="card-title">Promote Students to Next Class</h3></div>
          <div class="form-grid">
            <div class="form-group">
              <label>From Class</label>
              <select class="form-control" id="promo-from-cls">
                ${state.classes.map((c) => `<option value="${c.id}" ${firstCls && c.id === firstCls.id ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>To Target Class</label>
              <select class="form-control" id="promo-to-cls">
                ${state.classes.map((c) => `<option value="${c.id}" ${secCls && c.id === secCls.id ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label>Target Section</label>
              <select class="form-control" id="promo-to-sec"></select>
            </div>
            <div class="form-group">
              <label>Academic Year / Remarks</label>
              <input class="form-control" id="promo-remarks" value="Promoted for Academic Session 2026-2027" />
            </div>
          </div>

          <div id="promo-student-list" style="margin:12px 0;">Loading students...</div>
          <button class="btn btn-primary" id="btn-run-promo">Promote Selected Students →</button>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Recent Promotion History</h3></div>
          <table class="data-table">
            <thead><tr><th>Student</th><th>Adm No</th><th>From</th><th>To</th><th>Year</th><th>Date</th></tr></thead>
            <tbody>
              ${promotions
                .map(
                  (p) => `
                <tr>
                  <td><strong>${BPS.esc(p.student_name)}</strong></td>
                  <td>${BPS.esc(p.admission_no)}</td>
                  <td>${BPS.esc(p.from_class)} - ${BPS.esc(p.from_section)}</td>
                  <td><span class="badge badge-green">${BPS.esc(p.to_class)} - ${BPS.esc(p.to_section)}</span></td>
                  <td>${BPS.esc(p.academic_year)}</td>
                  <td>${BPS.esc(p.promoted_at)}</td>
                </tr>`
                )
                .join("") || `<tr><td colspan="6">No promotions recorded yet.</td></tr>`}
            </tbody>
          </table>
        </div>
      `;

      function syncTargetSections() {
        const toCid = document.getElementById("promo-to-cls").value;
        const cls = state.classes.find((c) => String(c.id) === String(toCid));
        document.getElementById("promo-to-sec").innerHTML = (cls ? cls.sections : [])
          .map((s) => `<option value="${s.id}">Section ${BPS.esc(s.name)}</option>`)
          .join("");
      }

      async function loadPromoStudents() {
        const fromCid = document.getElementById("promo-from-cls").value;
        const { students } = await BPS.api(`/api/students?class_id=${fromCid}&status=Active`);
        const listEl = document.getElementById("promo-student-list");
        if (!students.length) {
          listEl.innerHTML = `<p style="color:var(--text-muted);">No active students in this class.</p>`;
          return;
        }
        listEl.innerHTML = `
          <div style="margin-bottom:8px;">
            <label style="cursor:pointer;font-weight:600;"><input type="checkbox" id="promo-select-all" checked /> Select All (${students.length})</label>
          </div>
          <table class="data-table">
            <thead><tr><th>Select</th><th>Roll No</th><th>Student Name</th><th>Current Section</th></tr></thead>
            <tbody>
              ${students
                .map(
                  (s) => `
                <tr>
                  <td><input type="checkbox" class="promo-chk" value="${s.id}" checked /></td>
                  <td>#${BPS.esc(s.roll_number)}</td>
                  <td><strong>${BPS.esc(s.full_name)}</strong> (${BPS.esc(s.admission_no)})</td>
                  <td>Section ${BPS.esc(s.section_name)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
        document.getElementById("promo-select-all").onchange = (e) => {
          document.querySelectorAll(".promo-chk").forEach((c) => { c.checked = e.target.checked; });
        };
      }

      syncTargetSections();
      await loadPromoStudents();
      document.getElementById("promo-from-cls").onchange = loadPromoStudents;
      document.getElementById("promo-to-cls").onchange = syncTargetSections;
      document.getElementById("btn-run-promo").onclick = async () => {
        const ids = Array.from(document.querySelectorAll(".promo-chk:checked")).map((c) => Number(c.value));
        if (!ids.length) {
          BPS.toast("Please select at least one student.", "error");
          return;
        }
        try {
          const res = await BPS.api("/api/promotions", {
            method: "POST",
            body: {
              student_ids: ids,
              to_class_id: Number(document.getElementById("promo-to-cls").value),
              to_section_id: Number(document.getElementById("promo-to-sec").value),
              remarks: document.getElementById("promo-remarks").value,
            },
          });
          BPS.toast(res.message, "success");
          renderTab();
        } catch (err) {
          BPS.toast(err.message, "error");
        }
      };
    }
  }

  function openCreateClassModal() {
    BPS.ui.openModal({
      title: "Create New Class",
      bodyHtml: `
        <form id="cls-create-form">
          <div class="form-group"><label>Class Name *</label><input class="form-control" name="name" required placeholder="e.g. Grade 11" /></div>
          <div class="form-group"><label>Numeric Order *</label><input type="number" class="form-control" name="numeric_order" required value="${state.classes.length + 6}" /></div>
          <div class="form-group"><label>Default Section</label><input class="form-control" name="default_section" value="A" /></div>
          <div class="form-group"><label>Description</label><input class="form-control" name="description" placeholder="e.g. Senior Secondary" /></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-cls-btn">Create Class</button>`,
    });
    document.getElementById("save-cls-btn").onclick = async () => {
      const form = document.getElementById("cls-create-form");
      if (!form.reportValidity()) return;
      try {
        await BPS.api("/api/classes", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
        BPS.toast("Class created!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  }

  function openAddSectionModal() {
    BPS.ui.openModal({
      title: "Add Section to Class",
      bodyHtml: `
        <form id="sec-create-form">
          <div class="form-group"><label>Class *</label><select class="form-control" name="class_id">${state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("")}</select></div>
          <div class="form-group"><label>Section Name *</label><input class="form-control" name="name" required placeholder="e.g. B or C" /></div>
          <div class="form-group"><label>Capacity</label><input type="number" class="form-control" name="capacity" value="35" /></div>
          <div class="form-group"><label>Room Number</label><input class="form-control" name="room_number" placeholder="e.g. Room 205" /></div>
          <div class="form-group"><label>Class Teacher</label><select class="form-control" name="class_teacher_id"><option value="">Unassigned</option>${state.teachers.map((t) => `<option value="${t.id}">${BPS.esc(t.full_name)}</option>`).join("")}</select></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-sec-btn">Save Section</button>`,
    });
    document.getElementById("save-sec-btn").onclick = async () => {
      const form = document.getElementById("sec-create-form");
      if (!form.reportValidity()) return;
      try {
        await BPS.api("/api/sections", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
        BPS.toast("Section added!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  }

  function openAddSubjectModal() {
    BPS.ui.openModal({
      title: "Add New Subject",
      bodyHtml: `
        <form id="sub-create-form">
          <div class="form-group"><label>Subject Code *</label><input class="form-control" name="code" required placeholder="e.g. BIO" /></div>
          <div class="form-group"><label>Subject Name *</label><input class="form-control" name="name" required placeholder="e.g. Biology" /></div>
          <div class="form-group"><label>Description</label><input class="form-control" name="description" /></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="save-sub-btn">Add Subject</button>`,
    });
    document.getElementById("save-sub-btn").onclick = async () => {
      const form = document.getElementById("sub-create-form");
      if (!form.reportValidity()) return;
      try {
        await BPS.api("/api/subjects", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
        BPS.toast("Subject added!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  }

  BPS.modules._editSec = function (secId, name, cap, teacherId, room) {
    BPS.ui.openModal({
      title: `Assign Class Teacher — Section ${name}`,
      bodyHtml: `
        <form id="sec-edit-form">
          <div class="form-group"><label>Section Name *</label><input class="form-control" name="name" required value="${BPS.esc(name)}" /></div>
          <div class="form-group"><label>Capacity</label><input type="number" class="form-control" name="capacity" value="${cap}" /></div>
          <div class="form-group"><label>Room Number</label><input class="form-control" name="room_number" value="${BPS.esc(room)}" /></div>
          <div class="form-group"><label>Class Teacher</label><select class="form-control" name="class_teacher_id"><option value="">Unassigned</option>${state.teachers.map((t) => `<option value="${t.id}" ${t.id === teacherId ? "selected" : ""}>${BPS.esc(t.full_name)}</option>`).join("")}</select></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="upd-sec-btn">Save</button>`,
    });
    document.getElementById("upd-sec-btn").onclick = async () => {
      const form = document.getElementById("sec-edit-form");
      try {
        await BPS.api(`/api/sections/${secId}`, { method: "PUT", body: Object.fromEntries(new FormData(form).entries()) });
        BPS.toast("Section updated!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  };

  BPS.modules._delClass = async (id, name) => {
    if (!confirm(`Delete class "${name}"?`)) return;
    try { await BPS.api(`/api/classes/${id}`, { method: "DELETE" }); BPS.toast("Class deleted.", "success"); renderTab(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };
  BPS.modules._delSub = async (id) => {
    try { await BPS.api(`/api/subjects/${id}`, { method: "DELETE" }); BPS.toast("Subject removed.", "success"); renderTab(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };
  BPS.modules._delAssign = async (id) => {
    try { await BPS.api(`/api/class-subjects/${id}`, { method: "DELETE" }); BPS.toast("Assignment removed.", "success"); renderTab(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };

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
