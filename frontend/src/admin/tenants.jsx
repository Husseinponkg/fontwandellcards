import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api';
import { getToken } from '../session';
import '../App.css';

export async function fetchTenants() {
  const token = getToken();
  return apiRequest('/auth/get_all', {
    method: 'GET',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

export async function deleteTenant(tenantId) {
  const token = getToken();
  return apiRequest(`/auth/delete/${tenantId}`, {
    method: 'DELETE',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
}

function Tenants() {
    const [tenants, setTenants] = useState([]);
    const [error, setError] = useState('');
    const navigate = useNavigate();

    async function loadTenants() {
        setError('');
        try {
            const data = await fetchTenants();
            const list = Array.isArray(data.tenants) ? data.tenants : data;
            setTenants(list);
        } catch (err) {
            console.error('Failed to fetch tenants:', err);
            setError(err.message || 'Failed to fetch tenants');
        }
    }

    async function handleDelete(tenantId) {
        setError('');
        if (!window.confirm('Are you sure you want to delete this tenant?')) return;
        try {
            await deleteTenant(tenantId);
            setTenants((prev) => prev.filter((t) => t.id !== tenantId));
        } catch (err) {
            console.error('Failed to delete tenant:', err);
            setError(err.message || 'Failed to delete tenant');
        }
    }

    return (
        <div className="sms-container">
            <div className="sms-header">
                <div>
                    <p className="eyebrow">
                        <span className="eyebrow-dot" />
                        Directory
                    </p>
                    <h2 className="sms-title">
                        Manage Tenants<span className="heading-period">.</span>
                    </h2>
                </div>
                <button onClick={loadTenants} className="button button-dark">
                    Load Tenants
                </button>
            </div>
            {error && <p className="sms-error">{error}</p>}
            <div className="table-wrapper">
                <table className="sms-table">
                    <thead>
                        <tr>
                            <th>Name</th>
                            <th>Email</th>
                            <th>Phone</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        {tenants.length === 0 ? (
                            <tr>
                                <td colSpan="4">No tenants loaded yet.</td>
                            </tr>
                        ) : (
                            tenants.map((tenant, index) => (
                                <tr key={tenant.id || index}>
                                    <td>{tenant.name}</td>
                                    <td>{tenant.email}</td>
                                    <td>{tenant.phone}</td>
                                    <td>
                                        <button
                                            onClick={() => handleDelete(tenant.id)}
                                            className="button button-outline button-small"
                                        >
                                            Delete
                                        </button>
                                    </td>
                                </tr>
                            ))
                        )}
                    </tbody>
                </table>
            </div>
        </div>
    );
}

export default Tenants;
