import {
  Atom,
  BookOpenText,
  ChartSpline,
  Crosshair,
  DatabaseZap,
  FileKey,
  Grid3x3,
  ListOrdered,
  Radar,
  Scale,
  Search,
  Users,
  Waypoints,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { isAnalyst, useSession } from "../api/session";
import { Account } from "./Account";
import { Logo } from "./Logo";
import { PageErrors } from "./PageErrors";
import { SearchPalette } from "./SearchPalette";

const LINKS = [
  { to: "/command-center", label: "Command center", icon: Radar },
  { to: "/vulnerabilities", label: "Vulnerabilities", icon: Crosshair },
  { to: "/reading-list", label: "Reading list", icon: ListOrdered, forAnalysts: true },
  { to: "/attack", label: "ATT&CK", icon: Grid3x3 },
  { to: "/graph", label: "Graph", icon: Waypoints },
  { to: "/certificates", label: "Certificates", icon: FileKey },
  { to: "/forecast", label: "KEV forecast", icon: ChartSpline },
  { to: "/scenarios", label: "Defence scenarios", icon: Scale },
  { to: "/exercises", label: "Tabletop exercises", icon: Users },
  { to: "/quantum", label: "Quantum readiness", icon: Atom },
  { to: "/blog", label: "Blog", icon: BookOpenText },
  { to: "/sources", label: "Sources", icon: DatabaseZap },
];

/** The menu for whoever is signed in. */
export function useLinks() {
  const { data: session } = useSession();
  return LINKS.filter(({ forAnalysts }) => !forAnalysts || isAnalyst(session));
}

export function Layout() {
  const links = useLinks();
  const [searching, setSearching] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => {
    function openSearch(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearching(true);
      }
    }
    window.addEventListener("keydown", openSearch);
    return () => window.removeEventListener("keydown", openSearch);
  }, []);

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new page starts at its top
  useEffect(() => {
    document.documentElement.scrollTop = 0;
  }, [pathname]);

  return (
    <div className="lg:grid lg:min-h-screen lg:grid-cols-[14.5rem_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:m-2 focus:rounded focus:bg-raised focus:p-2"
      >
        Skip to content
      </a>
      <header className="border-line max-lg:border-b lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r lg:px-3 lg:py-6">
        <div className="flex items-center justify-between gap-4 px-5 pt-4 lg:block lg:px-3 lg:pt-0">
          <Link
            to="/"
            aria-label="SENTINEL, front page"
            className="flex items-center gap-2.5 text-xl font-semibold [font-stretch:125%]"
          >
            <Logo className="size-8" />
            SENTINEL
          </Link>
          <button
            type="button"
            onClick={() => setSearching(true)}
            aria-keyshortcuts="Control+K Meta+K"
            className="field flex items-center gap-2 text-muted lg:mt-7 lg:w-full"
          >
            <Search aria-hidden="true" className="size-4" />
            Search
            <kbd className="ml-auto font-sans text-sm max-lg:hidden">Ctrl K</kbd>
          </button>
        </div>
        <nav
          aria-label="Main"
          className="flex gap-1 overflow-x-auto px-3 py-3 lg:mt-5 lg:flex-col lg:px-0"
        >
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 whitespace-nowrap rounded-md px-3 py-2 ${isActive ? "bg-raised font-medium text-ink" : "text-muted hover:text-ink"}`
              }
            >
              <Icon aria-hidden="true" className="size-4.5 shrink-0" strokeWidth={1.75} />
              {label}
            </NavLink>
          ))}
        </nav>
        <Account />
        <p className="px-3 text-sm text-muted max-lg:hidden">
          Public data for defensive use. Every figure names its source.
        </p>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className="mx-auto w-full max-w-[100rem] min-w-0 px-5 py-7 outline-none lg:px-8"
      >
        <PageErrors>
          <Outlet />
        </PageErrors>
        <footer className="mt-14 border-t border-line pt-4 text-sm text-muted">
          This product uses data from the NVD API but is not endorsed or certified by the NVD.
        </footer>
      </main>
      {searching && <SearchPalette onClose={() => setSearching(false)} />}
    </div>
  );
}
