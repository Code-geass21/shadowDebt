import React, { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import toast from 'react-hot-toast'
import { getLoans, getPersons, createLoan, deleteLoan, cancelLoan, createLoanFee } from '../utils/api'
import { formatCurrency, formatDate, statusColor, directionColor } from '../utils/format'
import { exportLoansCSV } from '../utils/export'
import { Trash2, XCircle, Plus, ChevronDown } from 'lucide-react'

const STATUS_OPTIONS = [
  { value: 'active',    label: 'Active' },
  { value: 'partial',   label: 'Partial' },
  { value: 'overdue',   label: 'Overdue' },
  { value: 'settled',   label: 'Settled' },
  { value: 'defaulted', label: 'Defaulted' },
  { value: 'cancelled', label: 'Cancelled' },
]

const VALID_STATUS_VALUES = new Set(STATUS_OPTIONS.map(o => o.value))

const calcApr = (rate, period) => {
  const r = parseFloat(rate) || 0
  const mult = { daily: 365, weekly: 52, monthly: 12, yearly: 1 }[period] || 1
  return (r * mult).toFixed(2)
}

const EMPTY_LOAN = {
  person_id: '',
  institution_type: 'non_institutional',
  direction: 'lent',
  principal: '',
  currency: 'INR',
  interest_rate: '0',
  interest_type: 'simple',
  interest_period: 'yearly',
  tenure_months: '',
  date_issued: new Date().toISOString().split('T')[0],
  emi_start_date: '',
  due_date: '',
  purpose: '',
  notes: '',
  fee_name: 'Appraisal Fee',
  fee_amount: ''
}

export default function Loans() {
  const [loans, setLoans]     = useState([])
  const [persons, setPersons] = useState([])
  const [loading, setLoading] = useState(true)
  const [modal, setModal]     = useState(false)
  const [form, setForm]       = useState(EMPTY_LOAN)
  const [saving, setSaving]   = useState(false)
  const [search, setSearch]   = useState('')
  const [searchParams]        = useSearchParams()
  const navigate              = useNavigate()

  const initialStatuses = (searchParams.get('status') || '')
    .split(',')
    .map(s => s.trim().toLowerCase())
    .filter(s => VALID_STATUS_VALUES.has(s))

  const [filters, setFilters] = useState({
    direction: searchParams.get('direction') || '',
    statuses:  initialStatuses,
    currency:  ''
  })

  const [statusMenuOpen, setStatusMenuOpen] = useState(false)
  const statusMenuRef = useRef(null)

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (statusMenuRef.current && !statusMenuRef.current.contains(e.target)) {
        setStatusMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const toggleStatus = (val) => {
    setFilters(prev => {
      const exists = prev.statuses.includes(val)
      const next = exists
        ? prev.statuses.filter(s => s !== val)
        : [...prev.statuses, val]
      return { ...prev, statuses: next }
    })
  }

  const statusButtonLabel = () => {
    const selected = filters.statuses
    if (selected.length === 0 || selected.length === STATUS_OPTIONS.length) return 'All Statuses'
    if (selected.length <= 2) {
      return selected
        .map(v => STATUS_OPTIONS.find(o => o.value === v)?.label || v)
        .join(', ')
    }
    return `${selected.length} Statuses`
  }

  const load = () => {
    setLoading(true)
    const params = {}
    if (filters.direction) params.direction = filters.direction
    if (filters.statuses.length > 0 && filters.statuses.length < STATUS_OPTIONS.length) {
      params.status = filters.statuses.join(',')
    }
    if (filters.currency)  params.currency  = filters.currency
    Promise.all([getLoans(params), getPersons()])
      .then(([l, p]) => { setLoans(l.data); setPersons(p.data) })
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [filters])

  const save = async () => {
    if (!form.person_id) return toast.error('Select a person')
    if (!form.principal) return toast.error('Enter amount')
    setSaving(true)

    const payload = { ...form }
    payload.principal = parseFloat(payload.principal)
    payload.interest_rate = parseFloat(payload.interest_rate) || 0
    if (payload.tenure_months) payload.tenure_months = parseInt(payload.tenure_months, 10)
    else delete payload.tenure_months
    if (payload.emi_start_date === '') payload.emi_start_date = null
    if (payload.due_date === '') payload.due_date = null
    if (payload.purpose === '') payload.purpose = null
    if (payload.notes === '') payload.notes = null

    delete payload.fee_name
    delete payload.fee_amount

    try {
      const res = await createLoan(payload)
      const newLoanId = res.data.id

      if (form.fee_amount && parseFloat(form.fee_amount) > 0) {
        await createLoanFee({
          loan_id: newLoanId,
          fee_name: form.fee_name || 'Appraisal Fee',
          amount: parseFloat(form.fee_amount),
          status: 'pending'
        })
      }

      toast.success('Loan created successfully')
      setModal(false)
      setForm(EMPTY_LOAN)
      load()
    } catch (err) {
      console.error('Loan Save failed:', err.response?.data || err.message || err)
      toast.error('Failed to create loan. Check console.')
    } finally {
      setSaving(false)
    }
  }

  const remove = async (loan) => {
    if (!confirm('Delete this loan? This cannot be undone.')) return
    try {
      await deleteLoan(loan.id)
      toast.success('Loan deleted')
      load()
    } catch {
      toast.error('Failed to delete')
    }
  }

  const cancel = async (loan) => {
    if (!confirm('Cancel this loan?')) return
    try {
      await cancelLoan(loan.id)
      toast.success('Loan cancelled')
      load()
    } catch {
      toast.error('Failed to cancel')
    }
  }

  const filtered = loans.filter(l =>
    (l.person_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (l.purpose     || '').toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-title">Loans</div>
          <div className="page-sub">{loans.length} total</div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-secondary" onClick={exportLoansCSV} title="Export all loans to CSV">
            Export CSV
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/backup')} title="Manage backups">
            Backup
          </button>
          <button className="btn btn-primary" onClick={() => { setForm(EMPTY_LOAN); setModal(true) }}>
            <Plus size={14} style={{ marginRight: 4 }} /> New Loan
          </button>
        </div>
      </div>

      <div className="filter-bar">
        <input className="input" style={{ width: 200 }}
          placeholder="Search person or purpose..."
          value={search} onChange={e => setSearch(e.target.value)} />
        <select className="select" value={filters.direction}
          onChange={e => setFilters({ ...filters, direction: e.target.value })}>
          <option value="">All Directions</option>
          <option value="lent">↑ Lent</option>
          <option value="borrowed">↓ Borrowed</option>
        </select>

        {/* Multi-Select Status Checkbox Dropdown */}
        <div ref={statusMenuRef} style={{ position: 'relative' }}>
          <button
            type="button"
            className="select"
            onClick={() => setStatusMenuOpen(o => !o)}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
              minWidth: 165,
              cursor: 'pointer',
              textAlign: 'left',
            }}
          >
            <span>{statusButtonLabel()}</span>
            <ChevronDown size={14} style={{ flexShrink: 0, opacity: 0.7 }} />
          </button>

          {statusMenuOpen && (
            <div
              style={{
                position: 'absolute',
                top: 'calc(100% + 6px)',
                left: 0,
                minWidth: 210,
                background: 'var(--bg-card)',
                border: '1px solid var(--border-color)',
                borderRadius: 10,
                padding: 8,
                boxShadow: '0 10px 25px rgba(0,0,0,0.18)',
                zIndex: 60,
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  padding: '2px 6px 8px',
                  marginBottom: 4,
                  borderBottom: '1px solid var(--border-color)',
                  fontSize: 11,
                }}
              >
                <button
                  type="button"
                  onClick={() => setFilters(prev => ({ ...prev, statuses: ['active', 'partial', 'overdue'] }))}
                  style={{ background: 'none', border: 'none', color: 'var(--text-link)', cursor: 'pointer', fontWeight: 600 }}
                >
                  Open Only
                </button>
                <button
                  type="button"
                  onClick={() => setFilters(prev => ({ ...prev, statuses: [] }))}
                  style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer' }}
                >
                  Clear
                </button>
              </div>

              {STATUS_OPTIONS.map(opt => {
                const checked = filters.statuses.includes(opt.value)
                return (
                  <label
                    key={opt.value}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      padding: '6px 8px',
                      borderRadius: 6,
                      cursor: 'pointer',
                      fontSize: 13,
                      background: checked ? 'var(--bg-hover)' : 'transparent',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleStatus(opt.value)}
                      style={{ cursor: 'pointer' }}
                    />
                    <span className={`badge ${statusColor(opt.value)}`}>{opt.label}</span>
                  </label>
                )
              })}
            </div>
          )}
        </div>

        <select className="select" value={filters.currency}
          onChange={e => setFilters({ ...filters, currency: e.target.value })}>
          <option value="">All Currencies</option>
          <option value="INR">INR ₹</option>
          <option value="EUR">EUR €</option>
          <option value="USD">USD $</option>
          <option value="GBP">GBP £</option>
        </select>
      </div>

      {loading ? (
        <div className="spinner-wrap"><div className="spinner" /></div>
      ) : filtered.length === 0 ? (
        <div className="empty">
          <div className="empty-text">No loans found.</div>
        </div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ paddingLeft: 20 }}>Person</th>
                  <th>Direction</th>
                  <th>Principal</th>
                  <th>Balance Due</th>
                  <th>Interest</th>
                  <th>Due Date</th>
                  <th>Status</th>
                  <th>Purpose</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(loan => (
                  <tr key={loan.id}>
                    <td style={{ paddingLeft: 20 }}>
                      <Link to={`/loans/${loan.id}`} style={{ fontWeight: 600, color: 'var(--text-link, #3b82f6)' }}>
                        {loan.person_name}
                      </Link>
                      {loan.person_nickname && (
                        <div style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>{loan.person_nickname}</div>
                      )}
                    </td>
                    <td>
                      <span className={`badge ${directionColor(loan.direction)}`}>
                        {loan.direction === 'lent' ? '↑ Lent' : '↓ Borrowed'}
                      </span>
                    </td>
                    <td style={{ fontWeight: 600 }}>{formatCurrency(loan.principal, loan.currency)}</td>
                    <td style={{ fontWeight: 600 }}>
                      <span style={{ color: parseFloat(loan.balance_due) > 0 ? '#dc2626' : '#16a34a' }}>
                        {formatCurrency(loan.balance_due, loan.currency)}
                      </span>
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>
                      {parseFloat(loan.interest_rate) > 0
                        ? `${parseFloat(loan.interest_rate)}% ${loan.interest_type}`
                        : 'None'}
                    </td>
                    <td style={{ color: loan.days_overdue ? '#dc2626' : '#64748b' }}>
                      {formatDate(loan.due_date)}
                      {loan.days_overdue > 0 && (
                        <div style={{ fontSize: 11, color: '#dc2626' }}>{loan.days_overdue}d overdue</div>
                      )}
                    </td>
                    <td><span className={`badge ${statusColor(loan.status)}`}>{loan.status}</span></td>
                    <td style={{ color: 'var(--text-secondary)' }}>{loan.purpose || '—'}</td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                        {loan.status !== 'cancelled' && loan.status !== 'settled' && loan.status !== 'defaulted' && (
                          <button className="btn btn-secondary btn-sm"
                            onClick={() => cancel(loan)} title="Cancel loan"
                            style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                            <XCircle size={14} /> Cancel
                          </button>
                        )}
                        <button className="btn btn-danger btn-sm"
                          onClick={() => remove(loan)} title="Delete"
                          style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                          <Trash2 size={14} /> Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {modal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setModal(false)}>
          <div className="modal">
            <div className="modal-title">New Loan</div>
            <div className="form-group">
              <label className="label">Person *</label>
              <select className="select" value={form.person_id}
                onChange={e => setForm({ ...form, person_id: e.target.value })}>
                <option value="">Select person...</option>
                {persons.map(p => (
                  <option key={p.id} value={p.id}>
                    {p.full_name}{p.nickname ? ` (${p.nickname})` : ''}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
              <div className="form-group">
                <label className="label">Direction *</label>
                <select className="select" value={form.direction}
                  onChange={e => setForm({ ...form, direction: e.target.value })}>
                  <option value="lent">↑ I Lent (they owe me)</option>
                  <option value="borrowed">↓ I Borrowed (I owe them)</option>
                </select>
              </div>

              <div className="form-group">
                <label className="label">Institution Type *</label>
                <select className="select" value={form.institution_type}
                  onChange={e => setForm({ ...form, institution_type: e.target.value })}>
                  <option value="non_institutional">Non-Institutional (Friend / Informal)</option>
                  <option value="institutional">Institutional (Bank / Formal)</option>
                </select>
              </div>

              <div className="form-group">
                <label className="label">Currency</label>
                <select className="select" value={form.currency}
                  onChange={e => setForm({ ...form, currency: e.target.value })}>
                  <option value="INR">INR ₹</option>
                  <option value="EUR">EUR €</option>
                  <option value="USD">USD $</option>
                  <option value="GBP">GBP £</option>
                </select>
              </div>
              <div className="form-group">
                <label className="label">Principal Amount *</label>
                <input className="input" type="number" min="0" step="0.01"
                  placeholder="0.00" value={form.principal}
                  onChange={e => setForm({ ...form, principal: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="label">Interest Rate (%)</label>
                <input className="input" type="number" min="0" step="0.01"
                  placeholder="0 = no interest" value={form.interest_rate}
                  onChange={e => setForm({ ...form, interest_rate: e.target.value })} />
                <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
                  Effective APR: <strong>{calcApr(form.interest_rate, form.interest_period)}% p.a.</strong>
                </div>
              </div>
              <div className="form-group">
                <label className="label">Interest Type</label>
                <select className="select" value={form.interest_type}
                  onChange={e => setForm({ ...form, interest_type: e.target.value })}>
                  <option value="simple">Simple</option>
                  <option value="compound">Compound</option>
                </select>
              </div>
              <div className="form-group">
                <label className="label">Interest Period</label>
                <select className="select" value={form.interest_period}
                  onChange={e => setForm({ ...form, interest_period: e.target.value })}>
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                  <option value="yearly">Yearly</option>
                </select>
              </div>
              <div className="form-group">
                <label className="label">Tenure (in Months)</label>
                <input className="input" type="number" min="1" step="1"
                  placeholder="e.g. 12" value={form.tenure_months}
                  onChange={e => setForm({ ...form, tenure_months: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="label">Date Issued *</label>
                <input className="input" type="date" value={form.date_issued}
                  onChange={e => setForm({ ...form, date_issued: e.target.value })} />
              </div>

              <div className="form-group">
                <label className="label">EMI Start Date (optional)</label>
                <input className="input" type="date" value={form.emi_start_date}
                  onChange={e => setForm({ ...form, emi_start_date: e.target.value })} />
              </div>

              <div className="form-group">
                <label className="label">Due Date (optional)</label>
                <input className="input" type="date" value={form.due_date}
                  onChange={e => setForm({ ...form, due_date: e.target.value })} />
              </div>

              <div className="form-group" style={{ gridColumn: 'span 2', padding: '10px 0', borderTop: '1px solid var(--border-color)' }}>
                <label className="label" style={{ color: '#ea580c' }}>Upfront Charges (Admin/Appraisal)</label>
                <div style={{ display: 'flex', gap: 10 }}>
                  <select className="select" value={form.fee_name} style={{ flex: 1 }}
                    onChange={e => setForm({ ...form, fee_name: e.target.value })}>
                    <option value="Appraisal Fee">Appraisal Fee</option>
                    <option value="Administrative Fee">Administrative Fee</option>
                    <option value="Legal Fee">Legal Fee</option>
                    <option value="Other Charge">Other Charge</option>
                  </select>
                  <input className="input" type="number" placeholder="Fee Amount (0.00)" style={{ flex: 1 }}
                    value={form.fee_amount} onChange={e => setForm({ ...form, fee_amount: e.target.value })} />
                </div>
              </div>
            </div>

            <div className="form-group" style={{ marginTop: 12 }}>
              <label className="label">Purpose</label>
              <input className="input" value={form.purpose}
                onChange={e => setForm({ ...form, purpose: e.target.value })}
                placeholder="e.g. Medical emergency, Business loan..." />
            </div>
            <div className="form-group">
              <label className="label">Notes</label>
              <textarea className="input" value={form.notes} rows={2}
                onChange={e => setForm({ ...form, notes: e.target.value })} />
            </div>
            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button className="btn btn-secondary" onClick={() => setModal(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={save} disabled={saving}>
                {saving ? 'Creating...' : 'Create Loan'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
