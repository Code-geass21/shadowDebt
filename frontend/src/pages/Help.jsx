import React, { useState } from 'react';

function Help() {
  const [activeTab, setActiveTab] = useState('user');

  // --- Smooth Scroll Function ---
  const scrollToSection = (sectionId) => {
    const element = document.getElementById(sectionId);
    if (element) {
      const yOffset = -25;
      const y = element.getBoundingClientRect().top + window.pageYOffset + yOffset;
      window.scrollTo({ top: y, behavior: 'smooth' });
    }
  };

  // --- Inline Styles (Theme Aware) ---
  const containerStyle = { maxWidth: 1100, margin: '0 auto', padding: '30px', paddingBottom: '120px' };

  const tabContainerStyle = {
    display: 'flex', gap: '15px', marginBottom: '30px',
    borderBottom: '3px solid var(--border-color)', paddingBottom: '15px'
  };

  const getTabStyle = (tabName) => ({
    padding: '14px 28px', fontSize: '17px', fontWeight: '800', cursor: 'pointer',
    background: activeTab === tabName ? 'var(--text-link)' : 'transparent',
    color: activeTab === tabName ? '#ffffff' : 'var(--text-secondary)',
    border: 'none', borderRadius: '8px', transition: 'all 0.2s', letterSpacing: '0.5px'
  });

  const tocCardStyle = {
    background: 'var(--bg-card)', borderRadius: 10, padding: 30, marginBottom: 40,
    border: '1px solid var(--border-color)', borderTop: '5px solid var(--text-link)',
    boxShadow: '0 4px 6px rgba(0,0,0,0.05)'
  };

  const tocItemStyle = {
    color: 'var(--text-link)', cursor: 'pointer', fontWeight: '600',
    fontSize: '15.5px', display: 'inline-block', textDecoration: 'none',
    padding: '6px 0', transition: 'color 0.2s'
  };

  const cardStyle = {
    background: 'var(--bg-card)', borderRadius: 14, padding: 40, marginBottom: 35,
    border: '1px solid var(--border-color)', boxShadow: '0 2px 4px rgba(0,0,0,0.02)'
  };

  const h2Style = {
    fontSize: 26, fontWeight: 800, marginBottom: 20, color: 'var(--text-primary)',
    borderBottom: '3px solid var(--border-color)', paddingBottom: '12px'
  };

  const h3Style = { fontSize: 20, fontWeight: 800, marginTop: 35, marginBottom: 15, color: 'var(--text-primary)' };

  const pStyle = { fontSize: 16, color: 'var(--text-secondary)', lineHeight: 1.8, marginBottom: 18, textAlign: 'justify' };
  const ulStyle = { ...pStyle, paddingLeft: 28, margin: '15px 0 25px 0' };
  const liStyle = { marginBottom: '10px' };

  const codeStyle = {
    fontFamily: 'monospace', background: 'var(--bg-tertiary)', padding: '3px 8px',
    borderRadius: '5px', border: '1px solid var(--border-color)', fontSize: '14px', color: '#e83e8c'
  };

  const preBlockStyle = {
    fontFamily: 'monospace', background: 'var(--bg-tertiary)', padding: '20px',
    borderRadius: '8px', border: '1px solid var(--border-color)', fontSize: '14px',
    overflowX: 'auto', color: 'var(--text-secondary)', marginBottom: '20px', lineHeight: 1.6
  };

  const highlightStyle = { fontWeight: '800', color: 'var(--text-primary)' };

  return (
    <div style={containerStyle}>
      <h1 style={{ fontSize: 42, fontWeight: 900, marginBottom: 10, color: 'var(--text-primary)', letterSpacing: '-1px' }}>The Comprehensive Master Manual</h1>
      <p style={{ color: 'var(--text-secondary)', marginBottom: 40, fontSize: 18, lineHeight: 1.6 }}>
        The exhaustive, unabridged reference guide detailing every mathematical calculation, strict ledger rule, database constraint, and infrastructure architecture within the Personal Loan Tracker.
      </p>

      {/* --- TAB SELECTOR --- */}
      <div style={tabContainerStyle}>
        <button style={getTabStyle('user')} onClick={() => setActiveTab('user')}>📖 The Big Book (Complete User Manual)</button>
        <button style={getTabStyle('dev')} onClick={() => setActiveTab('dev')}>⚙️ The Under-the-Hood Architecture</button>
      </div>

      {/* ========================================== */}
      {/* USER GUIDE TAB (THE BIG BOOK)              */}
      {/* ========================================== */}
      {activeTab === 'user' && (
        <div className="fade-in">

          <div style={tocCardStyle}>
            <h2 style={{ fontSize: 20, fontWeight: 900, marginBottom: 20, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '1px' }}>
              📚 Master Index
            </h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '15px' }}>
              <ul style={{ listStyleType: 'none', padding: 0, margin: 0 }}>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-intro')}>1. Core Concepts & The Math Engine</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-ui')}>2. Interface & Global Navigation</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-dashboard')}>3. Dashboard Mechanics & Data Aggregation</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-people')}>4. The Borrower Database (People)</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-loans')}>5. Exhaustive Loan Lifecycle Management</span></li>
              </ul>
              <ul style={{ listStyleType: 'none', padding: 0, margin: 0 }}>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-payments')}>6. Audited Ledger Payments & Penalty Logic</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-alerts')}>7. Asynchronous Notification & Alert System</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-targets')}>8. Dashboard Month Filter & Financial Target Setting</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-attachments')}>9. Secure Document Vault & Attachments</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('user-backups')}>10. Data Sovereignty: Backups & Restore</span></li>
              </ul>
            </div>
          </div>

          <div id="user-intro" style={cardStyle}>
            <h2 style={h2Style}>1. Core Concepts & The Math Engine</h2>
            <p style={pStyle}>
              The Personal Loan Tracker is not a simple spreadsheet; it is a rigid, mathematically sound financial CRM (Customer Relationship Manager). Before utilizing the software to manage real-world capital, operators must thoroughly understand the four foundational pillars that govern the backend math engine. The application relies on strict adherence to these definitions to ensure that financial histories remain perfectly balanced over years of data entry.
            </p>
            <ul style={ulStyle}>
              <li style={liStyle}><span style={highlightStyle}>Principal (P):</span> The absolute initial capital disbursed to the borrower. This number forms the baseline of all subsequent calculations. It must represent the exact amount of cash handed over, prior to any fees or advanced interest deductions.</li>
              <li style={liStyle}><span style={highlightStyle}>Interest Rate (R):</span> The cost of borrowing, strictly represented as an Annual Percentage Rate (APR). The backend engine automatically divides this annual rate by 12 to calculate the accurate monthly burden when generating EMI schedules.</li>
              <li style={liStyle}><span style={highlightStyle}>Duration (N):</span> The lifespan of the contract, strictly measured in sequential 30-day blocks (months). A one-year loan must be entered as 12.</li>
              <li style={liStyle}><span style={highlightStyle}>Equated Monthly Installment (EMI):</span> The core mathematical output of the system. The application uses the standard amortized loan formula: <code style={codeStyle}>EMI = [P x R x (1+R)^N] / [(1+R)^N - 1]</code>. This determines the exact, non-negotiable amount the borrower is expected to deliver every 30 days to systematically reduce their principal and interest to precisely zero by the end of the duration.</li>
            </ul>
          </div>

          <div id="user-ui" style={cardStyle}>
            <h2 style={h2Style}>2. Interface & Global Navigation</h2>
            <p style={pStyle}>
              The application utilizes a persistent left-hand sidebar to ensure global navigation is always accessible regardless of the user's current depth within a specific loan or borrower profile. This menu acts as the primary routing mechanism for the React frontend, allowing seamless, single-page transitions without requiring full browser reloads.
            </p>
            <p style={pStyle}>
              Furthermore, the sidebar houses the <strong>System Alert Badge</strong>. This red numerical indicator is tied directly to the background Python worker. When the badge appears, it indicates that a temporal event has occurred—such as a borrower crossing a payment deadline—requiring immediate manual intervention. Finally, at the very base of the navigation panel, users will find the <strong>Theme Toggle</strong>. This button seamlessly alters the CSS variables across the entire application, swapping the interface from a high-contrast Light Mode to a low-luminosity Dark Mode, which drastically reduces eye strain during late-night auditing sessions. The application inherently remembers this preference across sessions.
            </p>
          </div>

          <div id="user-dashboard" style={cardStyle}>
            <h2 style={h2Style}>3. Dashboard Mechanics & Data Aggregation</h2>
            <p style={pStyle}>
              The Dashboard serves as the central intelligence hub of the application. It does not simply list data; it aggressively queries the PostgreSQL database, compiling millions of potential data points into critical financial metrics designed to give you an instantaneous snapshot of your total lending portfolio, grouped separately per currency.
            </p>
            <h3 style={h3Style}>The Aggregation Metrics</h3>
            <ul style={ulStyle}>
              <li style={liStyle}><span style={highlightStyle}>Active Loans:</span> This is a live count of all database entries in the Loans table where the remaining balance is strictly greater than zero. Closed loans, or loans that have been pre-closed via early payments, are instantly filtered out of this metric.</li>
              <li style={liStyle}><span style={highlightStyle}>Total Outstanding Balance:</span> The most critical number on the board. The system loops through active loans per currency and sums their remaining balances. This represents your total illiquid net worth currently held by external borrowers.</li>
              <li style={liStyle}><span style={highlightStyle}>Collected This Month:</span> A temporally-bound metric. The system calculates the sum of all payments logged in the database where the payment date falls within the selected month, grouped cleanly per currency.</li>
            </ul>
          </div>

          <div id="user-people" style={cardStyle}>
            <h2 style={h2Style}>4. The Borrower Database (People)</h2>
            <p style={pStyle}>
              A fundamental rule of this application's database architecture is that a "Loan" cannot exist in a vacuum; it must be permanently bound to a "Person" via a Foreign Key relationship. This ensures that even if a borrower takes out five different loans over a ten-year period, all of their financial history is tethered to a single, centralized profile.
            </p>
            <h3 style={h3Style}>Profile Creation & Immutability</h3>
            <p style={pStyle}>
              To initiate a new lending relationship, navigate to the <strong>People</strong> tab and execute the "Add Person" command. You are required to input their Full Name, Phone Number, Email, and physical Address. Accuracy here is paramount. If you enter two individuals with the name "John Smith," the system will treat them as entirely separate entities.
            </p>
            <p style={pStyle}>
              If a borrower's real-world circumstances change (e.g., they acquire a new phone number or move to a new house), you do not need to delete them. You simply open their profile and execute the <strong>Edit</strong> command. Because the database links loans to the user's invisible ID number rather than their text name, updating their contact information will instantly and safely cascade across every single active and historical loan attached to them, preserving data integrity.
            </p>
          </div>

          <div id="user-loans" style={cardStyle}>
            <h2 style={h2Style}>5. Exhaustive Loan Lifecycle Management</h2>
            <p style={pStyle}>
              The Loan module is where the core financial contracts are generated, monitored, and eventually retired. The lifecycle of a loan is rigidly structured to prevent accounting errors and ensure that neither the lender nor the borrower is subjected to miscalculated interest.
            </p>
            <h3 style={h3Style}>Initiation Phase (Creating the Contract)</h3>
            <p style={pStyle}>
              Upon clicking "New Loan," the user is prompted to select a pre-existing borrower. You then input the Principal, Rate, and Duration. At the exact moment you click submit, the FastAPI backend intercepts the data, runs the amortization algorithm, calculates the precise EMI, and commits the contract to the database. The loan is immediately flagged with an <code style={codeStyle}>ACTIVE</code> status. The system also calculates the 'Total Payable' amount, which represents the Principal plus the lifetime accumulation of interest.
            </p>
            <h3 style={h3Style}>The Mechanics of Pre-Closure</h3>
            <p style={pStyle}>
              Often, borrowers experience a windfall of cash and wish to terminate the debt prematurely. This is known as a Pre-Closure. The system handles this gracefully without requiring complex manual overrides. To pre-close a loan, simply view the exact numerical value listed under the <strong>Remaining Balance</strong> metric on the loan's detail page (or generate a Pre-Close Quote). You then log a payment or execute pre-closure for that exact amount. The backend engine will instantly detect that the remaining balance has been reduced to zero, assign a <code style={codeStyle}>SETTLED</code> status, and auto-dismiss open due/overdue alerts for that specific contract.
            </p>
          </div>

          <div id="user-payments" style={cardStyle}>
            <h2 style={h2Style}>6. Audited Ledger Payments & Penalty Logic</h2>
            <p style={pStyle}>
              The payment system operates on an audited accounting ledger. Every financial adjustment is tracked automatically so you maintain a transparent, verifiable history of all money entering or leaving a loan contract.
            </p>
            <h3 style={h3Style}>Executing, Editing & Deleting a Payment</h3>
            <p style={pStyle}>
              When cash is physically handed to you, or a bank transfer clears your account, record it on the loan page using the <strong>Add Payment</strong> interface. If a mistake is made—such as a typo in the payment amount, date, principal/interest split, or payment method—payments can be <strong>edited or deleted</strong> directly from the loan's payment history. Every creation, edit, or deletion is permanently recorded in the loan's <strong>Audit Log</strong> (capturing the before-and-after values), and the loan's paid totals, remaining balance, and status are automatically recalculated.
            </p>
            <h3 style={h3Style}>The Penalty & Charge Engine</h3>
            <p style={pStyle}>
              Borrowers occasionally incur penalties due to bounced checks, late payments, or contractual breaches. Instead of creating a separate "Penalty Loan," the system allows you to attach fees and charges directly to the existing contract. By adding a fee with a description and amount, the backend incorporates that charge into the contract accounting, ensuring it is tracked alongside principal and interest until settled or waived.
            </p>
          </div>

          <div id="user-alerts" style={cardStyle}>
            <h2 style={h2Style}>7. Asynchronous Notification & Alert System</h2>
            <p style={pStyle}>
              A CRM is impractical if it requires manually checking every profile daily to see who owes money. To solve this, the application features an isolated, asynchronous Python background worker container (<code style={codeStyle}>shadowdebt_worker</code>) that operates independently of the web interface.
            </p>
            <p style={pStyle}>
              The background worker runs <strong>daily (every 24 hours)</strong> to process interest accrual and scan all open loans in PostgreSQL. It checks both <strong>dynamic EMI schedules</strong> and <strong>final loan due dates</strong> against the configured <code style={codeStyle}>ALERT_LEAD_DAYS</code> window (default <strong>7 days</strong>). Upcoming installments or due dates within that lead window generate a <code style={codeStyle}>due_soon</code> alert, while missed EMI schedules or past-due contracts generate an <code style={codeStyle}>overdue</code> alert. When you dismiss an alert in the UI, it is keyed to that specific event date and remains <strong>permanently dismissed for that event</strong> rather than reappearing on the next daily run.
            </p>
          </div>

          <div id="user-targets" style={cardStyle}>
            <h2 style={h2Style}>8. Dashboard Month Filter & Financial Target Setting</h2>
            <p style={pStyle}>
              Beyond tracking active balances, the Dashboard combines monthly collection targets with a Month and Year selector so you can inspect cohort performance and monthly target progress without mixing currencies.
            </p>
            <h3 style={h3Style}>Monthly Targets & Per-Currency Totals</h3>
            <p style={pStyle}>
              On the Dashboard, you can set a <strong>Monthly Target</strong> per currency (for example, setting a monthly collection target in INR or USD). As payments are recorded for that month, the target progress bar updates to reflect collection progress for that specific currency. Across the Dashboard, all portfolio totals—such as principal lent, principal borrowed, collected amounts, and outstanding balances—are <strong>grouped separately per currency</strong> so multi-currency portfolios never distort totals by adding different currencies together.
            </p>
            <h3 style={h3Style}>The Dashboard Month Picker</h3>
            <p style={pStyle}>
              Located at the top of the Dashboard is a Month and Year dropdown selector, defaulting to the current month. Changing this selector filters the Dashboard's monthly loan activity to <strong>loans issued in that selected month</strong> while simultaneously loading your <strong>monthly target progress for that specific month</strong>, making it easy to review monthly origination volume and collection targets over time.
            </p>
          </div>

          <div id="user-attachments" style={cardStyle}>
            <h2 style={h2Style}>9. Secure Document Vault (Attachments)</h2>
            <p style={pStyle}>
              Paper contracts degrade, get lost, or are destroyed. The software includes a local document vault to permanently tether supporting evidence to person and loan records.
            </p>
            <p style={pStyle}>
              On any Person or Loan details page, you can upload supporting files such as signed agreements, government ID images, and payment receipts. Uploads are strictly restricted to <strong>JPG, PNG, WEBP, and PDF</strong> formats and are validated on the backend by inspecting the actual <strong>file signature (magic bytes)</strong> rather than trusting file extensions alone. Validated files are stored locally on the server inside <code style={codeStyle}>/app/uploads</code> (persisted via Docker volume) and are never sent to third-party cloud storage. Files are served exclusively through <strong>authenticated download endpoints</strong> with <code style={codeStyle}>Content-Disposition: attachment</code> headers so unauthorized users cannot access them and browsers treat downloads safely.
            </p>
          </div>

          <div id="user-backups" style={cardStyle}>
            <h2 style={h2Style}>10. Data Sovereignty: Backups & Restore</h2>
            <p style={pStyle}>
              Because this application is self-hosted and isolated from external cloud storage, regular backups ensure you can recover cleanly from hardware failure or accidental changes.
            </p>
            <h3 style={h3Style}>The Backup Paradigm</h3>
            <p style={pStyle}>
              Navigating to the <strong>Backup</strong> tab and triggering a backup creates a <strong>timestamped server folder</strong> inside <code style={codeStyle}>/app/backups</code> containing three artifacts: a complete JSON export (<code style={codeStyle}>data_*.json</code>), a full PostgreSQL SQL dump (<code style={codeStyle}>database_*.sql</code>), and a copy of all uploaded files from <code style={codeStyle}>/app/uploads</code>. You can download any backup snapshot directly from the UI as a single portable <code style={codeStyle}>.zip</code> archive for offsite storage.
            </p>
            <h3 style={h3Style}>Atomic JSON Restore & Safety Snapshot</h3>
            <p style={pStyle}>
              To restore data, upload a previously exported <code style={codeStyle}>data_*.json</code> file in the <strong>Restore</strong> tab. Before modifying any live records, the backend automatically creates a <strong>pre-restore safety backup</strong> on the server. The JSON restore then executes <strong>atomically inside a single database transaction</strong>—repopulating persons, loans, fees, payments, ledger entries, alerts, audit logs, and targets—so if any validation or constraint error occurs, the entire transaction rolls back cleanly without leaving partial data.
            </p>
          </div>
        </div>
      )}

      {/* ========================================== */}
      {/* DEVELOPER GUIDE TAB (ARCHITECTURE)         */}
      {/* ========================================== */}
      {activeTab === 'dev' && (
        <div className="fade-in">

          <div style={tocCardStyle}>
            <h2 style={{ fontSize: 20, fontWeight: 900, marginBottom: 20, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '1px' }}>
              ⚙️ Developer Index
            </h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '15px' }}>
              <ul style={{ listStyleType: 'none', padding: 0, margin: 0 }}>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-architecture')}>1. Microservices Architecture (The 5 Containers)</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-network')}>2. The Network Flow (Journey of a Packet)</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-frontend')}>3. Frontend Codebase Breakdown (React + Vite)</span></li>
              </ul>
              <ul style={{ listStyleType: 'none', padding: 0, margin: 0 }}>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-backend')}>4. Backend Codebase Breakdown (FastAPI + Python)</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-database')}>5. Database Mechanics & Background Worker</span></li>
                <li style={liStyle}><span style={tocItemStyle} onClick={() => scrollToSection('dev-docker')}>6. DevOps, Migrations & Deployment Traps</span></li>
              </ul>
            </div>
          </div>

          <div id="dev-architecture" style={cardStyle}>
            <h2 style={h2Style}>1. Microservices Architecture (The 5 Containers)</h2>
            <p style={pStyle}>
              This project uses a containerized <strong>Microservices Architecture</strong> orchestrated by Docker Compose, split into 5 specialized <code style={codeStyle}>shadowdebt_*</code> containers on an isolated internal bridge network:
            </p>
            <ul style={ulStyle}>
              <li style={liStyle}><span style={highlightStyle}>1. <code style={codeStyle}>shadowdebt_nginx</code> (Reverse Proxy):</span> The front-line gateway listening on host port <code style={codeStyle}>54316</code> (mapped to container port <code style={codeStyle}>80</code>). It routes <code style={codeStyle}>/api/</code> and <code style={codeStyle}>/health</code> requests to the FastAPI backend and serves all frontend routes from the static frontend Nginx container.</li>
              <li style={liStyle}><span style={highlightStyle}>2. <code style={codeStyle}>shadowdebt_frontend</code> (Static Production Nginx):</span> A multi-stage Docker build (<code style={codeStyle}>node:20-alpine</code> builder into <code style={codeStyle}>nginx:1.25-alpine</code>) that compiles the React/Vite app with <code style={codeStyle}>npm run build</code> and serves the minified static bundle on internal port <code style={codeStyle}>80</code> with SPA fallback routing.</li>
              <li style={liStyle}><span style={highlightStyle}>3. <code style={codeStyle}>shadowdebt_backend</code> (FastAPI + Python 3.12):</span> The API and financial engine running on <code style={codeStyle}>python:3.12-slim</code> with Uvicorn, handling authentication, Pydantic validation, amortization math, PDF/XLSX/TXT statement exports, backups, and SQLAlchemy ORM persistence.</li>
              <li style={liStyle}><span style={highlightStyle}>4. <code style={codeStyle}>shadowdebt_db</code> (PostgreSQL 16):</span> The relational database persisting all tables, enums, and ledger records in the <code style={codeStyle}>postgres_data</code> volume.</li>
              <li style={liStyle}><span style={highlightStyle}>5. <code style={codeStyle}>shadowdebt_worker</code> (Python 3.12 Worker):</span> The asynchronous background container running <code style={codeStyle}>python -m app.worker</code> on a 24-hour loop to process daily interest accrual and generate due-soon/overdue alerts.</li>
            </ul>
          </div>

          <div id="dev-network" style={cardStyle}>
            <h2 style={h2Style}>2. The Network Flow (Journey of a Packet)</h2>
            <p style={pStyle}>
              To understand how data traverses the internal Docker bridge network, trace the chronological journey of a request when a user adds a new loan via the UI:
            </p>
            <ol style={ulStyle}>
              <li style={liStyle}><strong>The Browser:</strong> The user submits the form in the React UI. Axios sends a POST request with a JSON payload and Bearer token to <code style={codeStyle}>http://localhost:54316/api/loans/</code> (or your configured host/domain on port <code style={codeStyle}>54316</code>).</li>
              <li style={liStyle}><strong>Nginx Gateway (<code style={codeStyle}>shadowdebt_nginx</code> on Port 54316):</strong> Nginx receives the packet on host port <code style={codeStyle}>54316</code>, matches the <code style={codeStyle}>/api/</code> location block, strips the <code style={codeStyle}>/api/</code> prefix, and proxies the request internally to <code style={codeStyle}>http://backend:8000/</code>.</li>
              <li style={liStyle}><strong>FastAPI Backend (<code style={codeStyle}>shadowdebt_backend</code> on Port 8000):</strong> FastAPI verifies the JWT token, validates the request body against the <code style={codeStyle}>LoanCreate</code> Pydantic schema (returning HTTP 422 on invalid types or values), and computes the EMI and balance fields.</li>
              <li style={liStyle}><strong>SQLAlchemy ORM:</strong> SQLAlchemy translates the ORM models (registered centrally via <code style={codeStyle}>app/models/__init__.py</code>) into parameterized SQL statements sent over the internal Docker network to <code style={codeStyle}>shadowdebt_db:5432</code>.</li>
              <li style={liStyle}><strong>PostgreSQL (<code style={codeStyle}>shadowdebt_db</code>):</strong> PostgreSQL commits the loan and audit log entries to disk and returns the created record back through FastAPI and Nginx to the browser, which updates the UI and displays a confirmation toast.</li>
            </ol>
          </div>

          <div id="dev-frontend" style={cardStyle}>
            <h2 style={h2Style}>3. Frontend Codebase Breakdown (React + Vite)</h2>
            <p style={pStyle}>
              The presentation layer lives in <code style={codeStyle}>/frontend</code>. Built with React 18 and Vite 5, it compiles into static HTML, CSS, and JavaScript assets served by Nginx in production.
            </p>
            <h3 style={h3Style}>Crucial Directory Structures:</h3>
            <ul style={ulStyle}>
              <li style={liStyle}><strong><code style={codeStyle}>src/pages/</code>:</strong> Full-screen route views including Dashboard, People, PersonDetail, Loans, LoanDetail, Alerts, BackupRestore, and Help.</li>
              <li style={liStyle}><strong><code style={codeStyle}>src/components/</code>:</strong> Shared UI components such as <code style={codeStyle}>Layout.jsx</code>, navigation sidebar, alert badges, and reusable modals.</li>
              <li style={liStyle}><strong><code style={codeStyle}>src/utils/api.js</code>:</strong> Centralized Axios client configured with <code style={codeStyle}>baseURL: '/api'</code> and request/response interceptors that attach the auth token and handle <code style={codeStyle}>401</code> session expiry cleanly across any host or port.</li>
              <li style={liStyle}><strong><code style={codeStyle}>nginx.spa.conf</code> & <code style={codeStyle}>Dockerfile</code>:</strong> Builds the production <code style={codeStyle}>dist/</code> bundle and configures Nginx with <code style={codeStyle}>try_files $uri $uri/ /index.html</code> so client-side React Router paths reload cleanly.</li>
            </ul>
          </div>

          <div id="dev-backend" style={cardStyle}>
            <h2 style={h2Style}>4. Backend Codebase Breakdown (FastAPI + Python 3.12)</h2>
            <p style={pStyle}>
              The backend engine lives in <code style={codeStyle}>/backend</code> and runs on Python 3.12 with FastAPI, SQLAlchemy 2.0, Pydantic 2, PyJWT, and Alembic.
            </p>
            <h3 style={h3Style}>The Core Layers:</h3>
            <ul style={ulStyle}>
              <li style={liStyle}><strong>Models (<code style={codeStyle}>app/models/</code>):</strong> Individual SQLAlchemy model modules (<code style={codeStyle}>person.py</code>, <code style={codeStyle}>loan.py</code>, <code style={codeStyle}>loan_fee.py</code>, <code style={codeStyle}>payment.py</code>, <code style={codeStyle}>interest_ledger.py</code>, <code style={codeStyle}>attachment.py</code>, <code style={codeStyle}>alert.py</code>, <code style={codeStyle}>audit_log.py</code>, <code style={codeStyle}>target.py</code>) imported centrally in <code style={codeStyle}>app/models/__init__.py</code> so SQLAlchemy mappers are always registered in FastAPI, Alembic, and the worker.</li>
              <li style={liStyle}><strong>Schemas (<code style={codeStyle}>app/schemas/</code>):</strong> Pydantic v2 request/response models enforcing strict input validation, enum checks, and clean serialization.</li>
              <li style={liStyle}><strong>Routers & Services (<code style={codeStyle}>app/api/</code> & <code style={codeStyle}>app/services/</code>):</strong> FastAPI routers delegate business logic (amortization schedules, pre-close quotes, payment recalculations, Unicode PDF/XLSX/TXT statements, magic-byte attachment checks, and atomic backups/restores) to dedicated service modules.</li>
            </ul>
          </div>

          <div id="dev-database" style={cardStyle}>
            <h2 style={h2Style}>5. Database Mechanics & Background Worker</h2>

            <h3 style={h3Style}>Schema Migrations with Alembic</h3>
            <p style={pStyle}>
              Initial bootstrap SQL scripts in <code style={codeStyle}>/docker-entrypoint-initdb.d/</code> only execute when <code style={codeStyle}>shadowdebt_db</code> initializes an empty volume for the first time. For all ongoing schema changes on an existing database, the project uses <strong>Alembic</strong> migrations rather than destructive volume resets.
            </p>
            <p style={pStyle}>
              After pulling updated backend code or adding a new Alembic revision, apply migrations in place without losing data by running:
            </p>
            <pre style={preBlockStyle}>docker exec shadowdebt_backend alembic upgrade head</pre>

            <h3 style={h3Style}>The Asynchronous Worker (<code style={codeStyle}>shadowdebt_worker</code>)</h3>
            <p style={pStyle}>
              Because HTTP APIs only execute when a client sends a request, <code style={codeStyle}>app/worker.py</code> runs inside <code style={codeStyle}>shadowdebt_worker</code> on a 24-hour cycle (<code style={codeStyle}>time.sleep(86400)</code>). Each cycle opens a SQLAlchemy session, runs <code style={codeStyle}>accrue_interest(db)</code> and <code style={codeStyle}>generate_alerts(db)</code>, upserts event-keyed alerts for upcoming or overdue EMIs and due dates, auto-dismisses stale alerts on closed loans, and closes the session cleanly.
            </p>
          </div>

          <div id="dev-docker" style={cardStyle}>
            <h2 style={h2Style}>6. DevOps, Migrations & Deployment Traps</h2>
            <p style={pStyle}>
              When deploying or upgrading the <code style={codeStyle}>shadowdebt_*</code> stack, keep these operational rules in mind:
            </p>

            <h3 style={h3Style}>Trap 1: Missing or Weak <code style={codeStyle}>.env</code> Secrets</h3>
            <p style={pStyle}>
              Database credentials, <code style={codeStyle}>JWT_SECRET_KEY</code>, and admin password hashes are loaded from <code style={codeStyle}>.env</code> (which is excluded from Git). Before starting the stack on a new host, copy <code style={codeStyle}>.env.example</code> to <code style={codeStyle}>.env</code> and configure strong secrets.
            </p>

            <h3 style={h3Style}>Trap 2: Host Port Collisions (<code style={codeStyle}>54316</code>)</h3>
            <p style={pStyle}>
              <code style={codeStyle}>shadowdebt_nginx</code> publishes port <code style={codeStyle}>54316:80</code> on the host. If port <code style={codeStyle}>54316</code> is already bound by another service on your server, update the host-side port mapping in <code style={codeStyle}>docker-compose.yml</code> and reload the stack.
            </p>

            <h3 style={h3Style}>Trap 3: Rebuilding Production Images & Running Alembic</h3>
            <p style={pStyle}>
              Both <code style={codeStyle}>shadowdebt_backend</code> (Python 3.12 + Uvicorn + <code style={codeStyle}>fonts-dejavu-core</code>) and <code style={codeStyle}>shadowdebt_frontend</code> (multi-stage Vite build served by Nginx) bake application code into immutable Docker images at build time. Whenever frontend or backend code changes, rebuild the images (<code style={codeStyle}>docker compose up -d --build</code>) and run <code style={codeStyle}>docker exec shadowdebt_backend alembic upgrade head</code>—never run <code style={codeStyle}>docker compose down -v</code> unless you intentionally want to wipe <code style={codeStyle}>postgres_data</code>, <code style={codeStyle}>uploads</code>, and <code style={codeStyle}>backups</code>.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export default Help;
