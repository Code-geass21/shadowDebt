import React, { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { Clock, Database, Download, FolderCheck, HardDrive, Play, RefreshCw, Save } from 'lucide-react'
import api from '../utils/api'

export default function Backup() {
  const [backups, setBackups] = useState([])
  const [loading, setLoading] = useState(true)
  const [backingUp, setBackingUp] = useState(false)
  const [downloadingName, setDownloadingName] = useState(null)

  const [autoConfig, setAutoConfig] = useState({
    enabled: false,
    secondary_path: '/app/backups_secondary',
    secondary_writable: false,
    secondary_error: null,
    schedule_hour: 6,
    last_run_at: null,
    last_status: null,
    last_error: null,
  })
  const [savingAuto, setSavingAuto] = useState(false)
  const [runningAuto, setRunningAuto] = useState(false)

  const loadAll = () => {
    setLoading(true)
    Promise.all([
      api.get('/backup/list'),
      api.get('/backup/auto-config'),
    ])
      .then(([listRes, cfgRes]) => {
        setBackups(Array.isArray(listRes.data) ? listRes.data : [])
        if (cfgRes.data) setAutoConfig(cfgRes.data)
      })
      .catch(() => toast.error('Failed to load backup information'))
      .finally(() => setLoading(false))
  }

  useEffect(() => { loadAll() }, [])

  const runBackup = async () => {
    if (!confirm('Run a full system backup now? This might take a few moments.')) return
    setBackingUp(true)
    try {
      const res = await api.post('/backup/run')
      if (res.data?.status === 'ok') {
        toast.success('Manual backup completed!')
        loadAll()
      } else {
        toast.error(res.data?.error || 'Backup failed')
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Network error while running backup')
    } finally {
      setBackingUp(false)
    }
  }

  const saveAutoConfig = async () => {
    setSavingAuto(true)
    try {
      const res = await api.patch('/backup/auto-config', {
        enabled: autoConfig.enabled,
        secondary_path: autoConfig.secondary_path,
      })
      setAutoConfig(res.data)
      toast.success(
        res.data.enabled
          ? 'Daily auto-backup enabled & secondary destination saved'
          : 'Daily auto-backup disabled'
      )
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to save auto-backup settings')
    } finally {
      setSavingAuto(false)
    }
  }

  const runAutoBackupNow = async () => {
    setRunningAuto(true)
    try {
      const res = await api.post('/backup/auto-run')
      const data = res.data
      if (data.status === 'ok') {
        toast.success('Dual-location auto-backup saved to both primary and secondary destinations!')
      } else if (data.status === 'partial') {
        toast.error(
          `Primary backup saved, but secondary copy failed: ${data.results?.secondary_mirror?.error || 'check path'}`
        )
      }
      loadAll()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Auto-backup failed')
    } finally {
      setRunningAuto(false)
    }
  }

  const downloadBackup = async (backupName) => {
    setDownloadingName(backupName)
    try {
      const res = await api.get(`/backup/${backupName}/download`, { responseType: 'blob' })
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/zip' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `${backupName}.zip`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
      toast.success(`Downloaded ${backupName}.zip`)
    } catch {
      toast.error(`Failed to download ${backupName}.zip`)
    } finally {
      setDownloadingName(null)
    }
  }

  const formatDate = (str) => {
    if (!str || str.length < 13) return str
    return `${str.slice(0, 4)}-${str.slice(4, 6)}-${str.slice(6, 8)} ${str.slice(9, 11)}:${str.slice(11, 13)}`
  }

  const kindBadge = (kind) => {
    if (kind === 'auto') return <span className="badge badge-green">Auto Daily</span>
    if (kind === 'pre_restore') return <span className="badge badge-yellow">Pre-Restore</span>
    return <span className="badge badge-blue">Manual</span>
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="page-title">System Backup</div>
          <div className="page-sub">Run manual backups or configure daily dual-location auto-backups</div>
        </div>
        <button
          className="btn btn-primary"
          onClick={runBackup}
          disabled={backingUp}
          style={{ display: 'flex', alignItems: 'center', gap: 6 }}
        >
          {backingUp ? <RefreshCw size={14} className="spin" /> : <Database size={14} />}
          {backingUp ? 'Generating Backup...' : 'Run Full Backup Now'}
        </button>
      </div>

      {/* Daily Auto-Backup Card */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-title" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Clock size={16} /> Daily Auto-Backup (Dual-Location)
          </span>
          <span className={`badge ${autoConfig.enabled ? 'badge-green' : 'badge-gray'}`}>
            {autoConfig.enabled
              ? `Active · Daily at ${String(autoConfig.schedule_hour ?? 6).padStart(2, '0')}:00`
              : 'Disabled'}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16, padding: '10px 14px', background: 'var(--bg-tertiary)', borderRadius: 8, border: '1px solid var(--border-color)' }}>
          <input
            type="checkbox"
            id="auto_backup_enabled"
            checked={autoConfig.enabled}
            onChange={e => setAutoConfig({ ...autoConfig, enabled: e.target.checked })}
            style={{ width: 16, height: 16, cursor: 'pointer' }}
          />
          <label htmlFor="auto_backup_enabled" style={{ fontWeight: 600, cursor: 'pointer', color: 'var(--text-primary)' }}>
            Enable automatic daily backup (saves simultaneously to primary + secondary folder)
          </label>
        </div>

        <div className="grid-2" style={{ gap: 16, marginBottom: 14 }}>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="label">Primary Backup Location (Default)</label>
            <input className="input" value="/app/backups (host: ./backups)" disabled />
            <div style={{ fontSize: 11, color: 'var(--text-tertiary)', marginTop: 4 }}>
              Always keeps your full JSON, SQL dump, and uploads here.
            </div>
          </div>

          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="label">Secondary Permanent Backup Location</label>
            <input
              className="input"
              value={autoConfig.secondary_path || ''}
              onChange={e => setAutoConfig({ ...autoConfig, secondary_path: e.target.value })}
              placeholder="/app/backups_secondary"
            />
            <div style={{ fontSize: 11, marginTop: 4, color: autoConfig.secondary_writable ? '#16a34a' : '#d97706' }}>
              {autoConfig.secondary_path
                ? autoConfig.secondary_writable
                  ? '✓ Mounted & writable (maps to SECONDARY_BACKUP_HOST_DIR in .env)'
                  : `⚠ Not writable: ${autoConfig.secondary_error || 'check Docker volume mount'}`
                : 'Leave empty to save auto-backups only in the primary location.'}
            </div>
          </div>
        </div>

        {autoConfig.last_run_at && (
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 14, padding: '8px 12px', background: 'var(--bg-tertiary)', borderRadius: 6 }}>
            <strong>Last Auto-Backup:</strong> {new Date(autoConfig.last_run_at).toLocaleString()} ·{' '}
            <span style={{ fontWeight: 600, color: autoConfig.last_status === 'ok' ? '#16a34a' : '#dc2626' }}>
              {(autoConfig.last_status || '').toUpperCase()}
            </span>
            {autoConfig.last_error && (
              <div style={{ color: '#dc2626', marginTop: 4 }}>{autoConfig.last_error}</div>
            )}
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button
            className="btn btn-primary"
            onClick={saveAutoConfig}
            disabled={savingAuto}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
          >
            <Save size={14} />
            {savingAuto ? 'Saving...' : 'Save Auto-Backup Settings'}
          </button>
          <button
            className="btn btn-secondary"
            onClick={runAutoBackupNow}
            disabled={runningAuto}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
          >
            {runningAuto ? <RefreshCw size={14} className="spin" /> : <Play size={14} />}
            {runningAuto ? 'Running Dual Backup...' : 'Test Auto-Backup Now'}
          </button>
        </div>
      </div>

      {/* Backup History */}
      <div className="card">
        <div className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <HardDrive size={16} /> Backup History
        </div>

        {loading ? (
          <div className="spinner-wrap"><div className="spinner" /></div>
        ) : backups.length === 0 ? (
          <div className="empty"><div className="empty-text">No backups found. Run your first backup!</div></div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Backup Directory Name</th>
                  <th>Type</th>
                  <th>Date Created</th>
                  <th>Total Size</th>
                  <th>Destinations</th>
                  <th>Download</th>
                </tr>
              </thead>
              <tbody>
                {backups.map(b => (
                  <tr key={b.name}>
                    <td style={{ fontWeight: 600, fontFamily: 'monospace', fontSize: 12, color: '#2563eb' }}>{b.name}</td>
                    <td>{kindBadge(b.kind)}</td>
                    <td>{formatDate(b.created)}</td>
                    <td style={{ fontWeight: 600 }}>{b.size_kb} KB</td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: 12 }}>
                      {b.mirrored ? (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#16a34a', fontWeight: 600 }}>
                          <FolderCheck size={14} /> Primary + Secondary
                        </span>
                      ) : (
                        'Primary only'
                      )}
                    </td>
                    <td>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => downloadBackup(b.name)}
                        disabled={downloadingName === b.name}
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
                      >
                        <Download size={14} />
                        {downloadingName === b.name ? 'Downloading...' : 'Download ZIP'}
                      </button>
                    </td>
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
