import { type ComponentType, lazy } from "react";

const LAST_RELOAD = "sentinel-reloaded-for-code";
const MINUTE = 60_000;

/** A page whose code is fetched when it is first opened. */
export function lazyPage<Name extends string>(
  name: Name,
  load: () => Promise<Record<Name, ComponentType>>,
) {
  return lazy(async () => ({ default: (await loadOrReload(load))[name] }));
}

/**
 * A new version of the site has new file names, so a tab that was opened before it can't fetch a page's
 * code any more. Loading the tab again brings the new names. A second failure within a minute has
 * another cause and is passed on.
 */
export async function loadOrReload<T>(load: () => Promise<T>, reload = () => location.reload()) {
  try {
    return await load();
  } catch (error) {
    if (Date.now() - Number(sessionStorage.getItem(LAST_RELOAD)) < MINUTE) {
      throw error;
    }
    sessionStorage.setItem(LAST_RELOAD, String(Date.now()));
    reload();
    // The browser is leaving this page, so there is nothing to show.
    return new Promise<never>(() => {});
  }
}
