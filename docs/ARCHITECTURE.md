# Architecture

## Design constraints

The editor stores artwork as an integer matrix. A cell contains `-1` for empty or a stable index into the project's embedded palette. UI widgets never become the source of truth for pixel data.

```text
Project
├── Palette
│   └── PaletteColor[]
├── Pattern
│   └── int32[height, width]
└── optional source image PNG
```

The image-processing pipeline is independent from Qt:

```text
Pillow image
→ EXIF/ICC normalization
→ crop/resize/sample
→ nearest enabled palette color in CIE Lab
→ optional dithering
→ optional isolated-pixel cleanup
→ Pattern
```

The screenshot palette pipeline is:

```text
QClipboard or image file
→ user crop
→ rows/columns supplied by user
→ central-cell median sampling
→ stable temporary ids
→ Palette
```

K-Means extraction uses OpenCV and sorts clusters by sampled frequency. The seed is fixed to make tests and repeated runs stable within the same OpenCV implementation.

## UI responsibilities

`MainWindow` coordinates documents and file actions. `PixelCanvas` renders the source image, pattern and grid in one widget, rather than allocating a QWidget per cell. `PalettePanel` displays palette colors. `NavigatorPanel` renders a reduced preview. Editing uses `QUndoStack` and commands storing changed cells.

## Extension points

- Add CIEDE2000 behind the color-distance interface.
- Add automatic swatch-grid detection in `palette_extract.py`.
- Add palette-to-palette mapping without changing project cell identities.
- Replace synchronous conversion with `QThreadPool` for very large boards.
- Add project migrations keyed by `formatVersion`.
