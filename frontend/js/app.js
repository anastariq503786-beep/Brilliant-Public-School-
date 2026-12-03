window.BPS = window.BPS || {};

BPS.state = {
  user: null,
  school: { name: "Brilliant Public School", motto: "Excellence in Knowledge, Character & Leadership" },
  currentView: "dashboard",
};

BPS.MENU_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "📊", roles: ["super_admin", "school_admin", "teacher", "accountant", "parent", "student"] },
  { id: "portal", label: "Parent / Student Portal", icon: "👪", roles: ["parent", "student"] },
  { id: "students", label: "Students", icon: "🎓", roles: ["super_admin", "school_admin", "teacher", "accountant"] },
  { id: "teachers", label: "Teachers", icon: "👩‍🏫", roles: ["super_admin", "school_admin", "teacher"] },
  { id: "classes", label: "Classes & Promotion", icon: "🏫", roles: ["super_admin", "school_admin", "teacher"] },
  { id: "attendance", label: "Attendance", icon: "✅", roles: ["super_admin", "school_admin", "teacher"] },
  { id: "fees", label: "Fees & Accounts", icon: "💳", roles: ["super_admin", "school_admin", "accountant"] },
  { id: "exams", label: "Exams & Results", icon: "📝", roles: ["super_admin", "school_admin", "teacher"] },
  { id: "timetable", label: "Timetable", icon: "🗓️", roles: ["super_admin", "school_admin", "teacher", "parent", "student"] },
  { id: "notices", label: "Notices", icon: "📢", roles: ["super_admin", "school_admin", "teacher", "accountant", "parent", "student"] },
  { id: "reports", label: "Reports & Exports", icon: "📈", roles: ["super_admin", "school_admin", "teacher", "accountant"] },
  { id: "admin", label: "Users & Backups", icon: "🛡️", roles: ["super_admin", "school_admin"] },
];

BPS.DEMO_ACCOUNTS = [
  { role: "super_admin", label: "Super Admin", user: "superadmin", pass: "SuperAdmin@123" },
  { role: "school_admin", label: "School Admin", user: "admin", pass: "Admin@123" },
  { role: "teacher", label: "Teacher", user: "teacher1", pass: "Teacher@123" },
  { role: "accountant", label: "Accountant", user: "accountant", pass: "Account@123" },
  { role: "parent", label: "Parent", user: "parent1", pass: "Parent@123" },
  { role: "student", label: "Student", user: "student1", pass: "Student@123" },
];

BPS.renderLogin = function () {
  let selectedRole = "";
  const root = document.getElementById("app");
  root.innerHTML = `
    <div class="login-shell">
      <div class="login-hero">
        <div class="login-brand">
          <div class="brand-logo-box">${BPS.ui.schoolCrest(34)}</div>
          <div>
            <h1>Brilliant Public School</h1>
            <span style="opacity:0.85;font-size:13px;">School Management Software</span>
          </div>
        </div>

        <div class="login-hero-copy">
          <h2>Unified Digital Campus for Excellence & Transparency</h2>
          <p>Manage admissions, daily attendance, fees, examinations, report cards, timetables, and parent engagement from one secure blue-and-white platform.</p>
          <div class="hero-highlights">
            <div class="hero-pill"><strong>6 Role Portals</strong><span>Strict role-based access control</span></div>
            <div class="hero-pill"><strong>Instant Reports</strong><span>One-click PDF & Excel exports</span></div>
            <div class="hero-pill"><strong>Smart Finance</strong><span>Monthly billing, concessions & receipts</span></div>
            <div class="hero-pill"><strong>Data Safety</strong><span>Encrypted passwords & DB backups</span></div>
          </div>
        </div>

        <div style="font-size:12px;opacity:0.75;">
          © ${new Date().getFullYear()} Brilliant Public School • All Rights Reserved
        </div>
      </div>

      <div class="login-panel">
        <div class="login-card">
          <div class="login-card-header">
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
              ${BPS.ui.schoolCrest(30)}
              <h2>Brilliant Public School</h2>
            </div>
            <p>Sign in with your assigned role and credentials</p>
          </div>

          <div class="role-grid" id="login-role-grid">
            ${BPS.DEMO_ACCOUNTS.map(
              (a) => `<button type="button" class="role-chip" data-role="${a.role}">${BPS.esc(a.label)}</button>`
            ).join("")}
          </div>

          <form id="login-form">
            <div class="form-group">
              <label>Username or Email</label>
              <input class="form-control" id="login-username" name="username" required placeholder="Enter username" autocomplete="username" />
            </div>
            <div class="form-group">
              <label>Password</label>
              <div style="display:flex;gap:6px;">
                <input type="password" class="form-control" id="login-password" name="password" required placeholder="Enter password" autocomplete="current-password" />
                <button type="button" class="btn btn-outline" id="toggle-pwd-btn" style="padding:0 12px;">Show</button>
              </div>
            </div>
            <div id="login-error" style="color:var(--danger);font-size:13px;margin-bottom:10px;"></div>
            <button type="submit" class="btn btn-primary" style="width:100%;padding:11px;font-size:14.5px;" id="login-submit-btn">Sign In to Dashboard</button>
          </form>

          <div class="demo-box">
            <div class="demo-box-title">Quick Demo Access (Click to Autofill):</div>
            <div class="demo-btn-row">
              ${BPS.DEMO_ACCOUNTS.map(
                (a) => `<button type="button" class="demo-fill-btn" data-role="${a.role}" data-user="${a.user}" data-pass="${a.pass}">${BPS.esc(a.label)}</button>`
              ).join("")}
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  function setActiveRole(role) {
    selectedRole = role;
    document.querySelectorAll(".role-chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.role === role);
    });
  }

  document.querySelectorAll(".role-chip").forEach((chip) => {
    chip.onclick = () => {
      setActiveRole(selectedRole === chip.dataset.role ? "" : chip.dataset.role);
    };
  });

  document.querySelectorAll(".demo-fill-btn").forEach((btn) => {
    btn.onclick = () => {
      setActiveRole(btn.dataset.role);
      document.getElementById("login-username").value = btn.dataset.user;
      document.getElementById("login-password").value = btn.dataset.pass;
    };
  });

  document.getElementById("toggle-pwd-btn").onclick = () => {
    const inp = document.getElementById("login-password");
    const btn = document.getElementById("toggle-pwd-btn");
    if (inp.type === "password") { inp.type = "text"; btn.textContent = "Hide"; }
    else { inp.type = "password"; btn.textContent = "Show"; }
  };

  document.getElementById("login-form").onsubmit = async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("login-error");
    const btn = document.getElementById("login-submit-btn");
    errEl.textContent = "";
    btn.disabled = true;
    btn.textContent = "Signing in...";
    try {
      const payload = {
        username: document.getElementById("login-username").value,
        password: document.getElementById("login-password").value,
      };
      if (selectedRole) payload.role = selectedRole;
      const res = await BPS.api("/api/auth/login", { method: "POST", body: payload });
      BPS.state.user = res.user;
      BPS.state.school = res.school;
      BPS.state.currentView = "dashboard";
      BPS.renderShell();
    } catch (err) {
      errEl.textContent = err.message;
      btn.disabled = false;
      btn.textContent = "Sign In to Dashboard";
    }
  };
};

BPS.renderShell = function () {
  const user = BPS.state.user;
  const allowedMenu = BPS.MENU_ITEMS.filter((item) => item.roles.includes(user.role));
  if (!allowedMenu.some((m) => m.id === BPS.state.currentView)) {
    BPS.state.currentView = allowedMenu[0].id;
  }

  document.getElementById("app").innerHTML = `
    <div class="sidebar-overlay" id="sidebar-overlay"></div>
    <div class="app-shell">
      <aside class="sidebar" id="sidebar">
        <div class="sidebar-brand">
          ${BPS.ui.schoolCrest(34)}
          <div>
            <h1>Brilliant Public School</h1>
            <span>Management Portal</span>
          </div>
        </div>
        <nav class="sidebar-nav" id="sidebar-nav">
          ${allowedMenu
            .map(
              (item) => `
            <button class="nav-item ${item.id === BPS.state.currentView ? "active" : ""}" data-view="${item.id}">
              <span class="nav-icon">${item.icon}</span>
              <span>${BPS.esc(item.label)}</span>
            </button>`
            )
            .join("")}
        </nav>
        <div class="sidebar-footer">
          <div>Signed in as <strong>${BPS.esc(user.role_label)}</strong></div>
          <div style="opacity:0.75;font-size:11px;">Session 2026-2027</div>
        </div>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="menu-toggle" id="menu-toggle">☰ Menu</button>
            <div>
              <div class="topbar-school">Brilliant Public School</div>
              <div class="topbar-sub">${BPS.esc(BPS.state.school.motto)}</div>
            </div>
          </div>
          <div class="topbar-right">
            <div class="user-pill">
              ${BPS.ui.avatar(user.full_name, user.avatar_url)}
              <div class="user-meta">
                <strong>${BPS.esc(user.full_name)}</strong>
                <span>${BPS.esc(user.role_label)}</span>
              </div>
            </div>
            <button class="btn btn-outline btn-sm" id="btn-chg-pwd">Password</button>
            <button class="btn btn-danger btn-sm" id="btn-logout">Logout</button>
          </div>
        </header>

        <main class="page-content" id="page-content"></main>
      </div>
    </div>
  `;

  const sidebar = document.getElementById("sidebar");
  const overlay = document.getElementById("sidebar-overlay");
  function closeDrawer() {
    sidebar.classList.remove("open");
    overlay.classList.remove("open");
  }
  document.getElementById("menu-toggle").onclick = () => {
    sidebar.classList.toggle("open");
    overlay.classList.toggle("open");
  };
  overlay.onclick = closeDrawer;

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.onclick = () => {
      closeDrawer();
      BPS.navigate(btn.dataset.view);
    };
  });

  document.getElementById("btn-logout").onclick = async () => {
    try { await BPS.api("/api/auth/logout", { method: "POST" }); } catch (_) {}
    BPS.state.user = null;
    BPS.renderLogin();
  };

  document.getElementById("btn-chg-pwd").onclick = () => {
    BPS.ui.openModal({
      title: "Change Password",
      bodyHtml: `
        <form id="chg-pwd-form">
          <div class="form-group"><label>Current Password *</label><input type="password" class="form-control" name="current_password" required /></div>
          <div class="form-group"><label>New Password (min 6 chars) *</label><input type="password" class="form-control" name="new_password" required minlength="6" /></div>
          <div id="pwd-err" style="color:var(--danger);font-size:13px;"></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-pwd">Update Password</button>`,
    });
    document.getElementById("btn-save-pwd").onclick = async () => {
      const form = document.getElementById("chg-pwd-form");
      if (!form.reportValidity()) return;
      try {
        const res = await BPS.api("/api/auth/change-password", {
          method: "POST",
          body: Object.fromEntries(new FormData(form).entries()),
        });
        BPS.toast(res.message, "success");
        BPS.ui.closeModal();
      } catch (err) { document.getElementById("pwd-err").textContent = err.message; }
    };
  };

  BPS.navigate(BPS.state.currentView);
};

BPS.navigate = function (viewId) {
  const user = BPS.state.user;
  const item = BPS.MENU_ITEMS.find((m) => m.id === viewId && m.roles.includes(user.role));
  if (!item) return;

  BPS.state.currentView = viewId;
  document.querySelectorAll(".nav-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === viewId);
  });

  const container = document.getElementById("page-content");
  const modFn = BPS.modules[viewId];
  if (typeof modFn === "function") {
    modFn(container);
  } else {
    container.innerHTML = `<div class="card">Module '${BPS.esc(viewId)}' not found.</div>`;
  }
};

(async function bootstrap() {
  try {
    const res = await BPS.api("/api/auth/me");
    BPS.state.user = res.user;
    BPS.state.school = res.school;
    BPS.renderShell();
  } catch (_) {
    BPS.renderLogin();
  }
})();
