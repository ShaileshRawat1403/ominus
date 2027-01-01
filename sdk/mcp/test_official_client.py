"""Optional conformance smoke using the official MCP Python SDK, not a runtime dependency."""
import asyncio,json,pathlib,sys,importlib.metadata
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT=pathlib.Path(__file__).resolve().parents[2]
async def main():
 async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(ROOT/"sdk/mcp/server.py")])) as (read,write):
  async with ClientSession(read,write) as session:
   info=await session.initialize()
   catalog=await session.list_tools()
   assert len(catalog.tools)==4
   w=json.loads((ROOT/"examples/typed-workflow.json").read_text())
   result=await session.call_tool("ominus_plan",{"workflow":w})
   assert not result.isError and result.structuredContent["ok"] and len(result.structuredContent["requests"])==3
   print(f"Official MCP Python SDK {importlib.metadata.version('mcp')} PASS; negotiated {info.protocolVersion}; listed and called real native planner.")
asyncio.run(main())
