# DiscoPrincess — The Listening Collection

An independent hospitality music catalog in development, with a dark, champagne-gold visual identity and five curated collections. The initial website is a public project showcase, not a live commercial streaming or licensing service.

- Project goal: https://github.com/DiscoPrincess/catalog/issues/1
- Intended Pages preview: https://discoprincess.github.io/catalog/
- Website entry: `index.html`
- Structured public repertoire metadata: `catalog.json`

## Local development

No dependencies or build step. Run `python -m http.server 8000` in the repository root and visit http://localhost:8000. Google Fonts are optional; system fallbacks work offline. The supplied Treblo previews open on their original host.

## Catalog maintenance

Add a new track to `catalog.json` with a stable collection-prefixed identifier. Update the matching listening section in `index.html` until the catalog-driven player is implemented. Preserve null for unknown metadata; the initial two track titles, artists, durations and rights status have not been independently verified. Do not publish private rights documents or master recordings in this public repository.

Required before licensing: accurate title and artist, duration, BPM, master and composition rights, commercial-use terms, territory, production method, performer/producer obligations, applicable collective licensing, and ISRC when appropriate. Keep evidence privately. A public preview link is not a commercial licence.

## Deployment

GitHub Pages is suitable for the static development showcase. If branch publishing is configured, select main / (root) under Settings > Pages. If GitHub Actions is the selected source, use the Pages workflow. The site does not process payments, transmit inquiries, grant rights or collect customer data.

Before launching the commercial service, select hosting appropriate for business use, configure a verified contact and privacy notice, complete rights clearance, and implement production inquiry handling, agreements, playback and billing. Review GitHub Pages usage restrictions: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits.

## Visual and music assets

The editorial hospitality photographs are AI-generated illustrations of imagined venues. The original inline SVG and CSS illustrations serve as fallbacks when image assets are absent. The external recordings are linked, not copied. No licence to redistribute music or artwork is implied by access to this public code repository.

### Editorial image assets

The six optimized WebP images are committed in the repository root's `assets/` directory. The responsive layout uses these paths:

| Asset | Dimensions | Purpose |
| --- | --- | --- |
| `assets/hero-lounge.webp` | 1600 × 900 | Hero banner |
| `assets/grand-lounge.webp` | 1000 × 750 | Collection cover |
| `assets/after-hours.webp` | 1000 × 750 | Collection cover |
| `assets/coastal-sessions.webp` | 1000 × 750 | Collection cover |
| `assets/dinner-collection.webp` | 1000 × 750 | Collection cover |
| `assets/morning-ritual.webp` | 1000 × 750 | Collection cover |

The Pages workflow copies the assets directory automatically. SVG illustrations provide a fallback if a photo fails to load. These generated images do not depict actual clients.

## Grand Lounge audio previews

The public source song links are retained in `catalog.json`. `scripts/import_treblo.py` resolves only the two supplied public Treblo song pages in a browser, validates the original OGG audio, and writes the two files under `assets/audio/`. The Pages workflow does not repeatedly attempt an unavailable source on every site update. Run it manually to import missing recordings. Supply the actual public .ogg URLs using the two workflow inputs if the song pages cannot be resolved, or place the original OGG files under assets/audio/ with filenames GL-0001.ogg and GL-0002.ogg and push them. The workflow validates existing files and updates the catalog. It publishes only verified local audio via the native HTML audio player; if a source cannot be accessed unambiguously, the original Treblo link remains available. No commercial clearance is inferred from import. The source song pages must permit public playback/download. Import failure on a manually triggered run stops deployment and is reported as failure, rather than a successful publication of nonexistent audio. Only use direct links intended for public download; do not enter account tokens or private URLs.

## Editorial parallax scenes

Three new AI-generated hospitality scenes featuring people are committed under `assets/parallax/`: a jazz performance, a rooftop gathering and a fine-dining conversation. They appear in full-width interludes between existing sections, leaving the collection covers and original hero intact. The hero and three editorial interludes use continuous scroll depth with stable oversized photographic layers. Modern browsers use native CSS scroll-driven animations on the transform layer, avoiding JavaScript scroll work and per-frame image resizing. Other browsers use a requestAnimationFrame fallback with cached geometry, updated only on layout changes. Both paths use linear progress with no mid-scroll clamps or visibility-triggered compositing changes. Reduced-motion preferences are honored by default; the hero control provides an explicit, locally stored override. Browser tests check coverage, relative movement, fixed layer dimensions and small-step forward and reverse scrolling. These images illustrate hospitality settings and do not imply that actual venues or performers are clients.
