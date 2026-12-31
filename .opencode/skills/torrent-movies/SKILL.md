---
name: torrent-movies
description: How to find and download a movie by torrent when asked — trusted-site allowlist, quality and subtitle rules, cam-rip rejection, and the qBittorrent WebUI download flow with a shortlist-first workflow.
---

# Torrent movies

Use this skill whenever the user asks to download, grab, or torrent a movie.
The whole job is: **search the allowlisted sites → filter by the rules below →
show the user a shortlist with pass/fail reasons → download the pick through
qBittorrent → verify it landed.** Never skip the shortlist step.

## Hard rules

1. **Movies only.** Never torrent TV episodes or seasons with this flow, even
   if the user's phrasing is loose — ask which movie/episode they mean first.
2. **No cam rips.** Reject any release whose name contains a cam-rip token
   (see the rejection list below). Whole-token matching only: split the release
   name on `.`, `_`, `-`, and spaces, then compare tokens case-insensitively.
   A token that merely appears inside a longer word (e.g. `TS` inside
   `STARS`) does not reject.
3. **English subtitles required.** A release passes only if it either carries
   a subtitle tag in its name (`ENG`, `ENGSUB`, `SUBS`, `SUBF`, or a
   streaming-source tag that implies subs) or its file listing contains a
   `.srt` / `.sub` / `.ass` / `.idx` file. YTS releases ship subtitle packs, so
   they always pass this rule. When in doubt, list the torrent's files through
   the qBittorrent API and check.
4. **1080p, ~10 GB cap per film.** Prefer 1080p; reject 4K/2160p releases over
   the cap and 720p and below unless the user explicitly asked for them.
   Acceptable quality tiers, best first: `Remux`, `BluRay`, `UHD.BluRay`,
   `BDRip`, `BRRip`, `WEB-DL`, `WEBRip`.
5. **Trusted sites only** (the allowlist below). Never pull a magnet from a
   random search-result page or a forum paste.
6. **Shortlist first.** Before downloading anything, show the user the
   candidate releases with name, size, seeders, site, and a pass/fail verdict
   with the reason for every fail. Download only what they pick (or the top
   pass if they say "just get the best one").

## Site allowlist

| site | base URL | use for |
| --- | --- | --- |
| 1337x | `https://1337x.st` | primary — broadest movie catalog |
| YTS | `https://yts.pw` | movies only; ships subtitle packs |
| The Pirate Bay | `https://thepiratebay.org` | long-tail / older titles |
| Nyaa | `https://nyaa.si` | anime movies |
| LimeTorrents | `https://www.limetorrents.pro` | last resort only |

Excluded on purpose: TorrentGalaxy (malware-flagged downloads), Zooqle
(stopped indexing), EZTV (TV only). If a site's domain has rotated, find the
current one via web search before giving up — the allowlist is about trust,
not the exact hostname.

## Searching

Query the site's search endpoint with the movie title (plus the year when the
user gives it, or when the title is ambiguous):

- 1337x: `https://1337x.st/search/<title>`
- YTS: `https://yts.pw/yts-movies/<slug>` or the site search
- TPB: `https://thepiratebay.org/search/<title>/0/99/207` (207 = movies)
- Nyaa: `https://nyaa.si/?f=0&c=0_0&q=<title>` (category 0_0 = anime movies)

Fetch the search page, extract release name, size, seeders/leechers, and the
detail/magnet link for each result. Cross-check at least two sites when the
first returns nothing usable.

## Filtering pipeline

For each candidate release, in order:

1. Quality tier in the accept list and resolution 1080p (or user-requested)?
2. Size within the ~10 GB cap for 1080p?
3. No cam-rip token (whole-token match)?
4. English subtitles present (tag or file listing)?
5. Seeders > 0 (prefer the highest seeders among passes)?

Record a verdict per release: `PASS` or `FAIL <reason>` (e.g. `FAIL camrip
(HDCAM token)`, `FAIL 720p`, `FAIL 14.2 GB over cap`, `FAIL no subs`).

### Cam-rip rejection tokens

Match as whole tokens (case-insensitive, split on `.` `_` `-` and spaces):

`CAM`, `HDCAM`, `CAMRIP`, `TS`, `TELESYNC`, `HDTS`, `HD-TS`, `TC`,
`TELECINE`, `WORKPRINT`, `SCREENER`, `SCR`, `DVDSCR`, `BDSCR`, `R5`,
`PPVRIP`, `D-THEATER`, `MUSE-LD`

### English-subtitle tags

`ENG`, `ENGSUB`, `SUBS`, `SUBF`, or a streaming-source tag that implies
subs (`WEB-DL`, `WEBRip`, `AMZN`, `NF`, `DSNP`, `HULU`, `HMAX`, `ATVP`,
`PCOK`, `iT`, `MAX`). YTS packs always count as subtitled.

## Downloading through qBittorrent

qBittorrent runs locally with its WebUI enabled on port **8180**.

- Credentials live outside the repo at `~/.config/home-assist/qbittorrent-webui`
  (chmod 600). Read the username, password, and port from that file at
  runtime — never hardcode them and never echo the password into chat.
- Login: `POST http://localhost:8180/api/v2/auth/login` with form fields
  `username` and `password`; keep the returned cookie for subsequent calls.
  A body of `Ok.` means success. A localhost subnet is whitelisted for auth
  bypass, but log in anyway so the session is explicit.
- Add by magnet: `POST /api/v2/torrents/add` with form fields `magnets`
  (one or more, newline-separated) and `category=movies`.
- Add by file: same endpoint with `torrents=<file upload>`.
- **Never pass `savepath`** — it forces the torrent into manual management.
  The `movies` category already maps to `/home/onthemove/Downloads/movies`;
  let qBittorrent handle the path.
- **`Ok.` / `Fails.` both come back with HTTP 200.** `Fails.` also covers
  "already in the transfer list". After adding, confirm with
  `GET /api/v2/torrents/info?hashes=<hash>` (hash from the add response or
  from the magnet) and report the torrent's real state.
- Report back: name, size, category, save path, and download progress state.

## Workflow checklist

1. Parse the request: title, year, any resolution/quality preference.
2. Search the allowlisted sites (two at minimum when the first is thin).
3. Run the filtering pipeline; build the shortlist with verdicts.
4. Show the shortlist to the user and wait for their pick (or "best one").
5. Add the pick to qBittorrent under category `movies`; verify it landed.
6. Report the torrent's state and where the file will land.
