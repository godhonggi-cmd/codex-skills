# Higgsfield Browser Automation

Use this reference after the user has a Higgsfield session open or asks Codex to run generation in Higgsfield.

## Browser Rules

- Use the Browser skill and its required setup before controlling the in-app browser.
- Do not collect or type passwords, OTPs, recovery codes, payment data, or cookies.
- If the page shows `Login`, ask the user to log in directly.
- If a captcha, 2FA, payment, upgrade, or credit purchase confirmation appears, stop and ask the user to handle or confirm it.
- Use a desktop viewport such as `1440x900` if the generator panel is hidden by the responsive mobile layout; reset the viewport before finishing.

## Model And Setting Policy

For quality-first storyboard stills, prefer:

```text
Model: GPT Image 2
Quality: High
Resolution: 4K when requested, otherwise 2K or the user's requested size
Aspect ratio: storyboard aspect ratio, usually 16:9
Quantity: 2 variants per cut
```

Use `Higgsfield Soul Cinema` for cinematic fashion looks when the user prioritizes style over crisp 4K/text handling. Use `Nano Banana Pro` or `Nano Banana 2` for faster or Unlimited exploration.

## Generation Procedure

1. Confirm the visible model and settings from the DOM or screenshot.
2. Fill the prompt textbox with one complete prompt for the cut.
3. Set quantity to the requested number of variants.
4. Click Generate only when the visible cost matches the approved run scope.
5. Queue cuts sequentially if the site allows parallel generation.
6. Wait until `Processing` and `Generating` are gone.
7. Extract generated image URLs and map them to cut IDs.

When using quantity `2/4`, one Generate click usually creates two variants for that cut. The two variants share the same timestamp in their `hf_YYYYMMDD_HHMMSS_...png` filenames. If multiple cuts are queued in order, sort timestamp groups ascending and map them to `cut_001`, `cut_002`, and so on.

## URL Extraction Pattern

Use this pattern in the browser session after all generations are visible:

```js
var domImages = await tab.playwright.evaluate(() => {
  return Array.from(document.querySelectorAll("img"))
    .map((img) => {
      const r = img.getBoundingClientRect();
      return {
        alt: img.getAttribute("alt"),
        src: img.getAttribute("src"),
        x: Math.round(r.x),
        y: Math.round(r.y),
        w: Math.round(r.width),
        h: Math.round(r.height)
      };
    })
    .filter((i) => i.alt === "image generation" && i.src && i.src.includes("hf_"));
}, undefined, { timeoutMs: 10000 });
```

For each `src`, parse the wrapped original URL:

```js
function originalUrl(src) {
  try {
    const u = new URL(src);
    return u.searchParams.get("url") || src;
  } catch {
    return src;
  }
}
function tsFromUrl(url) {
  const m = url.match(/hf_(\d{8})_(\d{6})_/);
  return m ? `${m[1]}_${m[2]}` : "";
}
```

Create `<batch-root>/download_manifest.json` as an array:

```json
[
  {
    "cutId": "cut_001",
    "variant": "A",
    "filename": "cut_001_A.png",
    "dest": "C:/.../cuts/cut_001/variants/cut_001_A.png",
    "url": "https://.../hf_YYYYMMDD_HHMMSS_uuid.png",
    "proxySrc": "https://images.higgs.ai/?..."
  }
]
```

Then run `scripts/finalize_higgsfield_batch.ps1`.

## Recovery Notes

- If visible cards are out of order because the user scrolled or the grid reflowed, prefer timestamp grouping over screen position.
- If old history images are mixed in, filter by the current run date/time or by the current user's latest `hf_` timestamps.
- If direct browser fetch fails but the URL is visible, use shell download through the finalization script; request network approval if sandboxing blocks it.
- If any generated cut is unusable, keep variants and mark `needs_regen` in `selection_log.csv` rather than deleting files.

