import { Link } from "react-router-dom";

export const GITHUB_REPO_URL = "https://github.com/Parths-29/CertiSpec_RAG";

export function Footer() {
  return (
    <footer className="site-footer inverted">
      <div className="container footer-grid">
        <div className="stack-sm">
          <div className="footer-title">CertiSpec-RAG</div>
          <p className="mono" style={{ fontSize: "0.85rem" }}>
            Calibrated, citation-grounded rulebook QA for Formula Student engineering specs.
          </p>
          <p className="mono" style={{ fontSize: "0.8rem" }}>
            Built by Parth Sharma · MIT License
          </p>
        </div>

        <div className="stack-sm">
          <div className="mono" style={{ fontWeight: 700, textTransform: "uppercase" }}>
            Navigation
          </div>
          <ul className="footer-list">
            <li>
              <Link to="/">Home</Link>
            </li>
            <li>
              <Link to="/hello">Hello</Link>
            </li>
            <li>
              <Link to="/method">Method</Link>
            </li>
            <li>
              <Link to="/ask">Ask Demo</Link>
            </li>
            <li>
              <Link to="/results">Results</Link>
            </li>
          </ul>
        </div>

        <div className="stack-sm">
          <div className="mono" style={{ fontWeight: 700, textTransform: "uppercase" }}>
            Source &amp; Contract
          </div>
          <ul className="footer-list">
            <li>
              <a href={GITHUB_REPO_URL} target="_blank" rel="noreferrer">
                GitHub Repository ↗
              </a>
            </li>
            <li>
              <a
                href={`${GITHUB_REPO_URL}/blob/main/docs/api_contract.md`}
                target="_blank"
                rel="noreferrer"
              >
                API Contract ↗
              </a>
            </li>
            <li>
              <a
                href={`${GITHUB_REPO_URL}/blob/main/docs/DATA_POLICY.md`}
                target="_blank"
                rel="noreferrer"
              >
                Data Policy ↗
              </a>
            </li>
          </ul>
        </div>
      </div>
    </footer>
  );
}
