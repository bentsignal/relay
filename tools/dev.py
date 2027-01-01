"""Keeps the list of builds to try, for tools/dev.sh. FOLDER has the lists, if there were any, and open.json.

    python tools/dev.py begin FOLDER PR                  makes this.json, and says which version is next
    python tools/dev.py list FOLDER PR VERSION PACKAGE   puts the build on the list, and takes closed ones off
    python tools/dev.py say FOLDER                       prints the list

Builds to try are versions 0.0.N, counted up across all of them; engine/builds.blood reads the list.
Windows' builds are on dev.json, the Mac's on dev.osx.json (RELAY_DEV_LIST names the one to change); both
count from the higher of the two, so a version is one build on either; tools/dev.sh gives both systems' builds of
a commit the same one. Each build also names the commit it was
made from, which is how Update all tells that a Windows build and a Mac build are the same.
"""
import hashlib, json, os, subprocess, sys, time

what, folder = sys.argv[1:3]
LISTS = ("dev.json", "dev.osx.json")
name = os.environ.get("RELAY_DEV_LIST", "dev.json")
assert name in LISTS, name
at = lambda name: os.path.join(folder, name)

def read(name, otherwise):
    if not os.path.exists(at(name)): return otherwise
    with open(at(name), encoding="utf-8") as f: return json.load(f)

def write(name, value):
    with open(at(name), "w", encoding="utf-8", newline="\n") as f: json.dump(value, f, indent=1, ensure_ascii=False)

feed = read(name, {"last": 0, "builds": []})
last = max(read(n, {}).get("last", 0) for n in LISTS)
titles = {p["number"]: p["title"] for p in read("open.json", [])}
titles[0] = "main"
commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()

if what == "begin":
    pr = int(sys.argv[3])
    write("this.json", {"pr": pr, "title": titles[pr], "commit": commit})
    print(f"0.0.{last + 1}")
elif what == "list":
    pr, version, package = int(sys.argv[3]), sys.argv[4], sys.argv[5]
    data = open(package, "rb").read()
    builds = [b for b in feed["builds"] if b["pr"] in titles and b["pr"] != pr]
    for b in builds: b["title"] = titles[b["pr"]]
    builds.append({"pr": pr, "title": titles[pr], "version": version, "file": os.path.basename(package),
                   "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "made": int(time.time()), "commit": commit})
    write(name, {"last": int(version.split(".")[-1]), "builds": builds})
else:
    for b in reversed(feed["builds"]): print(f"{'main' if b['pr'] == 0 else '#%d' % b['pr']}\t{b['title']}\t(build {b['version'].split('.')[-1]})")
