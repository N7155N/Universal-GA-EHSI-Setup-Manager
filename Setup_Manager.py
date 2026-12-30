"""Universal GA EHSI Setup & Data Manager — independent read-only foundation."""
import argparse,json
from pathlib import Path
from setup_manager import VERSION

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("--scan",action="store_true",help="Run headless inventory; print JSON to stdout")
    p.add_argument("--mode",choices=["native","hybrid"],default="native")
    p.add_argument("--xplane-root",action="append",default=[])
    p.add_argument("--ehsi-root",action="append",default=[])
    for name in ("openaip","geodata","gpkg","terrain"):p.add_argument("--"+name)
    p.add_argument("--report",type=Path,help="Write a new JSON/CSV report (only with --scan)")
    args=p.parse_args()
    if args.scan:
        from setup_manager.inventory import scan
        from setup_manager.report import write_report
        data=scan(args.mode,args.xplane_root,args.ehsi_root,{k:getattr(args,k) for k in ("openaip","geodata","gpkg","terrain")})
        if args.report:write_report(args.report,data)
        else:print(json.dumps(data,indent=2,ensure_ascii=True))
    else:
        if args.report or args.xplane_root or args.ehsi_root or args.mode!="native" or any(getattr(args,k) for k in ("openaip","geodata","gpkg","terrain")):p.error("CLI inventory options require --scan; use GUI controls otherwise")
        from setup_manager.gui import launch
        try:launch()
        except Exception as e:
            import tkinter
            if isinstance(e,tkinter.TclError):p.exit(1,"Desktop unavailable; use --scan for JSON inventory.\n")
            raise
if __name__=="__main__":main()
