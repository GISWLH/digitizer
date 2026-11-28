# Brand artwork

## Pixel identity (README)

The README banner and logo are pixel art drawn by [`pixel/build.py`](pixel/build.py)
with Pillow only. The mark, the wordmark and a 5-row caps font are hand-placed
sprites on an integer grid; curves use pixel-perfect rasterisation. One grid is
exported as an SVG of merged crisp rectangles and as a nearest-neighbour PNG, so
the two files match pixel for pixel. From the repository root:

```bash
python design/pixel/build.py   # writes assets/brand/{logo,banner}.{svg,png}
```

Palette on white: ink `#142723`, blue `#0089de` for the target series, pink
`#f54a8b` for the sample being digitized and the legend mask, lime `#d9f99d` for
the CSV header. Stepped transparent corners keep the white card tidy on dark
pages. The banner's table is read back from the drawn samples, and the one behind
the masked legend stays empty. It is schematic, not extraction evidence.

## Excalidraw (gallery site)

The gallery's banner and logo use Excalidraw 0.18.1, its rough strokes and Virgil
handwriting font. Open `docs/assets/banner.excalidraw` or `icon.excalidraw` in
Excalidraw to edit the scenes. SVG and PNG exports are bundled; no build is needed
to view them. The diagram and its numbers are schematic, not extraction evidence.

For a reproducible design export with Node.js 22.12+:

```bash
cd design
npm install
npm run dev
```

Open the printed localhost URL. `brand.js` constructs the scenes and uses
Excalidraw's native `exportToSvg`, `exportToBlob` and `serializeAsJSON`. The local
Vite middleware writes the six named assets into `docs/assets`. It accepts only
those filenames. Stop the server when finished. The gallery build deliberately
does not overwrite these designs or the three editorial READMEs.

Excalidraw is MIT-licensed. Virgil, by Ellinor Rapp, uses SIL OFL 1.1; see
[VIRGIL-LICENSE](VIRGIL-LICENSE),
[Excalidraw](https://github.com/excalidraw/excalidraw) and its copyright notices.
