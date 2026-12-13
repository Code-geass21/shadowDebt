import React, { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import toast from 'react-hot-toast'
import { getPerson, getLoans } from '../utils/api'
import { formatCurrency, formatDate, statusColor, directionColor, relationshipLabel, toCents } from '../utils/format'
import { ArrowLeft } from 'lucide-react'

export default function PersonDetail() {
  const { id } = useParams()
  const [person, setPerson] = useState(null)
  const [loans, setLoans]   = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    Promise.all([
      getPerson(id),
      getLoans({ person_id: id })
    ]).then(([p, l]) => {
      setPerson(p.data)
      setLoans(l.data)
    }).catch(() => toast.error('Failed to load contact details'))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <div className="spinner-wrap"><div className="spinner" /></div>
  if (!person) return <div className="empty"><div className="empty-text">Person not found</div></div>

  const currencyTotals = Object.values(
    loans.reduce((acc, l) => {
      const cur = (l.currency || 'INR').trim()
      if (!acc[cur]) acc[cur] = { currency: cur, lentCents: 0, borrowedCents: 0, netBalanceCents: 0 }
      const prinCents = toCents(l.principal)
      const balCents  = toCents(l.balance_due)
      if (l.direction === 'lent') {
        acc[cur].lentCents += prinCents
        acc[cur].netBalanceCents += balCents
      } else {
        acc[cur].borrowedCents += prinCents
        acc[cur].netBalanceCents -= balCents
      }
      return acc
    }, {})
  )
  const displayTotals = currencyTotals.length
    ? currencyTotals
    : [{ currency: 'INR', lentCents: 0, borrowedCents: 0, netBalanceCents: 0 }]

  return (
    <div>
      <div style={{ marginBottom: 20 }}>
        <Link to="/people" style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text-link)', fontSize: 13 }}>
          <ArrowLeft size={14} /> Back to People
        </Link>
      </div>

      {/* Person header */}
      {(() => {
        const isInstitution = person.entity_type === 'institution'
        return (
          <div className="card" style={{ marginBottom: 20 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
              <div style={{
                width: 60, height: 60, borderRadius: '50%',
                background: isInstitution ? '#f1f5f9' : '#dbeafe',
                color: isInstitution ? '#475569' : 'var(--text-link)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontWeight: 700, fontSize: 24
              }}>
                {isInstitution ? '🏦' : person.full_name[0].toUpperCase()}
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 20, fontWeight: 700 }}>{person.full_name}</div>
                {!isInstitution && person.nickname && (
                  <div style={{ color: 'var(--text-secondary)', fontSize: 13 }}>"{person.nickname}"</div>
                )}
                <div style={{ display: 'flex', gap: 8, marginTop: 6, flexWrap: 'wrap' }}>
                  {isInstitution ? (
                    <span className="badge badge-gray">🏦 Institution / Bank</span>
                  ) : (
                    <>
                      <span className="badge badge-blue">{relationshipLabel(person.relationship)}</span>
                      {person.kyc_status && (
                        <span className={`badge ${person.kyc_status === 'verified' ? 'badge-green' : person.kyc_status === 'rejected' ? 'badge-red' : 'badge-yellow'}`}>
                          KYC: {person.kyc_status}
                        </span>
                      )}
                      {person.trust_score !== null && person.trust_score !== undefined && (
                        <span className="badge badge-gray">Trust: {person.trust_score}/100</span>
                      )}
                    </>
                  )}
                </div>
              </div>
            </div>

            <div style={{ marginTop: 16, display: 'grid', gridTemplateColumns: 'repeat(2,1fr)', gap: 8 }}>
              {person.phone && <div className="detail-row"><span className="detail-label">📞 {isInstitution ? 'Support Phone' : 'Phone'}</span><span className="detail-value">{person.phone}</span></div>}
              {person.email && <div className="detail-row"><span className="detail-label">✉️ {isInstitution ? 'Support Email' : 'Email'}</span><span className="detail-value">{person.email}</span></div>}
              {!isInstitution && person.dob && <div className="detail-row"><span className="detail-label">🎂 DOB</span><span className="detail-value">{formatDate(person.dob)}</span></div>}
              {!isInstitution && person.national_id && <div className="detail-row"><span className="detail-label">🪪 National ID</span><span className="detail-value">{person.national_id}</span></div>}
              {!isInstitution && person.id_expiry && <div className="detail-row"><span className="detail-label">📅 ID Expiry</span><span className="detail-value">{formatDate(person.id_expiry)}</span></div>}
              {!isInstitution && person.emergency_contact && <div className="detail-row"><span className="detail-label">🚨 Emergency</span><span className="detail-value">{person.emergency_contact}</span></div>}
              {person.address && <div className="detail-row"><span className="detail-label">📍 {isInstitution ? 'Branch Address' : 'Address'}</span><span className="detail-value">{person.address}</span></div>}
            </div>
            {person.notes && (
              <div style={{ marginTop: 12, padding: '10px 12px', background: 'var(--bg-tertiary)', borderRadius: 8, fontSize: 13, color: 'var(--text-secondary)' }}>
                {person.notes}
              </div>
            )}
          </div>
        )
      })()}

      {/* Stats */}
      <div className="grid-3" style={{ gap: 14, marginBottom: 20 }}>
        <div className="card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>Total Lent</div>
          {displayTotals.map(row => (
            <div key={row.currency} style={{ fontSize: displayTotals.length > 1 ? 16 : 20, fontWeight: 700, color: '#16a34a' }}>
              {formatCurrency(row.lentCents / 100, row.currency)}
            </div>
          ))}
        </div>

        <div className="card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>Total Borrowed</div>
          {displayTotals.map(row => (
            <div key={row.currency} style={{ fontSize: displayTotals.length > 1 ? 16 : 20, fontWeight: 700, color: '#ea580c' }}>
              {formatCurrency(row.borrowedCents / 100, row.currency)}
            </div>
          ))}
        </div>

        <div className="card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>Net Outstanding Balance</div>
          {displayTotals.map(row => (
            <div key={row.currency} style={{ marginTop: displayTotals.length > 1 ? 4 : 0 }}>
              <div style={{
                fontSize: displayTotals.length > 1 ? 16 : 20,
                fontWeight: 700,
                color: row.netBalanceCents > 0 ? '#16a34a' : row.netBalanceCents < 0 ? '#dc2626' : '#2563eb'
              }}>
                {formatCurrency(Math.abs(row.netBalanceCents) / 100, row.currency)}
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginTop: 2 }}>
                {row.netBalanceCents > 0 ? 'They owe you' : row.netBalanceCents < 0 ? 'You owe them' : 'Fully Settled'}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Loans */}
      <div className="card">
        <div className="card-title">Loan History ({loans.length})</div>
        {loans.length === 0 ? (
          <div className="empty"><div className="empty-text">No loans with this person yet</div></div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Direction</th>
                  <th>Amount</th>
                  <th>Balance</th>
                  <th>Due Date</th>
                  <th>Status</th>
                  <th>Purpose</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {loans.map(loan => (
                  <tr key={loan.id}>
                    <td><span className={`badge ${directionColor(loan.direction)}`}>{loan.direction === 'lent' ? '↑ Lent' : '↓ Borrowed'}</span></td>
                    <td style={{ fontWeight: 600 }}>{formatCurrency(loan.principal, loan.currency)}</td>
                    <td>{formatCurrency(loan.balance_due, loan.currency)}</td>
                    <td>{formatDate(loan.due_date)}</td>
                    <td><span className={`badge ${statusColor(loan.status)}`}>{loan.status}</span></td>
                    <td style={{ color: 'var(--text-secondary)' }}>{loan.purpose || '—'}</td>
                    <td><Link to={`/loans/${loan.id}`} style={{ color: 'var(--text-link)', fontSize: 12 }}>View →</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
