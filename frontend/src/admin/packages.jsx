import React, { useEffect, useState } from "react";
import { apiRequest } from "../api";
import "../App.css";

function Packages() {
    const [name, setName] = useState("");
    const [price_tzs, setPrice] = useState("");
    const [description, setDescr] = useState("");
    const [sms_credits, setSms] = useState("");
    const [whatsapp_credits, setWhatsapp] = useState("0");
    const [email_credits, setEmail] = useState("0");
    const [packages, setPackages] = useState([]);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function fetchPackages() {
        setError("");
        try {
            const response = await apiRequest("/package/packs", { method: "GET" });
            setPackages(Array.isArray(response) ? response : []);
        } catch (err) {
            console.log("Error fetching packages:", err);
            setError(err.message || "Failed to load packages");
        }
    }

    useEffect(() => {
        fetchPackages();
    }, []);

    async function handleCreatePack(e) {
        e.preventDefault();
        setError("");
        setLoading(true);

        try {
            const payload = {
                name,
                price_tzs: Number(price_tzs),
                description: description || null,
                sms_credits: Number(sms_credits || 0),
                whatsapp_credits: Number(whatsapp_credits || 0),
                email_credits: Number(email_credits || 0),
                is_active: true,
            };

            await apiRequest("/package/create", {
                method: "POST",
                body: JSON.stringify(payload),
            });

            setName("");
            setPrice("");
            setDescr("");
            setSms("");
            setWhatsapp("0");
            setEmail("0");
            await fetchPackages();
        } catch (err) {
            console.log("Error creating package:", err);
            setError(err.message || "Failed to create package");
        } finally {
            setLoading(false);
        }
    }

    async function handleDelete(id) {
        if (!window.confirm("Delete this package?")) return;
        setError("");
        try {
            await apiRequest(`/package/delete/${id}`, { method: "DELETE" });
            setPackages((prev) => prev.filter((p) => p.id !== id));
        } catch (err) {
            console.log("Error deleting package:", err);
            setError(err.message || "Failed to delete package");
        }
    }

    return (
        <div className="sms-container">
            <div className="sms-header">
                <div>
                    <p className="eyebrow">
                        <span className="eyebrow-dot" />
                        Packages
                    </p>
                    <h2 className="sms-title">
                        Manage Packages<span className="heading-period">.</span>
                    </h2>
                </div>
                <button onClick={fetchPackages} className="button button-dark" type="button">
                    Refresh
                </button>
            </div>

            {error && <p className="sms-error">{error}</p>}

            <div className="table-wrapper" style={{ marginBottom: 24, padding: 20 }}>
                <form onSubmit={handleCreatePack} className="auth-form" style={{ maxWidth: 520 }}>
                    <div className="form-group">
                        <label className="form-label">Package Name</label>
                        <input className="form-input" type="text" value={name} onChange={(e) => setName(e.target.value)} required />
                    </div>
                    <div className="form-group">
                        <label className="form-label">Price (TZS)</label>
                        <input className="form-input" type="number" min="0" value={price_tzs} onChange={(e) => setPrice(e.target.value)} required />
                    </div>
                    <div className="form-group">
                        <label className="form-label">SMS Credits</label>
                        <input className="form-input" type="number" min="0" value={sms_credits} onChange={(e) => setSms(e.target.value)} required />
                    </div>
                    <div className="form-group">
                        <label className="form-label">WhatsApp Credits</label>
                        <input className="form-input" type="number" min="0" value={whatsapp_credits} onChange={(e) => setWhatsapp(e.target.value)} />
                    </div>
                    <div className="form-group">
                        <label className="form-label">Email Credits</label>
                        <input className="form-input" type="number" min="0" value={email_credits} onChange={(e) => setEmail(e.target.value)} />
                    </div>
                    <div className="form-group">
                        <label className="form-label">Description</label>
                        <textarea className="form-input" rows="3" value={description} onChange={(e) => setDescr(e.target.value)} />
                    </div>
                    <button type="submit" disabled={loading} className="button button-dark">
                        {loading ? "Creating..." : "Create Package"}
                    </button>
                </form>
            </div>

            <div className="table-wrapper">
                <table className="sms-table">
                    <thead>
                        <tr>
                            <th>Name</th>
                            <th>Price (TZS)</th>
                            <th>SMS</th>
                            <th>WhatsApp</th>
                            <th>Email</th>
                            <th>Description</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        {packages.length === 0 ? (
                            <tr>
                                <td colSpan="7">No packages available.</td>
                            </tr>
                        ) : (
                            packages.map((pkg) => (
                                <tr key={pkg.id}>
                                    <td>{pkg.name}</td>
                                    <td>{Number(pkg.price_tzs || 0).toLocaleString()}</td>
                                    <td>{pkg.sms_credits}</td>
                                    <td>{pkg.whatsapp_credits}</td>
                                    <td>{pkg.email_credits}</td>
                                    <td>{pkg.description || "-"}</td>
                                    <td>
                                        <button
                                            type="button"
                                            onClick={() => handleDelete(pkg.id)}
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

export default Packages;

