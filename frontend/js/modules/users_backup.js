window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.admin = async function (container) {
  const isSuper = BPS.state.user.role === "super_admin";
  const state = { tab: "users", search: "", role: "" };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>System Administration & Data Safety</h2>
        <p>Manage user accounts, role permissions, database backups, and security audit logs</p>
      </div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="users">Users & Roles</button>
      <button class="tab-btn" data-tab="backups">Backup & Data Safety</button>
      <button class="tab-btn" data-tab="audit">Security Audit Logs</button>
    </div>

    <div id="adm-tab-body">Loading...</div>
  `;

  async function renderTab() {
    const body = document.getElementById("adm-tab-body");

    if (state.tab === "users") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input class="form-control search-input" id="usr-search" placeholder="Search username, full name, email..." value="${BPS.esc(state.search)}" />
            <select class="form-control" id="usr-role">
              <option value="">All Roles</option>
              <option value="super_admin">Super Admin</option>
              <option value="school_admin">School Admin</option>
              <option value="teacher">Teacher</option>
              <option value="accountant">Accountant</option>
              <option value="parent">Parent</option>
              <option value="student">Student</option>
            </select>
            <button class="btn btn-primary" id="btn-add-user">+ Create User Account</button>
          </div>
          <div class="table-wrap" id="usr-table">Loading users...</div>
        </div>
      `;

      async function loadUsers() {
        const qs = BPS.buildQuery({ search: state.search, role: state.role });
        const { users } = await BPS.api(`/api/users${qs}`);
        document.getElementById("usr-table").innerHTML = `
          <table class="data-table">
            <thead><tr><th>Username</th><th>Full Name</th><th>Role</th><th>Email / Phone</th><th>Last Login</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${users
                .map(
                  (u) => `
                <tr>
                  <td><strong>${BPS.esc(u.username)}</strong></td>
                  <td>${BPS.esc(u.full_name)}</td>
                  <td><span class="badge badge-blue">${BPS.esc(u.role_label)}</span></td>
                  <td><div>${BPS.esc(u.email || "-")}</div><small style="color:var(--text-muted);">${BPS.esc(u.phone || "")}</small></td>
                  <td>${BPS.esc(u.last_login || "Never")}</td>
                  <td>${BPS.ui.badge(u.is_active ? "Active" : "Inactive")}</td>
                  <td>
                    <div style="display:flex;gap:5px;">
                      <button class="btn btn-outline btn-sm" onclick="BPS.modules._usrEdit(${u.id}, '${BPS.esc(u.username)}', '${BPS.esc(u.full_name)}', '${BPS.esc(u.role)}', '${BPS.esc(u.email || "")}', '${BPS.esc(u.phone || "")}', ${u.is_active})">Edit</button>
                      ${isSuper && u.id !== BPS.state.user.id ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._usrDel(${u.id}, '${BPS.esc(u.username)}')">Delete</button>` : ""}
                    </div>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }

      document.getElementById("usr-search").oninput = (e) => { state.search = e.target.value; loadUsers(); };
      document.getElementById("usr-role").onchange = (e) => { state.role = e.target.value; loadUsers(); };
      document.getElementById("btn-add-user").onclick = () => {
        BPS.ui.openModal({
          title: "Create User Account",
          bodyHtml: `
            <form id="usr-create-form">
              <div class="form-grid">
                <div class="form-group"><label>Username *</label><input class="form-control" name="username" required /></div>
                <div class="form-group"><label>Password (min 6 chars) *</label><input type="password" class="form-control" name="password" required minlength="6" /></div>
                <div class="form-group"><label>Full Name *</label><input class="form-control" name="full_name" required /></div>
                <div class="form-group"><label>Role *</label>
                  <select class="form-control" name="role">
                    ${isSuper ? `<option value="super_admin">Super Admin</option>` : ""}
                    <option value="school_admin">School Admin</option>
                    <option value="teacher">Teacher</option>
                    <option value="accountant">Accountant</option>
                    <option value="parent">Parent</option>
                    <option value="student">Student</option>
                  </select>
                </div>
                <div class="form-group"><label>Email</label><input type="email" class="form-control" name="email" /></div>
                <div class="form-group"><label>Phone</label><input class="form-control" name="phone" /></div>
              </div>
              <div id="usr-err" style="color:var(--danger);font-size:13px;"></div>
            </form>
          `,
          footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-usr">Create Account</button>`,
        });
        document.getElementById("btn-save-usr").onclick = async () => {
          const form = document.getElementById("usr-create-form");
          if (!form.reportValidity()) return;
          try {
            await BPS.api("/api/users", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
            BPS.toast("User account created!", "success");
            BPS.ui.closeModal();
            loadUsers();
          } catch (err) { document.getElementById("usr-err").textContent = err.message; }
        };
      };
      await loadUsers();
    } else if (state.tab === "backups") {
      const { backups } = await BPS.api("/api/backups");
      body.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Database Snapshots & Recovery</h3>
              <small style="color:var(--text-muted);">Create hot consistent backups of the entire SQLite database and download or restore safely.</small>
            </div>
            <button class="btn btn-primary" id="btn-create-backup">+ Create Backup Now</button>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Backup File</th><th>Type</th><th>Size</th><th>Created By</th><th>Created At</th><th>Actions</th></tr></thead>
              <tbody>
                ${backups
                  .map(
                    (b) => `
                  <tr>
                    <td><strong>${BPS.esc(b.filename)}</strong></td>
                    <td><span class="badge badge-blue">${BPS.esc(b.backup_type)}</span></td>
                    <td>${(b.size_bytes / 1024).toFixed(1)} KB</td>
                    <td>${BPS.esc(b.created_by_name)}</td>
                    <td>${BPS.esc(b.created_at)}</td>
                    <td>
                      <div style="display:flex;gap:6px;">
                        <a class="btn btn-secondary btn-sm" href="/api/backups/download/${encodeURIComponent(b.filename)}">Download .db</a>
                        ${isSuper ? `<button class="btn btn-danger btn-sm" onclick="BPS.modules._restoreBackup('${BPS.esc(b.filename)}')">Restore</button>` : ""}
                      </div>
                    </td>
                  </tr>`
                  )
                  .join("") || `<tr><td colspan="6">No backups created yet. Click "Create Backup Now" to create your first snapshot.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      `;
      document.getElementById("btn-create-backup").onclick = async () => {
        try {
          const res = await BPS.api("/api/backups", { method: "POST", body: {} });
          BPS.toast(res.message, "success");
          renderTab();
        } catch (err) { BPS.toast(err.message, "error"); }
      };
    } else if (state.tab === "audit") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input class="form-control search-input" id="aud-search" placeholder="Filter audit logs by username, action, entity..." />
          </div>
          <div class="table-wrap" id="aud-table">Loading audit logs...</div>
        </div>
      `;
      async function loadLogs() {
        const qs = BPS.buildQuery({ search: document.getElementById("aud-search").value });
        const { logs } = await BPS.api(`/api/audit-logs${qs}`);
        document.getElementById("aud-table").innerHTML = `
          <table class="data-table">
            <thead><tr><th>Timestamp</th><th>User</th><th>Action</th><th>Module / Entity</th><th>Details</th></tr></thead>
            <tbody>
              ${logs
                .map(
                  (l) => `
                <tr>
                  <td style="white-space:nowrap;">${BPS.esc(l.created_at)}</td>
                  <td><strong>${BPS.esc(l.username || "system")}</strong></td>
                  <td><span class="badge badge-blue">${BPS.esc(l.action)}</span></td>
                  <td>${BPS.esc(l.entity)} ${l.entity_id ? "#" + BPS.esc(l.entity_id) : ""}</td>
                  <td>${BPS.esc(l.details || "")}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }
      document.getElementById("aud-search").oninput = loadLogs;
      await loadLogs();
    }
  }

  BPS.modules._usrEdit = (id, username, fullName, role, email, phone, isActive) => {
    BPS.ui.openModal({
      title: `Edit User — ${username}`,
      bodyHtml: `
        <form id="usr-edit-form">
          <div class="form-grid">
            <div class="form-group"><label>Full Name *</label><input class="form-control" name="full_name" required value="${BPS.esc(fullName)}" /></div>
            <div class="form-group"><label>Role</label>
              <select class="form-control" name="role">
                ${isSuper ? `<option value="super_admin" ${role === "super_admin" ? "selected" : ""}>Super Admin</option>` : ""}
                ${["school_admin", "teacher", "accountant", "parent", "student"].map((r) => `<option value="${r}" ${role === r ? "selected" : ""}>${r.replace("_", " ")}</option>`).join("")}
              </select>
            </div>
            <div class="form-group"><label>Email</label><input type="email" class="form-control" name="email" value="${BPS.esc(email)}" /></div>
            <div class="form-group"><label>Phone</label><input class="form-control" name="phone" value="${BPS.esc(phone)}" /></div>
            <div class="form-group"><label>Account Status</label><select class="form-control" name="is_active"><option value="1" ${isActive ? "selected" : ""}>Active</option><option value="0" ${!isActive ? "selected" : ""}>Inactive</option></select></div>
            <div class="form-group"><label>Reset Password (Optional)</label><input type="password" class="form-control" name="new_password" placeholder="Leave blank to keep current" /></div>
          </div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-upd-usr">Save Changes</button>`,
    });
    document.getElementById("btn-upd-usr").onclick = async () => {
      const payload = Object.fromEntries(new FormData(document.getElementById("usr-edit-form")).entries());
      payload.is_active = payload.is_active === "1";
      try {
        await BPS.api(`/api/users/${id}`, { method: "PUT", body: payload });
        BPS.toast("User updated!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  };

  BPS.modules._usrDel = async (id, uname) => {
    if (!confirm(`Delete user "${uname}"?`)) return;
    try { await BPS.api(`/api/users/${id}`, { method: "DELETE" }); BPS.toast("User deleted.", "success"); renderTab(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };

  BPS.modules._restoreBackup = async (filename) => {
    if (!confirm(`Restore database from "${filename}"? A safety snapshot of the current database will be saved automatically first.`)) return;
    try {
      const res = await BPS.api("/api/backups/restore", { method: "POST", body: { filename } });
      BPS.toast(res.message, "success");
      renderTab();
    } catch (err) { BPS.toast(err.message, "error"); }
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
