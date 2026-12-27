import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { Link } from "react-router";
import { api, type Certificate } from "../api/client";
import { attackPath, CLASSIFICATIONS } from "../attack";
import { defang } from "../defang";
import { formatCount, formatDate } from "../format";
import { PageButtons } from "./PageButtons";
import { QueryState } from "./QueryState";

const PAGE_SIZE = 25;
const LINK = "text-link-underlined";

interface ListProps {
  search?: string | undefined;
  software?: string | undefined;
  page: number;
  onPage: (page: number) => void;
  empty: ReactNode;
}

/** Certificates of malware servers. Nothing that the source wrote is a link. */
export function CertificateList({ search, software, page, onPage, empty }: ListProps) {
  const request = {
    ...(search && { search }),
    ...(software && { software }),
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  };
  const query = useQuery({
    queryKey: ["certificates", request],
    queryFn: ({ signal }) => api.certificates(request, signal),
    placeholderData: keepPreviousData,
  });
  return (
    <QueryState query={query} loadingLabel="Loading certificates…">
      {({ items, total, offset }) =>
        items[0] ? (
          <>
            <p aria-live="polite" className="mb-3 text-sm text-muted">
              {formatCount(offset + 1)} to {formatCount(offset + items.length)} of{" "}
              {formatCount(total)}, newest first
            </p>
            <Table items={items} withSoftware={!software} />
            <p className="mt-3 text-sm text-muted">
              {CLASSIFICATIONS[items[0].classification]}{" "}
              <a href={items[0].source_url} rel="noreferrer" className={LINK}>
                {items[0].source_name}
              </a>
              . Not every malware server is listed.
            </p>
            {total > PAGE_SIZE && (
              <PageButtons
                page={page}
                hasMore={offset + items.length < total}
                onChange={onPage}
                labels={["Newer", "Older"]}
              />
            )}
          </>
        ) : (
          empty
        )
      }
    </QueryState>
  );
}

function Table({ items, withSoftware }: { items: Certificate[]; withSoftware: boolean }) {
  const headings = ["Listed", "SHA-1 fingerprint", "Reason", ...(withSoftware ? ["ATT&CK"] : [])];
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-2xl text-left">
        <thead className="bg-raised/50 text-sm text-muted">
          <tr>
            {headings.map((heading) => (
              <th key={heading} scope="col" className="px-4 py-3 font-medium">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map(({ sha1, listed_at, reason, software }) => (
            <tr key={sha1} className="border-t border-line align-top">
              <td className="whitespace-nowrap px-4 py-3">{formatDate(listed_at)}</td>
              <td className="px-4 py-3 font-mono text-sm">{sha1}</td>
              <td className="px-4 py-3">{defang(reason)}</td>
              {withSoftware && (
                <td className="px-4 py-3">
                  {software.map(({ attack_id, name }) => (
                    <Link
                      key={attack_id}
                      to={attackPath("software", attack_id, undefined)}
                      className={`${LINK} block`}
                    >
                      {name}
                    </Link>
                  ))}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The certificates of a malware family that shares a name with ATT&CK software. */
export function SoftwareCertificates({ attackId }: { attackId: string }) {
  const [page, setPage] = useState(1);
  return (
    <section aria-labelledby="certificates" className="mt-10">
      <h2 id="certificates" className="text-xl font-semibold">
        Certificates of malware servers
      </h2>
      <p className="mt-1 mb-4 max-w-3xl text-muted">
        TLS certificates listed under a name that this software also has. The same name does not
        prove that it is the same malware.
      </p>
      <CertificateList
        software={attackId}
        page={page}
        onPage={setPage}
        empty={<p>No certificate is listed under one of its names.</p>}
      />
    </section>
  );
}
