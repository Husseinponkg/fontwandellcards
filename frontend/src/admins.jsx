import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiRequest } from "./api";
import { saveSession } from "./session";
import "./App.css";

function Admins() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function handleAdminLogin(event) {
    event.preventDefault();
    setError("");

    try {
      const result = await apiRequest("/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      const token = result.token;
      if (token) {
        saveSession(token, email, "admin");
        document.cookie = `fontsmartcards_token=${token}; path=/; SameSite=Lax`;
        navigate("/admindash");
      } else {
        setError(result.message || "Login failed. Try again.");
      }
    } catch (err) {
      setError("Server error. Please try again later.");
      console.error(err);
    }
  }

  return (
    <div className="auth-page">
      <header className="auth-header">
        <div className="brand">
          <div className="brand-mark">FS</div>
          <span className="brand-accent">FontSmart</span> Admin
        </div>
        <a className="button button-dark" href="/">Back to home</a>
      </header>
      <div className="auth-layout">
        <div className="auth-story">
          <p className="eyebrow">Admin access</p>
          <h1>Manage your <em>cards and guests</em></h1>
          <p>Sign in to view RSVPs, manage invitations, and track contributions.</p>
        </div>
        <div className="auth-card">
          <div className="auth-card-heading">
            <p className="form-kicker">Admin sign in</p>
            <h2>Log in</h2>
            <p>Enter your admin email and password.</p>
          </div>
          {error && <div className="form-error">{error}</div>}
          <form onSubmit={handleAdminLogin} className="auth-form">
            <label>Email</label>
            <input
              type="email"
              name="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <label>Password</label>
            <input
              type="password"
              name="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <button type="submit" className="button button-dark auth-submit">
              Sign in
            </button>
          </form>
          <p className="auth-footnote">Don't have admin access? Contact the account owner.</p>
        </div>
      </div>
    </div>
  );
}

export default Admins;
