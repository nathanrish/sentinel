import { NavLink, Outlet } from "react-router";

const LINKS = [
  { to: "/vulnerabilities", label: "Vulnerabilities" },
  { to: "/attack", label: "ATT&CK" },
  { to: "/forecast", label: "KEV forecast" },
  { to: "/sources", label: "Sources" },
];

export function Layout() {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:rounded focus:bg-panel focus:p-2"
      >
        Skip to content
      </a>
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-baseline gap-x-10 gap-y-2 px-5 py-4">
          <span className="text-lg font-semibold tracking-wide">SENTINEL</span>
          <nav aria-label="Main" className="flex flex-wrap gap-6">
            {LINKS.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `border-b-2 pb-1 ${isActive ? "border-link text-ink" : "border-transparent text-muted hover:text-ink"}`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-5 py-8">
        <Outlet />
      </main>
    </>
  );
}
