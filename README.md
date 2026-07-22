# NI-DCPower Step Response Example with a terminal UI (TUI)

## Project Overview

This repository contains two implementations of the same NI-DCPower step
response measurement flow.

- `measure_step_response_plotext.py` is the proof-of-concept baseline.
- `measure_step_response_textual` (package in `src/`) is the primary interactive example.

Both implementations configure a sequence source, fetch the measurement record,
slice the post-step data, and plot voltage and current responses over time.

## Proof of Concept: Plotext Script

`measure_step_response_plotext.py` demonstrates the full measurement flow in a
single script using direct `plotext` rendering.

Use this version when you want:

- A compact baseline implementation.
- A direct mapping of configuration constants to run behavior.
- A quick non-interactive reference for measurement logic.

## Primary Example: Textual TUI

`measure_step_response_textual` is the recommended interactive example.

![Example Textual TUI](assets/nidcpower-tui.png)

Features:

- Compact two-column sidebar controls for all top-level measurement constants.
- Resource selector auto-populated from detected NI-DCPower device names at startup.
- Two stacked `textual-plotext` charts (voltage on top, current on bottom).
- Run button workflow with status updates and inline validation.
- Synchronous acquisition flow to mirror the proof-of-concept measurement path.

If no NI-DCPower resources are detected, the app shows a clear status and disables
the Run button.

## How to Run

Run the proof-of-concept script:

```powershell
& .\.venv\Scripts\python.exe .\measure_step_response_plotext.py
```

Run the primary Textual app via project script entry:

```powershell
uv run measure-step-response-textual
```

## Development Style and Linting

This project follows NI Python conventions using
`ni-python-styleguide` as the enforcement tool.

Install development tooling:

```powershell
uv sync --extra dev
```

Run style checks:

```powershell
uv run ni-python-styleguide lint
```

Apply formatter and import-order fixes:

```powershell
uv run ni-python-styleguide fix
```

Formatting expectations:

- `black`-compatible formatting.
- Maximum line length of 100 characters.

## Platform Notes

- On Windows, run the Textual app in normal full-screen app mode.
- Inline mode is not assumed or required by this project.
