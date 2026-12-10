# Python Implementation Guide

Illustrative patterns for matplotlib and plotly. APIs and rendering behavior vary by version; verify against the installed version and test the exported medium (screen, PDF, PNG). Hex values are non-normative starter tokens; IBCS does not prescribe exact color codes. Keep them consistent within the organization.

## What the tool does natively

**matplotlib** supports:

- zero-based axes (`ax.set_ylim(bottom=0)`);
- bar/column widths (`width`), including per-bar widths;
- outline-only patches (`facecolor='none'`, `edgecolor=...`);
- hatch patterns (`hatch='///'`, `hatch='...'`, `hatch='xxx'`);
- per-bar colors, edge colors, and line widths;
- line charts, scattergrams, and bubble charts;
- waterfall-style bars via `bottom=`;
- tables via `ax.table` or a separate table library;
- small multiples via `plt.subplots(..., sharex=True, sharey=True)`;
- PDF/SVG/PNG export.

**plotly** supports:

- zero-based axes (`range=[0, max]` or `autorange` with `rangemode='tozero'`);
- bar widths and gap control;
- outlined bars via transparent fill plus marker line;
- pattern fills via `marker.pattern` (support and export behavior vary by version and renderer);
- waterfall traces (`go.Waterfall`);
- subplots and small multiples (`make_subplots`);
- interactive labels and hover text;
- HTML export and static image export (static export needs Kaleido or an equivalent renderer).

## IBCS mapping

| IBCS element | matplotlib | plotly |
|---|---|---|
| AC solid dark | `color='#4D4D4D'` | `marker_color='#4D4D4D'` |
| PY solid light | `color='#BFBFBF'` | `marker_color='#BFBFBF'` |
| PL/BU outlined | `facecolor='none', edgecolor='#4D4D4D', linewidth=1.2` | `marker=dict(color='rgba(0,0,0,0)', line=dict(color='#4D4D4D', width=1.2))` |
| FC outlined + hatched | `facecolor='white', edgecolor='#4D4D4D', hatch='///'` | `marker=dict(pattern=dict(shape='/', fgcolor='#4D4D4D', bgcolor='white'), line=dict(color='#4D4D4D', width=1.2))` |
| Absolute measure width | `width=0.66` of category | `width=0.66` (category units) |
| Relative measure width | `width=0.33` | `width=0.33` |
| Variance green/red/blue | explicit color list | explicit `marker_color` list |
| Zero baseline | `ax.set_ylim(bottom=0)` | `yaxis=dict(rangemode='tozero')` |
| Scale band | `ax.axhspan(0, band, color=..., alpha=...)` | `fig.add_hrect(...)` |
| Outlier marker | custom marker/annotation | custom marker symbol/annotation |
| Small multiples | `plt.subplots(..., sharey=True)` | `make_subplots(..., shared_yaxes=True)` |

**Rule of thumb:** encode every semantic distinction explicitly. Do not rely on a library default palette or on automatic axis limits.

## Limitations and workarounds

- **Hatch color (version-dependent):**
  - matplotlib 3.11+ supports per-patch `hatchcolor=` and `hatch_linewidth=` (for example `ax.bar(..., hatch='///', hatchcolor='#4D4D4D', hatch_linewidth=0.8)`), and `Patch.set_hatch_linewidth` for existing patches. Hatch and border colors can then differ on the same bar.
  - The `hatch.color` and `hatch.linewidth` rcParams only set the creation-time default for new patches; they do not restyle existing artists.
  - On older versions, hatch color follows `edgecolor` (and the `hatch.color` rcParam). If you need a different hatch and border color there, use `matplotlib.rc_context` or draw a second outline patch.
  - Test the export in the version you ship.
- **Hatch density:** controlled by repeating characters (`/`, `//`, `///`). Hatch line width is set per patch on 3.11+ (see above) and via the `hatch.linewidth` rcParam as a creation-time default on older versions.
- **Per-series widths:** matplotlib supports different widths per call/bar, but a single `bar` call with an array of widths can make legends and grouping awkward. Draw series separately and build the legend manually.
- **Plotly patterns:** `marker.pattern` support depends on plotly version and renderer; static image exporters may not render patterns. Always inspect the exported PDF/PNG, not only the browser preview.
- **Plotly waterfall:** the built-in waterfall is convenient but its automatic totals/connectors may not match IBCS exactly. You can build a manual waterfall with `go.Bar` and `base=` for full control.
- **Tables:** `ax.table` is functional but typographically limited. For publication-quality tables, generate HTML or use a dedicated table renderer.
- **Fonts:** a non-default font may not embed correctly in PDF. Verify embedding and fallback behavior.
- **Color management:** screen RGB and print CMYK can shift. Test the final output and keep contrast.

## Code or configuration

### matplotlib: three-tier sales page skeleton

```python
import matplotlib.pyplot as plt
import numpy as np

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ac = np.array([8.4, 9.7, 10.1, 11.0, 10.8, 11.9, 11.3, 10.6, 11.1, 10.9, 11.0, 11.6])
pl = np.array([8.1, 9.9, 10.5, 10.8, 11.3, 12.4, 11.5, 10.9, 11.6, 12.0, 12.4, 13.2])
# Illustrative monthly path: totals (AC 128.4, PL 134.6), H1/H2 and Q4 variances match Example 1.
x = np.arange(len(months))
abs_var = ac - pl
# NaN = N/A: skip the pin and label it N/A; do not plot a misleading 0%.
rel_var = np.full_like(ac, np.nan, dtype=float)
np.divide(ac - pl, pl, out=rel_var, where=pl > 0)
rel_var *= 100

# Impact color helper for UN 4.1: green = desirable, red = undesirable,
# blue = neutral or ambiguous. Color is semantic, not arithmetic (UN 4.1, p. 52).
# Blue is returned only when neutral=True is passed explicitly. Zero and NaN have
# no impact sign, so they fall back to the solid scenario gray #4D4D4D; that
# zero-color choice is a non-normative local rendering decision, not an IBCS rule.
DESIRABLE, UNDESIRABLE, NEUTRAL, NO_IMPACT = "#00B050", "#C00000", "#0070C0", "#4D4D4D"


def variance_color(value, higher_is_better=True, neutral=False):
    if neutral:
        return NEUTRAL
    if value is None or value == 0 or np.isnan(value):
        return NO_IMPACT
    is_positive = value > 0
    return DESIRABLE if is_positive == higher_is_better else UNDESIRABLE


w = 0.66


def nice_floor(value, step):
    return step * np.floor(value / step)


def nice_ceil(value, step):
    return step * np.ceil(value / step)


# Value-axis limits come from the data; the padding and rounding steps are
# illustrative. Both EUR m tiers include zero.
base_lo, base_hi = 0.0, nice_ceil(1.2 * max(ac.max(), pl.max()), 2)  # 0 to 16 here
abs_lo = nice_floor(min(abs_var.min(), 0) - 0.3, 1)                  # -2 here
abs_hi = nice_ceil(max(abs_var.max(), 0) + 0.3, 1)                   # +1 here
finite = rel_var[np.isfinite(rel_var)]
pin_lo = nice_floor(min(finite.min() if finite.size else 0, 0) - 2, 5)
pin_hi = nice_ceil(max(finite.max() if finite.size else 0, 0) + 2, 5)

# height_ratios set the plot-area (axes) heights, i.e. the value-axis extents;
# tick labels, tier labels, and spacing sit outside them. Base and ΔPL plot heights
# are proportional to their mEUR spans (16:3 here), so both tiers show the same
# mEUR per unit of height (CO 4.2, p. 149; UN 4.1, p. 51). The pin tier uses its
# own unit (%) and is sized independently.
BASE_HEIGHT, PIN_HEIGHT = 55, 20
base_span, abs_span = base_hi - base_lo, abs_hi - abs_lo
abs_height = BASE_HEIGHT * abs_span / base_span  # 55 * 3/16 = 10.3 here

fig, (ax_pins, ax_abs, ax_base) = plt.subplots(
    3, 1, figsize=(12, 7), sharex=True, sharey=False,
    # Top to bottom: pins, absolute variance, base.
    gridspec_kw={"height_ratios": [PIN_HEIGHT, abs_height, BASE_HEIGHT]},
    constrained_layout=True,
)

# Top tier: relative variance pins.
# Pin body = impact hue; pin head = minuend scenario fill (solid dark for AC).
pin_colors = [variance_color(v, higher_is_better=True) for v in rel_var]
ax_pins.bar(x, rel_var, width=0.10, color=pin_colors)
ax_pins.scatter(x, rel_var, marker="s", s=60, color="#4D4D4D", zorder=3)
ax_pins.axhline(0, color="#4D4D4D", linewidth=0.8)
ax_pins.set_ylim(pin_lo, pin_hi)  # percent: its own unit, not shared with EUR m
ax_pins.set_ylabel("ΔPL%")
ax_pins.tick_params(labelbottom=False)
for xi, v in zip(x, rel_var):
    if np.isnan(v):
        ax_pins.annotate("N/A", (xi, 0), ha="center", va="bottom", fontsize=7)
    else:
        # Signed label beside the pin head: above for >= 0, below for < 0.
        up = v >= 0
        ax_pins.annotate(f"{v:+.1f}%", (xi, v), xytext=(0, 6 if up else -6),
                         textcoords="offset points", ha="center",
                         va="bottom" if up else "top", fontsize=7)

# Middle tier: absolute variance, same width and scale as the base tier.
abs_colors = [variance_color(v, higher_is_better=True) for v in abs_var]
ax_abs.bar(x, abs_var, width=w, color=abs_colors)
ax_abs.axhline(0, color="#4D4D4D", linewidth=0.8)
ax_abs.set_ylim(abs_lo, abs_hi)  # EUR m: same mEUR per unit of plot height as the base
ax_abs.set_ylabel("ΔPL")
ax_abs.tick_params(labelbottom=False)
for xi, v in zip(x, abs_var):
    # Signed label at the bar end: above for >= 0, below for < 0.
    up = v >= 0
    ax_abs.annotate(f"{v:+.1f}", (xi, v), xytext=(0, 2 if up else -2),
                    textcoords="offset points", ha="center",
                    va="bottom" if up else "top", fontsize=7)

# Bottom tier: primary grouped columns, each 2/3 category width, reference behind.
pl_bars = ax_base.bar(x + 0.08, pl, width=w, facecolor="none", edgecolor="#4D4D4D",
                      linewidth=1.2, label="PL", zorder=2)
ac_bars = ax_base.bar(x - 0.08, ac, width=w, color="#4D4D4D", label="AC", zorder=3)
ax_base.set_ylim(base_lo, base_hi)
ax_base.set_ylabel("EUR m")
# Draw order keeps PL behind AC; legend order is AC then PL.
# Place the legend above the primary/base axes, not inside the plot area.
ax_base.legend(handles=[ac_bars, pl_bars], labels=["AC", "PL"],
               frameon=False, ncol=2, loc="lower left",
               bbox_to_anchor=(0.0, 1.01), borderaxespad=0.0)
ax_base.set_xticks(x, months)  # month labels only on the bottom base tier

for ax in (ax_pins, ax_abs, ax_base):
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=0)

# Integrity check: the two EUR m tiers show the same mEUR per unit of plot height.
fig.canvas.draw()
h_abs, h_base = ax_abs.get_position().height, ax_base.get_position().height
assert np.isclose(abs_span / h_abs, base_span / h_base, rtol=1e-3)

fig.savefig("sales-three-tier.pdf", bbox_inches="tight")
```

### matplotlib: outline and hatch

```python
ax.bar(x, plan, width=0.66, facecolor="none",
       edgecolor="#4D4D4D", linewidth=1.2, label="PL")
ax.bar(x, forecast, width=0.66, facecolor="white",
       edgecolor="#4D4D4D", linewidth=1.2, hatch="///", label="FC")
```

### matplotlib: waterfall bridge

```python
labels = ["PL", "Volume", "Price", "Mix", "AC"]
values = [134.6, -4.8, 1.1, -2.5, 128.4]
# A negative contribution starts at the prior total and runs down to the new total.
bottoms = [0, 134.6, 129.8, 130.9, 0]

# Every item carries an explicit business impact: +1 desirable, -1 undesirable,
# 0 = no impact (gray unless neutral=True is passed explicitly), None = not an
# impact item (reference or actual total).
impacts = [None, -1, +1, -1, None]
is_total = [False, False, False, False, True]

colors, edges = [], []
for impact, total in zip(impacts, is_total):
    if impact is None:
        colors.append("#4D4D4D" if total else "#FFFFFF")  # AC solid; PL outlined
        edges.append("#4D4D4D")
    else:
        color = variance_color(impact, higher_is_better=True)  # helper above
        colors.append(color)
        edges.append(color)

ax.bar(labels, values, bottom=bottoms, width=0.66,
       color=colors, edgecolor=edges, linewidth=1.2)
ax.axhline(0, color="#4D4D4D", linewidth=0.8)
```

### plotly: outlined and hatched bars

```python
import plotly.graph_objects as go

fig = go.Figure()
fig.add_bar(
    x=months, y=pl, name="PL",
    marker=dict(color="rgba(0,0,0,0)", line=dict(color="#4D4D4D", width=1.2))
)
fig.add_bar(
    x=months, y=forecast, name="FC",
    marker=dict(
        pattern=dict(shape="/", fgcolor="#4D4D4D", bgcolor="white"),
        line=dict(color="#4D4D4D", width=1.2)
    )
)
fig.update_layout(barmode="group", bargap=0.34)
fig.update_yaxes(rangemode="tozero", title="EUR m")
fig.show()
```

### plotly: built-in waterfall (verify IBCS fit)

**Warning:** Plotly’s `increasing`/`decreasing` colors follow the **arithmetic sign only**; they do not encode business impact. A negative cost contribution can be favorable, and a positive price contribution can be either. For cost measures or per-item business impact, build a manual waterfall with `go.Bar` and `base=` and derive each color from an explicit impact value. The built-in example below is valid only for higher-is-better data such as sales.

```python
import plotly.graph_objects as go

labels = ["PL", "Volume", "Price", "Mix", "AC"]
measure = ["absolute", "relative", "relative", "relative", "total"]
values = [134.6, -4.8, 1.1, -2.5, 128.4]
fig = go.Figure(go.Waterfall(
    x=labels, measure=measure, y=values,
    connector={"line": {"color": "#808080"}},
    increasing={"marker": {"color": "#00B050"}},
    decreasing={"marker": {"color": "#C00000"}},
    totals={"marker": {"color": "#4D4D4D"}},
))
fig.update_yaxes(rangemode="tozero", title="EUR m")
fig.show()
```

### Small multiples

```python
fig, axes = plt.subplots(2, 3, figsize=(14, 6), sharex=True, sharey=True)
for ax, region in zip(axes.flat, regions):
    ax.bar(x, ac[region], width=0.66, color="#4D4D4D")
    ax.bar(x, pl[region], width=0.66, facecolor="none", edgecolor="#4D4D4D")
    ax.set_ylim(0, vmax)
    ax.set_title(region, loc="left")
```

**Version note:** the snippets are illustrative. Check the installed matplotlib/plotly version, the renderer, and the export format. A snippet that works in a notebook may render differently in PDF or PNG.

## Accessibility

- Do not rely on green/red alone; keep signs, labels, and position as redundant cues.
- Test the grayscale version and a color-vision simulation.
- Keep text contrast high; avoid light gray labels on white.
- Use a minimum font size that remains legible in the final print size.
- Add alt text or a data table for non-visual access.
- Avoid animation and interaction-only information for static reports.

## Verification checklist

- [ ] Every value axis starts at zero unless the indexed-data exception applies.
- [ ] Absolute bars/columns use 2/3 category width; relative bars/pins use 1/3 or thinner.
- [ ] AC, PY, PL/BU, and FC are visually distinct (solid dark, solid light, outlined, outlined + hatched).
- [ ] Variance signs, labels, and colors match UN 4.1.
- [ ] Negative denominators show `N/A`, not a computed percentage.
- [ ] Small multiples share type and scale.
- [ ] The page survives grayscale and color-vision checks.
- [ ] The exported PDF/PNG matches the on-screen version.
- [ ] Labels and legends do not overlap or clip.
