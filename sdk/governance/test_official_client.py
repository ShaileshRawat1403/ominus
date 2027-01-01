"""Optional actual official MCP client integration test."""
import asyncio,importlib.metadata,pathlib,sys,tempfile
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from demo import initialize
from gateway import Gateway
HERE=pathlib.Path(__file__).resolve().parent
async def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=initialize(pathlib.Path(tmp)/"private")
        g=Gateway(root)
        async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(HERE/"mcp_gateway.py"),"--data",str(root),"--principal","agent"])) as (read,write):
            async with ClientSession(read,write) as s:
                info=await s.initialize()
                assert len((await s.list_tools()).tools)==3
                a=await s.call_tool("ominus_propose",{"key":"official","service":"artifact@1","verb":"publish","arguments":{"value":"official client"}})
                assert not a.isError and a.structuredContent["state"]=="approval_required"
                op=a.structuredContent["id"]
                b=await s.call_tool("ominus_execute",{"operation":op})
                assert b.structuredContent["state"]=="approval_required"
                d=g.review(op);g.approve(op,d["request_digest"],d["policy_digest"])
                b=await s.call_tool("ominus_execute",{"operation":op})
                assert b.structuredContent["state"]=="committed" and b.structuredContent["receipt"]["outcome"]=="ok"
                assert len(list((root/"artifacts").glob("*.json")))==1
                print(f"Official MCP SDK {importlib.metadata.version('mcp')} PASS: {info.protocolVersion}, mediated approval and real artifact receipt.")
asyncio.run(main())
