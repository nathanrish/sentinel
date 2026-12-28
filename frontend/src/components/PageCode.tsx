import { Component, type ReactNode, Suspense } from "react";
import { useLocation } from "react-router";

/** Stands in for a page while its code is on the way, and says so if it can't be opened. */
export function PageCode({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <PageBoundary pathname={pathname}>
      <Suspense
        fallback={
          <p role="status" className="p-5 text-muted">
            Opening the page
          </p>
        }
      >
        {children}
      </Suspense>
    </PageBoundary>
  );
}

interface Props {
  pathname: string;
  children: ReactNode;
}

class PageBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.pathname !== this.props.pathname) {
      this.setState({ failed: false });
    }
  }

  render() {
    if (!this.state.failed) {
      return this.props.children;
    }
    return (
      <div role="alert" className="m-5 rounded-xl border border-critical/50 bg-panel p-5">
        <p className="font-semibold">This page could not be opened</p>
        <p className="mt-1 text-muted">Check your connection, then load it again.</p>
        <button
          type="button"
          onClick={() => location.reload()}
          className="mt-4 cursor-pointer rounded-md border border-line px-3 py-1.5 hover:border-muted"
        >
          Load again
        </button>
      </div>
    );
  }
}
