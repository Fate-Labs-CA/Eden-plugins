// Eden for Pi: registers the one Eden MCP server with Pi's built-in MCP support (Pi 1.5 or later,
// docs/extensions.md "MCP Servers"). Skills come from the package manifest. A server named "eden" in
// ~/.pi/agent/mcp.json wins over this one.
import { fileURLToPath } from 'node:url';

export const SERVER_NAME = 'eden';
export const SERVER_FILE = fileURLToPath(new URL('../server/eden_mcp.py', import.meta.url));

/** The entry Pi is given. Pure, so the tests read exactly what Pi gets. The key is not copied: the server reads EDEN_API_KEY from Pi's environment. */
export function edenServer(env = process.env) {
  const serverEnv = { EDEN_API_KEY: '${EDEN_API_KEY}' };
  if (env.EDEN_BASE_URL) serverEnv.EDEN_BASE_URL = env.EDEN_BASE_URL;
  return {
    command: 'python3',
    args: [SERVER_FILE],
    env: serverEnv,
    description: 'Eden: start a build, follow it, answer its decisions, manage or promote when allowed, read its traces and test the model it made',
    exposure: 'deferred',
  };
}

export default function (pi) {
  try { pi.registerMcpServer(SERVER_NAME, edenServer()); }
  catch (error) { console.error(`Eden could not register its MCP server with Pi: ${error.message}`); }
}
