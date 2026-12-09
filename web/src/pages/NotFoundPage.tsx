import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <section className="box-inverted stack-md" aria-labelledby="not-found-heading">
      <span className="eyebrow">HTTP 404</span>
      <h1 id="not-found-heading" className="page-title">
        Clause Not Found.
      </h1>
      <p className="lead">
        The requested route does not exist in this rulebook interface. Rather than guessing a destination, we abstained.
      </p>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
        <Link to="/" className="btn btn-inv">
          Return Home →
        </Link>
        <Link to="/ask" className="btn btn-inv">
          Open Ask Demo
        </Link>
      </div>
    </section>
  );
}
