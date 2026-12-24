import { useEffect, useEffectEvent, useState } from "react";

const SEARCH_DELAY_MS = 300;

interface Props {
  value: string;
  placeholder: string;
  onSearch: (value: string) => void;
}

/** A search box that applies its text shortly after the last key. */
export function SearchField({ value, placeholder, onSearch }: Props) {
  const [text, setText] = useState(value);

  // Follow the address when it changes from elsewhere, such as the back button or "Clear filters".
  useEffect(() => setText(value), [value]);

  // Reads the current filters when the delay ends, so one changed meanwhile is not lost.
  const apply = useEffectEvent((next: string) => {
    if (next !== value) {
      onSearch(next);
    }
  });
  useEffect(() => {
    const timer = setTimeout(() => apply(text.trim()), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text]);

  return (
    <label className="grid grow basis-64 gap-1">
      <span className="text-sm text-muted">Search</span>
      <input
        type="search"
        value={text}
        maxLength={100}
        onChange={(event) => setText(event.target.value)}
        placeholder={placeholder}
        className="rounded-md border border-line bg-panel px-3 py-2"
      />
    </label>
  );
}
