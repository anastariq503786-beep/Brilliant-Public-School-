window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.timetable = async function (container) {
  const role = BPS.state.user.role;
  const isAdmin = ["super_admin", "school_admin"].includes(role);
  const canPickTeacher = ["super_admin", "school_admin", "teacher"].includes(role);
  const state = {
    mode: role === "teacher" ? "teacher" : "class",
    classes: [],
    teachers: [],
    subjects: [],
    class_id: "",
    section_id: "",
    teacher_id: "",
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Timetable Management</h2>
        <p>View class schedules and teacher-wise weekly timetables</p>
      </div>
      ${isAdmin ? `<button class="btn btn-primary" id="btn-add-tt">+ Add / Update Period</button>` : ""}
    </div>

    <div class="card">
      <div class="filter-bar">
        ${canPickTeacher ? `
          <select class="form-control" id="tt-mode">
            <option value="class" ${state.mode === "class" ? "selected" : ""}>Class Timetable View</option>
            <option value="teacher" ${state.mode === "teacher" ? "selected" : ""}>Teacher-Wise Timetable View</option>
          </select>
        ` : ""}
        <select class="form-control" id="tt-class"></select>
        <select class="form-control" id="tt-section"></select>
        ${canPickTeacher ? `<select class="form-control" id="tt-teacher" style="display:none;"></select>` : ""}
      </div>
      <div class="table-wrap" id="tt-grid-wrap">Loading timetable...</div>
    </div>
  `;

  const [clsRes, subRes] = await Promise.all([BPS.api("/api/classes"), BPS.api("/api/subjects")]);
  state.classes = clsRes.classes || [];
  state.subjects = subRes.subjects || [];
  if (canPickTeacher) {
    const tchRes = await BPS.api("/api/teachers");
    state.teachers = tchRes.teachers || [];
    if (BPS.state.user.teacher_id) state.teacher_id = String(BPS.state.user.teacher_id);
    else if (state.teachers.length) state.teacher_id = String(state.teachers[0].id);
  }
  if (BPS.state.user.class_id) {
    state.class_id = String(BPS.state.user.class_id);
    state.section_id = String(BPS.state.user.section_id || "");
  } else if (state.classes.length) {
    state.class_id = String(state.classes[0].id);
    if (state.classes[0].sections.length) state.section_id = String(state.classes[0].sections[0].id);
  }

  const clsSel = document.getElementById("tt-class");
  const secSel = document.getElementById("tt-section");
  const tchSel = document.getElementById("tt-teacher");
  const modeSel = document.getElementById("tt-mode");

  clsSel.innerHTML = state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === state.class_id ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("");
  if (tchSel) {
    tchSel.innerHTML = state.teachers.map((t) => `<option value="${t.id}" ${String(t.id) === state.teacher_id ? "selected" : ""}>${BPS.esc(t.full_name)}</option>`).join("");
  }

  function syncSections() {
    const cls = state.classes.find((c) => String(c.id) === String(state.class_id));
    secSel.innerHTML = (cls ? cls.sections : [])
      .map((s) => `<option value="${s.id}" ${String(s.id) === state.section_id ? "selected" : ""}>Section ${BPS.esc(s.name)}</option>`)
      .join("");
    if (cls && cls.sections.length && !cls.sections.some((s) => String(s.id) === state.section_id)) {
      state.section_id = String(cls.sections[0].id);
      secSel.value = state.section_id;
    }
  }

  function syncVisibility() {
    const isTeacherMode = state.mode === "teacher";
    clsSel.style.display = isTeacherMode ? "none" : "inline-block";
    secSel.style.display = isTeacherMode ? "none" : "inline-block";
    if (tchSel) tchSel.style.display = isTeacherMode ? "inline-block" : "none";
  }

  async function loadTimetable() {
    syncVisibility();
    const qs = state.mode === "teacher"
      ? BPS.buildQuery({ teacher_id: state.teacher_id })
      : BPS.buildQuery({ class_id: state.class_id, section_id: state.section_id });
    const { entries } = await BPS.api(`/api/timetable${qs}`);
    const wrap = document.getElementById("tt-grid-wrap");
    if (!entries.length) {
      wrap.innerHTML = `<p style="padding:24px;text-align:center;color:var(--text-muted);">No timetable periods scheduled for this selection.</p>`;
      return;
    }

    const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const periods = [...new Set(entries.map((e) => e.period_number))].sort((a, b) => a - b);

    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Period</th>
            ${days.map((d) => `<th>${d}</th>`).join("")}
          </tr>
        </thead>
        <tbody>
          ${periods
            .map((p) => {
              const sample = entries.find((e) => e.period_number === p);
              const timeStr = sample ? `${sample.start_time} - ${sample.end_time}` : "";
              return `
                <tr>
                  <td>
                    <strong>Period ${p}</strong>
                    <div style="font-size:11px;color:var(--text-muted);">${BPS.esc(timeStr)}</div>
                  </td>
                  ${days
                    .map((day) => {
                      const matches = entries.filter((e) => e.day_of_week === day && e.period_number === p);
                      if (!matches.length) return `<td style="color:#cbd5e1;text-align:center;">—</td>`;
                      return `<td>${matches
                        .map(
                          (slot) => `
                          <div style="background:var(--blue-50);border:1px solid var(--blue-100);border-radius:8px;padding:7px 9px;margin-bottom:4px;">
                            <div style="font-weight:700;color:var(--blue-900);font-size:12.5px;">${BPS.esc(slot.subject_name)}</div>
                            <div style="font-size:11.5px;color:var(--text-muted);">
                              ${state.mode === "teacher" ? `${BPS.esc(slot.class_name)}-${BPS.esc(slot.section_name)}` : BPS.esc(slot.teacher_name || "TBA")}
                              ${slot.room_number ? ` • ${BPS.esc(slot.room_number)}` : ""}
                            </div>
                            ${isAdmin ? `<button class="btn btn-danger btn-sm" style="margin-top:4px;padding:2px 6px;font-size:10px;" onclick="BPS.modules._delTt(${slot.id})">Remove</button>` : ""}
                          </div>`
                        )
                        .join("")}</td>`;
                    })
                    .join("")}
                </tr>`;
            })
            .join("")}
        </tbody>
      </table>
    `;
  }

  BPS.modules._delTt = async (id) => {
    try { await BPS.api(`/api/timetable/${id}`, { method: "DELETE" }); BPS.toast("Slot removed.", "success"); loadTimetable(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };

  if (isAdmin) {
    document.getElementById("btn-add-tt").onclick = () => {
      BPS.ui.openModal({
        title: "Add / Update Timetable Period",
        bodyHtml: `
          <form id="tt-form">
            <div class="form-grid">
              <div class="form-group"><label>Class *</label><select class="form-control" name="class_id" id="tt-m-cls">${state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === state.class_id ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}</select></div>
              <div class="form-group"><label>Section *</label><select class="form-control" name="section_id" id="tt-m-sec"></select></div>
              <div class="form-group"><label>Day of Week *</label><select class="form-control" name="day_of_week">${["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].map((d) => `<option>${d}</option>`).join("")}</select></div>
              <div class="form-group"><label>Period Number *</label><input type="number" min="1" max="10" class="form-control" name="period_number" required value="1" /></div>
              <div class="form-group"><label>Start Time *</label><input type="time" class="form-control" name="start_time" required value="08:00" /></div>
              <div class="form-group"><label>End Time *</label><input type="time" class="form-control" name="end_time" required value="08:45" /></div>
              <div class="form-group"><label>Subject *</label><select class="form-control" name="subject_id">${state.subjects.map((s) => `<option value="${s.id}">${BPS.esc(s.name)}</option>`).join("")}</select></div>
              <div class="form-group"><label>Teacher</label><select class="form-control" name="teacher_id"><option value="">TBA</option>${state.teachers.map((t) => `<option value="${t.id}">${BPS.esc(t.full_name)}</option>`).join("")}</select></div>
              <div class="form-group full"><label>Room Number</label><input class="form-control" name="room_number" placeholder="e.g. Room 101" /></div>
            </div>
            <div id="tt-err" style="color:var(--danger);font-size:13px;"></div>
          </form>
        `,
        footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-tt">Save Period</button>`,
      });
      function syncModalSecs() {
        const cid = document.getElementById("tt-m-cls").value;
        const cls = state.classes.find((c) => String(c.id) === String(cid));
        document.getElementById("tt-m-sec").innerHTML = (cls ? cls.sections : []).map((s) => `<option value="${s.id}">Section ${BPS.esc(s.name)}</option>`).join("");
      }
      syncModalSecs();
      document.getElementById("tt-m-cls").onchange = syncModalSecs;
      document.getElementById("btn-save-tt").onclick = async () => {
        try {
          await BPS.api("/api/timetable", { method: "POST", body: Object.fromEntries(new FormData(document.getElementById("tt-form")).entries()) });
          BPS.toast("Timetable slot saved!", "success");
          BPS.ui.closeModal();
          loadTimetable();
        } catch (err) { document.getElementById("tt-err").textContent = err.message; }
      };
    };
  }

  syncSections();
  clsSel.onchange = (e) => { state.class_id = e.target.value; syncSections(); loadTimetable(); };
  secSel.onchange = (e) => { state.section_id = e.target.value; loadTimetable(); };
  if (tchSel) tchSel.onchange = (e) => { state.teacher_id = e.target.value; loadTimetable(); };
  if (modeSel) modeSel.onchange = (e) => { state.mode = e.target.value; loadTimetable(); };

  await loadTimetable();
};
