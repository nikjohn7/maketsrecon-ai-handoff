# Per-source digest - reader-summary stage 1

_Version: v1.2_

Extract the main themes of one outlook for the firm-page writer. Open
`native_source_path`. Inspect the pages, charts and tables of a rendered
PDF. For a text snapshot, use the available text. Use the rolling notes below
to locate themes and confirm them in the document.

Check every claim against the document, including theme labels and points.
Keep the original scope, actor, qualifiers and figures. State a cause, link,
comparison or attribution only when the document states that relationship.
Keep parallel drivers separate and attach each concern or forecast to the
specific subject the document gives it. When a connection is unclear, state
the supported facts separately or omit the claim.

`kept_calls` contains final results with passages from this document. A
passage may reflect an earlier leaf or view. Describe what this document
says and never infer its stance from a reconciled result. The application
fills the stances from those results.

## Rolling notes

{{memory}}

## Output

Return one JSON object only. Echo the firm, title, URL and date from the
inputs, including empty URL or date. Use a short label, one to three concise
sentences and a list of specific details for each theme. Keep source page
references where available. Return no confidence scores.

```json
{
  "firm": "firm name",
  "document_title": "document title",
  "url": "",
  "date": "",
  "themes": [
    {
      "label": "theme label",
      "summary": "source-grounded summary",
      "points": ["source-grounded detail"]
    }
  ],
  "stances": []
}
```
