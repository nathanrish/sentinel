/** A link to a report, named by its site. An address that is not a web address stays text. */
export function Report({ url }: { url: string }) {
  if (!/^https?:\/\//i.test(url) || !URL.canParse(url)) {
    return url;
  }
  return (
    <a href={url} title={url} rel="noreferrer nofollow" className="text-link-underlined">
      {new URL(url).hostname.replace(/^www\./, "")}
    </a>
  );
}
