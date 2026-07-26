// Active UI language is also the feed content language.

globalThis.document = {
  documentElement: {
    lang: "en",
    attrs: {},
    setAttribute(name, value) {
      this.attrs[name] = value;
    },
  },
};

const { setLang } = await import("../assets/js/i18n.js");
const {
  contentLang,
  filterItemsForContentLang,
  localizedApropos,
  localizedInsights,
  localizedItem,
  searchableText,
} = await import("../assets/js/content_lang.js");

const items = [
  { id: "en", lang: "en" },
  { id: "zh", lang: "zh" },
  { id: "implicit-en" },
];

setLang("en", { persist: false });
if (contentLang() !== "en") throw new Error("expected English content lang");
if (filterItemsForContentLang(items).map((i) => i.id).join(",") !== "en,implicit-en") {
  throw new Error("English mode should show only English items");
}

setLang("zh", { persist: false });
if (contentLang() !== "zh") throw new Error("expected Chinese content lang");
if (filterItemsForContentLang(items).map((i) => i.id).join(",") !== "zh") {
  throw new Error("Chinese mode should show only Chinese items");
}

// ---- machine-translated foreign items ----
const translated = {
  id: "t", lang: "en",
  title: "Europe wildfires: 300,000 flee", summary: "Firefighters battle blazes.",
  title_zh: "欧洲野火：30 万人撤离", summary_zh: "消防员奋力扑救。",
};
const mixed = [{ id: "en", lang: "en", title: "Plain" }, translated];

setLang("zh", { persist: false });
if (filterItemsForContentLang(mixed).map((i) => i.id).join(",") !== "t") {
  throw new Error("Chinese mode should show translated foreign items, not untranslated ones");
}
let shown = localizedItem(translated);
if (shown.title !== "欧洲野火：30 万人撤离" || shown.summary !== "消防员奋力扑救。") {
  throw new Error("Chinese mode should render the translation");
}
if (shown.originalTitle !== "Europe wildfires: 300,000 flee" || !shown.translated) {
  throw new Error("Chinese mode should keep the original title for cross-checking");
}
if (!searchableText(translated).includes("wildfires")
    || !searchableText(translated).includes("野火")) {
  throw new Error("search should match either language once a translation exists");
}

setLang("en", { persist: false });
if (filterItemsForContentLang(mixed).map((i) => i.id).join(",") !== "en,t") {
  throw new Error("English mode should still show both English-language items");
}
shown = localizedItem(translated);
if (shown.title !== "Europe wildfires: 300,000 flee" || shown.translated
    || shown.originalTitle !== null) {
  throw new Error("English mode should render the original, with no subtitle");
}
setLang("zh", { persist: false });
if (localizedItem({ lang: "en", title: "No translation" }).title !== "No translation") {
  throw new Error("an untranslated item must still render its original text");
}

const insights = {
  summaries: {
    en: { brief: "EN", news_summary: "EN news", papers_summary: "EN papers" },
    zh: { brief: "ZH", news_summary: "ZH news", papers_summary: "ZH papers" },
  },
  brief: "legacy",
};
if (localizedInsights(insights).brief !== "ZH") {
  throw new Error("Chinese mode should use summaries.zh");
}

const apropos = {
  summaries: {
    en: { summary: "EN detour", why_irrelevant: "EN why" },
    zh: { summary: "ZH detour", why_irrelevant: "ZH why" },
  },
};
if (localizedApropos(apropos).summary !== "ZH detour") {
  throw new Error("Chinese mode should use Apropos summaries.zh");
}

setLang("en", { persist: false });
if (localizedInsights({ brief: "legacy" }).brief !== "legacy") {
  throw new Error("English mode should support legacy scalar insights");
}
if (localizedApropos({ summaries: { en: { summary: "EN only" } } }).summary !== "EN only") {
  throw new Error("Apropos should fall back to English summaries");
}

setLang("zh", { persist: false });
if (localizedInsights({ brief: "legacy" }) !== null) {
  throw new Error("Chinese mode should not render legacy English-only insights");
}

console.log("OK content language helpers");
