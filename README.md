# Fieldnotes: Survival Library

A private, offline website for the survival reference archives in your Downloads folder. It includes searchable references, topic and format filters, bookmarks, and links to the locally stored originals. It does not use accounts, a CDN, analytics, or external assets.

The public GitHub Pages edition is generated separately. It includes the catalog metadata, PDF subtitles and short headings, 15 official online references, and four explicitly public-release U.S. government PDFs. Copyrighted originals are not uploaded to GitHub; their entries are labeled local-only in the public edition.

## Open the library

- Double-click `index.html` to use it directly, without installing anything or starting a server.
- Alternatively, double-click `Start Survival Library.cmd` to open it at `http://127.0.0.1:8765/`. It uses Python 3 and selects another local port if that port is occupied. Press `Ctrl+C` in the window to stop it.
- To use it on another computer, copy the entire project folder, including `documents/`, `data.js`, and `search-index.js`. Keep it private; it contains your supplied originals and is not intended for public redistribution.

## What is included

- Medical, Food and Water Part 2, Construction and Shelter, and selected field manuals are indexed.
- The duplicate `Medical(1).zip` is not imported twice.
- Medical chapter collections are grouped by series, with chapter sorting and section filters.
- PDF subtitles and short headings are extracted when available; the local catalog also indexes searchable words without reproducing PDF prose.
- Food and Water Part 1 was not found in Downloads. If it is added later under that exact name, it can be imported by rerunning the builder.
- The Smuggling, Caching and Scrounging archive is not indexed. Explicit trapping, combat-specific, and restricted documents are also omitted. The original archives are unchanged.
- Supplementary text, image, ZIP, and RAR files are included where available. Nested text and document files are exposed when possible; HTML bundles are offered as downloads rather than run inside the website.
- Search covers titles, sections, and words in readable PDFs and text files. It does not display PDF excerpts. Scanned or damaged PDFs can still be opened, but some contents may not be searchable.

Medical and construction material may be historical or require professional training. For emergencies, follow current local guidance and seek qualified help. This library is not medical advice.

## Rebuild and test

The generated website is already included; rebuilding is only necessary if you change the source archives.

```powershell
python -m pip install PyMuPDF
npm --prefix tools install
python build_library.py
npm test
```

The builder defaults to the current user's Downloads folder. To use another location: `python build_library.py --downloads "C:\path\to\downloads"`. The RAR reader is only needed to rebuild supplementary RAR archives; it is not needed to open the website.

To regenerate only the public edition from an existing local catalog, run `python build_public.py`. GitHub Pages deploys the generated `public/` folder through `.github/workflows/pages.yml`.
