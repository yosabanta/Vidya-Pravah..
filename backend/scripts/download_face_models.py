"""Download only the 3 required face-api.js model weight sets into frontend/models/."""

from __future__ import annotations

import json
import pathlib
import urllib.request

BASE_URL = "https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.14/model/"
MANIFESTS = [
    "tiny_face_detector_model-weights_manifest.json",
    "face_landmark_68_tiny_model-weights_manifest.json",
    "face_recognition_model-weights_manifest.json",
]


def main() -> None:
    target_dir = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "models"
    target_dir.mkdir(parents=True, exist_ok=True)

    downloaded: list[str] = []
    for manifest_name in MANIFESTS:
        manifest_path = target_dir / manifest_name
        if not manifest_path.exists():
            urllib.request.urlretrieve(BASE_URL + manifest_name, manifest_path)
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        downloaded.append(manifest_name)

        for group in manifest_data:
            for shard in group.get("paths", []):
                shard_path = target_dir / shard
                if not shard_path.exists():
                    urllib.request.urlretrieve(BASE_URL + shard, shard_path)
                downloaded.append(shard)

    total_bytes = sum((target_dir / f).stat().st_size for f in set(downloaded) if (target_dir / f).exists())
    print(f"Ready: {len(set(downloaded))} files in {target_dir} ({total_bytes / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
