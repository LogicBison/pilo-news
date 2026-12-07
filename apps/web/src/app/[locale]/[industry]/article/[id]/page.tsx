import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { AskQuestion } from "@/components/AskQuestion";
import { AssetOffer } from "@/components/AssetOffer";
import { CtaCard } from "@/components/CtaCard";
import { BriefSignup } from "@/components/BriefSignup";
import { StickyCta } from "@/components/Cta";
import { JsonLd } from "@/components/JsonLd";
import { LeadForm } from "@/components/LeadForm";
import { EmptyState, FallbackNotice } from "@/components/Notices";
import { SkinScene } from "@/components/SkinScene";
import { StoryCard } from "@/components/StoryCard";
import { TrustBlock } from "@/components/TrustBlock";
import { displayedStory, getArticle, getIndustry, getReferences } from "@/lib/api";
import { assetFor } from "@/lib/assets";
import { fallbackIndustry } from "@/lib/fallback";
import { offersOf } from "@/lib/offers";
import { resolveSkin } from "@/lib/skins";
import { formatDate, localePath, resolveLocale, t } from "@/lib/i18n";
import { channelBase } from "@/lib/url";
import { absoluteUrl, newsArticleJsonLd, pageMetadata } from "@/lib/seo";

type Params = { params: Promise<{ locale: string; industry: string; id: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale, industry, id } = await params;
  const resolved = resolveLocale(locale);
  const result = await getArticle(industry, id, resolved);
  if (!result.ok) {
    return { title: t(resolved, "article.notFound"), robots: { index: false, follow: false } };
  }
  const article = result.data;
  return pageMetadata({
    title: article.title,
    description: displayedStory(article) ?? article.title,
    path: `/${industry}/article/${id}`,
    locale: resolved,
    industry,
  });
}

export default async function ArticlePage({ params }: Params) {
  const { locale, industry, id } = await params;
  const resolved = resolveLocale(locale);
  const base = await channelBase(industry);
  const [articleResult, industryResult, references] = await Promise.all([
    getArticle(industry, id, resolved),
    getIndustry(industry, resolved),
    getReferences(industry, resolved),
  ]);
  if (!articleResult.ok) {
    if (articleResult.status === 404) notFound();
    return (
      <EmptyState
        locale={resolved}
        title={t(resolved, "states.degraded")}
        body={t(resolved, "states.degradedBody")}
      />
    );
  }
  const article = articleResult.data;
  const channel = industryResult.ok ? industryResult.data : fallbackIndustry(industry);
  const pagePath = localePath(resolved, `${base}/article/${id}`);
  const pageUrl = await absoluteUrl(pagePath);
  const offers = offersOf(channel);
  const asset = offers.asset && channel.cta.asset ? assetFor(channel.cta.asset) : undefined;
  const latestReference =
    references.ok && references.data.length > 0 ? references.data[0] : undefined;

  return (
    <>
      <JsonLd json={newsArticleJsonLd(channel, article, pageUrl)} />
      {articleResult.meta.fallback && resolved === "es" ? (
        <div className="mb-6">
          <FallbackNotice locale={resolved} href={pagePath} />
        </div>
      ) : null}
      <article className="mx-auto max-w-3xl">
        <Link
          href={localePath(resolved, `${base}`)}
          className="text-sm font-semibold text-[var(--sn-muted)] hover:text-[var(--sn-accent)]"
        >
          ← {t(resolved, "article.backToChannel", { industry: channel.name })}
        </Link>
        <header className="mt-4">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--sn-muted)]">
            {article.publisher ? (
              <span>{t(resolved, "article.by", { name: article.publisher })}</span>
            ) : null}
            {article.paywalled ? (
              <span className="sn-chip">{t(resolved, "article.paywalled")}</span>
            ) : null}
            <span aria-hidden="true">·</span>
            <time dateTime={article.published_at}>
              {t(resolved, "article.published")} {formatDate(article.published_at, resolved)}
            </time>
            {article.corroboration > 1 ? <span>· {article.corroboration} sources</span> : null}
          </div>
          <h1 className="mt-3 text-3xl font-extrabold leading-tight tracking-tight text-[var(--sn-text)] md:text-4xl">
            {article.title}
          </h1>
          <div className="mt-3 flex flex-wrap gap-2">
            {article.topics.map((topic) => (
              <span
                key={topic.slug}
                className="sn-chip"
              >
                {topic.label}
              </span>
            ))}
          </div>
        </header>

        {article.coverage === "partial" ? null : (
          <div className="sn-card sn-card-surface mt-6 p-6">
            <p className="sn-eyebrow">{t(resolved, "article.summaryLabel")}</p>
            <p className="mt-2 text-base leading-relaxed text-[var(--sn-text)]">
              {displayedStory(article) ?? ""}
            </p>
            {!article.summary && article.excerpt ? (
              <p className="mt-2 text-xs text-[var(--sn-muted)]">
                {t(resolved, "article.excerptLabel")}
              </p>
            ) : null}
            {!article.summary && !article.excerpt ? (
              <p className="mt-2 text-xs text-[var(--sn-muted)]">
                {t(resolved, "article.summaryUnavailable")}
              </p>
            ) : null}
          </div>
        )}

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <a
            href={`/go/${article.id}`}
            target="_blank"
            rel="noopener noreferrer"
            className="sn-btn"
          >
            {t(resolved, "article.readAtPublisher")} ↗
          </a>
          <p className="max-w-md text-xs text-[var(--sn-muted)]">{t(resolved, "article.attribution")}</p>
        </div>

        {offers.consultation ? (
          <div className="mt-8">
            <CtaCard
              industry={channel}
              locale={resolved}
              placement="article"
              articleId={article.id}
              compact
            />
          </div>
        ) : null}

        {offers.question ? (
          <AskQuestion
            industry={industry}
            locale={resolved}
            articleId={article.id}
            sourcePage={pagePath}
          />
        ) : null}

        {asset ? (
          <AssetOffer
            industry={industry}
            locale={resolved}
            asset={asset.slug}
            title={t(resolved, asset.titleKey)}
            body={t(resolved, asset.bodyKey)}
            sourcePage={pagePath}
            latestReference={
              latestReference
                ? {
                    href: localePath(resolved, `${base}/references/${latestReference.issue_date}`),
                    archiveHref: localePath(resolved, `${base}/references`),
                    issueDate: latestReference.issue_date,
                  }
                : undefined
            }
          />
        ) : null}

        {article.related.length > 0 ? (
          <section aria-labelledby="related-heading" className="mt-10">
            <h2 id="related-heading" className="text-xl font-semibold text-[var(--sn-text)]">
              {t(resolved, "article.related")}
            </h2>
            <div className="mt-4 grid gap-4 md:grid-cols-3">
              {article.related.map((related) => (
                <StoryCard key={related.id} article={related} industry={industry} locale={resolved} />
              ))}
            </div>
          </section>
        ) : null}

        <SkinScene
          skin={resolveSkin(channel.slug, channel.theme.layout)}
          channel={channel}
          locale={resolved}
          variant="strip"
        />

        {offers.consultation || offers.brief ? (
          <div className="sn-lead-standalone mt-10 grid gap-8">
            <TrustBlock locale={resolved} />
            {offers.consultation ? (
              <LeadForm
                base={base}
                industry={industry}
                industryName={channel.name}
                locale={resolved}
                kind="consultation"
                placement="article-end"
                articleId={article.id}
                sourcePage={pagePath}
                qualify={channel.cta.qualify}
              />
            ) : null}
            {offers.brief ? (
              <BriefSignup
                industry={industry}
                locale={resolved}
                placement="brief-article"
                articleId={article.id}
                sourcePage={pagePath}
              />
            ) : null}
          </div>
        ) : null}
      </article>
      {offers.consultation ? (
        <StickyCta industry={industry} locale={resolved} articleId={article.id} />
      ) : null}
    </>
  );
}
