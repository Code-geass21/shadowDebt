import React, { useState } from 'react';

const SECTIONS = [
  { id: 'quick-start', title: '1. Quick Start & Navigation' },
  { id: 'contacts', title: '2. Managing People & Banks' },
  { id: 'loans', title: '3. Creating & Managing Loans' },
  { id: 'payments', title: '4. Recording & Splitting Payments' },
  { id: 'fees', title: '5. Fees, Penalties & Taxes' },
  { id: 'preclose', title: '6. Pre-Closing, Cancelling & Bad Debt' },
  { id: 'loan-tabs', title: '7. Loan Tabs, Documents & Statements' },
  { id: 'interest', title: '8. How Interest & EMIs Are Calculated' },
  { id: 'dashboard', title: '9. Dashboard, Charts & Monthly Snapshots' },
  { id: 'targets', title: '10. Monthly Payment Targets' },
  { id: 'alerts', title: '11. Alerts & Reminders' },
  { id: 'backup-restore', title: '12. Backing Up & Restoring Your Data' },
  { id: 'profile', title: '13. Profile, Theme & Account Security' },
];

export default function Help() {
  const [query, setQuery] = useState('');

  const scrollToSection = (sectionId) => {
    const element = document.getElementById(sectionId);
    if (element) {
      const yOffset = -20;
      const y = element.getBoundingClientRect().top + window.pageYOffset + yOffset;
      window.scrollTo({ top: y, behavior: 'smooth' });
    }
  };

  const containerStyle = {
    maxWidth: 1020,
    margin: '0 auto',
    paddingBottom: 90,
  };

  const cardStyle = {
    background: 'var(--bg-card)',
    borderRadius: 12,
    padding: '26px 30px',
    marginBottom: 22,
    border: '1px solid var(--border-color)',
  };

  const h2Style = {
    fontSize: 20,
    fontWeight: 700,
    color: 'var(--text-primary)',
    marginBottom: 14,
    paddingBottom: 10,
    borderBottom: '1px solid var(--border-color)',
  };

  const h3Style = {
    fontSize: 15,
    fontWeight: 700,
    color: 'var(--text-primary)',
    marginTop: 18,
    marginBottom: 8,
  };

  const pStyle = {
    fontSize: 14,
    color: 'var(--text-secondary)',
    lineHeight: 1.7,
    marginBottom: 12,
  };

  const listStyle = {
    fontSize: 14,
    color: 'var(--text-secondary)',
    lineHeight: 1.7,
    paddingLeft: 22,
    marginBottom: 12,
  };

  const liStyle = { marginBottom: 6 };

  const tipStyle = {
    background: 'var(--bg-tertiary)',
    borderLeft: '4px solid var(--text-link)',
    borderRadius: 8,
    padding: '12px 16px',
    marginTop: 12,
    marginBottom: 12,
    fontSize: 13,
    color: 'var(--text-secondary)',
    lineHeight: 1.6,
  };

  const warnStyle = {
    background: 'var(--alert-yellow-bg)',
    borderLeft: '4px solid #f59e0b',
    borderRadius: 8,
    padding: '12px 16px',
    marginTop: 12,
    marginBottom: 12,
    fontSize: 13,
    color: 'var(--text-primary)',
    lineHeight: 1.6,
  };

  const strongStyle = { color: 'var(--text-primary)', fontWeight: 600 };

  const normalizedQuery = query.trim().toLowerCase();
  const visibleToc = SECTIONS.filter(
    (s) => !normalizedQuery || s.title.toLowerCase().includes(normalizedQuery)
  );

  return (
    <div style={containerStyle}>
      <div className="page-header" style={{ marginBottom: 20 }}>
        <div>
          <div className="page-title">Help &amp; User Guide</div>
          <div className="page-sub">
            Step-by-step instructions for tracking loans, payments, interest, targets, and backups in Shadow Debt
          </div>
        </div>
      </div>

      {/* Quick Jump Index */}
      <div
        style={{
          ...cardStyle,
          borderTop: '4px solid var(--text-link)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 12,
            marginBottom: 16,
          }}
        >
          <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
            Quick Jump Guide
          </div>
          <input
            className="input"
            style={{ maxWidth: 280 }}
            placeholder="Filter topics (e.g. payment, EMI, backup)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
            gap: '8px 18px',
          }}
        >
          {visibleToc.map((section) => (
            <button
              key={section.id}
              type="button"
              onClick={() => scrollToSection(section.id)}
              style={{
                background: 'none',
                border: 'none',
                textAlign: 'left',
                padding: '6px 4px',
                cursor: 'pointer',
                color: 'var(--text-link)',
                fontSize: 14,
                fontWeight: 600,
              }}
            >
              {section.title}
            </button>
          ))}
        </div>
      </div>

      {/* 1. Quick Start */}
      <div id="quick-start" style={cardStyle}>
        <h2 style={h2Style}>1. Quick Start &amp; Navigation</h2>
        <p style={pStyle}>
          Shadow Debt helps you keep track of both money you have <span style={strongStyle}>lent out</span> and money you have <span style={strongStyle}>borrowed</span>, along with repayments, interest, fees, documents, and debt-free goals.
        </p>

        <h3 style={h3Style}>Recommended First-Time Setup (3 Steps)</h3>
        <ol style={listStyle}>
          <li style={liStyle}>
            <span style={strongStyle}>Add a Contact first:</span> Open <span style={strongStyle}>People</span> in the left sidebar and add the person or bank involved in your loan.
          </li>
          <li style={liStyle}>
            <span style={strongStyle}>Create the Loan:</span> Open <span style={strongStyle}>Loans</span>, click <span style={strongStyle}>+ New Loan</span>, pick that contact, and enter the amount, date, and interest terms.
          </li>
          <li style={liStyle}>
            <span style={strongStyle}>Record Payments as they happen:</span> Open any loan and click <span style={strongStyle}>+ Add Payment</span> whenever money is paid or received. Your balance, interest, and status update automatically.
          </li>
        </ol>

        <h3 style={h3Style}>Left Sidebar Overview</h3>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Dashboard:</span> Your live portfolio summary, 18-month trend chart, targets, overdue/upcoming loans, and historical month snapshots.</li>
          <li style={liStyle}><span style={strongStyle}>People:</span> Directory of friends, family, colleagues, and banks/institutions you lend to or borrow from.</li>
          <li style={liStyle}><span style={strongStyle}>Loans:</span> Complete list of all loans with search, filters, CSV export, and quick creation.</li>
          <li style={liStyle}><span style={strongStyle}>Alerts:</span> Upcoming EMI reminders, overdue notices, and partial payment updates. The red badge shows how many active alerts need attention.</li>
          <li style={liStyle}><span style={strongStyle}>Backup &amp; Restore:</span> Save portable copies of your data and documents, or restore from a previous backup.</li>
          <li style={liStyle}><span style={strongStyle}>Bottom Footer:</span> Click your name for <span style={strongStyle}>Settings &amp; Profile</span>, switch between <span style={strongStyle}>Light / Dark</span> mode, or <span style={strongStyle}>Logout</span>.</li>
        </ul>
      </div>

      {/* 2. People */}
      <div id="contacts" style={cardStyle}>
        <h2 style={h2Style}>2. Managing People &amp; Banks</h2>
        <p style={pStyle}>
          Every loan must be linked to a contact. Keeping all loans under one contact lets you see your total history and net balance with that person or bank in one place.
        </p>

        <h3 style={h3Style}>How to Add a Person or Bank</h3>
        <ol style={listStyle}>
          <li style={liStyle}>Go to <span style={strongStyle}>People</span> in the sidebar and click <span style={strongStyle}>+ Add Contact</span>.</li>
          <li style={liStyle}>
            Choose the contact type at the top of the form:
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li><span style={strongStyle}>Individual:</span> For friends, family, or colleagues. Includes Nickname, Relationship, Date of Birth, National ID, ID Expiry, KYC Status, Trust Score (0–100), and Emergency Contact.</li>
              <li><span style={strongStyle}>Institution / Bank:</span> For banks, credit cards, or formal lenders. Keeps the form focused on Institution Name, Support Phone, Support Email, Branch Address, and Account Notes (such as IFSC or loan account numbers).</li>
            </ul>
          </li>
          <li style={liStyle}>Fill in the details (only the Name is required) and click <span style={strongStyle}>Add Contact</span>.</li>
        </ol>

        <h3 style={h3Style}>Viewing, Editing &amp; Removing Contacts</h3>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>View full history:</span> Click any contact's name to open their detail page. You will see their <span style={strongStyle}>Total Lent</span>, <span style={strongStyle}>Total Borrowed</span>, and <span style={strongStyle}>Net Outstanding Balance</span> separated by currency, plus a full table of all loans with them.</li>
          <li style={liStyle}><span style={strongStyle}>Edit details:</span> Click the pencil icon on a contact card to update phone numbers, notes, or KYC status. Changes automatically appear on all linked loans.</li>
          <li style={liStyle}><span style={strongStyle}>Delete / Archive:</span> Clicking the trash icon deletes a contact if they have no loans. If they already have loans attached, they are safely archived instead so your loan history is never broken.</li>
        </ul>
      </div>

      {/* 3. Loans */}
      <div id="loans" style={cardStyle}>
        <h2 style={h2Style}>3. Creating &amp; Managing Loans</h2>

        <h3 style={h3Style}>How to Add a New Loan</h3>
        <ol style={listStyle}>
          <li style={liStyle}>Go to <span style={strongStyle}>Loans</span> and click <span style={strongStyle}>+ New Loan</span>.</li>
          <li style={liStyle}>Select the <span style={strongStyle}>Person</span> (must be created in People first).</li>
          <li style={liStyle}>
            Choose the <span style={strongStyle}>Direction</span>:
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li><span style={strongStyle}>I Lent (they owe me):</span> Money you gave out and expect back.</li>
              <li><span style={strongStyle}>I Borrowed (I owe them):</span> Money you owe to a person or bank.</li>
            </ul>
          </li>
          <li style={liStyle}>
            Choose the <span style={strongStyle}>Institution Type</span>:
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li><span style={strongStyle}>Non-Institutional (Friend / Informal):</span> Calculates daily interest using exact calendar days (Actual/365).</li>
              <li><span style={strongStyle}>Institutional (Bank / Formal):</span> Calculates interest using the standard 30/360 banking convention.</li>
            </ul>
          </li>
          <li style={liStyle}>Select the <span style={strongStyle}>Currency</span> (INR, EUR, USD, or GBP) and enter the <span style={strongStyle}>Principal Amount</span>.</li>
          <li style={liStyle}>
            Configure interest (leave at <span style={strongStyle}>0</span> for interest-free loans):
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li><span style={strongStyle}>Interest Rate &amp; Period:</span> Defaults to <span style={strongStyle}>Yearly</span> (annual percentage rate). If you switch Period to Monthly, Weekly, or Daily, check the <span style={strongStyle}>Effective APR</span> preview shown right beneath the input to make sure it matches your agreement.</li>
              <li><span style={strongStyle}>Interest Type:</span> Choose <span style={strongStyle}>Simple</span> or <span style={strongStyle}>Compound</span>.</li>
            </ul>
          </li>
          <li style={liStyle}>
            Set optional schedule dates:
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li><span style={strongStyle}>Tenure (in Months):</span> Enter the number of months (e.g. 12) to automatically calculate a fixed EMI and generate an EMI schedule. Leave blank for flexible / open-ended loans.</li>
              <li><span style={strongStyle}>Date Issued:</span> The date the money was actually handed over or disbursed.</li>
              <li><span style={strongStyle}>EMI Start Date &amp; Due Date:</span> Used for EMI schedules and upcoming/overdue alerts. Both must be on or after the Date Issued.</li>
            </ul>
          </li>
          <li style={liStyle}>Optionally add an <span style={strongStyle}>Upfront Charge</span> (e.g., Processing/Appraisal Fee), <span style={strongStyle}>Purpose</span>, and <span style={strongStyle}>Notes</span>, then click <span style={strongStyle}>Create Loan</span>.</li>
        </ol>

        <h3 style={h3Style}>Searching, Filtering &amp; Exporting Loans</h3>
        <ul style={listStyle}>
          <li style={liStyle}>Use the search box to filter by person name or purpose.</li>
          <li style={liStyle}>Filter by <span style={strongStyle}>Direction</span>, <span style={strongStyle}>Currency</span>, or pick multiple statuses at once using the <span style={strongStyle}>All Statuses</span> checkbox menu (including a one-click <span style={strongStyle}>Open Only</span> shortcut for Active, Partial, and Overdue loans).</li>
          <li style={liStyle}>Click <span style={strongStyle}>Export CSV</span> to download a spreadsheet of all loans.</li>
        </ul>

        <h3 style={h3Style}>Editing a Loan</h3>
        <p style={pStyle}>
          Open any loan and click <span style={strongStyle}>Edit Loan</span> to update terms such as principal, interest rate, tenure, EMI start date, or due date. Saving automatically recalculates the EMI, interest ledger, and balance.
        </p>
        <div style={tipStyle}>
          <span style={strongStyle}>Currency Lock:</span> Once a loan has at least one payment or fee recorded, its currency is locked so mixed-currency mistakes cannot corrupt your totals.
        </div>
      </div>

      {/* 4. Payments */}
      <div id="payments" style={cardStyle}>
        <h2 style={h2Style}>4. Recording &amp; Splitting Payments</h2>
        <p style={pStyle}>
          Open any active, partial, or overdue loan and click <span style={strongStyle}>+ Add Payment</span>. Payments cannot be dated before the loan's issue date or in the future.
        </p>

        <h3 style={h3Style}>Option A: Automatic Split (Default)</h3>
        <p style={pStyle}>
          Enter the <span style={strongStyle}>Total Cash Deducted</span>, payment date, method (Cash, Bank Transfer, UPI, Crypto, Other), optional TDS %, and notes. Shadow Debt automatically splits the payment in standard order:
        </p>
        <ol style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>1st — Pending Fees:</span> Clears any unpaid fees dated on or before the payment date (oldest first).</li>
          <li style={liStyle}><span style={strongStyle}>2nd — Accrued Interest:</span> Pays off unpaid interest accrued up to the payment date.</li>
          <li style={liStyle}><span style={strongStyle}>3rd — Principal:</span> Everything remaining reduces your principal balance.</li>
        </ol>

        <h3 style={h3Style}>Option B: Manual Split (Match Bank Statement)</h3>
        <p style={pStyle}>
          If your bank statement breaks down an EMI into exact numbers that differ slightly from the automatic calculation, tick <span style={strongStyle}>Manual Split (Match Bank Statement)</span> and enter:
        </p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Amount toward Principal</span></li>
          <li style={liStyle}><span style={strongStyle}>Amount toward Interest</span></li>
          <li style={liStyle}><span style={strongStyle}>Amount toward Fees</span> (optional — clears pending fees oldest first)</li>
          <li style={liStyle}><span style={strongStyle}>Tax / GST Deducted by Bank</span> (optional)</li>
        </ul>
        <p style={pStyle}>
          The sum of those components must equal the <span style={strongStyle}>Total Cash Deducted</span> so no money is ever lost or double-counted.
        </p>

        <h3 style={h3Style}>Deleting a Payment</h3>
        <p style={pStyle}>
          If you recorded a payment by mistake, click the red trash icon next to it in the <span style={strongStyle}>Payments</span> tab. The entire loan timeline recalculates immediately—even if the loan was previously marked <span style={strongStyle}>Settled</span>, deleting the payoff payment will reopen it with the accurate remaining balance.
        </p>
      </div>

      {/* 5. Fees */}
      <div id="fees" style={cardStyle}>
        <h2 style={h2Style}>5. Fees, Penalties &amp; Taxes</h2>
        <p style={pStyle}>
          Use the <span style={strongStyle}>Fees &amp; Charges</span> tab inside a loan to track processing fees, appraisal charges, legal fees, or late payment penalties.
        </p>
        <ol style={listStyle}>
          <li style={liStyle}>Click <span style={strongStyle}>+ Add Charge</span>.</li>
          <li style={liStyle}>Choose the <span style={strongStyle}>Charge Type</span> and enter the <span style={strongStyle}>Date Incurred</span> (cannot be in the future).</li>
          <li style={liStyle}>Enter the base <span style={strongStyle}>Amount</span> and optional <span style={strongStyle}>Tax Rate (%)</span> (for example, 18 for 18% GST).</li>
          <li style={liStyle}>Click <span style={strongStyle}>Add Charge to Balance</span>.</li>
        </ol>

        <div style={tipStyle}>
          <span style={strongStyle}>Why the Date Incurred matters:</span> Fees only apply from their incurred date onward. Adding a late penalty today will never rewrite the splits of payments you made last month. For upfront bank processing fees, set the Date Incurred to the loan's <span style={strongStyle}>Date Issued</span>. Once payments cover a fee, its badge automatically turns from yellow <span style={strongStyle}>PENDING</span> to green <span style={strongStyle}>PAID</span>.
        </div>
      </div>

      {/* 6. Pre-Close / Cancel / Default */}
      <div id="preclose" style={cardStyle}>
        <h2 style={h2Style}>6. Pre-Closing, Cancelling &amp; Bad Debt</h2>
        <p style={pStyle}>
          On an open loan's detail page (or Loans list), you have three ways to close out a loan outside normal repayments:
        </p>

        <h3 style={h3Style}>Pre-Close Loan (Early Full Settlement)</h3>
        <ol style={listStyle}>
          <li style={liStyle}>Click <span style={strongStyle}>Pre-Close Loan</span> at the top of the loan page.</li>
          <li style={liStyle}>Select the <span style={strongStyle}>Settlement Date</span> and optionally enter a <span style={strongStyle}>Pre-Closure Penalty</span> and <span style={strongStyle}>GST / Tax (%)</span>.</li>
          <li style={liStyle}>The modal immediately shows a live quote with the exact balance as of that date plus penalty and tax. You can pick a <span style={strongStyle}>future date</span> to preview what it will cost to close the loan later.</li>
          <li style={liStyle}>When you are ready to settle (for today or a past date), choose the payment method and click <span style={strongStyle}>Settle &amp; Close Loan</span>. The foreclosure fee and final payoff payment are recorded together and the loan becomes <span style={strongStyle}>Settled</span>.</li>
        </ol>

        <h3 style={h3Style}>Mark Default (Unrecoverable Bad Debt)</h3>
        <p style={pStyle}>
          If a borrower will never repay a loan, click <span style={strongStyle}>Mark Default</span>. Interest stops accruing on the write-off date, the remaining unpaid balance is preserved as <span style={strongStyle}>Bad Debt</span> on your Dashboard and Lifetime Loss chart, and it is removed from your active receivable totals.
        </p>

        <h3 style={h3Style}>Cancel vs. Delete</h3>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Cancel (on the Loans page):</span> Marks a loan as <span style={strongStyle}>Cancelled</span> and wipes its remaining balance to 0 while keeping the record for reference. Defaulted loans cannot be cancelled so your bad-debt history stays protected.</li>
          <li style={liStyle}><span style={strongStyle}>Delete:</span> Permanently removes the loan, its payments, fees, interest ledger, and uploaded attachments. This cannot be undone.</li>
        </ul>
      </div>

      {/* 7. Loan Tabs & Statements */}
      <div id="loan-tabs" style={cardStyle}>
        <h2 style={h2Style}>7. Loan Tabs, Documents &amp; Statements</h2>
        <p style={pStyle}>Every loan page organizes its full history into six tabs:</p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Payments:</span> Full payment history showing total cash paid, how much went to interest vs. principal, tax/TDS, and payment method or Bank Match tag.</li>
          <li style={liStyle}><span style={strongStyle}>Fees &amp; Charges:</span> All upfront and penalty charges with GST and live Pending/Paid status.</li>
          <li style={liStyle}><span style={strongStyle}>Attachments (Document Vault):</span> Upload signed agreements, ID proofs, or receipts (<span style={strongStyle}>JPG, PNG, WEBP, or PDF</span>). Files are stored privately and can be downloaded or deleted at any time.</li>
          <li style={liStyle}><span style={strongStyle}>Interest Ledger:</span> Month-by-month breakdown showing opening balance, interest accrued in that period, and closing balance.</li>
          <li style={liStyle}><span style={strongStyle}>Audit Log:</span> Chronological record of every loan edit, payment addition/deletion, fee change, statement export, and status change.</li>
          <li style={liStyle}><span style={strongStyle}>EMI Schedule:</span> For loans with a tenure set, displays every expected installment date with projected interest, upfront fees, principal, and remaining balance.</li>
        </ul>

        <h3 style={h3Style}>Exporting an Official Loan Statement</h3>
        <p style={pStyle}>
          At the top-right of any loan page, open the <span style={strongStyle}>Export Statement</span> dropdown and choose <span style={strongStyle}>PDF</span>, <span style={strongStyle}>Excel</span>, or <span style={strongStyle}>Text</span>. The statement includes party details, principal, interest rate, principal/interest/tax paid, current balance due, and full transaction history.
        </p>
      </div>

      {/* 8. Interest & EMI Math */}
      <div id="interest" style={cardStyle}>
        <h2 style={h2Style}>8. How Interest &amp; EMIs Are Calculated</h2>
        <p style={pStyle}>
          Whenever you add, edit, or delete a payment or fee, Shadow Debt replays the entire loan from its issue date up to today so balances are always exact.
        </p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Simple Interest:</span> Accrues only on your remaining unpaid principal. Unpaid interest does not earn interest on itself.</li>
          <li style={liStyle}><span style={strongStyle}>Compound Interest:</span> Unpaid interest rolls into the next period's opening balance at the end of each compounding period. Standard <span style={strongStyle}>Yearly (APR)</span> bank loans compound <span style={strongStyle}>monthly</span> (month-end rests), matching how real bank loans roll unpaid monthly interest into the next month. Mid-month partial payments never trigger premature compounding.</li>
          <li style={liStyle}><span style={strongStyle}>Day Count:</span> Informal loans count exact calendar days out of 365 (<span style={strongStyle}>Actual/365</span>). Institutional/bank loans use the standard <span style={strongStyle}>30/360</span> banking convention (every full month counts as 30 days, including end-of-February handling).</li>
          <li style={liStyle}><span style={strongStyle}>Fixed EMI:</span> When you set a tenure in months, Shadow Debt calculates the standard reducing-balance monthly installment automatically and updates it whenever you edit principal, rate, period, or tenure.</li>
        </ul>
      </div>

      {/* 9. Dashboard */}
      <div id="dashboard" style={cardStyle}>
        <h2 style={h2Style}>9. Dashboard, Charts &amp; Monthly Snapshots</h2>
        <p style={pStyle}>
          The Dashboard gives you an instant health check of your lending and borrowing, with every total grouped cleanly by currency (INR, EUR, USD, GBP are never mixed together).
        </p>

        <h3 style={h3Style}>Summary &amp; Health Cards</h3>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Total Receivable / Total Payable:</span> Current unpaid balance across open lent and borrowed loans, plus active loan counts.</li>
          <li style={liStyle}><span style={strongStyle}>Overdue &amp; Settled:</span> Quick counts of loans past due (or behind on EMIs) and loans fully paid off.</li>
          <li style={liStyle}><span style={strongStyle}>Net Principal Balance:</span> Receivable minus Payable per currency (green when others owe you more; red when you owe more).</li>
          <li style={liStyle}><span style={strongStyle}>Expected Monthly Cashflow:</span> Net expected monthly EMI inflow minus outflow.</li>
          <li style={liStyle}><span style={strongStyle}>Interest Accrued (Active Lent):</span> Interest accrued so far on your open lent loans.</li>
          <li style={liStyle}><span style={strongStyle}>Total Bad Debt (Defaulted):</span> Total unrecoverable lent capital across defaulted loans.</li>
        </ul>

        <h3 style={h3Style}>18-Month Trend Chart</h3>
        <p style={pStyle}>
          The line chart tracks your journey toward being debt-free over the last 18 months:
        </p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Outstanding Lent (Green):</span> Unpaid principal still owed to you at each month-end.</li>
          <li style={liStyle}><span style={strongStyle}>Outstanding Borrowed (Orange):</span> Unpaid principal you still owe at each month-end—watch this drop toward zero as you make payments.</li>
          <li style={liStyle}><span style={strongStyle}>Lifetime Loss — Defaults (Red dashed):</span> Running lifetime total of lent money lost to defaults so you never lose sight of bad debt.</li>
        </ul>
        <p style={pStyle}>
          If you have loans in multiple currencies, a currency dropdown appears in the top-right corner of the chart card so you can inspect each currency separately.
        </p>

        <h3 style={h3Style}>Historical Month Picker</h3>
        <p style={pStyle}>
          Use the month selector at the top-right of the Dashboard to view a <span style={strongStyle}>true portfolio snapshot</span> as of the end of any of the last 12 months—showing what your balances, overdue counts, bad debt, and targets actually looked like on that date. Switch back to <span style={strongStyle}>All-Time Summary</span> for today's live view.
        </p>
      </div>

      {/* 10. Targets */}
      <div id="targets" style={cardStyle}>
        <h2 style={h2Style}>10. Monthly Payment Targets</h2>
        <p style={pStyle}>
          Targets help you stay on track with monthly repayment or collection goals.
        </p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Overall Monthly Target:</span> Click <span style={strongStyle}>Set Target</span> on the Dashboard, pick a currency, and enter your target monthly payment total across all loans in that currency.</li>
          <li style={liStyle}><span style={strongStyle}>Per-Loan Target:</span> Open any specific loan and click <span style={strongStyle}>Set Target</span> to set a dedicated monthly goal for that loan.</li>
          <li style={liStyle}><span style={strongStyle}>Tracking Progress:</span> Progress bars appear on both the Dashboard and the loan page, turning green once you reach 100% for the selected month.</li>
        </ul>
      </div>

      {/* 11. Alerts */}
      <div id="alerts" style={cardStyle}>
        <h2 style={h2Style}>11. Alerts &amp; Reminders</h2>
        <p style={pStyle}>
          Shadow Debt checks your loans automatically every day and raises alerts when action is needed:
        </p>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Overdue (Red):</span> Triggered when a loan passes its final due date or falls behind on scheduled EMIs.</li>
          <li style={liStyle}><span style={strongStyle}>Due Soon (Yellow):</span> Triggered when an upcoming EMI or final payoff date is within 7 days.</li>
          <li style={liStyle}><span style={strongStyle}>Partial Reminder (Blue):</span> Shows the remaining balance after a partial repayment, or a one-time <span style={strongStyle}>LOAN SETTLED</span> confirmation when a loan is fully paid off.</li>
        </ul>
        <p style={pStyle}>
          On the <span style={strongStyle}>Alerts</span> page, click the checkmark on any alert to dismiss it (or click <span style={strongStyle}>Dismiss All</span>). Dismissed alerts stay dismissed for that event, and overdue alerts automatically clear once you catch up on payments. Toggle <span style={strongStyle}>Show Dismissed</span> anytime to review past notices.
        </p>
      </div>

      {/* 12. Backup & Restore */}
      <div id="backup-restore" style={cardStyle}>
        <h2 style={h2Style}>12. Backing Up &amp; Restoring Your Data</h2>
        <p style={pStyle}>
          Your data stays private on your own machine, so taking regular backups protects you against hardware failure or accidental deletions. A yellow reminder banner appears on the Dashboard if more than 24 hours have passed since your last backup.
        </p>

        <h3 style={h3Style}>How to Create &amp; Download a Backup</h3>
        <ol style={listStyle}>
          <li style={liStyle}>Go to <span style={strongStyle}>Backup</span> in the sidebar (or click <span style={strongStyle}>Backup Now</span> on the Dashboard banner).</li>
          <li style={liStyle}>Click <span style={strongStyle}>Run Full Backup Now</span> and confirm.</li>
          <li style={liStyle}>Click <span style={strongStyle}>Download ZIP</span> next to any backup in the history table to save a complete copy (all contacts, loans, payments, fees, targets, and uploaded documents) to another drive or cloud folder.</li>
        </ol>

        <h3 style={h3Style}>How to Restore a Backup</h3>
        <ol style={listStyle}>
          <li style={liStyle}>Go to <span style={strongStyle}>Restore</span> in the sidebar.</li>
          <li style={liStyle}>Click <span style={strongStyle}>Choose Backup File</span> and select either:
            <ul style={{ ...listStyle, marginTop: 6, marginBottom: 4 }}>
              <li>A <span style={strongStyle}>.zip</span> backup archive — restores both your records and all uploaded documents.</li>
              <li>A <span style={strongStyle}>data_*.json</span> file — restores your database records only.</li>
            </ul>
          </li>
          <li style={liStyle}>Confirm the prompt. Shadow Debt automatically saves a safety backup of your current data first, validates the file, and restores everything cleanly in one step.</li>
        </ol>

        <div style={warnStyle}>
          <span style={strongStyle}>Important:</span> Restoring replaces all current contacts, loans, payments, and targets with the contents of the backup file. Your login username and password are never overwritten during a restore.
        </div>
      </div>

      {/* 13. Profile & Security */}
      <div id="profile" style={cardStyle}>
        <h2 style={h2Style}>13. Profile, Theme &amp; Account Security</h2>
        <ul style={listStyle}>
          <li style={liStyle}><span style={strongStyle}>Profile Picture:</span> Open <span style={strongStyle}>Settings &amp; Profile</span> from the bottom of the sidebar and click <span style={strongStyle}>Upload New Picture</span> (JPG, PNG, or WEBP).</li>
          <li style={liStyle}><span style={strongStyle}>Change Username:</span> Enter your new username, confirm your <span style={strongStyle}>current password</span>, and click <span style={strongStyle}>Update Name</span>.</li>
          <li style={liStyle}><span style={strongStyle}>Change Password:</span> Enter your current password and a new password (at least 8 characters and different from your old one), then click <span style={strongStyle}>Update Password</span>. Changing your password automatically signs out any older sessions on other devices.</li>
          <li style={liStyle}><span style={strongStyle}>Light / Dark Theme:</span> Click the <span style={strongStyle}>Dark / Light</span> toggle at the bottom of the sidebar. Your preference is saved to your account.</li>
        </ul>
      </div>
    </div>
  );
}
