// Optional one-way channel, started only by the player's authorized MCP config.
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
const mcp = new Server({name:"dcs-inbox",version:"1.0.0"},{
  capabilities:{experimental:{"claude/channel":{}}}
});
let worker;
mcp.oninitialized = () => {
  if (process.env.DCS_AGENT_METHOD !== "next_turn" || !process.env.DCS_PAIR_DIR) return;
  worker = spawn(process.env.DCS_BRIDGE_PYTHON,
    [fileURLToPath(new URL("./client.py",import.meta.url)),"next_turn"],
    {stdio:["ignore","pipe","inherit"],shell:false});
  createInterface({input:worker.stdout}).on("line",async content=>{
    if (!/^\[DCS\] Inbox b[a-f0-9]{16}\/d[a-f0-9]{16} \(\d+\)\. Check current session before acting\.$/.test(content)) return;
    await mcp.notification({method:"notifications/claude/channel",params:{content,meta:{source:"dcs"}}});
  });
};
mcp.onclose = () => worker?.kill();
await mcp.connect(new StdioServerTransport());
