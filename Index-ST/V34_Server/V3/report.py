"""Read-only comparison export. Pending exits stay explicitly unpriced."""
from .runtime import database
import argparse,csv,json,sqlite3
from pathlib import Path


def comparisons(db,day):
    fills={}
    for (row,) in db.execute("SELECT payload FROM events WHERE substr(json_extract(payload,'$.time'),1,10)=? ORDER BY seq",(day,)):
        r=json.loads(row)
        if r["kind"] in ("ENTRY","FOLLOWUP"):
            fills[r["trade"]]=r["position"]
        elif r["kind"]=="EXIT":
            fills[r["trade"]]["legs"][r["policy"]].update(price=r["bid"],exit=r["time"],reason=r["reason"],net=r["net"])
    for row, in db.execute("SELECT payload FROM snapshots"):
        snapshot=json.loads(row)
        if snapshot["day"]==day:
            fills.update(snapshot["records"])
    for uid,p in fills.items():
        dual=p["legs"]["DUAL"].get("net")
        for mode,leg in p["legs"].items():
            after=leg.get("post_high")
            net=leg.get("net")
            yield dict(trade=uid,policy=mode,contract=p["symbol"],entry_IST=p["entry"],exit_IST=leg.get("exit"),
                       premium=p["ask"]/100,low=p["low"]/100,stop=p["sl"]/100,risk=p["risk"]/100,
                       spot=p["spot"],spot_sl=p["spot_sl"],spot_best=p["spot_best"],spot_worst=p["spot_worst"],
                       score=p["score"],qty=p["qty"],exit_bid=leg.get("price",0)/100 if net is not None else None,
                       reason=leg.get("reason",leg.get("pending","OPEN")),net=net,
                       dual_minus_policy=round(dual-net,2) if net is not None and dual is not None else None,
                       realized_R=round((leg["price"]-p["ask"])/p["risk"],4) if net is not None else None,
                       post_exit_high=after/100 if after else None,
                       later_1R=int(after>=p["ask"]+p["risk"]) if after else None,
                       later_2R=int(after>=p["ask"]+2*p["risk"]) if after else None)


def export(db,day,output):
    records=list(comparisons(db,day))
    if not records:
        return
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile("w",dir=output.parent,encoding="utf-8-sig",delete=False,newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    Path(stream.name).replace(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("day")
    parser.add_argument("output")
    args=parser.parse_args()
    db=sqlite3.connect(database().resolve().as_uri()+"?mode=ro",uri=True)
    records=list(comparisons(db,args.day))
    if not records:
        raise SystemExit("No fills for this session.")
    with open(args.output,"x",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
