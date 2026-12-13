import React, { useState, useEffect } from 'react';
import toast from 'react-hot-toast';
import api from '../utils/api';

export default function Profile() {
    const [user, setUser] = useState({ username: '', has_avatar: false });
    const [avatarUrl, setAvatarUrl] = useState(null);
    const [passwords, setPasswords] = useState({ old_password: '', new_password: '' });
    const [newUsername, setNewUsername] = useState('');
    const [usernamePassword, setUsernamePassword] = useState('');

    const loadMe = () => {
        api.get('/auth/me').then(r => setUser(r.data)).catch(() => {});
    };

    useEffect(() => {
        loadMe();
    }, []);

    useEffect(() => {
        let objectUrl = null;
        if (user?.has_avatar) {
            api.get('/auth/avatar/me', { responseType: 'blob' })
                .then(res => {
                    objectUrl = URL.createObjectURL(res.data);
                    setAvatarUrl(objectUrl);
                })
                .catch(() => setAvatarUrl(null));
        } else {
            setAvatarUrl(null);
        }
        return () => {
            if (objectUrl) URL.revokeObjectURL(objectUrl);
        };
    }, [user?.has_avatar]);

    const changePassword = async () => {
        try {
            const res = await api.post('/auth/change-password', passwords);
            if (res.data?.access_token) {
                localStorage.setItem('token', res.data.access_token);
            }
            toast.success('Password updated safely');
            setPasswords({ old_password: '', new_password: '' });
            loadMe();
        } catch (e) {
            toast.error(e.response?.data?.detail || 'Failed to update password');
        }
    };

    const changeUsername = async () => {
        if (!newUsername.trim()) return toast.error("Username cannot be empty");
        if (!usernamePassword) return toast.error("Enter your current password to change username");
        try {
            const res = await api.post('/auth/update-username', {
                new_username: newUsername.trim(),
                current_password: usernamePassword,
            });

            if (res.data?.access_token) {
                localStorage.setItem('token', res.data.access_token);
            }

            toast.success('Username updated successfully');
            setNewUsername('');
            setUsernamePassword('');
            window.location.reload();
        } catch (e) {
            toast.error(e.response?.data?.detail || 'Failed to update username');
        }
    };

    const uploadAvatar = async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const fd = new FormData();
        fd.append('file', file);
        try {
            await api.post('/auth/avatar', fd, { headers: { 'Content-Type': 'multipart/form-data' }});
            toast.success('Profile picture updated');
            window.location.reload();
        } catch (err) {
            toast.error(err.response?.data?.detail || 'Upload failed');
        } finally {
            e.target.value = '';
        }
    };

    return (
        <div>
            <div className="page-header">
                <div className="page-title">Admin Profile</div>
            </div>

            {user?.must_change_password && (
                <div style={{
                    background: '#fef3c7',
                    border: '1px solid #f59e0b',
                    color: '#92400e',
                    padding: '12px 16px',
                    borderRadius: 8,
                    marginBottom: 20,
                    fontSize: 14,
                    fontWeight: 600
                }}>
                    Please change your password to continue using a secure account.
                </div>
            )}

            <div className="grid-2">
                <div className="card">
                    <div className="card-title">Profile Identity</div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 20, marginBottom: 24, paddingBottom: 24, borderBottom: '1px solid var(--border-color)' }}>
                        {avatarUrl ? (
                            <img src={avatarUrl} alt="Profile" style={{ width: 80, height: 80, borderRadius: '50%', objectFit: 'cover' }} />
                        ) : (
                            <div style={{ width: 80, height: 80, borderRadius: '50%', background: '#2563eb', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 30, fontWeight: 700 }}>
                                {user.username.charAt(0).toUpperCase()}
                            </div>
                        )}
                        <label className="btn btn-secondary" style={{ cursor: 'pointer' }}>
                            Upload New Picture
                            <input type="file" style={{ display: 'none' }} accept="image/*" onChange={uploadAvatar} />
                        </label>
                    </div>

                    <div style={{ marginBottom: 12, fontSize: 13, color: 'var(--text-secondary)' }}>
                        Current Username: <strong>{user.username}</strong>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                        <input
                            className="input"
                            type="text"
                            placeholder="Enter new username"
                            value={newUsername}
                            onChange={e => setNewUsername(e.target.value)}
                        />
                        <div style={{ display: 'flex', gap: 10 }}>
                            <input
                                className="input"
                                type="password"
                                placeholder="Confirm current password"
                                value={usernamePassword}
                                onChange={e => setUsernamePassword(e.target.value)}
                            />
                            <button className="btn btn-primary" onClick={changeUsername} style={{ whiteSpace: 'nowrap' }}>
                                Update Name
                            </button>
                        </div>
                    </div>
                </div>

                <div className="card">
                    <div className="card-title">Change Password</div>
                    <input className="input" type="password" placeholder="Current Password" value={passwords.old_password} onChange={e => setPasswords({...passwords, old_password: e.target.value})} style={{ marginBottom: 12 }} />
                    <input className="input" type="password" placeholder="New Password" value={passwords.new_password} onChange={e => setPasswords({...passwords, new_password: e.target.value})} style={{ marginBottom: 16 }} />
                    <button className="btn btn-primary" onClick={changePassword}>Update Password</button>
                </div>
            </div>
        </div>
    );
}
