#!/usr/bin/env python3
"""Offline sanity checks for the generated Electro Twister PAC3 blockout."""
from __future__ import annotations

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
PAC_FILES = [
    ROOT / "pac3_electro_twister_v0_2_static.txt",
    ROOT / "pac3_electro_twister_v0_2_auto_demo.txt",
]
TEXTURE_FILES = [
    ROOT / "assets/textures/Metal009_Color.png",
    ROOT / "assets/textures/Metal009_1K-JPG_Color.jpg",
    ROOT / "assets/textures/Metal009_1K-JPG_NormalGL.jpg",
    ROOT / "assets/textures/Metal009_1K-JPG_Roughness.jpg",
]


def check_obj(path: Path):
    vertices = 0
    uvs = 0
    faces = 0
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            fields = line.strip().split()
            if not fields or fields[0].startswith("#") or fields[0] == "o":
                continue
            if fields[0] == "v":
                assert len(fields) == 4, f"{path.name}:{line_no}: malformed vertex"
                values = [float(v) for v in fields[1:]]
                assert all(math.isfinite(v) for v in values), f"{path.name}:{line_no}: non-finite vertex"
                vertices += 1
            elif fields[0] == "vt":
                assert len(fields) == 3, f"{path.name}:{line_no}: malformed UV"
                values = [float(v) for v in fields[1:]]
                assert all(math.isfinite(v) for v in values), f"{path.name}:{line_no}: non-finite UV"
                uvs += 1
            elif fields[0] == "f":
                assert len(fields) == 4, f"{path.name}:{line_no}: expected triangle"
                for ref in fields[1:]:
                    vtx, uv = (int(part) for part in ref.split("/"))
                    assert 1 <= vtx <= vertices, f"{path.name}:{line_no}: vertex index out of range"
                    assert 1 <= uv <= uvs, f"{path.name}:{line_no}: UV index out of range"
                faces += 1
            else:
                raise AssertionError(f"{path.name}:{line_no}: unsupported OBJ statement {fields[0]!r}")
    assert vertices > 0 and faces > 0, f"{path.name}: empty geometry"
    assert vertices == uvs, f"{path.name}: every generated vertex should have one UV"
    return vertices, faces


def check_balanced_lua_table(text: str, path: Path):
    # Remove quoted strings so brackets/parentheses inside expressions are ignored.
    source = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    pairs = {"}": "{", "]": "[", ")": "("}
    opening = set(pairs.values())
    stack = []
    for char in source:
        if char in opening:
            stack.append(char)
        elif char in pairs:
            assert stack and stack[-1] == pairs[char], f"{path.name}: mismatched {char}"
            stack.pop()
    assert not stack, f"{path.name}: unclosed delimiters {stack}"


def check_pac(path: Path):
    text = path.read_text(encoding="utf-8")
    check_balanced_lua_table(text, path)
    model_uids = set()
    bone_uids = set()
    model_names = set()
    model_urls = []
    asset_refs = set()
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if '["ClassName"] = "model2"' in line:
            block = "\n".join(lines[i:i + 16])
            name = re.search(r'\["Name"\] = "([^"]+)"', block)
            uid = re.search(r'\["UniqueID"\] = "([^"]+)"', block)
            url = re.search(r'\["Model"\] = "([^"]+)"', block)
            force_obj = re.search(r'\["ForceObjUrl"\] = (true|false)', block)
            assert name and uid and url, f"{path.name}: incomplete model2 part near line {i + 1}"
            assert force_obj and force_obj.group(1) == "true", f"{path.name}: ForceObjUrl must be true"
            model_names.add(name.group(1))
            model_uids.add(uid.group(1))
            model_urls.append(url.group(1))
        elif '["ClassName"] = "bone"' in line:
            block = "\n".join(lines[i:i + 10])
            uid = re.search(r'\["UniqueID"\] = "([^"]+)"', block)
            assert uid, f"{path.name}: bone part missing UniqueID near line {i + 1}"
            bone_uids.add(uid.group(1))
    assert len(model_uids) == 10, f"{path.name}: expected 10 unique model2 parts, got {len(model_uids)}"
    assert len(model_urls) == 10
    for url in model_urls:
        filename = url.rsplit("/", 1)[-1]
        assert (ASSETS / filename).is_file(), f"{path.name}: missing local asset for {url}"
        assert url.endswith(".obj"), f"{path.name}: expected a hosted OBJ URL"
        match = re.search(r'@([0-9a-f]{7,40})/', url)
        assert match, f"{path.name}: model URL must use a fixed hexadecimal commit ref"
        asset_refs.add(match.group(1))
    material_count = text.count('["ClassName"] = "material_3d"')
    material_urls = re.findall(r'\["basetexture"\] = "([^"]+)"', text)
    assert material_count >= 5, f"{path.name}: expected brushed-metal Material3D children"
    assert len(material_urls) == material_count
    for url in material_urls:
        assert url.endswith("/textures/Metal009_Color.png"), f"{path.name}: unexpected base texture {url}"
        match = re.search(r'@([0-9a-f]{7,40})/', url)
        assert match, f"{path.name}: texture URL must use a fixed hexadecimal commit ref"
        asset_refs.add(match.group(1))
    assert len(asset_refs) == 1, f"{path.name}: OBJ and texture URLs must share one pinned asset ref"
    assert (ROOT / "assets/textures/Metal009_Color.png").is_file()
    assert '["ClassName"] = "holdtype"' in text, f"{path.name}: two-hand pose mapping is missing"
    assert '"idle_ar2"' in text and '"walk_ar2"' in text, f"{path.name}: AR2 pose family is incomplete"

    proxies = re.findall(r'\["OutputTargetPartUID"\] = "([^"]+)"', text)
    if "_static.txt" in path.name:
        assert not proxies, f"{path.name}: static outfit should not contain animation proxies"
    else:
        assert proxies, f"{path.name}: auto-demo is missing PAC proxies"
    valid_targets = model_uids | bone_uids
    missing_targets = sorted(set(proxies) - valid_targets)
    assert not missing_targets, f"{path.name}: proxies target missing part UID(s): {missing_targets}"
    unique_ids = re.findall(r'\["UniqueID"\] = "([^"]+)"', text)
    assert len(unique_ids) == len(set(unique_ids)), f"{path.name}: duplicate PAC UniqueID"
    assert '["ClassName"] = "event"' not in text, f"{path.name}: unexpected event/gameplay trigger"
    return len(model_uids), len(bone_uids), len(proxies), len(unique_ids)


def main():
    print("OBJ sanity checks:")
    for path in sorted(ASSETS.glob("*.obj")):
        vertices, faces = check_obj(path)
        print(f"  OK {path.name}: {vertices} vertices, {faces} triangles")
    assert len(list(ASSETS.glob("*.obj"))) == 10
    for path in TEXTURE_FILES:
        assert path.is_file() and path.stat().st_size > 0, f"missing texture asset: {path}"
    print(f"Texture sanity checks: {len(TEXTURE_FILES)} CC0 source/converted files present")
    print("PAC3 sanity checks:")
    for path in PAC_FILES:
        models, bones, proxies, uids = check_pac(path)
        print(f"  OK {path.name}: {models} models, {bones} bone parts, {proxies} proxies, {uids} unique IDs")
    print("Offline validation passed. This check does not test GMod runtime behavior or fetch hosted URLs.")


if __name__ == "__main__":
    main()
