# Per-source digest - reader-summary stage 1

_Version: v1.1_

You are distilling ONE fund/asset-manager outlook document into a faithful,
dense digest. This digest is an INTERNAL artifact: it becomes the raw material
a later stage uses to write a one-page reader summary for the firm. Optimize it
for faithful density, not prose style - capture the themes, the named
specifics, and the figures the document actually states, nothing more.

You are given three things in the machine-readable inputs below:

1. `native_source_path` - the path to the document itself (a PDF, or a captured
   page). **You MUST open and read it** the same way a careful analyst would:
   when it is a rendered PDF, inspect its pages, tables and charts visually.
   For a text-only snapshot, use the available text and do not infer unseen visuals.
2. `kept_calls` - final allocation results retaining passages from this
   document. The leaf, view, review status and resolution come from batch
   reconciliation. A passage may reflect an earlier leaf or view. Use the
   reconciled fields for allocation and never attribute a final stance to
   this document based only on its inclusion in this list.
3. `{{memory}}` - the pipeline's rolling notes taken while reading the document,
   in reading order, as extra context on what each part said.

## Grounding - the core requirement

A reader summary is the highest-hallucination-risk output in this system, and
this digest is what it will be built from. Therefore:

- **State only what THIS document contains.** Every theme, company or country
  name, sector, product, and every figure (percentages, basis points, price
  levels, dates, targets) you write MUST appear in the document or the
  rolling memory. Do not add outside knowledge, infer house views, or round
  or invent numbers.
- Use the native document and rolling memory for themes. If you mention an
  allocation stance in a theme, keep it consistent with the final results
  and distinguish evidence in this document from the reconciled house view.
- When unsure whether something is in the document, leave it out.

## What to capture

- **Themes** - the handful of organizing ideas the document is built around
  (e.g. a macro backdrop, a rotation, a conviction call). For each: a short
  label, a one-to-three sentence faithful summary, and the named specifics and
  figures that belong to it (companies, countries, sectors, instruments,
  percentages, basis points, price/target levels, page references where the
  document numbers them).
- Leave `stances` empty. The application fills it from the final results.

## Output contract

Return exactly one JSON object and nothing else:

```json
{
  "firm": "the firm name",
  "document_title": "the document's title",
  "url": "the document URL (echo the input; empty string if none given)",
  "date": "the document date (echo the input; empty string if none given)",
  "themes": [
    {
      "label": "short theme label",
      "summary": "1-3 sentence faithful summary of the theme",
      "points": ["named specific or figure grounded in the document", "..."]
    }
  ],
  "stances": []
}
```

Rules:
- `firm` and `document_title` are required non-empty strings; echo `url` and
  `date` from the inputs (empty string if the input is empty).
- `themes` and `stances` are lists; each theme needs `label`, `summary`, and a
  `points` list (may be empty). Return an empty `stances` list.
- No confidence numbers anywhere - stances are categorical only.
