# Yauhen Bichel: projects

The source of my portfolio page: one page that lists my public projects,
grouped by theme. Each card says what the project is, why it helps, and links
to its demo, measured results, code, docs and Hugging Face models or datasets
where they exist.

Site: https://yauhenbichel.github.io/

![Screenshot of the portfolio page](docs/screenshot.png)

## How it works

- `data/projects.yml` holds every project, theme and link. This is the only
  file you normally edit.
- `data/schema.json` describes what a valid entry looks like.
- `tools/build.py` checks the YAML and renders `templates/` into `index.html`
  (plain HTML, one stylesheet in `assets/style.css`, no JavaScript needed).
- `assets/filter.js` adds an optional tag filter; the page works without it.
- `.github/workflows/ci.yml` lints, tests, builds and checks every link.
- `.github/workflows/pages.yml` builds the site and deploys it to GitHub Pages.

## Build it locally

You need [uv](https://docs.astral.sh/uv/).

```bash
uv run tools/build.py          # writes index.html
uv run pytest                  # schema, every project rendered, no duplicates
uv run ruff check .            # lint
uv run tools/check_links.py    # every link must answer 200
```

Open `index.html` in a browser to see the result.

## Add a project

1. Add an entry under `projects:` in `data/projects.yml`:

   ```yaml
   - name: my-repo                 # the GitHub repository name
     theme: privacy                # one of the theme ids at the top of the file
     summary: >-                   # what it is, in words a non-engineer follows
       Spots private details in a message before it is sent anywhere.
     why: >-                       # why it is useful, one sentence
       Keeps health data on your own computer.
     facts:                        # optional: measured results from the README
       - "Catches 110 of 111 sensitive examples"
     tags: [privacy, llm]
     links:                        # only links that exist; kinds:
       - {kind: demo, url: "https://..."}     # demo, benchmarks, docs, model,
       - {kind: code, url: "https://github.com/YauhenBichel/my-repo"}  # dataset, package, code
   ```

2. Use only facts and links that appear in the project's own README. Write
   plainly: no hype words, explain jargon.
3. Run `uv run tools/build.py` and `uv run pytest`, then commit `index.html`
   together with the YAML.

To see what is missing, run `uv run tools/refresh.py`. It lists public
repositories (not forks, not archived) that are not on the page yet, and any
dead links. It only reports; it never rewrites descriptions.

## Search engines and AI assistants

The build adds what search engines and AI assistants read:

- in the page head: a description, a canonical link, Open Graph and Twitter
  tags with a preview image (`assets/og.jpg`), and schema.org JSON-LD that
  names the person and lists every project with its code link;
- in the deployed site: `llms.txt` (every project as plain Markdown, see
  [llmstxt.org](https://llmstxt.org)), `sitemap.xml` and `robots.txt`, which
  lets every crawler in, AI crawlers included.

The repository is named `YauhenBichel.github.io`, so the site is served at the
root of the domain, where crawlers look for `robots.txt` and `llms.txt`.

After each deploy, the Pages workflow runs `tools/indexnow.py`, which tells
Bing and the other [IndexNow](https://www.indexnow.org) search engines that the
page changed. Google does not use IndexNow: add the site and its sitemap in
Google Search Console once.

## Old demo

The original AngularJS demo ("Monkey tricks") was removed. It is still in the
git history before this change.

## Contributors

Thank you to everyone who has helped.

<!-- readme: contributors,bots/- -start -->
<p align="center">
  <a href="https://github.com/YauhenBichel" title="Yauhen Bichel" aria-label="Yauhen Bichel"><img src=".github/faces/YauhenBichel.svg" width="87" height="99" alt="Yauhen Bichel" /></a>
</p>
<!-- readme: contributors,bots/- -end -->

Filled from GitHub commits (bots omitted). Live demo: [readme-contributors](https://github.com/YauhenBichel/readme-contributors#live-demo).
