import { Link, useSearchParams } from "react-router";
import { Lattice } from "../blog/Lattice";
import { MarksChart } from "../blog/MarksChart";
import { citedSources, KINDS, type Post, type SourceKind, TOPICS, type Topic } from "../blog/model";
import { POSTS } from "../blog/posts";
import { SOURCES } from "../blog/sources";
import { useTitle } from "../blog/useTitle";
import { formatDate, formatQuantity } from "../format";

const isTopic = (value: string | null): value is Topic => value !== null && value in TOPICS;

export function BlogPage() {
  useTitle("Blog");
  const [params] = useSearchParams();
  const chosen = params.get("topic");
  const topic = isTopic(chosen) ? chosen : null;
  const [lead, ...others] = POSTS.filter(({ topics }) => !topic || topics.includes(topic));
  return (
    <>
      <h1 className="text-3xl font-semibold">Blog</h1>
      <p className="mt-2 max-w-3xl text-muted">
        Current research on cybersecurity, read at the source. Every claim links to the paper or
        document that makes it.
      </p>
      <nav aria-label="Topics" className="mt-6 flex flex-wrap gap-2">
        <TopicLink topic={null} current={topic} label="All" />
        {Object.entries(TOPICS).map(([id, label]) => (
          <TopicLink key={id} topic={id as Topic} current={topic} label={label} />
        ))}
      </nav>
      {lead && (
        <article className="panel relative mt-6 grid overflow-hidden hover:border-severity-none lg:grid-cols-[3fr_2fr]">
          <div className="p-6 lg:p-8">
            <Heading post={lead} className="text-2xl lg:text-3xl" />
          </div>
          <Picture post={lead} />
        </article>
      )}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        {others.map((post) => (
          <article
            key={post.slug}
            className="panel relative flex flex-col overflow-hidden hover:border-severity-none"
          >
            <div className="p-6">
              <Heading post={post} className="text-xl" />
            </div>
            <Picture post={post} />
          </article>
        ))}
      </div>
    </>
  );
}

function TopicLink(props: { topic: Topic | null; current: Topic | null; label: string }) {
  const active = props.topic === props.current;
  return (
    <Link
      to={props.topic ? `/blog?topic=${props.topic}` : "/blog"}
      aria-current={active ? "true" : undefined}
      className={`rounded-md border px-3 py-1.5 ${active ? "border-volume bg-raised" : "border-line text-muted hover:text-ink"}`}
    >
      {props.label}
    </Link>
  );
}

function Heading({ post, className }: { post: Post; className: string }) {
  return (
    <>
      <p className="text-sm text-muted">
        {formatDate(post.publishedOn)} · {post.topics.map((topic) => TOPICS[topic]).join(", ")}
      </p>
      <h2 className={`mt-2 font-semibold ${className}`}>
        {/* The link covers the whole card. */}
        <Link to={`/blog/${post.slug}`} className="after:absolute after:inset-0 hover:underline">
          {post.title}
        </Link>
      </h2>
      <p className="mt-3 max-w-prose leading-relaxed">{post.summary}</p>
      <p className="mt-4 text-sm text-muted">{describeSources(post)}</p>
    </>
  );
}

/** "9 sources: 5 official documents, 4 company publications" */
export function describeSources(post: Post): string {
  const kinds = citedSources(post).map((id): SourceKind => SOURCES[id].kind);
  const counts = (Object.keys(KINDS) as SourceKind[])
    .map((kind) => ({ kind, count: kinds.filter((item) => item === kind).length }))
    .filter(({ count }) => count > 0)
    .map(({ kind, count }) =>
      formatQuantity(count, KINDS[kind].many.replace(/s$/, ""), KINDS[kind].many),
    );
  return `${formatQuantity(kinds.length, "source")}: ${counts.join(", ")}`;
}

/** The article's own chart, or a lattice if it has none. */
function Picture({ post }: { post: Post }) {
  const chart = post.blocks.find((block) => block.type === "chart");
  if (!chart) {
    return <Lattice className="size-full max-h-72 border-line max-lg:border-t lg:border-l" />;
  }
  return (
    <div className="mt-auto border-t border-line bg-canvas/40 p-6 text-sm">
      <p className="mb-3 font-medium">{chart.title}</p>
      <MarksChart chart={{ ...chart, marks: chart.marks.slice(-4) }} />
    </div>
  );
}
