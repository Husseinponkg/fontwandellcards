import React from "react";
import { Link, useLocation } from "react-router-dom";
import "../src/App.css";

function Adminadash() {
  const location = useLocation();

  const navItems = [
    { to: "/sms", label: "SMS Balance & More" },
    { to: "/tenants", label: "Tenants" },
    { to: "/activity", label: "Activities" },
    { to: "/admin/payments", label: "Payments" },
    { to: "/cards", label: "Cards" },
    { to: "/packages", label: "Packages" },
  ];

  return (
    <div className="admin-shell">
      {/* Top Header matching .site-header and .brand */}
      <header className="site-header">
        <Link to="/" className="brand">
          <span className="brand-mark">F</span>
          <span>
            font<span className="brand-accent">smartcards</span>
          </span>
        </Link>

        <nav className="site-nav">
          {navItems.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              className={location.pathname === item.to ? "nav-active" : ""}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </header>

      {/* Main Workspace with Sidebar */}
      <div className="admin-workspace">
        <aside className="admin-sidebar">
          <p className="eyebrow">
            <span className="eyebrow-dot" />
            Admin Workspace
          </p>

          <ul className="sidebar-menu">
            {navItems.map((item) => (
              <li key={item.to}>
                <Link
                  to={item.to}
                  className={`sidebar-link ${
                    location.pathname === item.to ? "is-active" : ""
                  }`}
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </aside>

        <main className="admin-content">
          <p className="eyebrow">
            <span className="eyebrow-dot" />
            Overview
          </p>
          <h1 className="admin-title">
            Admin Dashboard<span className="heading-period">.</span>
          </h1>
          <p className="hero-description">
            Manage your SMS credits, active tenants, payments, and smartcards from one workspace.
          </p>
        </main>
      </div>
    </div>
  );
}

export default Adminadash;
