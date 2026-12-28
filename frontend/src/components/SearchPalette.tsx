import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { type KeyboardEvent, useEffect, useId, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { type AttackKind, api } from "../api/client";
import { attackPath, KIND_LABELS } from "../attack";
import { useLinks } from "./Layout";

const DELAY_MS = 200;
const SHOWN = 5;
const ATTACK_KINDS: AttackKind[] = ["technique", "group", "software"];

interface Result {
  to: string;
  title: string;
  detail: string;
}

function useDelayed(value: string): string {
  const [delayed, setDelayed] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDelayed(value), DELAY_MS);
    return () => clearTimeout(timer);
  }, [value]);
  return delayed;
}

async function findCves(search: string, signal: AbortSignal): Promise<Result[]> {
  const { items } = await api.vulnerabilities(
    { scope: "all", search, limit: SHOWN, offset: 0 },
    signal,
  );
  return items.map(({ cve_id, name }) => ({
    to: `/vulnerabilities/${cve_id}`,
    title: cve_id,
    detail: name,
  }));
}

async function findAttack(search: string, signal: AbortSignal): Promise<Result[]> {
  const pages = await Promise.all(
    ATTACK_KINDS.map((kind) => api.attackObjects({ kind, search, limit: 3, offset: 0 }, signal)),
  );
  return pages.flatMap(({ items }) =>
    items.map(({ kind, attack_id, name }) => ({
      to: attackPath(kind, attack_id, undefined),
      title: name,
      detail: `${KIND_LABELS[kind].one} ${attack_id}`,
    })),
  );
}

/** One search over CVEs, ATT&CK and pages. */
export function SearchPalette({ onClose }: { onClose: () => void }) {
  const links = useLinks();
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const opened = useRef(false);
  const navigate = useNavigate();
  const id = useId();
  const search = useDelayed(text.trim());
  const enabled = search.length >= 2;
  const cves = useQuery({
    queryKey: ["search-cves", search],
    queryFn: ({ signal }) => findCves(search, signal),
    enabled,
    placeholderData: keepPreviousData,
  });
  const attack = useQuery({
    queryKey: ["search-attack", search],
    queryFn: ({ signal }) => findAttack(search, signal),
    enabled,
    placeholderData: keepPreviousData,
  });

  useEffect(() => {
    const before = document.activeElement;
    input.current?.focus();
    return () => {
      // After a result opened, or if nothing had the focus, go on from the content of the page.
      const back = opened.current || before === document.body ? null : before;
      const target = back instanceof HTMLElement ? back : document.getElementById("main");
      target?.focus();
    };
  }, []);

  const pages: Result[] = links
    .filter(({ label }) => label.toLowerCase().includes(text.trim().toLowerCase()))
    .map(({ to, label }) => ({ to, title: label, detail: "Page" }));
  const groups = [
    { name: "CVEs", results: enabled ? (cves.data ?? []) : [] },
    { name: "ATT&CK", results: enabled ? (attack.data ?? []) : [] },
    { name: "Pages", results: pages },
  ].filter(({ results }) => results.length > 0);
  const results = groups.flatMap((group) => group.results);
  const current = Math.min(chosen, results.length - 1);
  const waiting = text.trim() !== search || (enabled && (cves.isFetching || attack.isFetching));
  const failed = cves.isError || attack.isError;

  function open(result: Result | undefined) {
    if (result) {
      opened.current = true;
      onClose();
      navigate(result.to);
    }
  }

  function press(event: KeyboardEvent) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step && results.length > 0) {
      event.preventDefault();
      const next = (current + step + results.length) % results.length;
      setChosen(next);
      list.current?.querySelectorAll("[role=option]")[next]?.scrollIntoView?.({ block: "nearest" });
    } else if (event.key === "Enter") {
      event.preventDefault();
      open(results[current]);
    } else if (event.key === "Escape") {
      onClose();
    } else if (event.key === "Tab") {
      // The field is the only stop, and the arrow keys move through the results.
      event.preventDefault();
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 grid items-start justify-items-center bg-canvas/75 px-4 pt-[12vh] backdrop-blur-sm"
      onPointerDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Search everything"
        className="w-full max-w-2xl overflow-hidden rounded-xl border border-line bg-panel shadow-2xl shadow-canvas"
      >
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search aria-hidden="true" className="size-5 text-muted" />
          <input
            ref={input}
            role="combobox"
            aria-label="Search CVEs, ATT&CK and pages"
            aria-expanded={results.length > 0}
            aria-controls={id}
            aria-activedescendant={results.length > 0 ? `${id}-${current}` : undefined}
            aria-autocomplete="list"
            value={text}
            maxLength={100}
            placeholder="CVE ID, product, technique or group"
            onChange={(event) => {
              setText(event.target.value);
              setChosen(0);
            }}
            onKeyDown={press}
            className="w-full bg-transparent py-4 text-lg outline-none placeholder:text-muted"
          />
        </div>
        <div
          ref={list}
          id={id}
          role="listbox"
          aria-label="Results"
          className="max-h-[55vh] overflow-y-auto p-2"
        >
          {groups.map((group, index) => {
            const offset = groups
              .slice(0, index)
              .reduce((sum, earlier) => sum + earlier.results.length, 0);
            return (
              // biome-ignore lint/a11y/useSemanticElements: a listbox may hold groups, not fieldsets
              <div key={group.name} role="group" aria-label={group.name} className="pb-2">
                <p aria-hidden="true" className="px-3 py-1.5 text-sm text-muted">
                  {group.name}
                </p>
                {group.results.map((result, position) => (
                  // biome-ignore lint/a11y/useKeyWithClickEvents: the field handles the keys
                  // biome-ignore lint/a11y/useFocusableInteractive: focus stays in the field
                  <div
                    key={result.to}
                    id={`${id}-${offset + position}`}
                    role="option"
                    aria-selected={offset + position === current}
                    onClick={() => open(result)}
                    onPointerMove={() => setChosen(offset + position)}
                    className="flex cursor-pointer items-baseline gap-4 rounded-md px-3 py-2 aria-selected:bg-raised"
                  >
                    <span className="shrink-0 font-medium">{result.title}</span>
                    <span className="truncate text-muted">{result.detail}</span>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
        <p role="status" className="border-t border-line px-4 py-2.5 text-sm text-muted">
          {waiting
            ? "Searching…"
            : failed
              ? "Part of the search failed. Change the text to try again."
              : enabled && results.length === 0
                ? "Nothing matches."
                : "Arrow keys to choose, Enter to open, Escape to close."}
        </p>
      </div>
    </div>
  );
}
