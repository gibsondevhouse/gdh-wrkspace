---
title: YouTube embed-first viewer without an API key
kind: guide
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - "shinjuterasu, a project log: youtube-free-viewer-without-api-key.md"
tags: [youtube, embed, oembed, rss, cloudflare, workers, d1, caching]
---

# YouTube embed-first viewer without an API key

How to ship a public, free site where visitors watch videos and Shorts in YouTube's own player, with no Google API key, no quota and no scraping. Also a straight answer on whether a script can map a channel's Videos/Shorts endpoints, and why that is the wrong foundation for a public site.

## Core concepts

There are three doors into YouTube, and only two of them are yours to use.

| Door | What it is | Needs a key? | Allowed? |
| --- | --- | --- | --- |
| **Official APIs** | `youtube.googleapis.com/youtube/v3/*`: channels, playlists, videos. Quota-metered, covered by the YouTube API Services Terms | API key (public data) or OAuth (a user's own data) | Yes, with policy obligations |
| **Sanctioned public endpoints** | The **embed player**, **oEmbed**, the per-channel **RSS feed** | No | Yes, with caveats (below) |
| **The web client's internals** | `/youtubei/v1/browse`, `ytInitialData` in channel HTML, continuation tokens | No | No: robots.txt and the YouTube Terms of Service both say so |

Definitions you need before designing:

- **Embed player**: `https://www.youtube-nocookie.com/embed/<videoId>`. An iframe running YouTube's own player. This is the *only* sanctioned way to play YouTube content on your site: playback, ads, monetisation, view counting, captions and regional rules all stay inside YouTube's control. Your server only ever handles an 11-character id.
- **oEmbed**: a documented, key-less lookup for a single video URL. `https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=<id>&format=json` returns `title`, `author_name`, `author_url`, `thumbnail_url` and the canonical `html` embed snippet. One URL in, one card's worth of metadata out.
- **Channel RSS feed**: `https://www.youtube.com/feeds/videos.xml?channel_id=UC...` (Atom + MediaRSS): the channel's **15 newest uploads**, with `yt:videoId`, `media:title`, `published`, `media:thumbnail`, `media:description`, `media:statistics` (view count). No duration, no live status, no posts, no pagination.
- **InnerTube**: the private JSON API the youtube.com web app itself calls. Reverse-engineered, undocumented, and the thing every "YouTube scraper" actually talks to.
- **Quota**: the API's fair-use meter: 10,000 units/day per Cloud project by default, about 1 unit per read call.
- **Thin client**: the architectural stance this guide recommends. Your site stores **ids and titles it was given or syndicated**, and YouTube does all playback. You never mirror a catalogue, never touch audiovisual bytes.

## How it works

### The insight that makes a free site possible

**Watching needs no API at all.** The embed player takes an id and nothing else. Every hard problem in this kind of app (authentication, quota, token storage, catalogue pagination) is about *discovery*, not playback. Split those two and the key-less site becomes obvious:

```
browser ──GET /──────────────► your Worker ──► D1/KV cache ──► shelves + cards
   │                              │
   │                              └─ miss ─► oEmbed (single video)  [key-less]
   │                                         feed/videos.xml (15 newest) [key-less]
   │
   └─ <iframe src="youtube-nocookie.com/embed/ID"> ──► YouTube's player
                                    (ads, view counts, captions, region rules)
```

(**Worker**, **D1** and **KV** are Cloudflare's serverless function, SQL database and key-value store; any equivalent trio works.)

Your server never proxies video, never stores video, and never mints a player. It is a **shelf service**: it holds a list of ids with titles and thumbnails, and hands the browser an iframe per id.

### What each key-less source actually gives you

| Source | Cost | Gives | Missing |
| --- | --- | --- | --- |
| Embed player | 0 | Playback of any public video or Short, in YouTube's own UI | Nothing you need, but you must not skin or bypass it |
| oEmbed (per URL) | 0 | Title, channel name + URL, thumbnail, canonical embed html | Duration, publish date, tags, playlist membership |
| Channel RSS | 0 | 15 newest uploads with ids, titles, dates, thumbs, view counts | Pagination, durations (so **no Shorts/Live split**), posts, unlisted |
| `channels.list` / `playlistItems.list` | 1 unit each | Full catalogue, durations, broadcast metadata | Needs an API key |
| InnerTube / HTML parse | 0, plus your IP reputation | Everything the website shows | Permission, stability, support |

### The honest ceiling without a key

- **15 items per channel**, newest first, no page 2. There is no key-less pagination.
- **No Shorts filter.** Shorts and videos arrive in the same feed with no duration field, so you cannot classify them server-side. You only know a URL *is* a Short because the user pasted a `/shorts/` link; the embed renders it vertically either way.
- **No Live, no Posts.** Live state is not in the feed; Posts are not exposed anywhere official (the feature request against the Data API is closed "Won't Fix").
- **No search.** `search.list` is the most expensive call and requires a key regardless.
- **Handle -> `UC...` resolution is the one real gap.** `forHandle` is an API-only filter. Key-less, you must ask for a `/channel/UC...` link (YouTube -> channel -> Share -> Copy channel ID) or keep your own handle-to-id table. The RSS feed only accepts `channel_id` or a legacy `user=` name; `?user=@handle` returns 404.

If your product needs "browse this channel's whole archive, filter Shorts", you need an API key. That is the trade, and it is worth stating on your own roadmap rather than pretending around it.

### Feeding a site from a feed: cache discipline

A public site must not hit `feeds/videos.xml` per visitor. Fetch on a schedule and serve from your own storage:

- **Cron refresh** every 15 to 60 minutes per curated channel; 15 entries per fetch is one small request.
- **Store the parsed entries**, not the XML: `channel_id`, `video_id`, `title`, `published_at`, `thumbnail_url`, `view_count`, `fetched_at`.
- **oEmbed results** cached the same way, keyed by `video_id`; titles and thumbnails barely change, so a long TTL is fine.
- **Stale-while-revalidate**: serve the last snapshot even if the refresh failed; a dead feed should degrade a band, not the page.

One honest wrinkle: YouTube's `robots.txt` lists `Disallow: /feeds/videos.xml`. The path is a public syndication endpoint intended for feed readers, but that line is a clear signal it is **not** meant to be harvested as a catalogue API. Treat it as "one subscription per channel, politely cached", not "crawl 500 channels hourly".

### If you later want real catalogues: the key + cache shape

Adding a key does not mean calling the API per page view. The sustainable design is the same shelf service with a keyed refresh:

- 10,000 units/day per project, reset midnight Pacific, about 1 unit per `channels.list`, `playlistItems.list`, `videos.list`.
- A channel refresh = 1 (`channels`) + 1 (`playlistItems`, 50 ids) + 1 (`videos`, 50 ids), about **3 units** for 50 uploads, including durations and live metadata.
- 20 channels x 48 refreshes/day x 3 units is about 2,880 units/day, leaving headroom, with unlimited visitors, because visitors read your cache and never your quota.
- Beyond that you are into the [compliance audit and quota extension form](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits), and approved quota is tied to the use case you described.

A middle path some sites use: **bring your own key**. The visitor pastes their own restricted key, it stays in their browser and is sent per request to your Worker. Your project's quota stays untouched, but every user must create a Cloud project first, which is a brutal onboarding toll for a "free resource".

## Can a script map a channel's Videos and Shorts endpoints?

**Technically yes. Legally and practically, no, and not for a public site.**

What such a script does, mechanically: fetch the channel page or POST to `/youtubei/v1/browse` with `browseId=UC...` and a `WEB` client context, read the tab params for Videos and Shorts, then walk `continuationCommand.token` values to page through results, splitting `videoRenderer` items from `reelItemRenderer` items. It is a known reverse-engineering exercise and people publish working versions of it constantly.

Why it is the wrong foundation:

1. **It is explicitly disallowed.** YouTube's `robots.txt` (checked 2026-12-03) lists `Disallow: /youtubei/`, `/watch_ajax`, `/results`, `/api/`, `/feeds/videos.xml`. The Terms of Service separately prohibit accessing the Service by automated means other than the public interface. There is no licence for the extracted data, and no support channel when it breaks.
2. **It breaks silently and often.** Client versions rotate, `ytInitialData` shapes change, shelf layouts are A/B tested, and bot checks (`po_token`, consent walls, region redirects) now appear on datacentre IPs first. A scraper is a permanent maintenance tax paid in outages.
3. **A public site multiplies the blast radius.** Requests come from your Workers' egress IPs, which are shared and easy to block. One bad night can take the whole product offline, and unlike an API key there is no appeal, no quota page, and nobody to email.
4. **It conflicts with an "official APIs only" house rule.** If a project's rulebook says official APIs only, no scraping, no third-party downloaders, a public viewer built on InnerTube needs that rule rewritten, a decision record to justify it, and an acceptance that the app can be killed by a policy change it does not control.

So the answer to "is it possible to write the script?" is: yes, in an afternoon. The answer to "should this be the architecture of a free public viewer?" is: no. The compliant equivalent of what that script gives you is *an API key plus a cache*, and it costs about 3 units per 50 videos.

## Worked example

### 1. Accept a pasted URL and prove it exists (no key)

```ts
const ID = /^[A-Za-z0-9_-]{11}$/;

export function videoIdFromInput(raw: string): string | null {
	const input = raw.trim();
	if (ID.test(input)) return input;
	let url: URL;
	try {
		url = new URL(input.includes('://') ? input : `https://${input}`);
	} catch {
		return null;
	}
	const host = url.hostname.replace(/^(www|m)\./, '');
	if (host === 'youtu.be') {
		const id = url.pathname.split('/').filter(Boolean)[0];
		return id && ID.test(id) ? id : null;
	}
	if (host !== 'youtube.com' && host !== 'youtube-nocookie.com') return null;
	const parts = url.pathname.split('/').filter(Boolean);
	if (parts[0] === 'watch') {
		const id = url.searchParams.get('v');
		return id && ID.test(id) ? id : null;
	}
	// /shorts/<id>, /embed/<id>, /live/<id>, /v/<id>
	if (['shorts', 'embed', 'live', 'v'].includes(parts[0] ?? '') && parts[1] && ID.test(parts[1])) {
		return parts[1];
	}
	return null;
}
```

Then confirm with oEmbed before rendering a card. It rejects private, deleted and region-blocked ids, which is exactly the set you do not want in a shelf:

```ts
const OEMBED = 'https://www.youtube.com/oembed';

export async function describeVideo(id: string) {
	const res = await fetch(`${OEMBED}?url=${encodeURIComponent(`https://www.youtube.com/watch?v=${id}`)}&format=json`);
	if (res.status === 404 || res.status === 401 || res.status === 403) return null; // gone / private / blocked
	if (!res.ok) throw new Error(`oEmbed ${res.status}`);
	const d = (await res.json()) as {
		title: string;
		author_name: string;
		author_url: string;
		thumbnail_url: string;
	};
	return { id, title: d.title, channel: d.author_name, channelUrl: d.author_url, thumbnail: d.thumbnail_url };
}
```

### 2. A channel strip from the feed, cached

```ts
const FEED = 'https://www.youtube.com/feeds/videos.xml';

export async function newestUploads(channelId: string) {
	if (!/^UC[A-Za-z0-9_-]{22}$/.test(channelId)) throw new Error('Need a /channel/UC... id');
	const xml = await (await fetch(`${FEED}?channel_id=${channelId}`)).text();
	// Parse yt:videoId, media:title, published, media:thumbnail url, media:statistics views.
	// 15 entries, newest first. Cache this snapshot and refresh on a cron.
	return parseEntries(xml);
}
```

### 3. The card and the player

```svelte
<!-- Shorts are the same embed, rendered tall; nothing else changes. -->
{#if video.id}
	<div class={video.isShort ? 'aspect-[9/16]' : 'aspect-video'}>
		<iframe
			src="https://www.youtube-nocookie.com/embed/{video.id}"
			title={video.title}
			allow="encrypted-media; picture-in-picture; fullscreen"
			referrerpolicy="strict-origin-when-cross-origin"
			loading="lazy"
		></iframe>
	</div>
{/if}
```

Lazy-load every iframe. Twenty embeds on one page will otherwise pull twenty player bundles and tank the metrics you were proud of.

### 4. Storage shape

```sql
-- Refreshable snapshots (feed / oEmbed), never audiovisual content.
CREATE TABLE channels (
	channel_id TEXT PRIMARY KEY,      -- UC...
	title      TEXT,
	fetched_at TEXT NOT NULL
);
CREATE TABLE videos (
	video_id     TEXT PRIMARY KEY,    -- 11 chars
	channel_id   TEXT REFERENCES channels(channel_id) ON DELETE CASCADE,
	title        TEXT NOT NULL,
	published_at TEXT,
	thumbnail    TEXT,
	views        INTEGER,
	source       TEXT NOT NULL CHECK (source IN ('feed', 'oembed')),
	fetched_at   TEXT NOT NULL        -- last refresh; stale rows are served, then dropped
);
CREATE TABLE shelves (               -- user-curated lists, anonymous token or account
	shelf_id TEXT PRIMARY KEY,
	owner    TEXT NOT NULL,           -- signed cookie value / user id
	name     TEXT NOT NULL,
	created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE shelf_items (
	shelf_id TEXT REFERENCES shelves(shelf_id) ON DELETE CASCADE,
	video_id TEXT NOT NULL,
	position INTEGER NOT NULL,
	PRIMARY KEY (shelf_id, video_id)
);
```

### 5. Product shape that fits the constraints

- **Home**: a wall of curated channel strips (15 newest each), built from a list you maintain, not from a crawl.
- **Watch room**: paste any video or Short URL, it becomes a card in *your* shelf, played in the embed.
- **Shorts rail**: a vertical, snap-scrolling column of 9:16 embeds; visually YouTube-like, entirely made of `shorts/<id>` links users added.
- **Channel view**: the 15 newest, with a "see the full archive on YouTube" link out.
- No accounts required: a signed anonymous cookie holds the shelf; add accounts only if you want cross-device shelves.

## Pitfalls

**Product limits you must design around**

- 15 entries per channel and no pagination: never promise "all videos" in copy.
- No durations, so no Shorts/Videos split from the feed; do not fake it with title heuristics (`#shorts`). It is wrong often enough to be embarrassing.
- Live status and Posts do not exist key-less. If a channel is mid-stream, the feed may not show it at all.
- Region-blocked and age-restricted videos: the embed shows "Video unavailable". Detect that (oEmbed 401/403) at add-time so shelves do not rot.

**Compliance and etiquette for a public site**

- Play only through the YouTube embed; never build a custom player, restyle the iframe, or cover the YouTube chrome.
- Attribute and link back to YouTube and the channel; state plainly that the site is unaffiliated.
- Do not cache or proxy audiovisual content, ever. Ids, titles and thumbnails only.
- Cache politely, refresh on a schedule, and identify your service in a `User-Agent` if you fetch feeds server-side.
- Publish a privacy policy and a content/DMCA contact. Privacy-enhanced embeds (`youtube-nocookie.com`) defer cookies until playback, but cookies still appear on play; say so.
- Rate-limit your own endpoints per IP; run Turnstile (Cloudflare's CAPTCHA alternative) on write endpoints if you let anonymous users create public shelves.

**Operational risk register**

| Risk | Likelihood | Mitigation |
| --- | --- | --- |
| Feed endpoint changed or withdrawn | Low to medium (Google retires endpoints) | Snapshot in D1; the site keeps working from cache; add a keyed refresh path behind a flag |
| oEmbed throttling | Low | Cache per `video_id`, one call per add |
| Videos going private/deleted | Certain, over time | Re-validate on a schedule; hide broken cards rather than show errors |
| Host blocks the egress pattern | Low (you make few, regular requests) | Single scheduled fetch, not per-visitor |
| Someone rehosts your shelf as a downloader | Medium | No AV storage means there is nothing to download; keep it that way |

**Cost**: Cloudflare Workers free tier (100k requests/day), D1 free tier (5 GB, 5M reads/day), KV for hot cache: nothing per month for a small site, plus a domain.

**Growing an existing local-only tool into this**

If you already have a local app that talks to the Data API with a key, the migration is a fork (or a second app in the same monorepo) on `adapter-cloudflare`, with D1 replacing the local SQLite behind the same database-module signatures, and the feed module promoted from fallback to primary source. The API-key path stays as an optional "full catalogue" mode for the day you decide 3 units per 50 videos is worth it. Do not loosen the local app's own identity or policy module in place.

## Quick reference

| Question | Answer |
| --- | --- |
| Can users watch videos and Shorts with no API key? | Yes: YouTube's own embed player, key-less, unlimited, ToS-clean |
| Can I list a channel's videos without a key? | The **15 newest** via the RSS feed; nothing deeper |
| Can I separate Shorts from videos without a key? | No: no durations in the feed. Only the user's pasted `/shorts/` URL tells you |
| Can I show Live or Posts? | No. Live is not in the feed; Posts exist in no official surface |
| Can a script map `youtubei`/channel-page endpoints instead? | Technically yes; it is robots-disallowed, ToS-prohibited, brittle, and a public site gets blocked fast. Not recommended |
| What if I need full catalogues? | A **Data API key plus a cache**: about 3 units per 50 videos, refreshed on a cron, visitors served from your DB |
| What does the site actually store? | Ids, titles, thumbnails, view counts, shelves; never audiovisual content |
| Free to run? | Yes: Workers/D1 free tiers and a domain |

**The one-sentence architecture:** a shelf service that stores ids and metadata, refreshes a handful of channels on a schedule, and plays everything through YouTube's embed, with an API key added later only if catalogue depth becomes the product.

## See also

- [Repo structures for multi-domain apps](../architecture/repo-structures-multi-domain-apps.md), for where a second app like this lives
