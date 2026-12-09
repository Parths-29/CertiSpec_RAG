import { NavLink } from "react-router-dom";
import { isMockMode } from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Home", end: true },
  { to: "/hello", label: "Hello", end: false },
  { to: "/method", label: "Method", end: false },
  { to: "/ask", label: "Ask", end: false },
  { to: "/results", label: "Results", end: false },
];

export function TopNav() {
  const mock = isMockMode();

  return (
    <header className="site-header">
      <div className="container">
        <nav className="nav-grid" aria-label="Primary navigation">
          <NavLink to="/" className="brand-cell" end>
            <span>CertiSpec-RAG</span>
            <span className="brand-badge">FS Rules</span>
          </NavLink>

          <ul className="nav-links">
            {NAV_ITEMS.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    isActive ? "nav-link active" : "nav-link"
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>

          <div className="nav-meta" aria-label="Data source mode">
            <span>MODE:</span>
            <span className="tag">{mock ? "MOCK DATA" : "LIVE API"}</span>
          </div>
        </nav>
      </div>
    </header>
  );
}
