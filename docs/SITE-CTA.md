# Landing-page call to action (religion channels)

Owner decision, 2026-12-07: the three religion channels send viewers to the landing page of
`storyandprayer.com` (free 7-day journal, the 40-day book, the monthly membership). It covers
**Whispers From Heaven**, **the word of reflection** and **Story & Prayer**, every long video and
every Short, already published, still scheduled and every future one. It overrides the older "no
call to action in the description" rule of Whispers; the metadata prompts stay unchanged because
code adds the block, not the model. The product and its site are in the private repository
`AlexandreZanata/storyandprayer`.

## What a video carries

| Where | Long video | Short |
| --- | --- | --- |
| Description | A two-line block **first**: what the free journal is, and the link | One line **before the hashtags**: the free journal and the link |
| Pinned comment | One of four short, reverent variants plus the link | One of three variants plus the link and a line saying YouTube does not open links inside Shorts |

- The link is `https://storyandprayer.com/start/?src=<code>`. `/start/` is the landing page built
  for video descriptions (free journal, then the book, then the membership). The code is
  `yt-reflection`, `yt-whispers` or `yt-sap` (Story & Prayer; its registry slug
  `story-and-prayer` is historical), then `-long` or `-short`, and `-pin` on the comment. The
  site keeps it for the visit and the checkout stores it with the order
  (`<button>.<code>`, 40 characters at most, which `tests/test_site_cta.py` guards).
- The wording is plain English, no urgency, no promise of an outcome and never a claim that a
  person reads or prays over comments. It lives in `tools/ytbot/site_cta.py`.
- Story & Prayer episodes are packaged by `scripts/story_and_prayer/package.py` with their own
  story-page link in the description and their own pinned comment. The call to action never
  duplicates them: a description that already names the site is left alone, and a packaged
  `pinned-comment.txt` is the comment that gets pinned. The one earlier private pricing video
  `STP5N04RJI8` is excluded and stays untouched.

## Are the links clickable in Shorts?

No. YouTube's own help page says URLs in Shorts descriptions and Shorts comments are not
clickable, to reduce spam, and the 2026 sources found announce no change
([Sharing links with your audiences](https://support.google.com/youtube/answer/13748639)). What
does work:

1. **The related video.** Every Short already links to one published long video of its channel
   (`faith_shorts.link_related_video`), and that long video's description and pinned comment are
   clickable. This is the clickable path, and why Shorts keep their plain-text link as a fallback
   people can copy.
2. **Channel profile links** (Studio, Customization, Profile, Links) are clickable and appear under
   the banner and on the About page. They are a channel setting, so they are changed only on the
   owner's request: not done as part of this rule.

## Running it

```bash
python3 -m tools.ytbot site-cta --channel reflection all --dry-run   # counts only
python3 -m tools.ytbot site-cta --channel reflection descriptions    # stamp every description
python3 -m tools.ytbot site-cta --channel reflection pins            # post and pin on public videos
python3 -m tools.ytbot site-cta --channel whispers-from-heaven all --limit 20
```

- It is resumable and idempotent. The journal is `.local/ytbot/site-cta/<slug>.json`
  (per video: `description` done/present/failed, `comment` started/posted/pinned/unconfirmed).
  A video whose description already names the site is skipped.
- **Descriptions** are edited in Studio on every public or scheduled video, the live text is kept
  whole, and the page is reloaded to prove it persisted.
- **Comments** are posted from the watch page as the channel (the signed-in channel name is
  checked first), then pinned from the comment menu. They are paced 200 to 380 seconds apart and
  a run stops after five failures in a row. A comment whose submit was not confirmed is marked
  `unconfirmed` and is only looked for on the page, never posted again.
- The comment menu follows the browser profile's interface language, so the Pin item is matched by
  `site_cta.PIN_ITEM`: "Pin" in English and "Fixar no topo" in the Portuguese `youtube-2` profile
  (Whispers From Heaven). On 2026-12-08 the English-only match left 174 Whispers comments posted but
  never pinned ("the Pin item was not in the menu"); `site-cta --channel whispers-from-heaven pins`
  finds those comments and pins them without posting again. A new language needs one more label there.
- A comment needs a published video. Scheduled videos get their description now and their comment
  the first time any later visit finds them public.
- An expired session follows the [session contract](SESSION-CONTRACT.md) and stops that channel.

## Pin sweep

Owner decision, 2026-12-10: pinning is a standing task of every channel visit, not only of a manual
`site-cta pins` run. `site_cta.pin_sweep(context)` collects the catalog, finds public videos whose journal
state is not `pinned` and pins up to `SWEEP_LIMIT` (3) of them, at the usual comment gap. It runs for the
three religion channels only (it returns at once for any other) and is called from:

| Action | Where |
| --- | --- |
| `batch`, `run` | before topics are chosen (`batch.py`) |
| `faith-shorts` | when Studio is opened (`faith_shorts._open_studio`) |
| long-video worker (`distribute`, service jobs) | after the channel identity check (`production_longs.advance`) |
| `comments`, `distribute`, `distribute-shorts` | after each channel's inbox (`comments.answer_all`) |
| `community` (one channel or all) | after the daily post (`community.publish_all`, `command_community`) |

A dry run never pins. A failed sweep is logged as `pin sweep warning` and the action goes on; an expired
session is not swallowed by it and follows the [session contract](SESSION-CONTRACT.md). A backlog larger
than three (for example after a menu label changed) is cleared with `site-cta --channel <slug> pins`.

## Replies to comments

The comment-answer bot (`tools/ytbot/comments.py`, [Community](COMMUNITY.md#comment-answers)) thanks
every commenter on these three channels (owner request 2026-12-07) and, politely and in plain words,
says there is a free 7-day journal of Bible stories and prayers on the website, with the link last
(a full stop behind a URL can end up inside the link):

> Thank you so much, @name. 🙏 Your kind words mean a lot. If it would help, there is a free 7-day
> journal of Bible stories and prayers on our website, no pressure at all: https://storyandprayer.com/start/?src=yt-whispers-reply

- The code is `yt-reflection-reply`, `yt-whispers-reply` or `yt-sap-reply`, so the site and the
  checkout can tell the replies from the descriptions and pinned comments.
- **English replies only**: the site is English, so a Portuguese comment is thanked in Portuguese and
  gets no link. **Never on criticism**: a critical comment gets the respectful answer, no link.
- **Limits so it never reads as spam:** one reply with the link per commenter per 30 days and at most
  12 such replies per channel in any 24 hours (`LINK_REPEAT_DAYS`, `LINKED_PER_DAY`). Everything else
  is still thanked, with the channel's one-line voice instead of the link.
- Never a claim that anyone reads or prays over comments, no urgency and no promise of an outcome.
  Links are not clickable in Shorts comments (YouTube policy); the reply still names the address.
- The comment journal records `author` and `linked` for each reply, which is what the limits read.

## Future videos

- `site_cta.stamp_meta` runs in `youtube.open_upload` and `video_details.apply_details`, so every
  new upload of these channels is stamped exactly once.
- `batch` and `faith-shorts` call `site_cta.pin_published` before producing, which pins the call to
  action on up to three videos that went public since the last visit. The standalone command above
  does the same for any backlog.
- Nothing changes for any other channel: `stamp_meta` returns their metadata untouched.
