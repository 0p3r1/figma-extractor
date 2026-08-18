<h1 align="center">figma-extractor</h1>

<p align="center">
  <strong>Extract a whole Figma design — specs, style tokens and screen renders — through the free REST API.</strong><br>
  No Dev Mode license. No dependencies. One file.
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green?style=flat-square"></a>
  <img alt="Dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen?style=flat-square">
  <img alt="Figma REST API" src="https://img.shields.io/badge/Figma-REST%20API-F24E1E?style=flat-square&logo=figma&logoColor=white">
  <a href="#contributing"><img alt="PRs welcome" src="https://img.shields.io/badge/PRs-welcome-blueviolet?style=flat-square"></a>
</p>

---

## Why

Figma's **Dev Mode** — the panel that hands developers measurements, colors and code
snippets — requires a paid plan **and** a Full or Dev seat. It is not available on the
free Starter plan.

Its code generation is also **per selected layer**: select a button, you get that
button's snippet; select the label under it, you get that one. Rebuilding a whole screen
means walking the tree selection by selection, and the panel never hands you the file as
a single structured whole. The same seat gates Figma's official Dev Mode MCP server, the
supported route for feeding designs to a coding agent.

The **REST API is available on every plan**, Starter included, and returns the raw data
behind that panel — every node's bounding box, fills, strokes and text style — for the
**entire file in one request**, plus server-side PNG/SVG rendering of any frame.

`figma-extractor` turns that into a folder you can build from: a JSON tree of the design,
frequency-sorted style tokens, and a render of every screen. Because it dumps the whole
tree at once instead of one selection at a time, the result is also usable as-is as
context for a coding agent implementing the design. It was written to ship a designer's
Figma file as an Android app without buying a Dev Mode seat.

|                           | Dev Mode                     | figma-extractor                      |
| ------------------------- | ---------------------------- | ------------------------------------ |
| Cost                      | Paid plan + Full or Dev seat | Free, any plan (Starter included)    |
| Scope of one operation    | The selected layer           | The whole file                       |
| Output                    | Snippets in a panel          | JSON tree + tokens + renders on disk |
| Figma Variables           | Yes                          | No — values only, never names/modes  |
| Code Connect, annotations | Yes                          | No                                   |

## Features

- **Zero dependencies** — Python standard library only, single file, drop it anywhere.
- **Full design tree** (`file.json`) — exact px specs, colors and typography for every node.
- **Style tokens** (`tokens.json`) — colors and text styles deduplicated and sorted by
  usage, so the real palette and type scale surface on top.
- **Screen renders** — server-side PNG or SVG export of every frame, up to 4×.
- **Source images** — optionally download the original photos and textures behind
  `IMAGE` fills, with the nodes that use them.
- **Agent-ready** — one JSON tree plus renders is the context a coding agent needs to
  implement a screen, with no per-layer selection loop.
- **Token-safe** — the access token is read from the environment only and never
  written to any output.

## Requirements

- **Python 3.10+** (the script uses the `float | None` annotation syntax)
- A Figma **Personal Access Token**:
  `figma.com → Settings → Security → Personal access tokens → Generate`
  Grant it **read access to file content** (`file_content:read`), otherwise the API
  answers `403`.
- Access to the target file — the token inherits your account's permissions.

> **Seat matters for rate limits, not for access.** `GET file` and `GET image` are Tier 1
> endpoints: a **Dev or Full seat** gets 10 req/min on Starter, 15 on Professional, 20 on
> Organization, while a **View or Collab seat is capped at ~6 requests per month** — not
> enough to run this tool. Limits follow the plan of the file's workspace, not yours.

## Install

```bash
git clone https://github.com/0p3r1/figma-extractor.git
cd figma-extractor
```

Or grab the single file:

```bash
curl -O https://raw.githubusercontent.com/0p3r1/figma-extractor/main/extract_figma.py
```

## Quick start

**1. Export your token** (never commit it):

```bash
export FIGMA_TOKEN="figd_xxx"
```

**2. List the screens.** The **file key** is in the design URL —
`figma.com/design/`**`<FILE_KEY>`**`/<name>`:

```console
$ python3 extract_figma.py AbCdEf123456 --list
→ Fetching the design file...
  7 frame(s) found:
    [1:2] Mobile / Splash  (390x844)
    [1:48] Mobile / Onboarding  (390x844)
    [1:120] Mobile / Home  (390x844)
    ...

Frames listed in figma/frames.json.
```

**3. Extract everything:**

```console
$ python3 extract_figma.py AbCdEf123456
→ Fetching the design file...
  7 frame(s) found:
    ...
  Full tree -> figma/file.json
  Tokens -> figma/tokens.json (34 colors, 12 text styles)
→ Rendering 7 node(s) as png (x2)...
    ✓ figma/images/1-2.png
    ✓ figma/images/1-48.png
    ...

Extraction complete.
```

Then narrow down to the screens you are implementing, at higher resolution:

```bash
python3 extract_figma.py AbCdEf123456 --nodes 1:120 1:48 --scale 3
```

## Options

| Option          | Description                                       | Default    |
| --------------- | ------------------------------------------------- | ---------- |
| `--list`        | List the frames, then exit before the full export | —          |
| `--nodes`       | Specific node-ids to render (`12:34` format)      | all frames |
| `--scale`       | PNG render scale (1–4)                            | `2`        |
| `--format`      | `png` or `svg`                                    | `png`      |
| `--image-fills` | Download the source images into `figma/fills/`    | —          |
| `--out`         | Output directory                                  | `figma`    |

`--list` and `--image-fills` combine: source images are downloaded before the early exit.

## Outputs

Everything lands in `./figma/` (override with `--out`):

| File                | Contents                                               | Written when         |
| ------------------- | ------------------------------------------------------ | -------------------- |
| `frames.json`       | Frame list (page, name, node-id, dimensions)           | always               |
| `file.json`         | Full design tree (px specs, colors, typography)        | without `--list`     |
| `tokens.json`       | Colors and text styles, sorted by frequency            | without `--list`     |
| `images/<id>.<fmt>` | Render of each requested frame/node (`.png` or `.svg`) | without `--list`     |
| `fills/<ref>.png`   | Source images of the file                              | with `--image-fills` |

The `:` in node-ids becomes `-` in file names (`12:34` → `images/12-34.png`).
The `figma/` directory is git-ignored — every output is reproducible from the file key.

<details>
<summary><strong>Example <code>tokens.json</code></strong></summary>

```json
{
  "colors": [
    { "hex": "#1B1B1F", "count": 128 },
    { "hex": "#FFFFFF", "count": 96 },
    { "hex": "#6750A4", "count": 41 }
  ],
  "textStyles": [
    {
      "font": "Inter",
      "size": 16,
      "weight": 400,
      "lineHeight": 24,
      "letterSpacing": 0,
      "count": 62
    },
    {
      "font": "Inter",
      "size": 22,
      "weight": 600,
      "lineHeight": 28,
      "letterSpacing": 0,
      "count": 14
    }
  ]
}
```

Counts are occurrences across the whole tree: the top entries are the values that
actually structure the design, the tail is usually one-off noise.

</details>

## Typical workflow

1. `--list` to map the screens and note the node-ids you care about.
2. Full extraction — `tokens.json` gives you the palette and the type scale to seed
   your theme (Material 3, Tailwind config, design tokens…).
3. `file.json` is the reference for a component's exact specs: `absoluteBoundingBox`
   for geometry, `fills` for color, `style` for typography.
4. The PNGs in `images/` are your visual reference while building the UI.

## How it works

Three public REST endpoints, no scraping, no browser automation:

| Endpoint                    | Used for                                             |
| --------------------------- | ---------------------------------------------------- |
| `GET /v1/files/:key`        | The full document tree → `file.json`, frames, tokens |
| `GET /v1/images/:key`       | Server-side render of the requested nodes            |
| `GET /v1/files/:key/images` | The URLs of the file's source image fills            |

Authentication is a single `X-Figma-Token` header.

## Known limitations

- Figma fills are often **JPEG** even though the file is written with a `.png` extension.
- `--image-fills` downloads **every** image of the file, not just the ones used by the
  requested frames; the image → nodes mapping is printed to the console only.
- All node-ids go out in a **single** `/images` call — on a very large design, split the
  export with `--nodes`.
- `file.json` can be large: it is the file's full, unfiltered tree.
- **Figma Variables are not read.** The script never calls the variables endpoints, on
  any plan — `tokens.json` is derived from the fills and text styles actually applied to
  the nodes. So if the designer's tokens live in Variables, you still recover every
  _value_, but not the variable names, aliases or modes. Wiring those endpoints up would
  only help **Enterprise** orgs: `file_variables:read` is restricted to that plan.
- Dev Mode exclusives are out of scope: Code Connect mappings, annotations and
  "ready for dev" statuses are not exposed the same way by the REST API.
- No automated test suite yet (see [Contributing](#contributing)).

## Security

The token is read from `FIGMA_TOKEN` only — it is never accepted as a CLI argument
(where it would land in your shell history) and never written to any output file.
`.gitignore` already covers `figma/`, `.env*` and `*.token` — if you extract to a custom
`--out` directory, add it there too.

## Contributing

Issues and pull requests are welcome at
[0p3r1/figma-extractor](https://github.com/0p3r1/figma-extractor).

A few conventions that keep this tool what it is:

- **Standard library only.** No dependency, ever — that constraint is the point.
- **Keep it a single file** that can be copied into any project.
- English code, comments and console output; PEP 8; 100-column lines.
- Run `python3 -m py_compile extract_figma.py` and try your change against a real
  Figma file before opening a PR.
- Never commit a token, a file key, or extracted output.

## License

[MIT](LICENSE) © 0p3r1
