# binghatti-invest.com

Catalog of Binghatti projects (EN/RU/DE) by David Remizov. Vercel serves the repository root; `_gen/` holds the generator.

## How prices update
1. David uploads the daily Binghatti Excel to the Deal Finder repository (as before).
2. Deal Finder publishes https://binghatti.davidremizov.com/data/inventory.json.
3. `.github/workflows/update-inventory.yml` runs every 15 minutes, rebuilds the site with `_gen/gen.py --if-changed`
   when the inventory timestamp changed, commits, and Vercel publishes it. It also pings IndexNow.
Manual run: GitHub → Actions → "Update prices from Deal Finder" → Run workflow.

## Edit texts
Project descriptions: `_gen/projects.py`. Interface texts: `_gen/i18n.py`. Styles: `_gen/styles.css`.
Local build: `pip install pillow && python3 _gen/gen.py`.
