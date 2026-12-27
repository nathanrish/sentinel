import { useEffect } from "react";

/** Name the page in the browser's tab and in bookmarks while it is open. */
export function useTitle(title: string) {
  useEffect(() => {
    const before = document.title;
    document.title = `${title} · SENTINEL`;
    return () => {
      document.title = before;
    };
  }, [title]);
}
