# Faultline inspector design

Faultline is a read-only systems debugging utility. Take cues from Wireshark, Prometheus, pprof, and mitmproxy. Prioritize scanability, exact values, and explicit uncertainty.

| Theme | Canvas | Surface | Text | Border |
| --- | --- | --- | --- | --- |
| Light | `#F6F8FA` | `#FFFFFF` | `#1F2328` | `#D0D7DE` |
| Dark | `#0D1117` | `#161B22` | `#E6EDF3` | `#30363D` |

Follow system color preference. Use system sans-serif for labels and tabular system monospace for data, timestamps, tables, and JSON. Use 1px separators, a 4px spacing scale, and 0–2px corner radii. Aim for a 36–40px utility bar and 26–30px desktop rows. Keep native controls, native scrolling, and visible keyboard focus. Use accessible, theme-specific colors for status and selection.

Use a flat utility bar, a separate execution and verification status line, compact key-value fields, and aligned trace tables. Keep exact client offsets available and label their clock origin. Assertions show recorded IDs and outcomes. Preserve precision in the JSON viewer. Keep tables scrollable within the viewport and retain the current report on import errors.

Skip cards, badges, shadows, gradients, illustrations, decorative icons, motion, oversized numbers, and instructional filler. The interface only displays validated report evidence.

## CLI presentation

Use portable, color-free ASCII text. Align summary records and delivery columns with spaces. Keep field names stable and easy to filter. Report all durations and offsets as integer nanoseconds, with an `_ns` suffix in the field or column name.

Keep execution outcome, delivery status, and verification verdict distinct. Identify dispatch ranks and offsets as client observations. Use a dash for unavailable observations. Keep scenario URLs and sensitive inputs out of the preview and summary. Put report output on stdout and diagnostics on stderr. Use JSON for automation.

## Investigation states

Keep execution, verdict and completeness separate in the overview. Preserve plan position when sorting client intervals. Relative slot delays have no absolute axis. Display only the recorded endpoints of verification sampling. Never infer commit order or continuous correctness. Use 50-row trace and comparison pages and 100-row assertion pages. Keep unknown legacy fields visibly unavailable.

The loaded report is the base. A separate selection supplies the candidate. Comparison uses the CLI core and retains the open report on errors. Use actual text for statuses, clear keyboard focus, system colors for native controls and horizontally scrollable data regions on narrow screens. Section copying preserves the validator's integer tokens.
