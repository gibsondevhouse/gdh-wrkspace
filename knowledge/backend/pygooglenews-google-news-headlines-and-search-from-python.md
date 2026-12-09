---
title: pygooglenews: Google News headlines and search from Python
kind: guide
status: current
created: 2026-12-09
updated: 2026-12-09
sources:
  - https://github.com/kotartemiy/pygooglenews (README, read 2026-12-09)
  - https://raw.githubusercontent.com/kotartemiy/pygooglenews/master/pygooglenews/__init__.py (read 2026-12-09)
  - https://raw.githubusercontent.com/kotartemiy/pygooglenews/master/pyproject.toml (read 2026-12-09)
  - https://github.com/kotartemiy/pygooglenews/issues (first page of open issues, read 2026-12-09)
  - A direct request to https://news.google.com/rss/search on 2026-12-09, to confirm the feed still answers and to see its item fields
tags: [python, news, rss, scraping]
---

# pygooglenews: Google News headlines and search from Python

pygooglenews is a small Python library that fetches Google News as data: top stories, a topic, a place, or a search. It is not an official Google product. It builds the address of Google News's public RSS feed (RSS is a plain XML format that sites publish so programs can read their latest items), downloads it, and hands back the articles as Python dictionaries. It matters because it is the shortest path from "what is the news saying about X" to a list you can loop over, and because its limits are easy to trip on if you treat it like a real API.

This guide was written from the library's README and source code. The library was not installed or run for it. Version numbers and behaviour below are what the repository's `master` branch showed on 2026-12-09.

## What it is

- **A wrapper around Google News RSS.** The README calls it "A python wrapper of the Google News RSS feed." Everything it returns comes from `https://news.google.com/rss`.
- **Unofficial.** The README says Google News once had an API that "was deprecated many years ago", and that there is "no official documentation" for the RSS syntax. The author collected what works by experiment.
- **Small.** One class, `GoogleNews`, with four methods. The parsing is done by two other libraries: `feedparser` reads the RSS, and `beautifulsoup4` (an HTML parser) pulls related stories out of each item's summary.
- **Licence:** MIT.
- **Maintenance:** low. The repository shows 19 commits. Its issue list has 26 open issues, most from 2020 to 2023, several about installing or importing, and the newest (August 2025) is titled "can't import". Treat it as working code that nobody is actively looking after.

## How it works

### One class, four methods

```python
from pygooglenews import GoogleNews

gn = GoogleNews(lang='en', country='US')
```

`lang` and `country` both have those defaults. Only combinations Google News itself supports return anything.

| Method | What it fetches | Address it builds |
|---|---|---|
| `top_news()` | The front page for that language and country | `/rss` |
| `topic_headlines(topic)` | One section, or a topic by its Google id | `/rss/headlines/section/topic/<NAME>` or `/rss/topics/<id>` |
| `geo_headlines(geo)` | Stories about a place | `/rss/headlines/section/geo/<geo>` |
| `search(query, ...)` | A full-text search | `/rss/search?q=<query>` |

Every address ends with the language and country: `?ceid=US:en&hl=en&gl=US`.

The eight section names `topic_headlines` recognises are `WORLD`, `NATION`, `BUSINESS`, `TECHNOLOGY`, `ENTERTAINMENT`, `SCIENCE`, `SPORTS` and `HEALTH`, in any letter case. Anything else is treated as a Google topic id, which the README warns is different for each language and country.

### What comes back

Each method returns a dictionary with two keys:

- `feed`: details of the feed itself, such as its title.
- `entries`: the list of articles.

Both come straight from `feedparser`. The raw RSS item behind each entry carries six fields: `title`, `link`, `pubDate`, `description`, `source` and `guid`. `feedparser` exposes them under its own names (for example `published` for `pubDate`); the README does not list them, so check one entry before relying on a field name.

pygooglenews adds one field of its own to each entry:

- `sub_articles`: a list of related stories, each with `url`, `title` and `publisher`, or `None`. The README says it is usually filled for `top_news()` and `topic_headlines()`.

### Search

```python
search(query, helper=True, when=None, from_=None, to_=None,
       proxies=None, scraping_bee=None)
```

- **`helper`** (default `True`) URL-encodes the query for you, so `'New York metro opening'` becomes `New+York+metro+opening`. Set it to `False` only if you encode the query yourself.
- **`when`** limits results to a recent window. The library appends ` when:<value>` to the query. The README lists `h` for hours, `d` for days and `m` for months (`'1h'`, `'7d'`, `'6m'`), and reports it worked up to about `101h` and `48m`. Google does not document this.
- **`from_` and `to_`** give a date range. The library parses each with `dateparser`, formats it as `YYYY-MM-DD`, and appends ` after:<from_>` and ` before:<to_>`. A value it cannot parse raises `Exception('Could not parse your date')`.

Search operators the README says work, written inside the query string:

| Operator | Meaning | Example |
|---|---|---|
| `OR` | either word | `'boeing OR airbus'` |
| `-word` | exclude a word | `'boeing -airbus'` |
| `"..."` | exact phrase | `'"supply chain"'` |
| `intitle:word` | word in the headline (no space after the colon) | `'intitle:boeing'` |
| `allintitle:` | every following word in the headline (at the start of the query) | `'allintitle:boeing strike'` |
| `inurl:word`, `allinurl:` | word in the article's address | `'inurl:reuters'` |
| `allintext:` | every following word in the body | `'allintext:boeing union'` |

The README says `allinlinks:`, `related:` and most `as_*` terms do not work.

### Proxies and ScrapingBee

Every method accepts `proxies` (a dictionary passed to the `requests` library) or `scraping_bee` (an API key for a paid service that fetches pages for you). Passing both raises an exception.

## How to do it well

1. **Use `when` or the date range, never both.** The code only applies `from_` and `to_` when `when` is not set. Give both and the date range is dropped without an error.
2. **Check that a time window took effect.** A `when` value Google does not understand is ignored, not rejected. Compare the oldest `published` date in the results against the window you asked for.
3. **Plan for about 100 results per request.** The README's own tip for a live feed is to search with `when='1h'` so that "if Google captured fewer than 100 articles over the past hour, you should be able to retrieve all of them". To cover a longer period, make several narrow requests and merge them.
4. **Deduplicate on the entry's `id`, not its title.** Overlapping windows return the same story more than once, and different outlets reuse headlines.
5. **Treat every call as a network request to Google that can fail or be blocked.** Wrap calls in error handling, cache results, and space requests out. The README warns "you do not want your servers IP address to be locked by Google".
6. **Do not depend on `link` being the publisher's address.** In the live feed checked for this guide, each item's link was a Google redirect address beginning `https://news.google.com/rss/articles/`. Follow the redirect if you need the real page, and expect that step to be the most fragile.
7. **Pin the version and its dependencies.** With no active maintenance, the next breakage will come from Google changing the feed or from a dependency release, and a pinned environment at least makes it reproducible.
8. **Keep the library behind one function of your own.** Return your own shape (title, source, published time, link). When it breaks, you replace one function, not every caller.

## Worked example

A script that collects the last day's headlines about a subject for a daily digest.

```python
from pygooglenews import GoogleNews

def headlines(subject: str, window: str = '1d') -> list[dict]:
    """One day's headlines mentioning the subject in the title."""
    gn = GoogleNews(lang='en', country='US')
    try:
        result = gn.search(f'intitle:{subject}', when=window)
    except Exception as error:
        # The library raises plain Exception; say what failed and carry on.
        print(f'Google News search failed: {error}')
        return []

    seen: set[str] = set()
    items: list[dict] = []
    for entry in result['entries']:
        key = entry.get('id') or entry.get('link')
        if key in seen:
            continue
        seen.add(key)
        items.append({
            'title': entry.get('title'),
            'source': (entry.get('source') or {}).get('title'),
            'published': entry.get('published'),
            'link': entry.get('link'),  # a Google redirect, not the publisher
        })
    return items

for item in headlines('python'):
    print(item['published'], item['source'], item['title'])
```

What this shows:
- one function owns the library, and returns a plain shape;
- the time window is a `when` value, with no date range beside it;
- failures are caught and reported, because the library raises bare `Exception`;
- results are deduplicated on `id`.

The field names read from each entry (`id`, `source`, `published`) are `feedparser`'s usual names for the RSS fields seen in the live feed. This example was not run; print one entry first and adjust.

## Pitfalls

- **Installing fails or the import breaks.** The issue list has a run of these: "Can't install - feedreader dependency issue", "i Can't Install it!!!", "AttributeError at importation", "can't import". The cause differs by version and Python release. Prevent surprises by installing into a fresh virtual environment and pinning what worked. Note that `pyproject.toml` on `master` gives version `0.1.3` with `feedparser ^6.0.8`; the version on the package index was not checked for this guide and may be older.
- **`from_` and `to_` are silently ignored** when `when` is also passed. See rule 1.
- **A wrong `when` value returns everything** instead of an error. See rule 2.
- **"Could not parse your date"** has two open issues. Pass dates as `YYYY-MM-DD` strings to avoid relying on what `dateparser` guesses.
- **The `proxies` argument may do nothing.** In the source read for this guide, the code fetches the feed through the proxy and then, on the next lines, fetches it again without one and uses that second response. This was read, not tested. If you need a proxy, confirm your traffic actually goes through it.
- **Fewer results than expected.** There are open issues about exactly this, and about the 100-result ceiling. It is Google's feed, not a bug you can configure away.
- **An unsupported topic or place raises an exception.** `topic_headlines` raises `Exception('unsupported topic')` when the feed comes back empty, and any method raises `Exception('This feed is not available')` when Google redirects to its "unsupported" address.
- **`geo_headlines` does not encode the place name.** A name with spaces or non-ASCII letters may need encoding before you pass it.
- **It is someone else's unofficial feed.** Google can change or withdraw it without notice, and its terms for automated access apply to you, not to the library. For anything that must keep working, the README itself points to paid news APIs.

## Quick reference

| I want | Call |
|---|---|
| Front page | `gn.top_news()` |
| A section | `gn.topic_headlines('business')` |
| A place | `gn.geo_headlines('Chicago')` |
| A search, last hour | `gn.search('query', when='1h')` |
| A search, date range | `gn.search('query', from_='2026-01-01', to_='2026-01-31')` |
| Headline must contain a word | `gn.search('intitle:word')` |
| Exclude a word | `gn.search('this -that')` |

- Install: `pip install pygooglenews --upgrade`
- Returns: `{'feed': ..., 'entries': [...]}`; each entry also has `sub_articles`.
- Dependencies on `master`: `feedparser`, `beautifulsoup4`, `dateparser`, `requests`.
- Not verified here: the latest version on the package index, the last commit date, and any behaviour that needs the library to be run.

## See also

- [YouTube embed-first viewer without an API key](youtube-embed-first-viewer-without-api-key.md): another case of reading a large platform's public output without its official API.
