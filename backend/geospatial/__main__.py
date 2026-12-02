import argparse
from .pipeline import terrain, load_zones
from .sar import detect

p = argparse.ArgumentParser(description="Process local, georeferenced study inputs.")
sub = p.add_subparsers(dest="action", required=True)
dem = sub.add_parser("terrain")
for field in ["zones", "dem", "output"]:
    dem.add_argument(field)
sar = sub.add_parser("sar")
for field in ["before", "after", "output"]:
    sar.add_argument(field)
sar.add_argument("--permanent-water")
sar.add_argument("--threshold", type=float, default=-17)
args = p.parse_args()
if args.action == "terrain":
    terrain(load_zones(args.zones), args.dem, args.output)
else:
    detect(args.before, args.after, args.output, args.permanent_water, args.threshold)
