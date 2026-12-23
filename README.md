# Fieldnotes: Survival Library

A private, offline website for the survival reference archives in your Downloads folder. It includes searchable references, topic and format filters, bookmarks, and links to the locally stored originals. It does not use accounts, a CDN, analytics, or external assets.

The [public GitHub Pages edition](https://nichkt.github.io/survival-library/) is generated separately. It includes the catalog metadata, PDF subtitles and short headings, 15 official online references, and 22 verified redistributable PDFs. The public download button packages the website, search index, bundled PDFs, and offline copies or independent summaries of all 15 linked resources. Purchase links are not included.

Government pages are copied when redistribution is permitted; third-party images, logos, and scripts are omitted. Red Cross and Hesperian entries have independently written offline summaries, not copies of their copyrighted websites or books. Other external links may still require internet access. Copyrighted originals without verified redistribution rights are not uploaded to GitHub; their entries are labeled local-only.

## Open the library

- Double-click `index.html` to use it directly, without installing anything or starting a server.
- Alternatively, double-click `Start Survival Library.cmd` to open it at `http://127.0.0.1:8765/`. It uses Python 3 and selects another local port if that port is occupied. Press `Ctrl+C` in the window to stop it.
- To use it on another computer, copy the entire project folder, including `documents/`, `data.js`, and `search-index.js`. Keep it private; it contains your supplied originals and is not intended for public redistribution.
- For a public, shareable copy, use **Download offline site** on GitHub Pages. Extract `fieldnotes-offline.zip` and open `index.html`; no server or account is needed. The ZIP is also committed at `public/fieldnotes-offline.zip`.

## Android app

**Field notes: Offline survival guides** is a native Android wrapper around the public offline library. It bundles 22 redistributable PDFs, 15 linked resources with offline copies or summaries, and three supplemental official PDFs. It has no account, analytics, ads, or internet permission; external official links open in the device browser. The app includes a native PDF viewer, bookmarks, and a save-to-device action.

See [Android build and Play publishing instructions](android/README.md). The [privacy policy](https://nichkt.github.io/survival-library/privacy.html) is published on GitHub Pages.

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

To regenerate only the public edition from an existing local catalog, run `python build_public.py`. On a fresh GitHub checkout, `python build_public.py --package-only` regenerates the offline ZIP from committed public files without needing the private Downloads archives. The ZIP uses fixed metadata and stores files without a second compression pass so its bytes are reproducible across platforms. GitHub Pages deploys `public/` through `.github/workflows/pages.yml`.

To refresh the linked-page copies, install `python -m pip install -r tools/requirements.txt` and run `python tools/offline_resources.py`. For sites that block automated requests, use `--capture-dir` with browser captures named `fieldnotes-capture-ID.html`. The generated offline HTML and official PDFs are committed; GitHub Actions does not fetch external pages during deployment.
