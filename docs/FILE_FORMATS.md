# File formats

## `.beadpalette`

A UTF-8 JSON file:

```json
{
  "format": "beadpixel-palette",
  "formatVersion": 1,
  "id": "screenshot:...",
  "name": "截图提取色盘",
  "sourceType": "SCREENSHOT",
  "version": 1,
  "metadata": {
    "officialStatus": "unknown"
  },
  "colors": [
    {
      "id": "EVT-001",
      "name": "颜色 001",
      "rgb": [34, 34, 34],
      "hex": "#222222",
      "enabled": true,
      "sourceType": "SCREENSHOT",
      "officialCode": null
    }
  ]
}
```

Color `id` is stable. Display order and official code are metadata and must not be used as the persistent identity.

## `.beadproj`

A ZIP archive:

```text
manifest.json
palette.json
pattern.json
preview.png
source.png       optional
```

`pattern.json` stores a row-major flattened integer matrix. Each non-negative integer points to an item in embedded `palette.json`; `-1` is empty. Embedding the palette ensures another user can open the project without first installing the same palette.
