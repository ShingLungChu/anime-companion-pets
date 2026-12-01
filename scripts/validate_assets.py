#!/usr/bin/env python3
"""Validate portable asset paths, byte integrity, atlas geometry and coverage.

Uses Python 3.10+ standard library only. This checks the packaged artifacts;
it does not claim to regenerate artwork or replace an animator's visual review.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import struct
import sys
import zlib
from pathlib import Path, PurePosixPath

EXPECTED_SLUGS = {'border-collie', 'schnauzer', 'golden-retriever', 'husky'}
EXPECTED_STATES = [
    ('idle', 6), ('running-right', 8), ('running-left', 8), ('waving', 4),
    ('jumping', 5), ('failed', 8), ('waiting', 6), ('running', 6),
    ('review', 6), ('look-row-9', 8), ('look-row-10', 8),
]
PRIVATE_PATTERNS = {
    'machine-specific absolute path': re.compile(r'(?<![A-Za-z0-9])[A-Za-z]:[\\/]|/(?:Users|home)/[^\s"<>]+'),
    'account-specific pet ID': re.compile(r'\bpet_[A-Za-z0-9]{12,}\b'),
    'upload session': re.compile(r'\b(?:upload_session_id|active_pet_id|spritesheet_url_expires_at)\b'),
}


class Validation:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.errors: list[str] = []
        self.verified_files: set[str] = set()

    def check(self, condition: bool, message: str) -> None:
        if not condition:
            self.errors.append(message)

    def resolve(self, value: object) -> Path | None:
        if not isinstance(value, str) or not value:
            self.errors.append(f'Invalid asset path: {value!r}')
            return None
        pure = PurePosixPath(value)
        if '\\' in value or pure.is_absolute() or '..' in pure.parts or ':' in value:
            self.errors.append(f'Non-portable or escaping path: {value}')
            return None
        path = (self.root / value).resolve()
        if not path.is_relative_to(self.root):
            self.errors.append(f'Path leaves repository: {value}')
            return None
        self.check(path.is_file(), f'Missing referenced file: {value}')
        return path if path.is_file() else None

    def png_header(self, path: Path) -> tuple[int, int, int, int] | None:
        with path.open('rb') as stream:
            header = stream.read(33)
        if len(header) != 33 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[8:16] != b'\x00\x00\x00\rIHDR':
            self.errors.append(f'Invalid PNG header: {path.relative_to(self.root)}')
            return None
        self.check(zlib.crc32(header[12:29]) & 0xffffffff == struct.unpack('>I', header[29:33])[0],
                   f'Invalid PNG IHDR checksum: {path.relative_to(self.root)}')
        width, height, bit_depth, color_type = struct.unpack('>IIBB', header[16:26])
        self.check(width > 0 and height > 0, f'Empty PNG dimensions: {path.name}')
        return width, height, bit_depth, color_type

    def verify_file(self, entry: dict) -> None:
        path = self.resolve(entry.get('path'))
        if not path:
            return
        relative = entry['path']
        self.check(relative not in self.verified_files, f'Duplicate file inventory entry: {relative}')
        self.verified_files.add(relative)
        data = path.read_bytes()
        self.check(len(data) == entry.get('bytes'), f'Byte length changed: {relative}')
        self.check(hashlib.sha256(data).hexdigest() == entry.get('sha256'), f'SHA-256 mismatch: {relative}')
        self.check(len(data) < 100 * 1024 * 1024, f'File exceeds standard GitHub blob limit: {relative}')
        if path.suffix.lower() == '.png':
            header = self.png_header(path)
            if header:
                self.check(header[:2] == (entry.get('width'), entry.get('height')), f'PNG dimensions differ from inventory: {relative}')

    def scan_json(self) -> None:
        # Audit all authored JSON, including future metadata added to the repository.
        for path in self.root.rglob('*.json'):
            if any(part in {'.git', 'node_modules', '.venv'} for part in path.relative_to(self.root).parts):
                continue
            try:
                text = path.read_text(encoding='utf-8-sig')
                data = json.loads(text)
            except (UnicodeError, json.JSONDecodeError) as exc:
                self.errors.append(f'Invalid JSON {path.relative_to(self.root)}: {exc}')
                continue
            for label, pattern in PRIVATE_PATTERNS.items():
                # Check decoded values too, since JSON escapes may hide backslashes.
                for value in string_values(data):
                    if pattern.search(value):
                        self.errors.append(f'{label} in {path.relative_to(self.root)}')
                        break
            for key in all_keys(data):
                if key in {'upload_session_id', 'active_pet_id', 'spritesheet_url_expires_at'}:
                    self.errors.append(f'Account transport field in {path.relative_to(self.root)}: {key}')


def string_values(data):
    if isinstance(data, str):
        yield data
    elif isinstance(data, list):
        for value in data:
            yield from string_values(value)
    elif isinstance(data, dict):
        for key, value in data.items():
            yield key
            yield from string_values(value)


def all_keys(data):
    if isinstance(data, dict):
        for key, value in data.items():
            yield key
            yield from all_keys(value)
    elif isinstance(data, list):
        for value in data:
            yield from all_keys(value)


def validate(root: Path) -> dict:
    v = Validation(root)
    manifest = json.loads((v.root / 'asset-manifest.json').read_text(encoding='utf-8'))
    v.check(manifest.get('schema_version') == 1, 'Unsupported manifest schema')
    atlas = manifest.get('atlas', {})
    expected_atlas = {'columns': 8, 'rows': 11, 'cell_width': 192, 'cell_height': 208,
                      'width': 1536, 'height': 2288, 'populated_frames': 73}
    v.check(atlas == expected_atlas, 'Unexpected atlas geometry')
    states = manifest.get('states', [])
    v.check(len(states) == 11, 'Expected eleven animation rows')
    for row, (state_id, count) in enumerate(EXPECTED_STATES):
        if row >= len(states):
            continue
        state = states[row]
        v.check((state.get('id'), state.get('row'), state.get('frames')) == (state_id, row, count),
                f'Incorrect row or frame count for {state_id}')
        timing = state.get('durations_ms', [])
        v.check(len(timing) == count and all(isinstance(ms, int) and ms > 0 for ms in timing),
                f'Invalid frame timings for {state_id}')
        v.check(0 < count <= atlas.get('columns', 0), f'Frames leave row slots for {state_id}')
    v.check(sum(s.get('frames', 0) for s in states) == 73, 'Expected 73 populated atlas frames')
    directions = manifest.get('look_directions', [])
    expected_directions = [{'degrees': i * 22.5, 'row': 9 + i // 8, 'column': i % 8} for i in range(16)]
    v.check(directions == expected_directions, 'Look direction slots must follow clockwise 22.5-degree steps')

    pets = manifest.get('pets', [])
    v.check(len(pets) == 4 and {p.get('slug') for p in pets} == EXPECTED_SLUGS, 'Expected the four distinct breeds')
    for pet in pets:
        slug = pet.get('slug', '<missing>')
        sprite = pet.get('spritesheet', {})
        path = v.resolve(sprite.get('path'))
        if path:
            header = v.png_header(path)
            v.check(header == (1536, 2288, 8, 6), f'Atlas must be 1536×2288 RGBA8 PNG: {slug}')
            data = path.read_bytes()
            v.check(hashlib.sha256(data).hexdigest() == sprite.get('sha256'), f'Atlas digest mismatch: {slug}')
        layout_path = v.resolve(pet.get('layout'))
        if layout_path:
            layout = json.loads(layout_path.read_text(encoding='utf-8'))
            v.check(layout.get('spritesheetPath') == 'spritesheet.png', f'Broken local atlas name: {slug}')
            dimensions = layout.get('spritesheetLayout', {})
            v.check((dimensions.get('columns'), dimensions.get('rows'), dimensions.get('cellWidth'), dimensions.get('cellHeight')) == (8, 11, 192, 208), f'Incorrect pet layout: {slug}')
        layers = pet.get('layers', {})
        for role, count in [('switch-pickup', 6), ('switch-retrieve', 8), ('switch-farewell', 8)]:
            layer = layers.get(role, {})
            frames = layer.get('frames', [])
            v.check(layer.get('frame_count') == len(frames) == count, f'Incorrect {role} frame count: {slug}')
            strip = v.resolve(layer.get('strip'))
            if strip:
                header = v.png_header(strip)
                v.check(header is not None and header[:2] == (192 * count, 208), f'Incorrect strip dimensions: {slug}/{role}')
            for frame_path in frames:
                frame = v.resolve(frame_path)
                if frame:
                    header = v.png_header(frame)
                    v.check(header is not None and header[:2] == (192, 208), f'Incorrect layer cell dimensions: {frame_path}')

    transitions = manifest.get('transitions', {})
    clips = transitions.get('clips', [])
    expected_pairs = set(itertools.permutations(EXPECTED_SLUGS, 2))
    v.check(len(clips) == 12 and {(c.get('from'), c.get('to')) for c in clips} == expected_pairs,
            'Transitions must cover all twelve directed pairs exactly once')
    v.check((transitions.get('duration_seconds'), transitions.get('fps'), transitions.get('frames_per_clip')) == (7.2, 20, 144),
            'Unexpected transition playback timing')
    for clip in clips:
        v.check(clip.get('path') == f"previews/switches/{clip.get('from')}--{clip.get('to')}.mp4", 'Transition filename does not match its directed pair')

    files = manifest.get('files', [])
    for entry in files:
        v.verify_file(entry)
    actual_files = {p.relative_to(v.root).as_posix() for top in ['assets', 'sources', 'previews']
                    for p in (v.root / top).rglob('*') if p.is_file()}
    v.check(actual_files == v.verified_files, 'Asset inventory does not exactly match packaged files')
    for value in string_values(manifest):
        if value.startswith(('assets/', 'sources/', 'previews/')):
            v.resolve(value)
            v.check(value in v.verified_files, f'Referenced file lacks a checksum inventory entry: {value}')
    v.scan_json()
    return {'ok': not v.errors, 'pet_count': len(pets), 'transition_count': len(clips),
            'verified_files': len(v.verified_files), 'errors': v.errors,
            'checks': ['portable references', 'file byte lengths and SHA-256', 'PNG header and atlas geometry',
                       'row frame counts and timings', 'sixteen gaze slots', 'transparent layer cell dimensions',
                       'twelve directed transition pairs', 'account-free portable JSON metadata']}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1], help='Repository root')
    parser.add_argument('--json-out', type=Path, help='Optional report destination; omitted by default')
    args = parser.parse_args()
    try:
        report = validate(args.root)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        report = {'ok': False, 'errors': [str(exc)]}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text + '\n', encoding='utf-8')
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
