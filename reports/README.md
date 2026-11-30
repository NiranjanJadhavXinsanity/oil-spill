# reports/ — Investigation report generation

Generates evidence-based investigation reports for a spill.

| Path | Purpose |
|------|---------|
| `generator/generate_report.py` | `build_report(spill, candidates)` → JSON report; `render_html(report)` → printable HTML |
| `templates/report_template.html` | HTML template filled by the generator |

## Report contents

* Incident ID, location, area, detection confidence, estimated time window
* Number of vessels analysed
* Candidate vessels with all four evidence scores
* A conclusion that always uses the wording:

> "Candidate vessel(s) for further investigation"

and explicitly states that the analysis is evidence-based correlation that
**does not establish legal responsibility**.

## Usage

```python
from reports.generator import generate_report

report = generate_report.build_report(spill, candidates)
html   = generate_report.render_html(report)
```

The backend exposes this via `POST /api/reports/generate` and
`GET /api/reports`.