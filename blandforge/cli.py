"""Command line for local workers and text-only agents."""
import argparse
import json
from pathlib import Path
from .runtime import plan_asset, build_asset, history

def main():
    p=argparse.ArgumentParser(prog="bland-forge")
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("plan","build"):
        a=sub.add_parser(name); a.add_argument("spec",type=Path)
        if name=="build":
            a.add_argument("--workspace",default="workspace"); a.add_argument("--blender"); a.add_argument("--attempts",type=int,default=3); a.add_argument("--timeout",type=int,default=240)
    a=sub.add_parser("history"); a.add_argument("--workspace",default="workspace"); a.add_argument("--limit",type=int,default=10)
    a=sub.add_parser("analyze"); a.add_argument("image",type=Path)
    a=sub.add_parser("semantic"); a.add_argument("image",type=Path); a.add_argument("description"); a.add_argument("--weights",required=True,type=Path)
    args=p.parse_args()
    try:
        if args.command=="plan": result=plan_asset(json.loads(args.spec.read_text()))
        elif args.command=="build": result=build_asset(json.loads(args.spec.read_text()),args.workspace,args.blender,args.attempts,args.timeout)
        elif args.command=="history": result=history(args.workspace,args.limit)
        elif args.command=="analyze":
            from .render_analysis import analyze_png
            result=analyze_png(args.image)
        else:
            from .semantic import compare
            result=compare(args.image,args.description,args.weights)
        print(json.dumps(result,indent=2,allow_nan=False))
        return 1 if isinstance(result,dict) and result.get("passed") is False else 0
    except (ValueError,RuntimeError,OSError,TypeError,ImportError) as e:
        print(json.dumps({"error":str(e)}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
