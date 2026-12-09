# Instructional image support

Topic records may include an optional `images` array. Existing topics without this field remain fully compatible.

Each record must contain:

```json
{
  "url": "https://your-approved-host.example/path/image.jpg",
  "alt": "A clear description for users who cannot see the image",
  "caption": "What the image demonstrates",
  "source": "https://original-publisher.example/page",
  "credit": "Photographer or creator name",
  "license": "License name or public-domain status"
}
```

## Runtime behavior

- The first curated image is displayed in the Discord lesson embed.
- Caption, alt text, creator credit, license, and attribution/source link are displayed with it.
- Images are optional; a failed image must never prevent the text lesson from loading.
- Up to eight image records may be stored per topic for future gallery/pagination support.
- Use HTTPS URLs, stable hosting, appropriate reuse permissions, and accurate attribution.
- Do not store private keys, seed phrases, personal information, or security-sensitive screenshots in images.
- Prefer original instructional photos, licensed images, or diagrams. Do not hotlink random search-engine thumbnails.

## Adding an image

1. Obtain or create an image with appropriate reuse rights.
2. Host it at a stable HTTPS URL accessible to Discord.
3. Add the four required metadata fields to the relevant topic in `genius_data.json`.
4. Run `pytest -q` and `python preflight.py`.
5. Use `/genius-reload` in Discord (moderator only), or restart the bot.

The schema is intentionally optional and backward-compatible. No image is marked approved merely because its URL is reachable.

## Initial curated image rollout

The initial rollout attaches seven image records across five lessons: the Pizza Reference Guide (three process photos), Ham Radio Getting Started, Ham Radio Antennas and Power, Outdoor Water Treatment, and Hardware Wallet Comparison. Each record includes descriptive alt text, a caption, a Wikimedia Commons file-page source, and creator/license metadata where confirmed. The Discord embed displays the first image for each lesson; additional pizza images remain available in the topic metadata for future gallery support.

The image URLs use Wikimedia Commons' `Special:FilePath` redirect. The Commons file pages and stated licenses were reviewed during curation; this build environment could not perform an external HTTP fetch of the final redirect URLs, so live image rendering should be confirmed after the bot is updated.


## Visual rollout phase 2

Four additional topics now include curated image metadata: 72-hour emergency kits, outdoor first aid, dehydrating/jerky, and pressure canning. Captions explicitly state when a photo is illustrative rather than a validated safety procedure. See `INSTRUCTIONAL_IMAGE_ATTRIBUTION.md` for creator, source, and license details.

## Local generated assets

A topic may use a project-local image by setting `images[0].attachment` to a path relative to the project root, with `alt`, `caption`, `credit`, and `license` metadata. The bot uploads that file with the Discord embed using an `attachment://` image URL. Keep the file inside the project directory; path traversal outside the project is rejected.

The Pizza Reference Guide uses exactly one bundled original image at `assets/images/pizza-reference-guide.png`. The same file is attached in Academy Learn, Academy Tutorial, and exact-topic `/genius` responses. Do not add unrelated cooking imagery to this topic.


## Phase 13 generated illustration

`assets/images/emergency-kit-field-guide.png` is an original generated flat-lay illustration attached to the `72-hour-emergency-kit` topic. It is a visual inventory aid, not a technical specification or proof that every household needs the pictured items. The topic text remains the authority for quantities, medical planning, and safety boundaries.
