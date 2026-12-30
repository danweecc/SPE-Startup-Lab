"""Export and restore complete offline AUTO EEPROMs in separate workspaces."""
import argparse
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from auto_workspace import Workspace
from flash import catalog
from recovery import pack, unpack


def export(folder, profile, archive):
    if profile not in range(len(catalog())):
        raise ValueError("Unknown AUTO profile")
    if not (folder / f"auto-{profile:02d}.sqlite3").is_file():
        raise FileNotFoundError(folder)
    source = Workspace(folder, profile, catalog()[profile]["name"])
    if source.image is None:
        raise ValueError("No saved EEPROM")
    with archive.open("xb") as dst:
        dst.write(pack((profile, 0, source.image)))
    if unpack(archive.read_bytes()) != (profile, 0, source.image):
        raise ValueError("Snapshot readback failed")
    return sha256(source.image).hexdigest()


def restore(archive, destination):
    profile, _, image = unpack(archive.read_bytes())
    destination.mkdir(exist_ok=False)
    name = catalog()[profile]["name"]
    workspace = Workspace(destination, profile, name)
    workspace.checkpoint(SimpleNamespace(ee=image, changes=[]))
    if Workspace(destination, profile, name).image != image:
        raise ValueError("Restored EEPROM readback failed")
    return sha256(image).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    save = commands.add_parser("export")
    save.add_argument("folder", type=Path)
    save.add_argument("profile", type=int, choices=range(len(catalog())))
    save.add_argument("archive", type=Path)
    load = commands.add_parser("restore")
    load.add_argument("archive", type=Path)
    load.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.op == "export":
        print(export(args.folder, args.profile, args.archive))
    else:
        print(restore(args.archive, args.destination))
