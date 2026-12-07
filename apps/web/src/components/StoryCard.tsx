import Link from "next/link";

import { displayedStory, type ArticleCard } from "@/lib/api";
import { formatDate, localePath, t, type Locale } from "@/lib/i18n";
import { channelBase } from "@/lib/url";

interface StoryCardProps {
  article: ArticleCard;
  industry: string;
  locale: Locale;
  featured?: boolean;
}

export async function StoryCard({ article, industry, locale, featured = false }: StoryCardProps) {
  const base = await channelBase(industry);
  const href = localePath(locale, `${base}/article/${article.id}`);
  const body = displayedStory(article);
  return (
    <article
      className={`sn-card-interactive sn-story group flex flex-col gap-3 ${
        featured ? "sn-story-feature" : ""
      }`}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-[var(--sn-muted)]">
        {article.publisher ? (
          <span className="sn-chip">{t(locale, "article.by", { name: article.publisher })}</span>
        ) : null}
        {article.paywalled ? (
          <span className="sn-chip">{t(locale, "article.paywalled")}</span>
        ) : null}
        <time dateTime={article.published_at}>
          {formatDate(article.published_at, locale)}
        </time>
        {article.corroboration > 1 ? (
          <span className="sn-chip">
            {article.corroboration} {t(locale, "article.sources")}
          </span>
        ) : null}
      </div>
      <h3
        className={`font-bold leading-snug tracking-tight text-[var(--sn-text)] ${
          featured ? "text-2xl md:text-3xl" : "text-lg"
        }`}
      >
        <Link
          href={href}
          className="transition-colors group-hover:text-[var(--sn-primary)] focus-visible:underline"
        >
          {article.title}
        </Link>
      </h3>
      {body ? <p className="text-sm leading-relaxed text-[var(--sn-muted)]">{body}</p> : null}
      <div className="mt-auto flex flex-wrap items-center gap-2 pt-2">
        {article.topics.slice(0, 3).map((topic) => (
          <span key={topic.slug} className="sn-chip">
            {topic.label}
          </span>
        ))}
        <Link
          href={href}
          className="ml-auto text-sm font-bold text-[var(--sn-accent)] underline-offset-4 transition-colors hover:underline"
          aria-label={`${t(locale, "common.readMore")}: ${article.title}`}
        >
          {t(locale, "common.readMore")} →
        </Link>
      </div>
    </article>
  );
}
