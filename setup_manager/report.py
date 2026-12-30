"""Explicit exports, never overwrite existing files."""
import csv,json
def write_report(path,report):
    if path.suffix.lower() not in (".json",".csv"):raise ValueError("Use .json or .csv")
    with path.open("x",encoding="utf-8-sig" if path.suffix.lower()==".csv" else "utf-8",newline="") as f:
        if path.suffix.lower()==".json":json.dump(report,f,indent=2,ensure_ascii=False)
        else:
            fields=["manager_version","instrument_baseline","utc","preview_mode","group","name","status","path","detail","evidence"]
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            def safe(v):
                # Prevent spreadsheet formula injection from untrusted filenames / DB labels.
                return "'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v
            for row in report["rows"]:
                d={k:report[k] for k in fields[:4]};d.update(row);d["evidence"]=json.dumps(d["evidence"],ensure_ascii=False)
                w.writerow({k:safe(v) for k,v in d.items()})
