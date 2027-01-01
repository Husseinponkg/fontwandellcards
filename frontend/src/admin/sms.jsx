import { useState } from 'react';
import '../App.css';
import { apiRequest } from '../api';

function Sms() {
    const [balance, setBalance] = useState(null);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);

    async function handleBalance(e) {
        e.preventDefault();
        setError('');
        setLoading(true);

        try {
            const data = await apiRequest('/sms/balance', { method: 'GET' });
            setBalance(data);
        } catch (err) {
            console.log('Failed to fetch SMS balance:', err);
            setError(err.message || 'Failed to fetch SMS balance');
        } finally {
            setLoading(false);
        }
    }

    const value = (v) => (v === null || v === undefined || v === '' ? '-' : v);

    return (
        <div className="sms-container">
            <div className="sms-header">
                <div>
                    <p className="eyebrow">
                        <span className="eyebrow-dot" />
                        NextSMS Gateway
                    </p>
                    <h2 className="sms-title">
                        SMS Balance<span className="heading-period">.</span>
                    </h2>
                </div>

                <button onClick={handleBalance} className="button button-dark" disabled={loading}>
                    {loading ? 'Checking...' : 'Check Balance'}
                </button>
            </div>

            {error && <p className="sms-error">{error}</p>}

            {balance && (
                <div className="table-wrapper">
                    <table className="sms-table">
                        <thead>
                            <tr>
                                <th>SMS Balance</th>
                                <th>Over Draft</th>
                                <th>Type</th>
                                <th>Default Balance</th>
                                <th>Default Channel</th>
                                <th>Display</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>{value(balance.sms_balance)}</td>
                                <td>{value(balance.over_draft)}</td>
                                <td>{value(balance.type)}</td>
                                <td>{value(balance.default_balance)}</td>
                                <td>{value(balance.default)}</td>
                                <td className="sms-highlight">{value(balance.display ?? balance.currency)}</td>
                            </tr>
                        </tbody>
                    </table>
                    {balance.source === 'nextsms_unavailable' && (
                        <p className="sms-error">NextSMS unavailable; showing fallback balance.</p>
                    )}


                </div>
            )}
        </div>
    );
}

export default Sms;
