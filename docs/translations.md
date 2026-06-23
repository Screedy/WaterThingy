# Adding a language

The frontend uses [vue-i18n](https://vue-i18n.intlify.dev/). Translations live in
`frontend/src/i18n/locales/<code>.json` and are **auto-loaded** — adding a file is all it
takes, no code change.

## Steps
1. Copy `frontend/src/i18n/locales/en.json` to `frontend/src/i18n/locales/<code>.json`
   (use a 2-letter code, e.g. `de.json`, `pl.json`, `sk.json`).
2. Set `"_meta": { "name": "…" }` to the language's **own** name (e.g. `Deutsch`,
   `Polski`) — that's what shows in the language switcher.
3. Translate every value. Keep the keys and the `{placeholders}` unchanged.
4. Rebuild the frontend. The language appears automatically in the account menu (and the
   login page switcher).

## Notes
- **Plurals** use `|`-separated forms. English has 2 (`one | other`); languages with more
  forms add them (Czech has 3: `one | few | other`). If your language needs custom plural
  rules, add a `pluralRules` entry in `frontend/src/i18n/index.js`.
- **Enum values** (sun/water/category/…) live under the `enum.*` keys. Missing ones fall
  back to a prettified English string, so a partial translation still works.
- **Not translated** (it's data, not UI): species names, notes, tags, and Trefle content.
- The chosen language is saved to `localStorage['wt-lang']`; first-time visitors default to
  their browser language, else English.
