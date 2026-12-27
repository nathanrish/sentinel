import { useSearchParams } from "react-router";
import { CertificateList } from "../components/Certificates";
import { SearchField } from "../components/SearchField";
import { SourceNotice } from "../components/SourceNotice";

export function CertificatesPage() {
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const requestedPage = Number(params.get("page"));
  const page = Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;

  function show(nextSearch: string, nextPage: number) {
    setParams(
      {
        ...(nextSearch && { search: nextSearch }),
        ...(nextPage > 1 && { page: String(nextPage) }),
      },
      { replace: nextSearch !== search },
    );
  }

  return (
    <>
      <SourceNotice />
      <h1 className="text-3xl font-semibold">Certificates</h1>
      <p className="mt-2 max-w-2xl text-muted">
        TLS certificates that malware servers used. Paste a fingerprint from your logs to see
        whether it is listed. One that is not listed may still be malicious.
      </p>
      <search className="my-6 flex max-w-2xl">
        <SearchField
          value={search}
          placeholder="SHA-1 fingerprint or malware family"
          onSearch={(value) => show(value, 1)}
        />
      </search>
      <CertificateList
        search={search}
        page={page}
        onPage={(next) => show(search, next)}
        empty={
          <div className="rounded-xl border border-line p-8">
            <p className="font-semibold">
              {search ? "Not in the list" : "No certificates have been collected yet"}
            </p>
            {search && (
              <p className="mt-2">
                This does not mean that it is safe. Only SHA-1 fingerprints can be found, not
                SHA-256.
              </p>
            )}
          </div>
        }
      />
    </>
  );
}
