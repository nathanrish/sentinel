import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold">Page not found</h1>
      <p className="mt-2 text-muted">There is nothing at this address.</p>
      <Link to="/vulnerabilities" className="mt-4 inline-block text-link-underlined">
        Go to vulnerabilities
      </Link>
    </>
  );
}
