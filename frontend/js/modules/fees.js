window.BPS = window.BPS || {};
BPS.modules = BPS.modules || {};

BPS.modules.fees = async function (container) {
  const canManage = ["super_admin", "school_admin", "accountant"].includes(BPS.state.user.role);
  const state = { tab: "invoices", search: "", class_id: "", status: "", month: "", classes: [] };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <h2>Fee Management & Accounts</h2>
        <p>Manage class fee structures, monthly fee generation, concessions, collections, and receipts</p>
      </div>
      ${canManage ? `<button class="btn btn-primary" id="btn-gen-fees">+ Generate Monthly Fees</button>` : ""}
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="invoices">Fee Invoices & Tracking</button>
      <button class="tab-btn" data-tab="payments">Payment History & Receipts</button>
      ${canManage ? `<button class="tab-btn" data-tab="structures">Fee Structure by Class</button>` : ""}
    </div>

    <div id="fee-tab-body">Loading...</div>
  `;

  if (canManage) {
    const clsRes = await BPS.api("/api/classes");
    state.classes = clsRes.classes || [];
  }

  async function renderTab() {
    const body = document.getElementById("fee-tab-body");

    if (state.tab === "invoices") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input class="form-control search-input" id="fee-search" placeholder="Search invoice no, student name, admission no..." value="${BPS.esc(state.search)}" />
            ${canManage ? `<select class="form-control" id="fee-cls"><option value="">All Classes</option>${state.classes.map((c) => `<option value="${c.id}" ${String(c.id) === String(state.class_id) ? "selected" : ""}>${BPS.esc(c.name)}</option>`).join("")}</select>` : ""}
            <input type="month" class="form-control" id="fee-month" value="${BPS.esc(state.month)}" title="Filter by billing month" />
            <select class="form-control" id="fee-status">
              <option value="">All Statuses</option>
              ${["Paid", "Partial", "Unpaid", "Overdue"].map((s) => `<option value="${s}" ${state.status === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
          </div>
          <div class="table-wrap" id="fee-inv-table">Loading invoices...</div>
        </div>
      `;

      async function loadInvoices() {
        const qs = BPS.buildQuery({
          search: state.search,
          class_id: state.class_id,
          month: state.month,
          status: state.status,
        });
        const { invoices } = await BPS.api(`/api/fees/invoices${qs}`);
        const wrap = document.getElementById("fee-inv-table");
        if (!invoices.length) {
          wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No fee invoices match your filters.</p>`;
          return;
        }
        wrap.innerHTML = `
          <table class="data-table">
            <thead>
              <tr>
                <th>Invoice No</th>
                <th>Student</th>
                <th>Month / Title</th>
                <th>Base</th>
                <th>Discount</th>
                <th>Net</th>
                <th>Paid</th>
                <th>Balance</th>
                <th>Due Date</th>
                <th>Status</th>
                ${canManage ? "<th>Actions</th>" : ""}
              </tr>
            </thead>
            <tbody>
              ${invoices
                .map((inv) => {
                  const bal = Math.max(0, (inv.net_amount || 0) - (inv.paid_amount || 0));
                  return `
                    <tr>
                      <td><strong>${BPS.esc(inv.invoice_no)}</strong></td>
                      <td>
                        <strong>${BPS.esc(inv.student_name)}</strong>
                        <div style="font-size:11.5px;color:var(--text-muted);">${BPS.esc(inv.class_name)} - ${BPS.esc(inv.section_name)} (${BPS.esc(inv.admission_no)})</div>
                      </td>
                      <td>${BPS.esc(inv.title)}</td>
                      <td>${BPS.money(inv.base_amount)}</td>
                      <td style="color:var(--success);">${inv.discount_amount > 0 ? "-" + BPS.money(inv.discount_amount) : "$0.00"}</td>
                      <td><strong>${BPS.money(inv.net_amount)}</strong></td>
                      <td>${BPS.money(inv.paid_amount)}</td>
                      <td style="font-weight:700;color:${bal > 0 ? "var(--danger)" : "var(--success)"};">${BPS.money(bal)}</td>
                      <td>${BPS.esc(inv.due_date)}</td>
                      <td>${BPS.ui.badge(inv.status)}</td>
                      ${
                        canManage
                          ? `<td>
                              <div style="display:flex;gap:5px;">
                                ${bal > 0 ? `<button class="btn btn-primary btn-sm" onclick="BPS.modules._feePayModal(${inv.id}, '${BPS.esc(inv.invoice_no)}', '${BPS.esc(inv.student_name)}', ${bal})">Collect</button>` : ""}
                                <button class="btn btn-outline btn-sm" onclick="BPS.modules._feeAdjustModal(${inv.id}, ${inv.discount_amount}, '${BPS.esc(inv.discount_reason || "")}', ${inv.late_fine})">Concession</button>
                              </div>
                            </td>`
                          : ""
                      }
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;
      }

      document.getElementById("fee-search").oninput = (e) => { state.search = e.target.value; loadInvoices(); };
      const clsEl = document.getElementById("fee-cls");
      if (clsEl) clsEl.onchange = (e) => { state.class_id = e.target.value; loadInvoices(); };
      document.getElementById("fee-month").onchange = (e) => { state.month = e.target.value; loadInvoices(); };
      document.getElementById("fee-status").onchange = (e) => { state.status = e.target.value; loadInvoices(); };
      await loadInvoices();
    } else if (state.tab === "payments") {
      body.innerHTML = `
        <div class="card">
          <div class="filter-bar">
            <input class="form-control search-input" id="pay-search" placeholder="Search receipt no, invoice no, student name..." />
          </div>
          <div class="table-wrap" id="pay-table">Loading payment history...</div>
        </div>
      `;
      async function loadPayments() {
        const qs = BPS.buildQuery({ search: document.getElementById("pay-search").value });
        const { payments } = await BPS.api(`/api/fees/payments${qs}`);
        const wrap = document.getElementById("pay-table");
        if (!payments.length) {
          wrap.innerHTML = `<p style="padding:20px;text-align:center;color:var(--text-muted);">No fee payments found.</p>`;
          return;
        }
        wrap.innerHTML = `
          <table class="data-table">
            <thead>
              <tr><th>Receipt No</th><th>Date</th><th>Student</th><th>Invoice</th><th>Method</th><th>Amount Paid</th><th>Collected By</th><th>Receipt</th></tr>
            </thead>
            <tbody>
              ${payments
                .map(
                  (p) => `
                <tr>
                  <td><span class="badge badge-blue">${BPS.esc(p.receipt_no)}</span></td>
                  <td>${BPS.esc(p.payment_date)}</td>
                  <td><strong>${BPS.esc(p.student_name)}</strong> (${BPS.esc(p.class_name)})</td>
                  <td>${BPS.esc(p.invoice_no)} • ${BPS.esc(p.invoice_title)}</td>
                  <td>${BPS.esc(p.payment_method)}</td>
                  <td><strong style="color:var(--success);">${BPS.money(p.amount_paid)}</strong></td>
                  <td>${BPS.esc(p.collected_by_name || "Accounts")}</td>
                  <td><button class="btn btn-secondary btn-sm" onclick="BPS.ui.showReceiptModal(${p.id})">View / Print</button></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        `;
      }
      document.getElementById("pay-search").oninput = loadPayments;
      await loadPayments();
    } else if (state.tab === "structures") {
      const { structures } = await BPS.api("/api/fees/structures");
      body.innerHTML = `
        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Add / Update Class Fee Item</h3></div>
            <form id="fee-struct-form">
              <div class="form-group"><label>Class *</label><select class="form-control" name="class_id">${state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("")}</select></div>
              <div class="form-group"><label>Fee Head / Type *</label><input class="form-control" name="fee_type" required placeholder="e.g. Tuition Fee, Transport Fee" /></div>
              <div class="form-group"><label>Amount ($) *</label><input type="number" step="0.01" min="0" class="form-control" name="amount" required /></div>
              <div class="form-group"><label>Frequency</label><select class="form-control" name="frequency"><option>Monthly</option><option>Quarterly</option><option>Annual</option><option>One-Time</option></select></div>
              <button class="btn btn-primary" type="submit">Save Fee Structure</button>
            </form>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Current Class Fee Structures</h3></div>
            <div class="table-wrap">
              <table class="data-table">
                <thead><tr><th>Class</th><th>Fee Type</th><th>Amount</th><th>Frequency</th><th></th></tr></thead>
                <tbody>
                  ${structures
                    .map(
                      (s) => `
                    <tr>
                      <td><strong>${BPS.esc(s.class_name)}</strong></td>
                      <td>${BPS.esc(s.fee_type)}</td>
                      <td>${BPS.money(s.amount)}</td>
                      <td><span class="badge badge-blue">${BPS.esc(s.frequency)}</span></td>
                      <td><button class="btn btn-danger btn-sm" onclick="BPS.modules._delFeeStruct(${s.id})">✕</button></td>
                    </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      `;
      document.getElementById("fee-struct-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          await BPS.api("/api/fees/structures", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
          BPS.toast("Fee structure saved!", "success");
          renderTab();
        } catch (err) { BPS.toast(err.message, "error"); }
      };
    }
  }

  BPS.modules._feePayModal = function (invId, invNo, studentName, balance) {
    BPS.ui.openModal({
      title: `Collect Fee Payment — ${invNo}`,
      bodyHtml: `
        <p style="margin-top:0;">Student: <strong>${BPS.esc(studentName)}</strong> • Remaining Balance: <strong style="color:var(--danger);">${BPS.money(balance)}</strong></p>
        <form id="fee-pay-form">
          <div class="form-grid">
            <div class="form-group"><label>Amount to Pay ($) *</label><input type="number" step="0.01" min="0.01" max="${balance}" class="form-control" name="amount_paid" required value="${balance}" /></div>
            <div class="form-group"><label>Payment Method *</label><select class="form-control" name="payment_method"><option>Cash</option><option>Bank Transfer</option><option>Card</option><option>Cheque</option><option>Online</option></select></div>
            <div class="form-group"><label>Payment Date *</label><input type="date" class="form-control" name="payment_date" required value="${BPS.today()}" /></div>
            <div class="form-group"><label>Reference / Txn No</label><input class="form-control" name="reference_no" placeholder="Optional" /></div>
            <div class="form-group full"><label>Remarks</label><input class="form-control" name="remarks" placeholder="e.g. Paid at counter" /></div>
          </div>
          <div id="pay-err" style="color:var(--danger);font-size:13px;"></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-confirm-pay">Record Payment & Generate Receipt</button>`,
    });
    document.getElementById("btn-confirm-pay").onclick = async () => {
      const form = document.getElementById("fee-pay-form");
      if (!form.reportValidity()) return;
      const payload = Object.fromEntries(new FormData(form).entries());
      payload.invoice_id = invId;
      try {
        const res = await BPS.api("/api/fees/pay", { method: "POST", body: payload });
        BPS.toast(res.message, "success");
        BPS.ui.closeModal();
        renderTab();
        BPS.ui.showReceiptModal(res.payment_id);
      } catch (err) {
        document.getElementById("pay-err").textContent = err.message;
      }
    };
  };

  BPS.modules._feeAdjustModal = function (invId, discount, reason, fine) {
    BPS.ui.openModal({
      title: "Apply Discount / Concession / Fine",
      bodyHtml: `
        <form id="fee-adj-form">
          <div class="form-group"><label>Discount / Concession ($)</label><input type="number" step="0.01" min="0" class="form-control" name="discount_amount" value="${discount}" /></div>
          <div class="form-group"><label>Concession Reason</label><input class="form-control" name="discount_reason" value="${BPS.esc(reason)}" placeholder="e.g. Merit Scholarship / Sibling Discount" /></div>
          <div class="form-group"><label>Late Fine ($)</label><input type="number" step="0.01" min="0" class="form-control" name="late_fine" value="${fine}" /></div>
        </form>
      `,
      footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-save-adj">Save Adjustments</button>`,
    });
    document.getElementById("btn-save-adj").onclick = async () => {
      const payload = Object.fromEntries(new FormData(document.getElementById("fee-adj-form")).entries());
      try {
        await BPS.api(`/api/fees/invoices/${invId}`, { method: "PUT", body: payload });
        BPS.toast("Invoice updated!", "success");
        BPS.ui.closeModal();
        renderTab();
      } catch (err) { BPS.toast(err.message, "error"); }
    };
  };

  BPS.modules._delFeeStruct = async (id) => {
    try { await BPS.api(`/api/fees/structures/${id}`, { method: "DELETE" }); BPS.toast("Removed.", "success"); renderTab(); }
    catch (err) { BPS.toast(err.message, "error"); }
  };

  if (canManage) {
    document.getElementById("btn-gen-fees").onclick = () => {
      BPS.ui.openModal({
        title: "Generate Monthly Fee Invoices",
        bodyHtml: `
          <form id="fee-gen-form">
            <div class="form-group"><label>Billing Month *</label><input type="month" class="form-control" name="billing_month" required value="${BPS.currentMonth()}" /></div>
            <div class="form-group"><label>Due Date *</label><input type="date" class="form-control" name="due_date" required value="${BPS.today()}" /></div>
            <div class="form-group"><label>Class Scope</label><select class="form-control" name="class_id"><option value="">All Active Classes</option>${state.classes.map((c) => `<option value="${c.id}">${BPS.esc(c.name)}</option>`).join("")}</select></div>
            <div class="form-group"><label>Default Concession ($)</label><input type="number" step="0.01" min="0" class="form-control" name="discount_amount" value="0" /></div>
            <div class="form-group"><label>Concession Reason</label><input class="form-control" name="discount_reason" placeholder="Optional" /></div>
          </form>
        `,
        footerHtml: `<button class="btn btn-outline" onclick="BPS.ui.closeModal()">Cancel</button><button class="btn btn-primary" id="btn-run-gen">Generate Invoices</button>`,
      });
      document.getElementById("btn-run-gen").onclick = async () => {
        const form = document.getElementById("fee-gen-form");
        if (!form.reportValidity()) return;
        try {
          const res = await BPS.api("/api/fees/generate", { method: "POST", body: Object.fromEntries(new FormData(form).entries()) });
          BPS.toast(res.message, "success");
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
