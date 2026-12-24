interface Props {
  page: number;
  hasMore: boolean;
  onChange: (page: number) => void;
  labels?: [previous: string, next: string];
}

export function PageButtons({ page, hasMore, onChange, labels = ["Previous", "Next"] }: Props) {
  return (
    <nav aria-label="Pages" className="mt-4 flex justify-between">
      <PageButton label={labels[0]} disabled={page <= 1} onClick={() => onChange(page - 1)} />
      <PageButton label={labels[1]} disabled={!hasMore} onClick={() => onChange(page + 1)} />
    </nav>
  );
}

function PageButton(props: { label: string; disabled: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      disabled={props.disabled}
      onClick={props.onClick}
      className="cursor-pointer rounded-md border border-line px-4 py-2 hover:border-muted disabled:cursor-default disabled:opacity-40"
    >
      {props.label}
    </button>
  );
}
