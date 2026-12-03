window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.notices = async function (container) {
  const role = BPS.state.user.role;
  const canPublish = ["super_admin", "school_admin", "teacher"].includes(role);
  const canDelete = ["super_admin", "school_admin"].includes(role);
  const state = { search: "", audience: "", priority: "" };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Notices & Announcements</h2>
        <p>Official Brilliant Public School circulars and announcements</p>
      </div>
      ${canPublish ? `<button class="btn btn-primary" id="btn-new-notice">+ Publish Notice</button>` : ""}
    </div>

    <div class="card">
      <div class="filter-bar">
        <input class="form-control search-input" id="not-search" placeholder="Search notices by title or content..." />
        <select class="form-control" id="not-aud">
          <option value="">All Audiences</option>
          <option value="All">All</option>
          <option value="Students">Students</option>
          <option value="Teachers">Teachers</option>
          <option value="Parents">Parents</option>
          <option value="Staff">Staff</option>
        </select>
        <select class="form-control" id="not-pri">
          <option value="">All Priorities</option>
          <option value="Urgent">Urgent</option>
          <option value="Important">Important</option>
          <option value="Normal">Normal</option>
        </select>
      </div>
      <div id="notices-list">Loading notices...</div>
    </div>
  `;

  async function loadNotices() {
    const qs = BPS.buildQuery({ search: state.search, audience: state.audience, priority: state.priority });
    const { notices } = await BPS.api(`/api/notices${qs}`);
    const list = document.getElementById("notices-list");
    if (!notices.length) {
      list.innerHTML = `<p style="padding:24px;text-align:center;color:var(--text-muted);">No notices found.</p>`;
      return;
    }
    list.innerHTML = notices
      .map(
        (n) => `
        <div class="card" style="margin-bottom:12px;border-left:4px solid ${n.priority === "Urgent" ? "var(--danger)" : n.priority === "Important" ? "var(--warning)" : "var(--blue-600)"};">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
            <div>
              <h3 style="margin:0 0 4px;color:var(--blue-900);font-size:16px;">${n.is_pinned ? "📌 " : ""}${BPS.esc(n.title)}</h3>
              <div style="font-size:12px;color:var(--text-muted);">
                Published: <strong>${BPS.esc(n.publish_date)}</strong> • By: ${BPS.esc(n.author_name || "Admin")} • Audience: <span class="badge badge-blue">${BPS.esc(n.target_audience)}</span>
              </div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;">
              ${BPS.ui.badge(n.priority)}
              ${canDelete ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._delNotice(${n.id})">Delete</button>` : ""}
            </div>
          </div>
          <p style="margin:10px 0 0;white-space:pre-line;color:#334155;">${BPS.esc(n.content)}</p>
        </div>`
      )
      .join("");
  }

  BPS.modules._delNotice = async (id) => {
    if (!confirm("Delete this notice?")) return;
    try { await BPS.api(`/api/notices/${id}`, { method: "DELETE" }); BPS.toast("Notice deleted.", "success"); loadNotices(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };

  if (canPublish) {
    document.getElementById("btn-new-notice").onclick = () => {
      BPS.ui.openModal({
        title: "Publish School Notice",
        bodyHtml: `
          <form id="notice-form">
            <div class="form-group"><label>Notice Title *</label><input class="form-control" name="title" required placeholder="e.g. Winter Break Schedule" /></div>
            <div class="form-grid">
              <div class="form-group"><label>Target Audience</label><select class="form-control" name="target_audience"><option>All</option><option>Students</option><option>Teachers</option><option>Parents</option><option>Staff</option></select></div>
              <div class="form-group"><label>Priority</label><select class="form-control" name="priority"><option>Normal</option><option>Important</option><option>Urgent</option></select></div>
              <div class="form-group"><label>Publish Date</label><input type="date" class="form-control" name="publish_date" value="${BPS.today()}" /></div>
              <div class="form-group"><label>Expiry Date (Optional)</label><input type="date" class="form-control" name="expiry_date" /></div>
            </div>
            <div class="form-group"><label>Notice Message *</label><textarea class="form-control" name="content" rows="4" required placeholder="Write clear details for students, teachers, or parents..."></textarea></div>
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;"><input type="checkbox" name="is_pinned" value="1" /> Pin notice to top of board</label>
          </form>
        `,
        footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-pub-notice">Publish Notice</button>`,
      });
      document.getElementById("btn-pub-notice").onclick = async () => {
        const form = document.getElementById("notice-form");
        if (!form.reportValidity()) return;
        const payload = Object.fromEntries(new FormData(form).entries());
        payload.is_pinned = form.querySelector('[name="is_pinned"]').checked;
        try {
          await BPS.api("/api/notices", { method: "POST", body: payload });
          BPS.toast("Notice published!", "success");
          BPS.ui.closeModal();
          loadNotices();
        } catch (err) { BPS.toast(err.message, "error"); }
      };
    };
  }

  document.getElementById("not-search").oninput = (e) => { state.search = e.target.value; loadNotices(); };
  document.getElementById("not-aud").onchange = (e) => { state.audience = e.target.value; loadNotices(); };
  document.getElementById("not-pri").onchange = (e) => { state.priority = e.target.value; loadNotices(); };
  await loadNotices();
};
