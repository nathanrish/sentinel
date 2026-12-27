import { Link, useParams } from "react-router";
import { BlockView } from "../blog/BlockView";
import { citedSources, type Post, TOPICS } from "../blog/model";
import { POSTS } from "../blog/posts";
import { SourceList } from "../blog/SourceList";
import { useTitle } from "../blog/useTitle";
import { formatDate } from "../format";
import { describeSources } from "./BlogPage";

export function BlogPostPage() {
  const { slug } = useParams();
  const post = POSTS.find((item) => item.slug === slug);
  return post ? <Article post={post} /> : <NoArticle />;
}

function NoArticle() {
  useTitle("Article not found");
  return (
    <>
      <h1 className="text-3xl font-semibold">Article not found</h1>
      <p className="mt-2 text-muted">There is no article at this address.</p>
      <Link to="/blog" className="mt-4 inline-block text-link-underlined">
        Go to the blog
      </Link>
    </>
  );
}

function Article({ post }: { post: Post }) {
  useTitle(post.title);
  const order = citedSources(post);
  return (
    <article className="mx-auto max-w-3xl">
      <Link to="/blog" className="text-link-underlined">
        All articles
      </Link>
      <h1 className="mt-5 text-3xl font-semibold lg:text-4xl">{post.title}</h1>
      <p className="mt-3 text-muted">
        {formatDate(post.publishedOn)} · {post.topics.map((topic) => TOPICS[topic]).join(", ")}
      </p>
      <p className="mt-5 text-xl leading-relaxed">{post.summary}</p>
      <p className="mt-5 border-y border-line py-3 text-sm text-muted">
        Researched and written by Claude, an AI model made by Anthropic, whose own work some
        articles cite. Check what matters to you at the source. {describeSources(post)}.
      </p>
      <div className="mt-6 grid gap-5 text-lg leading-relaxed">
        {post.blocks.map((block, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: the blocks of an article never change order
          <BlockView key={index} block={block} order={order} />
        ))}
      </div>
      <section aria-labelledby="sources" className="mt-12">
        <h2 id="sources" className="text-2xl font-semibold">
          Sources
        </h2>
        <SourceList order={order} />
      </section>
    </article>
  );
}
