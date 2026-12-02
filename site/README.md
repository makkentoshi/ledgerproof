# LedgerProof landing page

Static one-page site (`public/index.html` + `public/styles.css` + `public/img/`), deployed as a
Cloudflare Worker with static assets (`wrangler.jsonc`, no Worker script).

## Preview locally

```bash
cd Everyday/ledgerproof/site
npx wrangler dev          # http://localhost:8787
```

## Deploy (needs the owner's Cloudflare account)

```bash
cd Everyday/ledgerproof/site
npx wrangler login        # opens the browser once
npx wrangler deploy       # prints https://ledgerproof.<your-subdomain>.workers.dev
```

## Before deploying

- "Watch the demo" in the hero currently scrolls to `#product`. Replace its `href` in
  `public/index.html` with the demo video URL once it is published.
- Screenshots in `public/img/` are WebP copies (1800 px wide) of `../assets/screens/ui_*.png`.
