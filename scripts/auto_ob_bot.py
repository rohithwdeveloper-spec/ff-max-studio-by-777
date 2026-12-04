import csv
import datetime
import json
import os
import re
import zipfile

REPO_OWNER = "rohithwdeveloper-spec"
REPO_NAME = "ff-max-studio-by-777"
RELEASE_TAG = "ob-latest"
DEFAULT_OB = "OB55"

PLATFORM_PATHS = {
    "FF_MAX_ANDROID": (
        "FF MAX Android",
        "com.dts.freefiremax/files/contentcache/Optional/android/gameassetbundles/",
    ),
    "FF_NORMAL_ANDROID": (
        "FF Normal Android",
        "com.dts.freefireth/files/contentcache/Optional/android/gameassetbundles/",
    ),
    "FF_MAX_IOS": (
        "FF MAX iOS",
        "Documents/contentcache/Optional/ios/gameassetbundles/",
    ),
    "FF_NORMAL_IOS": (
        "FF Normal iOS",
        "Documents/contentcache/Optional/ios/gameassetbundles/",
    ),
}

os.makedirs("public", exist_ok=True)
os.makedirs("dist_packs", exist_ok=True)


def read_text_file(path: str, default: str = "") -> str:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
            val = f.read().strip()
            if val:
                return val
    return default


def guess_category(name: str) -> str:
    n = name.lower()
    if "gloo" in n or "icewall" in n:
        return "Gloo Wall"
    if "fist" in n:
        return "Fist"
    if "emote" in n:
        return "Emote"
    if "avatar" in n:
        return "Avatar"
    if "banner" in n:
        return "Banner"
    if any(w in n for w in ["hair", "cap", "hat"]):
        return "Hair"
    if any(w in n for w in ["mask", "helmet", "bandana", "dino", "head"]):
        return "Mask"
    if any(w in n for w in ["pant", "bottom", "angelic", "short"]):
        return "Bottom"
    if any(w in n for w in ["shoe", "boot", "sneaker"]):
        return "Shoes"
    if any(w in n for w in ["top", "shirt", "jacket", "hoodie", "vest"]):
        return "Top"
    if any(w in n for w in ["mp40", "ak", "m1887", "scar", "ump", "awm", "gun", "evo", "katana"]):
        return "Weapon"
    return "Bundle"


def is_hex(val: str) -> bool:
    v = re.sub(r"\s+", "", val)
    return len(v) >= 6 and len(v) % 2 == 0 and bool(re.fullmatch(r"[0-9a-fA-F]+", v))


def clean_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return cleaned or "Crimson_Pack"


def parse_swap_pairs(raw_swaps: str) -> list[tuple[str, str, str]]:
    """
    Parses one or more swap pairs separated by ';'.
    Example: '1A2B3C4D -> 5E6F7A8B ; AABBCCDD -> EEFF0011'
    Returns list of (src, dst, mode).
    """
    pairs = []
    for chunk in raw_swaps.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = re.split(r"\s*(?:->|=>|→|\bto\b|\|)\s*", chunk, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) != 2:
            parts = [p.strip() for p in chunk.split(",", 1)]
        if len(parts) != 2:
            continue
        src, dst = parts[0].strip(), parts[1].strip()
        if not src or not dst:
            continue
        mode = "hex" if (is_hex(src) and is_hex(dst)) else "text"
        if mode == "hex":
            src = re.sub(r"\s+", "", src)
            dst = re.sub(r"\s+", "", dst)
        pairs.append((src, dst, mode))
    return pairs


def parse_raw_codes_to_csv(ob_version: str) -> list[dict]:
    """Converts ob-input/raw_codes.txt into structured rows & writes ob-input/codes.csv."""
    raw_path = "ob-input/raw_codes.txt"
    csv_path = "ob-input/codes.csv"
    rows = []

    if os.path.exists(raw_path):
        with open(raw_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            lines = f.read().splitlines()

        for idx, line in enumerate(lines, 1):
            clean = line.strip()
            if not clean or clean.startswith("#") or clean.lower().startswith("pack_name"):
                continue

            # Format 1: Pack Name: DefaultCode -> RareCode  (or Pack Name = DefaultCode to RareCode)
            m = re.match(r"^([^:=\n]{2,70}?)\s*[:=]\s*(.+)$", clean)
            if m:
                pack_name = m.group(1).strip(" -*•[]")
                swaps_part = m.group(2).strip()
            else:
                # Format 2: Pack Name, DefaultCode, RareCode  (or separated by |)
                split_pipe = [p.strip() for p in re.split(r"\s*\|\s*", clean)]
                split_comma = [p.strip() for p in clean.split(",")]
                if len(split_pipe) >= 3:
                    pack_name = split_pipe[0].strip(" -*•")
                    swaps_part = f"{split_pipe[1]} -> {split_pipe[2]}"
                elif len(split_comma) >= 3:
                    pack_name = split_comma[0].strip(" -*•")
                    swaps_part = f"{split_comma[1]} -> {split_comma[2]}"
                else:
                    pack_name = f"Crimson_Pack_{idx}"
                    swaps_part = clean

            pairs = parse_swap_pairs(swaps_part)
            if not pairs:
                continue

            # Encode pairs cleanly for CSV (multi-swap supported via ';')
            src_joined = ";".join(p[0] for p in pairs)
            dst_joined = ";".join(p[1] for p in pairs)
            mode_joined = ";".join(p[2] for p in pairs)

            rows.append({
                "Pack_Name": pack_name,
                "Default_Code": src_joined,
                "Rare_Code": dst_joined,
                "Mode": mode_joined,
                "Category": guess_category(pack_name),
                "OB": ob_version,
            })

        if rows:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["Pack_Name", "Default_Code", "Rare_Code", "Mode", "Category", "OB"],
                )
                writer.writeheader()
                writer.writerows(rows)
            print(f"[PARSER] Converted {len(rows)} packs from ob-input/raw_codes.txt -> ob-input/codes.csv")
            return rows

    # Fallback: read existing ob-input/codes.csv directly if no raw_codes.txt
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8-sig", errors="ignore") as f:
            for r in csv.DictReader(f):
                rows.append({
                    "Pack_Name": (r.get("Pack_Name") or "").strip(),
                    "Default_Code": (r.get("Default_Code") or r.get("Default_Hex") or "").strip(),
                    "Rare_Code": (r.get("Rare_Code") or r.get("Rare_Hex") or "").strip(),
                    "Mode": (r.get("Mode") or "hex").strip().lower(),
                    "Category": (r.get("Category") or "").strip(),
                    "OB": (r.get("OB") or ob_version).strip(),
                })
        print(f"[PARSER] Loaded {len(rows)} packs directly from ob-input/codes.csv")

    return rows


def compile_all_zips():
    ob_version = read_text_file("ob-input/ob_version.txt", DEFAULT_OB)
    internal_name = read_text_file("ob-input/base_filename.txt", "base_file")
    platform_key = read_text_file("ob-input/platform.txt", "FF_MAX_ANDROID").upper()
    platform_label, internal_dir = PLATFORM_PATHS.get(
        platform_key, PLATFORM_PATHS["FF_MAX_ANDROID"]
    )

    rows = parse_raw_codes_to_csv(ob_version)
    base_file = "ob-input/base_file"
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    report = {
        "updatedAt": now_iso,
        "obVersion": ob_version,
        "platform": platform_label,
        "baseFilename": internal_name,
        "builtCount": 0,
        "skippedCount": 0,
        "skippedReasons": [],
    }

    if not os.path.exists(base_file):
        report["skippedReasons"].append("Missing ob-input/base_file.")
        save_outputs([], report)
        print("[ERROR] Missing ob-input/base_file. Upload it to ob-input/ to build ZIPs.")
        return

    if not rows:
        report["skippedReasons"].append("No valid swap lines in ob-input/raw_codes.txt or codes.csv.")
        save_outputs([], report)
        print("[ERROR] No swap codes found.")
        return

    with open(base_file, "rb") as f:
        base_bytes = f.read()

    # Clear old local dist_packs files before building
    for old_f in os.listdir("dist_packs"):
        if old_f.endswith(".zip"):
            os.remove(os.path.join("dist_packs", old_f))

    packs = []
    seen_ids = set()

    for row in rows:
        raw_name = row["Pack_Name"]
        if not raw_name or not row["Default_Code"] or not row["Rare_Code"]:
            continue

        src_list = [s.strip() for s in row["Default_Code"].split(";")]
        dst_list = [d.strip() for d in row["Rare_Code"].split(";")]
        mode_list = [m.strip().lower() for m in row["Mode"].split(";")]

        if len(src_list) != len(dst_list):
            report["skippedCount"] += 1
            report["skippedReasons"].append(f"{raw_name}: mismatched swap count.")
            continue

        patched = base_bytes
        applied_swaps = 0
        fail_reason = None

        for i, (src, dst) in enumerate(zip(src_list, dst_list)):
            mode = mode_list[i] if i < len(mode_list) else ("hex" if is_hex(src) and is_hex(dst) else "text")
            try:
                src_b = bytes.fromhex(src) if mode == "hex" else src.encode("utf-8")
                dst_b = bytes.fromhex(dst) if mode == "hex" else dst.encode("utf-8")
            except ValueError:
                fail_reason = f"{raw_name}: invalid hex characters."
                break

            # Strict equal byte-length guard prevents Free Fire MAX crashes
            if len(src_b) != len(dst_b):
                fail_reason = f"{raw_name}: byte length mismatch ({len(src_b)} vs {len(dst_b)} bytes)."
                break

            if src_b not in patched:
                fail_reason = f"{raw_name}: default code '{src[:16]}...' not found inside base_file."
                break

            patched = patched.replace(src_b, dst_b)
            applied_swaps += 1

        if fail_reason or applied_swaps == 0:
            report["skippedCount"] += 1
            if fail_reason:
                report["skippedReasons"].append(fail_reason)
                print(f"[SKIP] {fail_reason}")
            continue

        safe_name = clean_filename(raw_name)
        pack_id = safe_name.lower()
        if pack_id in seen_ids:
            pack_id = f"{pack_id}_{len(packs) + 1}"
            safe_name = f"{safe_name}_{len(packs) + 1}"
        seen_ids.add(pack_id)

        zip_filename = f"{safe_name}.zip"
        zip_path = os.path.join("dist_packs", zip_filename)
        category = row["Category"] or guess_category(raw_name)
        ob_ver = row["OB"] or ob_version

        readme_text = (
            f"=== CRIMSON MODS — FF MAX STUDIO BY 777 ===\n"
            f"Pack Name : {raw_name}\n"
            f"Category  : {category}\n"
            f"OB Patch  : {ob_ver}\n"
            f"Platform  : {platform_label}\n"
            f"Swaps     : {applied_swaps} verified equal-length patch(es)\n"
            f"Built On  : {now_iso}\n\n"
            f"HOW TO INSTALL (SHIZUKU + ZARCHIVER):\n"
            f"1. Backup your original {internal_dir}{internal_name} first.\n"
            f"2. Start Shizuku and open ZArchiver.\n"
            f"3. Extract this ZIP directly into Android/data/ and choose Overwrite.\n"
            f"4. Always test on a Guest Account first.\n"
        )

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(internal_dir + internal_name, patched)
            zf.writestr("README_INSTALL.txt", readme_text)

        size_kb = max(1, os.path.getsize(zip_path) // 1024)
        packs.append({
            "id": pack_id,
            "name": raw_name,
            "category": category,
            "obVersion": ob_ver,
            "size": f"{size_kb} KB",
            "platform": platform_label,
            "swapsCount": applied_swaps,
            "updatedAt": now_iso,
            "description": f"{ob_ver} Auto-Compiled Glitch Pack ({applied_swaps} swap) • Guest-Test First",
            "url": f"https://github.com/{REPO_OWNER}/{REPO_NAME}/releases/download/{RELEASE_TAG}/{zip_filename}",
        })
        print(f"[BUILT] {zip_filename} ({size_kb} KB)")

    report["builtCount"] = len(packs)
    save_outputs(packs, report)
    print(f"[DONE] Built {len(packs)} ZIPs, skipped {report['skippedCount']}.")


def save_outputs(packs: list[dict], report: dict):
    with open("public/packs.json", "w", encoding="utf-8") as f:
        json.dump(packs, f, indent=2)
    with open("public/build_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)


if __name__ == "__main__":
    compile_all_zips()
