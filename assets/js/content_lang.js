// Content-language helpers. The interface language now also selects which
// news/research items and AI summaries are visible.
//
// A foreign item the pipeline translated (title_zh present, see
// scripts/newsdash/translate.py) counts as Chinese content: it is visible in
// Chinese mode and renders through localizedItem(). Without a translation the
// old rule stands — an item only shows in its own language's mode.

import { getLang } from "./i18n.js";

export function contentLang() {
  return getLang() === "zh" ? "zh" : "en";
}

export function hasTranslation(item) {
  return Boolean(item?.title_zh);
}

export function itemMatchesContentLang(item) {
  const lang = contentLang();
  if (lang === "zh" && hasTranslation(item)) return true;
  return (item?.lang || "en") === lang;
}

export function filterItemsForContentLang(items) {
  return (items || []).filter(itemMatchesContentLang);
}

// The title/summary to render, plus the original title when we are showing a
// translation (kept as a subtitle so the reader can check the wording and
// still search by the English headline).
export function localizedItem(item) {
  if (!item) return { title: "", summary: "", originalTitle: null, translated: false };
  if (contentLang() === "zh" && hasTranslation(item)) {
    return {
      title: item.title_zh,
      summary: item.summary_zh || item.summary || "",
      originalTitle: item.title || null,
      translated: true,
    };
  }
  return {
    title: item.title || "",
    summary: item.summary || "",
    originalTitle: null,
    translated: false,
  };
}

// Text a search box should match: both languages when a translation exists,
// so "wildfire" and "野火" both find the same card.
export function searchableText(item) {
  const parts = [item?.title, item?.summary, item?.source];
  if (hasTranslation(item)) parts.push(item.title_zh, item.summary_zh);
  return parts.filter(Boolean).join(" ").toLowerCase();
}

export function localizedInsights(insights) {
  if (!insights) return null;
  const lang = contentLang();
  return insights.summaries?.[lang]
    || (lang === "en"
      ? {
          brief: insights.brief,
          news_summary: insights.news_summary,
          papers_summary: insights.papers_summary,
        }
      : null);
}

export function localizedApropos(apropos) {
  if (!apropos) return null;
  const lang = contentLang();
  return apropos.summaries?.[lang]
    || apropos.summaries?.en
    || null;
}
