#!/usr/bin/env python3
"""
Extract a Figma design file through the REST API (free, no Dev Mode required).

Requirements:
  - A Figma Personal Access Token:
      figma.com -> Settings -> Security -> Personal access tokens -> Generate
    Export it as an environment variable (NEVER hardcode it):
      export FIGMA_TOKEN="figd_xxx"
  - The file key: taken from the URL figma.com/design/<FILE_KEY>/<name>

Usage:
  # 1) List the available frames (screens) to find their node-ids
  python3 extract_figma.py <FILE_KEY> --list

  # 2) Extract everything (full JSON + PNGs + style tokens)
  python3 extract_figma.py <FILE_KEY>

  # 3) Extract specific screens (node-ids found via --list)
  python3 extract_figma.py <FILE_KEY> --nodes 12:34 56:78 --scale 3

Outputs (in ./figma/):
  file.json           Full design tree (px specs, colors, typography...)
  frames.json         Frame list (name + node-id + dimensions)
  tokens.json         Extracted colors and text styles
  images/<id>.png     Rendered PNG for each requested frame/node
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.figma.com/v1"


def _get(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"X-Figma-Token": token})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        sys.exit(f"HTTP error {e.code} on {url}\n{body}")
    except urllib.error.URLError as e:
        sys.exit(f"Network error: {e.reason}")


def fetch_file(file_key: str, token: str) -> dict:
    return _get(f"{API}/files/{urllib.parse.quote(file_key)}", token)


def collect_frames(doc: dict) -> list[dict]:
    """Return the top-level frames (the 'screens') of every page."""
    frames = []
    for page in doc.get("document", {}).get("children", []):
        page_name = page.get("name", "")
        for node in page.get("children", []):
            if node.get("type") in ("FRAME", "COMPONENT", "COMPONENT_SET"):
                box = node.get("absoluteBoundingBox") or {}
                frames.append(
                    {
                        "page": page_name,
                        "name": node.get("name", ""),
                        "id": node.get("id", ""),
                        "type": node.get("type", ""),
                        "width": box.get("width"),
                        "height": box.get("height"),
                    }
                )
    return frames


def _rgba(color: dict, opacity: float | None = None) -> str:
    r = round(color.get("r", 0) * 255)
    g = round(color.get("g", 0) * 255)
    b = round(color.get("b", 0) * 255)
    a = color.get("a", 1) if opacity is None else opacity
    if a >= 1:
        return f"#{r:02X}{g:02X}{b:02X}"
    return f"#{round(a * 255):02X}{r:02X}{g:02X}{b:02X}"


def extract_tokens(node: dict, colors: dict, texts: dict) -> None:
    """Walk the tree recursively to collect colors and text styles."""
    for fill in node.get("fills", []) or []:
        if fill.get("type") == "SOLID" and fill.get("visible", True):
            hexv = _rgba(fill.get("color", {}), fill.get("opacity"))
            colors[hexv] = colors.get(hexv, 0) + 1
    if node.get("type") == "TEXT":
        st = node.get("style", {}) or {}
        key = json.dumps(
            {
                "font": st.get("fontFamily"),
                "weight": st.get("fontWeight"),
                "size": st.get("fontSize"),
                "lineHeight": st.get("lineHeightPx"),
                "letterSpacing": st.get("letterSpacing"),
            },
            sort_keys=True,
        )
        texts[key] = texts.get(key, 0) + 1
    for child in node.get("children", []) or []:
        extract_tokens(child, colors, texts)


def fetch_images(file_key: str, node_ids: list[str], token: str, scale: int, fmt: str) -> dict:
    ids = ",".join(node_ids)
    url = (
        f"{API}/images/{urllib.parse.quote(file_key)}"
        f"?ids={urllib.parse.quote(ids)}&scale={scale}&format={fmt}"
    )
    return _get(url, token)


def collect_image_refs(node: dict, refs: dict) -> None:
    """Collect the imageRef of every IMAGE fill along with the nodes using it."""
    for fill in node.get("fills", []) or []:
        if fill.get("type") == "IMAGE" and fill.get("imageRef"):
            refs.setdefault(fill["imageRef"], []).append(node.get("name", node.get("id", "")))
    for child in node.get("children", []) or []:
        collect_image_refs(child, refs)


def fetch_image_fills(file_key: str, token: str) -> dict:
    """Return {imageRef: url} for every source image (photos, textures)."""
    data = _get(f"{API}/files/{urllib.parse.quote(file_key)}/images", token)
    return (data.get("meta") or {}).get("images", {})


def download(url: str, dest: str) -> None:
    with urllib.request.urlopen(url) as resp, open(dest, "wb") as f:
        f.write(resp.read())


def main() -> None:
    parser = argparse.ArgumentParser(description="Figma design extraction (REST API).")
    parser.add_argument("file_key", help="File key from the URL figma.com/design/<FILE_KEY>/...")
    parser.add_argument("--list", action="store_true", help="List the frames and exit.")
    parser.add_argument("--nodes", nargs="*", default=None, help="Specific node-ids to render.")
    parser.add_argument("--scale", type=int, default=2, help="PNG render scale (1-4).")
    parser.add_argument("--format", default="png", choices=["png", "svg"], help="Export format.")
    parser.add_argument(
        "--image-fills",
        action="store_true",
        help="Download the source images (photos/background textures) into figma/fills/.",
    )
    parser.add_argument("--out", default="figma", help="Output directory.")
    args = parser.parse_args()

    token = os.environ.get("FIGMA_TOKEN")
    if not token:
        sys.exit("FIGMA_TOKEN is missing. Run: export FIGMA_TOKEN=\"figd_...\"")

    os.makedirs(args.out, exist_ok=True)
    os.makedirs(os.path.join(args.out, "images"), exist_ok=True)

    print("→ Fetching the design file...")
    data = fetch_file(args.file_key, token)
    frames = collect_frames(data)

    with open(os.path.join(args.out, "frames.json"), "w", encoding="utf-8") as f:
        json.dump(frames, f, ensure_ascii=False, indent=2)

    print(f"  {len(frames)} frame(s) found:")
    for fr in frames:
        dim = f'{fr["width"]:.0f}x{fr["height"]:.0f}' if fr["width"] else "?"
        print(f'    [{fr["id"]}] {fr["page"]} / {fr["name"]}  ({dim})')

    if args.image_fills:
        os.makedirs(os.path.join(args.out, "fills"), exist_ok=True)
        refs: dict = {}
        collect_image_refs(data.get("document", {}), refs)
        urls = fetch_image_fills(args.file_key, token)
        print(f"→ Downloading {len(urls)} source image(s)...")
        for ref, url in urls.items():
            if not url:
                continue
            dest = os.path.join(args.out, "fills", f"{ref.replace(':', '-')}.png")
            download(url, dest)
            used_by = ", ".join(sorted(set(refs.get(ref, [])))) or "?"
            print(f"    ✓ {dest}  (used by: {used_by})")

    if args.list:
        print(f'\nFrames listed in {os.path.join(args.out, "frames.json")}.')
        return

    with open(os.path.join(args.out, "file.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f'  Full tree -> {os.path.join(args.out, "file.json")}')

    colors: dict = {}
    texts: dict = {}
    extract_tokens(data.get("document", {}), colors, texts)
    tokens = {
        "colors": [
            {"hex": h, "count": c}
            for h, c in sorted(colors.items(), key=lambda kv: -kv[1])
        ],
        "textStyles": [
            {**json.loads(k), "count": c}
            for k, c in sorted(texts.items(), key=lambda kv: -kv[1])
        ],
    }
    with open(os.path.join(args.out, "tokens.json"), "w", encoding="utf-8") as f:
        json.dump(tokens, f, ensure_ascii=False, indent=2)
    print(
        f'  Tokens -> {os.path.join(args.out, "tokens.json")} '
        f'({len(tokens["colors"])} colors, {len(tokens["textStyles"])} text styles)'
    )

    node_ids = args.nodes if args.nodes else [fr["id"] for fr in frames]
    if not node_ids:
        print("No node to render.")
        return

    print(f"→ Rendering {len(node_ids)} node(s) as {args.format} (x{args.scale})...")
    result = fetch_images(args.file_key, node_ids, token, args.scale, args.format)
    images = result.get("images", {})
    for node_id, img_url in images.items():
        if not img_url:
            print(f"    ! No image for {node_id}")
            continue
        safe = node_id.replace(":", "-")
        dest = os.path.join(args.out, "images", f"{safe}.{args.format}")
        download(img_url, dest)
        print(f"    ✓ {dest}")

    print("\nExtraction complete.")


if __name__ == "__main__":
    main()
