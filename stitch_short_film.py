import json
from pathlib import Path

def main():
    manifest_path = Path("shot_manifest.json")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(f"Loaded manifest: {data.get('title')} | shots: {len(data.get('shots', []))}")

if __name__ == "__main__":
    main()
