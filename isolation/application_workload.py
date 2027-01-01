"""Ordinary inventory-like application fixture, no model or workflow builder.
A narrow application operation uses the same sealed transport and Blood kernel.
"""
import json,sys,os
channel.initialize()
for line in sys.stdin:
    q=json.loads(line);kind=q["action"]
    if kind=="record":
        result=channel.tool("propose",key=q["key"],service="artifact@1",verb="publish",arguments={"value":q["value"]})
    elif kind=="commit":
        result=channel.tool("execute",operation=q["id"])
    elif kind=="status":
        result=channel.tool("status",operation=q["id"])
    else:raise ValueError("unsupported application action")
    print(json.dumps(result),flush=True)
