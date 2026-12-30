"""Read-only, bounded local inventory. Never execute discovered programs or access APIs."""
from __future__ import annotations
import os, sys, re, json, sqlite3, time, hashlib, ctypes
from pathlib import Path
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from contextlib import closing
from itertools import islice
from . import VERSION, BASELINE, BASELINE_COMMIT

MAX_JSON=2*1024*1024
MAX_DIR=300
BRIDGE="TelemetryBridge_AutoGate_v05_EHSI.lua"
@dataclass
class Row:
    group: str
    name: str
    status: str
    path: str = ""
    detail: str = ""
    evidence: dict = field(default_factory=dict)

def read_small(p, limit=MAX_JSON):
    with p.open("rb") as f:
        b=f.read(limit+1)
    if len(b)>limit: raise ValueError("File exceeds inspection limit")
    return b.decode("utf-8-sig",errors="replace")
def unique(paths):
    result=[]; seen=set()
    for p in paths:
        if not p: continue
        try:
            p=Path(p).expanduser().resolve(); key=os.path.normcase(str(p))
            if key not in seen: result.append(p); seen.add(key)
        except (OSError,RuntimeError,ValueError): continue
    return result
def children(path,limit=MAX_DIR):
    try:
        with os.scandir(path) as entries:
            return [Path(e.path) for e in islice(entries,limit) if e.is_dir(follow_symlinks=False)]
    except OSError: return []
def file_ok(p):
    try:return p.is_file()
    except OSError:return False
def drive_roots():
    if os.name!="nt":return []
    mask=ctypes.windll.kernel32.GetLogicalDrives()
    # Fixed local disks only; no network or removable drive scans.
    return [Path(f"{chr(65+i)}:/") for i in range(26) if mask&(1<<i)
            and ctypes.windll.kernel32.GetDriveTypeW(f"{chr(65+i)}:\\")==3]
def steam_libraries(roots):
    steam=[]
    for root in roots:
        steam += [root/"SteamLibrary",root/"Steam",root/"Program Files (x86)"/"Steam",root/"Program Files"/"Steam"]
    if os.name=="nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as k:
                steam.append(Path(winreg.QueryValueEx(k,"SteamPath")[0]))
        except OSError: pass
    for path in list(steam):
        vdf=path/"steamapps"/"libraryfolders.vdf"
        if file_ok(vdf):
            try:
                for match in re.finditer(r'"path"\s+"([^"]+)"',read_small(vdf)):
                    # Steam VDF escapes Windows separators.
                    steam.append(Path(match.group(1).replace("\\\\","\\")))
            except (OSError,ValueError): pass
    return unique(steam)
def is_xplane(root):
    return file_ok(root/"X-Plane.exe") or file_ok(root/"X-Plane-x86_64") or (root/"X-Plane.app").is_dir()
def discover_xplane(manual=(), roots=None, profile=None):
    roots=list(drive_roots() if roots is None else roots)
    paths=list(manual)
    profile=Path(profile or os.environ.get("LOCALAPPDATA",Path.home()))
    for base in [profile,Path.home()/"AppData"/"Local"]:
        p=base/"x-plane_install_12.txt"
        if file_ok(p):
            try:paths += [Path(line.strip().strip('"')) for line in read_small(p).splitlines() if line.strip()]
            except (OSError,ValueError):pass
    for root in roots:
        root=Path(root)
        paths += [root/"X-Plane 12",root/"X-Plane 12 LAB",root/"SteamLibrary"/"steamapps"/"common"/"X-Plane 12"]
        for parent in (root,root/"Games",root/"Simulators",root/"FlightSim"):
            paths += [p for p in children(parent) if "x-plane" in p.name.lower() or "xplane" in p.name.lower()]
    for lib in steam_libraries([Path(p) for p in roots]):
        paths += [lib/"steamapps"/"common"/"X-Plane 12"]
    return [p for p in unique(paths) if is_xplane(p)]
def first_file(paths):
    return next((p for p in unique(paths) if file_ok(p)),None)
def profile_mode(local):
    p=local/"UniversalGAEHSI_v073"/"data_mode.json"
    try:
        d=json.loads(read_small(p))
        if type(d.get("schema")) is int and d["schema"]==1 and d.get("mode") in ("native","hybrid") and type(d.get("native_radio_authorized")) is bool:
            return d["mode"],d["native_radio_authorized"]
    except (OSError,ValueError,AttributeError):pass
    return None,None

def simulator_rows(root):
    label="X-Plane"
    path=str(root)
    version="Unverified (executable presence only)"
    log=root/"Log.txt"
    if file_ok(log):
        try:
            with log.open("rb") as f: start=f.read(8192).decode("utf-8",errors="replace")
            m=re.search(r"X-Plane\s+(?:version\s+)?(12[.\d]+(?:[a-z]\d+)?)",start,re.I)
            if m: version=m[1]+" (Log.txt; may be from earlier run)"
        except OSError:pass
    rows=[Row(label,"Simulator installation","DETECTED",path,version)]
    items={
        "Global airport data":[root/"Global Scenery"/"Global Airports"/"Earth nav data"/"apt.dat",root/"Custom Scenery"/"Global Airports"/"Earth nav data"/"apt.dat",root/"Resources"/"default scenery"/"default apt dat"/"Earth nav data"/"apt.dat"],
        "Radio navigation data":[root/"Custom Data"/"earth_nav.dat",root/"Resources"/"default data"/"earth_nav.dat"],
        "IFR fixes":[root/"Custom Data"/"earth_fix.dat",root/"Resources"/"default data"/"earth_fix.dat"],
        "Airways":[root/"Custom Data"/"earth_awy.dat",root/"Resources"/"default data"/"earth_awy.dat"],
        "Scenery priority list":[root/"Custom Scenery"/"scenery_packs.ini"],
        "FlyWithLua bridge":[root/"Resources"/"plugins"/"FlyWithLua"/"Scripts"/BRIDGE],
    }
    for name,paths in items.items():
        p=first_file(paths)
        detail="File present; contents / runtime not validated" if p else "Not found in known locations"
        if name=="Radio navigation data":detail+="; licence authorization not established by presence"
        rows.append(Row(label,name,"PRESENT" if p else "MISSING",str(p or paths[0]),detail))
    lua=root/"Resources"/"plugins"/"FlyWithLua"
    rows.append(Row(label,"FlyWithLua plugin","PRESENT" if lua.is_dir() else "MISSING",str(lua),"Directory presence only; load status unverified"))
    scripts=lua/"Scripts"
    try:
        with os.scandir(scripts) as es:
            matches=[Path(e.path).name for e in islice(es,MAX_DIR) if e.is_file(follow_symlinks=False) and "telemetrybridge" in e.name.lower() and e.name.lower().endswith(".lua")]
        if len(matches)>1:rows.append(Row(label,"Potential bridge duplicates","REVIEW",str(scripts),", ".join(sorted(matches))))
    except OSError:pass
    for name,detail in [("Native basemap","Not implemented in EHSI 0.8.0"),("Native terrain","DSF provider not enabled; datum unverified"),("Native airspace","Native fallback not implemented")]:
        rows.append(Row(label,name,"UNAVAILABLE",path,detail))
    return rows

def discover_ehsi(explicit,roots,local):
    paths=list(explicit)
    dirs=[Path.home()/"Downloads",local/"UniversalGAEHSI"]
    for drive in roots:
        dirs.extend([drive/"Downloads",drive/"UniversalGAEHSI"])
    # Deliberately bounded: two product-name levels, no recursive disk crawls.
    for base in dirs:
        for p in children(base):
            if "universal" in p.name.lower() and "ehsi" in p.name.lower() and "setup" not in p.name.lower() and "inspector" not in p.name.lower():
                paths.append(p)
                paths.extend(c for c in children(p) if "ehsi" in c.name.lower())
    found=[]
    for p in unique(paths):
        for q in unique([p,p/"Universal_GA_EHSI"]):
            try:
                with os.scandir(q) as es:
                    manifests=[Path(e.path) for e in islice(es,MAX_DIR) if e.name.startswith("Universal_GA_EHSI_Manifest_v") and e.name.endswith(".json") and e.is_file(follow_symlinks=False)]
                for m in manifests:found.append(m)
            except OSError:pass
    return unique(found)
def manifest_row(p):
    try:
        d=json.loads(read_small(p));v=d.get("version")
        if not isinstance(v,str) or not re.fullmatch(r"\d+\.\d+\.\d+",v):raise ValueError("Version field missing")
        status="PRESENT";detail=f"Declared version {v}; manifest presence only; runtime unverified"
        if v!=BASELINE:status="REVIEW";detail+="; differs from frozen 0.8.0"
        elif d.get("base_version")!="0.7.9":status="REVIEW";detail+="; unexpected base version"
        else:
            files=d.get("files",{}); ext=f"Universal_GA_EHSI_v{v}_External.py"
            info=files.get(ext,{})
            q=p.parent/ext
            if not file_ok(q):status="REVIEW";detail+="; main source missing"
            elif q.stat().st_size>MAX_JSON:status="REVIEW";detail+="; source exceeds inspection limit"
            elif hashlib.sha256(q.read_bytes()).hexdigest()!=info.get("sha256"):status="REVIEW";detail+="; main source hash mismatch"
            else:detail+="; main source hash matches local manifest (not authenticated)"
        return Row("Components","EHSI application",status,str(p),detail,{"version":v})
    except (ValueError,OSError,AttributeError,TypeError):return Row("Components","EHSI application","UNVERIFIED",str(p),"Unreadable or invalid manifest")
def runtime_row(name,p,marker=None):
    exists=file_ok(p)
    detail="Executable detected; not executed, dependencies not tested" if exists else "Executable not found"
    if marker:detail+="; setup marker "+("present" if file_ok(marker) else "absent")
    return Row("Components",name,"PRESENT" if exists else "MISSING",str(p),detail)

def columns(db,table):
    return {r[1] for r in db.execute('PRAGMA table_info("'+table+'")')}
SCHEMAS={
 "openaip":{"features":{"country","category","id","name","geometry","fetched"},"metadata":{"key","value"}},
 "geodata":{"features":{"id","wkb","layer","scale","name","kind","properties"},"feature_rtree":{"id","minx","maxx","miny","maxy"},"metadata":{"key","value"},"datasets":{"dataset"}},
 "gpkg":{"gpkg_geometry_columns":{"table_name","column_name","srs_id"},"gpkg_contents":{"table_name","data_type"}},
 "terrain":{"tiles":{"id","path","west","north"},"bounds":{"id","west","east","south","north"},"metadata":{"key","value"}},
}
def db_inspect(kind,p):
    names={"openaip":"OpenAIP","geodata":"Natural Earth / GeoData","gpkg":"Natural Earth / GeoPackage","terrain":"Sonny Terrain"}
    name=names[kind]
    if not p:return Row("Reference database",name,"MISSING",detail="No database at known candidates; browse to select")
    p=Path(p)
    if not file_ok(p):return Row("Reference database",name,"MISSING",str(p),"Selected file not found")
    def signature():
        st=p.stat();return (st.st_size,st.st_mtime_ns)
    def active():
        return any(x.is_file() and x.stat().st_size>0 for x in [Path(str(p)+"-wal"),Path(str(p)+"-journal")])
    try:
        # immutable mode avoids creating SHM/journal files. Never inspect a DB with active sidecars.
        if active():return Row("Reference database",name,"UNVERIFIED",str(p),"Active WAL/journal; close data importer and retry")
        sig=signature()
        with closing(sqlite3.connect(p.resolve().as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as db:
            db.execute("PRAGMA query_only=ON"); db.execute("PRAGMA trusted_schema=OFF")
            stop=time.monotonic()+3
            db.set_progress_handler(lambda: int(time.monotonic()>stop),10000)
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            missing=[table+"."+col for table,cols in SCHEMAS[kind].items() for col in sorted(cols-columns(db,table))]
            if missing:return Row("Reference database",name,"REVIEW",str(p),"Missing expected columns: "+", ".join(missing))
            evidence={"size_bytes":sig[0]}
            if kind=="openaip":
                counts=dict(db.execute("SELECT category,count(*) FROM features GROUP BY category"))
                evidence.update(counts=counts,countries=db.execute("SELECT count(DISTINCT country) FROM features").fetchone()[0],oldest_fetch=db.execute("SELECT min(fetched) FROM features").fetchone()[0])
                indexed={"feature_rtree","feature_bounds"}<=tables
                evidence["spatial_index_present"]=indexed
                if indexed and (not {"fid","min_lon"}<=columns(db,"feature_rtree") or not {"fid","country","category","id"}<=columns(db,"feature_bounds")):
                    return Row("Reference database",name,"REVIEW",str(p),"Indexed OpenAIP tables do not match expected columns",evidence)
                detail=f"{sum(counts.values()):,} features · {evidence['countries']} countries · index {'present' if indexed else 'legacy / absent'}"
            elif kind=="geodata":
                meta=dict(db.execute("SELECT key,value FROM metadata WHERE key IN ('schema_version','crs')"))
                evidence.update(meta)
                if meta.get("schema_version")!="1" or meta.get("crs")!="EPSG:4326":return Row("Reference database",name,"REVIEW",str(p),"GeoData schema version / CRS differs from frozen EHSI expectation",evidence)
                if not db.execute("SELECT 1 FROM features WHERE layer='land' AND scale=10 LIMIT 1").fetchone():return Row("Reference database",name,"REVIEW",str(p),"Required 10m land layer not found",evidence)
                counts=dict(db.execute("SELECT printf('%s / %s',layer,scale),count(*) FROM features GROUP BY layer,scale"))
                evidence.update(counts=counts);detail=f"{sum(counts.values()):,} features · {len(counts)} layer/scale pairs"
            elif kind=="gpkg":
                layers=db.execute("SELECT table_name,column_name,srs_id FROM gpkg_geometry_columns LIMIT 501").fetchall()
                evidence.update(layers=layers[:500]);detail=f"{len(layers)}{'+' if len(layers)==501 else ''} registered geometry layers (sample capped)"
            else:
                count=db.execute("SELECT count(*) FROM tiles").fetchone()[0]
                extent=db.execute("SELECT min(west),min(south),max(east),max(north) FROM bounds").fetchone()
                checked=missing_rasters=missing_levels=unsafe=0
                for (rel,) in db.execute("SELECT path FROM tiles LIMIT 5001"):
                    if checked>=5000:break
                    checked+=1
                    q=(p.parent/str(rel)).resolve()
                    if q.parent!=(p.parent/"Tiles").resolve():unsafe+=1;continue
                    if not file_ok(q):missing_rasters+=1
                    for f in (3,9,27,81):
                        if not file_ok(q.with_name(q.stem+f"_max{f}.tif")):missing_levels+=1
                evidence.update(tile_count=count,extent_wsen=extent,checked_paths=checked,missing_base_rasters=missing_rasters,missing_pyramids=missing_levels,unsafe_paths=unsafe)
                detail=f"{count:,} tiles · {checked} checked · {missing_rasters} missing base · {missing_levels} missing pyramid files · {unsafe} unsafe paths"
            if active() or signature()!=sig: return Row("Reference database",name,"UNVERIFIED",str(p),"Database changed during inspection; retry after importer closes")
            incomplete=kind=="terrain" and (missing_rasters or missing_levels or unsafe or checked<count)
            empty=(kind=="openaip" and not counts) or (kind=="geodata" and not counts) or (kind=="gpkg" and not layers) or (kind=="terrain" and not count)
            return Row("Reference database",name,"REVIEW" if incomplete or empty else "SCHEMA OK",str(p),detail+"; geometry/datum/licence not validated",evidence)
    except (sqlite3.Error,OSError,ValueError,TypeError,RuntimeError) as e:
        return Row("Reference database",name,"UNVERIFIED",str(p),f"Inspection incomplete ({type(e).__name__}); no data modified")

def scan(mode="native",xplane=(),ehsi=(),overrides=None,roots=None,local=None,started=None):
    if mode not in ("native","hybrid"):raise ValueError("Invalid mode")
    roots=[Path(p) for p in (drive_roots() if roots is None else roots)]
    local=Path(local or os.environ.get("LOCALAPPDATA",Path.home()))
    overrides=overrides or {}
    found=discover_xplane(xplane,roots,local)
    rows=[]
    if not found:rows.append(Row("X-Plane","Simulator installation","MISSING",detail="Browse to X-Plane root; discovery is bounded"))
    for p in unique(xplane):
        if p not in found:rows.append(Row("X-Plane","Manual location","REVIEW",str(p),"No X-Plane executable detected"))
    for p in found:rows+=simulator_rows(p)
    manifests=discover_ehsi(ehsi,roots,local)
    rows.extend(manifest_row(p) for p in manifests)
    if not manifests:rows.append(Row("Components","EHSI application","MISSING",detail="Browse to extracted EHSI application folder"))
    base=local/"UniversalGAEHSI"
    rows.append(Row("Components","Manager Python","DETECTED",sys.executable,sys.version.split()[0]+" (current process)"))
    rows.append(runtime_row("Desktop runtime",base/"DesktopRuntime"/"Scripts"/"python.exe",base/"DesktopRuntime"/".ready-v0.6.0"))
    stored,radio=profile_mode(local)
    rows.append(Row("Components","Existing EHSI mode preference","PRESENT" if stored else "UNVERIFIED",detail=f"{stored or 'not found/invalid'}; native radio permission flag: {radio}; preview does not modify preference"))
    if mode=="native":
        for name in ["OpenAIP","Natural Earth / GeoData","Natural Earth / GeoPackage","Sonny Terrain","OPERA Weather","NOAA SIGMET","OPERA runtime","Terrain runtime"]:
            rows.append(Row("Reference database" if name in ["OpenAIP","Natural Earth / GeoData","Natural Earth / GeoPackage","Sonny Terrain"] else "Online / runtime",name,"EXCLUDED",detail="Native mode: external provider not inspected"))
    else:
        candidates={
            "openaip":[r/"OpenAIP"/"Database"/"openaip.sqlite3" for r in roots]+[p/"Output"/"UniversalGAEHSI"/"openaip.sqlite3" for p in found],
            "geodata":[r/"GeoData"/"Database"/"geodata.sqlite3" for r in roots],
            "gpkg":[r/"GeoData"/"Sources"/"NaturalEarth"/"natural_earth_vector.gpkg" for r in roots]+[r/"Downloads"/"NaturalEarth"/"packages"/"natural_earth_vector.gpkg" for r in roots],
            "terrain":[r/"TerrainData"/"Database"/"terrain.sqlite3" for r in roots],
        }
        for kind,paths in candidates.items():
            selected=Path(overrides[kind]) if overrides.get(kind) else first_file(paths)
            row=db_inspect(kind,selected)
            # A discovered alternative location is not implicitly configured in the frozen instrument.
            row.evidence["candidate_only"]=True
            rows.append(row)
        opera=base/"Opera078"/"venv"; old=base/"Research077"/"venv"
        chosen=opera if file_ok(opera/".ready-078") else old
        rows.append(runtime_row("OPERA runtime",chosen/"Scripts"/"python.exe",chosen/".ready-078" if chosen==opera else None))
        rt=first_file([r/"TerrainData"/"Importer"/"runtime_v1.0.0"/"Scripts"/"python.exe" for r in roots])
        rows.append(runtime_row("Terrain runtime",rt) if rt else Row("Components","Terrain runtime","MISSING",detail="Known runtime not found"))
        for name,detail in [("OPERA Weather","Personal MeteoGate key may be required; not read or tested"),("NOAA SIGMET","Public data API; not contacted")]:
            rows.append(Row("Online / runtime",name,"NOT TESTED",detail=detail))
    return {"manager_version":VERSION,"instrument_baseline":BASELINE,"baseline_commit":BASELINE_COMMIT,"utc":datetime.now(timezone.utc).isoformat(),"preview_mode":mode,"existing_mode":stored,"read_only":True,"simulator_live_tested":False,"rows":[asdict(r) for r in rows]}
