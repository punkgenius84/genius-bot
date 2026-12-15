# Genius Bot — Discord Operating Guide

Genius Bot is the bot account. Waynes World After Dark is the server where it operates.

## Recommended member workflow

1. **Structured learning:** use `/academy` as the single entry point. Browse a subject area, select a topic, then open its lesson, tutorial, or curated resources.
2. **Direct question:** use `/genius question:` for a natural-language answer from the knowledge base.
3. **Find a likely topic:** use `/genius-search query:` when you want ranked matches before opening a full answer.
4. **Bring it into a conversation:** mention `@Genius Bot`, or reply to one of the bot's messages with a follow-up. The bot still needs a confident topic match; a mention is not permission to invent an answer.

Learning and topic browsing are intentionally consolidated in `/academy`. Separate `/learn`, `/tutorial`, `/resources`, `/genius-categories`, `/genius-list`, and `/ask` commands are not part of the simplified command set.

## When the bot should speak without being asked

The bot should chime in only when all of these are true:

- The message appears to be a genuine question or help request.
- It is not clearly directed at another member.
- It is in a channel where passive answers are permitted.
- Retrieval finds a strong match in the knowledge base.
- Neither the member nor the channel is inside its passive cooldown.

It should stay quiet during greetings, jokes, ordinary opinions, fast-moving banter, rhetorical questions, unrelated discussions, and questions it cannot confidently answer. It should not repeatedly restate an answer after another member has already handled the question. The current code uses question detection, match thresholds, channel controls, and cooldowns as practical safeguards; it cannot perfectly understand every social nuance.

## Recommended server layout

- `#ask-the-bot` — allow passive replies; members can ask naturally.
- `#general` — use slash commands or direct mentions; keep passive replies disabled here initially.
- `#announcements`, `#moderator-chat`, `#trading-alerts`, and private channels — deny passive replies.

Use `AUTO_REPLY_CHANNEL_ALLOWLIST` for the `#ask-the-bot` channel ID. An allowlist is safer than allowing the bot to speak passively everywhere. Direct mentions and replies to the bot continue to work outside the allowlist.

## Operating modes

| `AUTO_REPLY_MODE` | Behavior |
|---|---|
| `off` | Slash commands only. |
| `mentions` | Only direct mentions and replies to bot messages. |
| `questions` | Selective passive questions only. |
| `hybrid` | Same direct + selective passive behavior; recommended starting mode. |

`AUTO_REPLY_ENABLED=false` is the master off switch for message-based replies and also avoids requesting Message Content Intent. Slash commands remain available.

## Recommended initial settings

```dotenv
AUTO_REPLY_ENABLED=true
AUTO_REPLY_MODE=hybrid
AUTO_REPLY_COOLDOWN=300
DIRECT_REPLY_COOLDOWN=10
PASSIVE_CHANNEL_COOLDOWN=90
AUTO_REPLY_CHANNEL_ALLOWLIST=YOUR_ASK_CHANNEL_ID
AUTO_REPLY_CHANNEL_DENYLIST=
PASSIVE_SEMANTIC_THRESHOLD=0.60
```

Replace `YOUR_ASK_CHANNEL_ID` with the actual numeric channel ID. Enable Discord Developer Portal **Message Content Intent** when message-based replies are enabled. Give the bot View Channel, Send Messages, Embed Links, and Read Message History only in channels where it should operate.

## Moderation and maintenance

- Use `/genius-reload` after updating `genius_data.json`; it requires Manage Server or the configured moderator role.
- Run `python check_resources.py` periodically to check source-link reachability. Treat blocked/rate-limited URLs as inconclusive and review resource content manually. The script does not certify a video's content.
- If the bot becomes too chatty, first remove channels from the allowlist or switch to `mentions` mode. Do not lower the passive threshold to make it speak more often without checking answer quality.
- If it is too quiet, inspect the topic coverage and search quality before relaxing thresholds. A missing knowledge entry should be fixed at the source rather than compensated for with weak matching.
- Review channel feedback after a small pilot. The bot should be useful, predictable, and easy to ignore when it has nothing valuable to add.


## Learning and resource quality

- `/academy` retrieves lessons, tutorials, and resources from the local knowledge base; it does not invent lessons or search the live web.
- The Academy Tutorial view exposes source links attached to the matched topic. A URL being present does not mean it has been checked for current content or reviewed as a tutorial.
- Add resources only after checking publisher identity, relevance, date/version, redirects, and content. For videos, watch enough of the video to verify that it actually teaches the described subject.
- Keep official documentation and primary sources ahead of influencer summaries for tax, legal, security, banking, and protocol topics.
- If a question has no confident topic match, the bot should say so. Capture the gap for moderator review rather than lowering the confidence threshold to force an answer.


## Knowledge-gap review (optional)

Genius Bot can keep a small local log of direct/passive questions it could not confidently match. This helps moderators identify missing topics instead of weakening answer thresholds. It is **disabled by default**. To enable it, add `QUESTION_GAP_LOGGING_ENABLED=true` to `.env` and restart. Inform server members before enabling because question text is retained locally. The log stores the question, timestamp, guild ID, and channel ID; it does not store the author's user ID. It retains at most 2,000 entries.

Moderators can use `/genius-gaps` to privately review the latest 1–25 entries. Review the context and remove personal or sensitive details before turning a question into knowledge-base content. The feature does not automatically publish questions or feed unreviewed user content into answers.

## Curated resources

- The Academy Resources button searches `curated_resources.json` and privately shows publisher, subject, link status, and content-review status.
- The Academy Tutorial view combines the local topic explanation with matching curated resources.
- The catalog intentionally distinguishes URL reachability from material review. All 65 current resources have dated content-review notes, but an inconclusive link check is not a confirmed dead link and a reviewed page is not a blanket endorsement. The link checker must never promote a resource to `reviewed` automatically.
- The first catalog entries are candidate learning hubs and tutorials. Treat vendor documentation as authoritative for its own product, not as independent comparative advice.
- Run `python check_resources.py` to check both topic source URLs and catalog URLs. Use `python check_resources.py --topic xrpl-amm` to narrow by a topic key/tag. Reports preserve resource IDs and review status.

## Academy subject guides

In `/academy`, select a subject area. The topic screen includes a **Subject Guide** button for the category. The guide is paginated; use **Previous part** and **Next part** to read it, then **Browse topics** to return to the category's individual lessons. Subject guides are stored in `academy_guides.json` and are validated at startup and during `/genius-reload`.

## Live check after an update (10 minutes)

The automated tests (`test_discord_flows.py`) use fake Discord objects. They prove the code sends the right things, but not that Discord displays them. After each update, run this once in your server.

**Images**
1. `/genius sim swap` → the card shows the SIM-swap diagram (an uploaded image). Press **Read the full guide**: page 1 shows the image. Press **Next part**: the image does not repeat and there is no broken-image box.
2. `/genius 72 hour kit` → same check, with a local image.
3. `/genius hardware wallet comparison` and `/genius water treatment` → these use **Wikimedia links**, not uploads. If they show no picture, Discord isn't following Wikimedia's redirect. Tell the maintainer, who will switch them to direct `upload.wikimedia.org` URLs.
4. `/academy` → pick a group → a topic → **Tutorial**. Page 1 shows the image; Next/Previous don't break it.
5. On a **long** answer (for example `/genius diy llc`), check that nothing is cut off and that only the first message carries an image.

**Security monitor** (use a test account that is *not* a moderator, or set `SECURITY_EXEMPT_MODERATORS=false` for the test)
1. Post `whats your passphrase`. The message disappears, the channel shows "A message was removed by Genius Bot", the author gets a DM about seed phrases, and #mod-alerts gets a **HIGH** alert.
2. Post `is it safe to sell my old wallet?`. The message **stays**, the bot replies with a safety note, the author gets a DM saying the message was left up, and the alert says "phrased as a question".
3. Post `never share your seed phrase`. Nothing happens.
4. Post 12 BIP39 words (for example `abandon ability able about above absent absorb abstract absurd abuse access accident`). The message is deleted, the author gets the "move your funds" DM, and the alert shows the text as withheld.
5. Check the console for one `[SECURITY]` line per test, and that none of them contain the words you posted.
6. From a test account that joined **more than 7 days ago**, post `claim your free XRP airdrop at xrp-claim-test.com`. The message disappears, the channel shows the airdrop safety note, the author gets a DM, and the alert says "not banned: member for N days". (A brand-new account posting the same thing gets banned, so only test that with a throwaway account you don't mind banning, then unban it under Server Settings > Bans.)
7. Post `beware of fake airdrop links`. Nothing happens.
