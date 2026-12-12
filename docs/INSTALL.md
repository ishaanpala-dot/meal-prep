# Install the GitHub-only free price refresh

This is an **overlay package** for `ishaanpala-dot/meal-prep`. It contains the GitHub Actions workflow, scraper, item-search configuration, status writer and an app integration patch. It does not include your full `index.html` or recipe content.

## 1. Copy files into your repository

Unzip this package. Copy its `.github/`, `scripts/`, `refresh-status.json`, and `app-price-widget-snippet.html` into the root of your existing meal-prep repo.

## 2. Add the app widget

Open `index.html` and add the HTML from `app-price-widget-snippet.html` immediately after `<div id="banner" class="banner"></div>` in the Shopping section.

Then add the JavaScript integration from the same snippet near the end of the main app script, immediately before the existing `render();` call. The snippet has separate HTML and JavaScript sections and keeps your current `P`, `ITEMS`, and `render()` design.

## 3. Enable Actions

In GitHub: repo → Settings → Actions → General → allow actions and workflow permissions. Choose **Read and write permissions** so the workflow can commit `prices.json` and `refresh-status.json`.

Go to Actions → Refresh grocery prices → Run workflow for a first manual test.

## 4. Schedule

The workflow runs daily at 20:15 UTC (07:15 Sydney standard time; 08:15 daylight time). GitHub scheduled workflows run on the default branch and can be delayed during busy periods. If a public repository has no activity for 60 days, GitHub can disable its scheduled workflows; re-enable it or trigger a commit.

## Safe failure behaviour

- `prices.json` is only rewritten after both retailers return a meaningful number of confident matches.
- If the run fails, existing price values remain untouched.
- The workflow commits a warning in `refresh-status.json`.
- The app widget should show the warning and the last successful refresh timestamp.
- Matching by retailer search text is heuristic. Review `scripts/products.json` and the returned product descriptions before trusting the first live run.

## Free / no other platform

This uses GitHub Actions and public retailer storefront endpoints only. Standard GitHub-hosted runners are free for public repositories. No API keys, AI, paid scraper services, or separate hosting are configured. Retailer anti-bot controls and endpoint changes can still make refreshes fail.
