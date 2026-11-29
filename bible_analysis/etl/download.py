"""Téléchargement résilient et idempotent des datasets bruts vers data/raw/."""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from bible_analysis.config import AUXILIARY_DATASETS, EDITION_SPECS, EditionSpec

USER_AGENT = "BibleAnalysis/0.1 (+https://local.bible-analysis)"


def _download_one(url: str, dest: Path, force: bool = False, timeout: int = 45) -> tuple[str, int, bool]:
    """Télécharge un fichier de manière atomique avec reprises exponentielles."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest.name, dest.stat().st_size, False

    tmp_path = dest.with_name(dest.name + ".tmp")
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if not data:
                raise RuntimeError(f"Réponse vide depuis {url}")
            tmp_path.write_bytes(data)
            os.replace(tmp_path, dest)
            return dest.name, len(data), True
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, RuntimeError) as exc:
            last_err = exc
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Échec téléchargement {url}: {last_err}")


def select_editions(tier: str = "full") -> list[EditionSpec]:
    """Sélectionne les éditions selon le palier ('priority1' ou 'full')."""
    if tier == "priority1":
        # 'en' (KJV) est toujours inclus comme ancre canonique de versification 31 102 versets
        return [e for e in EDITION_SPECS if e.priority_tier == 1 or e.lang_code == "en"]
    if tier == "full":
        return list(EDITION_SPECS)
    raise ValueError(f"Palier inconnu '{tier}' (attendu: 'priority1' ou 'full')")


def download_all(
    raw_dir: Path,
    tier: str = "full",
    force: bool = False,
    max_workers: int = 4,
) -> dict[str, Path]:
    """Télécharge toutes les éditions demandées et les datasets auxiliaires."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    bibles_dir = raw_dir / "bibles"
    aux_dir = raw_dir / "aux"

    tasks: list[tuple[str, str, Path]] = []
    editions = select_editions(tier)
    for ed in editions:
        tasks.append((f"bible:{ed.lang_code}", ed.url, bibles_dir / ed.filename))

    for key, (url, filename) in AUXILIARY_DATASETS.items():
        tasks.append((f"aux:{key}", url, aux_dir / filename))

    paths: dict[str, Path] = {}
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {
            pool.submit(_download_one, url, dest, force): (key, dest)
            for key, url, dest in tasks
        }
        for fut in as_completed(future_map):
            key, dest = future_map[fut]
            try:
                name, size_bytes, downloaded = fut.result()
                status = "téléchargé" if downloaded else "en cache"
                print(f"  [{status}] {key:18s} -> {name} ({size_bytes / 1024:.1f} Ko)")
                paths[key] = dest
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{key}: {exc}")

    if errors:
        raise RuntimeError("Erreurs de téléchargement:\n" + "\n".join(errors))
    return paths
