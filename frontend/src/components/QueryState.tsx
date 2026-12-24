import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

interface Props<T> {
  query: UseQueryResult<T>;
  loadingLabel: string;
  children: (data: T) => ReactNode;
}

/** Show a query's data, or its loading or error state. */
export function QueryState<T>({ query, loadingLabel, children }: Props<T>) {
  if (query.data !== undefined) {
    return children(query.data);
  }
  if (query.isError) {
    return (
      <div role="alert" className="rounded-lg border border-critical/50 bg-panel p-5">
        <p className="font-semibold">This could not be loaded</p>
        <p className="mt-1 text-muted">{query.error.message}</p>
        <button
          type="button"
          onClick={() => query.refetch()}
          className="mt-4 cursor-pointer rounded-md border border-line px-3 py-1.5 hover:border-muted"
        >
          Try again
        </button>
      </div>
    );
  }
  return (
    <p role="status" className="py-8 text-muted">
      {loadingLabel}
    </p>
  );
}
