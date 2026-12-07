import Link from "next/link";

import { displayedStory, type BundleData } from "@/lib/api";
import { formatDate, localePath, t, type Locale } from "@/lib/i18n";
import { offersOf } from "@/lib/offers";
import { channelBase } from "@/lib/url";

import { CtaCard } from "./CtaCard";
import { StoryCard } from "./StoryCard";

export async function Hero({
  bundle,
  locale,
  industry,
}: {
  bundle: BundleData;
  locale: Locale;
  industry: BundleData["industry"];
}) {
  const base = await channelBase(industry.slug);
  // The hero panel is the desk's primary rung: consultation or the weekly brief.
  // A brief-only desk keeps the panel, rendered as the brief card.
  const offers = offersOf(industry);
  const lead = bundle.featured.lead;
  const favorites = bundle.featured.favorites;
  if (!lead && bundle.items.length === 0) {
    return null;
  }
  if (!lead) return null;
  return (
    <section aria-labelledby="hero-heading" className="sn-hero">
      <div className="sn-hero-card overflow-hidden">
        <div className="flex flex-wrap items-center gap-3">
          <span className="sn-kicker" aria-hidden="true" />
          <span className="sn-eyebrow">{t(locale, "home.featured")}</span>
          <span className="sn-chip">
            <time dateTime={lead.published_at}>{formatDate(lead.published_at, locale)}</time>
          </span>
          {lead.publisher ? (
            <span className="sn-chip">{t(locale, "article.by", { name: lead.publisher })}</span>
          ) : null}
        </div>
        <h1
          id="hero-heading"
          className="sn-display mt-4 font-extrabold text-[var(--sn-text)]"
        >
          <Link
            href={localePath(locale, `${base}/article/${lead.id}`)}
            className="transition-colors hover:text-[var(--sn-primary)]"
          >
            {lead.title}
          </Link>
        </h1>
        {displayedStory(lead) ? (
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-[var(--sn-muted)]">
            {displayedStory(lead)}
          </p>
        ) : null}
        <div className="mt-6 flex flex-wrap items-center gap-2">
          {lead.topics.map((topic) => (
            <span key={topic.slug} className="sn-chip">
              {topic.label}
            </span>
          ))}
        </div>
        {favorites.length > 0 ? (
          <ul className="sn-rail mt-7 grid gap-2 border-t border-[var(--sn-border)] pt-5 sm:grid-cols-3">
            {favorites.map((item) => (
              <li key={item.id}>
                <Link
                  href={localePath(locale, `${base}/article/${item.id}`)}
                  className="block rounded-[calc(var(--sn-radius)+2px)] p-3 transition-colors hover:bg-[color-mix(in_srgb,var(--sn-primary)_7%,var(--sn-bg))]"
                >
                  <p className="text-sm font-semibold leading-snug text-[var(--sn-text)]">
                    {item.title}
                  </p>
                  {item.publisher ? (
                    <p className="mt-1 text-xs text-[var(--sn-muted)]">
                      {t(locale, "article.by", { name: item.publisher })}
                    </p>
                  ) : null}
                </Link>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
      {offers.consultation || offers.brief ? (
        <CtaCard industry={industry} locale={locale} placement="hero" />
      ) : null}
    </section>
  );
}

export function StoryColumns({
  bundle,
  locale,
  industry,
}: {
  bundle: BundleData;
  locale: Locale;
  industry: string;
}) {
  const items = Array.from(
    new Map(bundle.columns.flatMap((column) => column.items).map((article) => [article.id, article])).values(),
  );
  if (items.length === 0) return null;
  return (
    <section aria-labelledby="latest-heading" className="mt-12">
      <div className="flex items-end justify-between gap-4">
        <h2
          id="latest-heading"
          className="sn-section-title shrink-0 font-extrabold text-[var(--sn-text)]"
        >
          {t(locale, "home.latest")}
        </h2>
        <span aria-hidden="true" className="sn-rule" />
      </div>
      <div className="sn-columns mt-5">
        {items.map((article, index) => (
          <StoryCard
            key={article.id}
            article={article}
            industry={industry}
            locale={locale}
            featured={index === 0}
          />
        ))}
      </div>
    </section>
  );
}
