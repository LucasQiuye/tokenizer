import type { Connect, Plugin } from "vite";
import { rpcHandler } from "./handler";

function readBody(req: Connect.IncomingMessage): Promise<Buffer | undefined> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk: Buffer) => chunks.push(Buffer.from(chunk)));
    req.on("end", () => resolve(chunks.length ? Buffer.concat(chunks) : undefined));
    req.on("error", reject);
  });
}

function rpcMiddleware(): Connect.NextHandleFunction {
  return async (req, res, next) => {
    if (!req.url?.startsWith("/rpc")) {
      next();
      return;
    }

    try {
      const headers = new Headers();
      for (const [key, value] of Object.entries(req.headers)) {
        if (value !== undefined) {
          headers.set(key, Array.isArray(value) ? value.join(",") : value);
        }
      }

      const url = new URL(req.url, `http://${req.headers.host ?? "localhost"}`);
      const body = await readBody(req);
      const request = new Request(url, {
        method: req.method,
        headers,
        body: body ? new Uint8Array(body) : undefined,
      });

      const { matched, response } = await rpcHandler.handle(request, { prefix: "/rpc" });
      if (!matched) {
        next();
        return;
      }

      res.statusCode = response.status;
      response.headers.forEach((value, key) => res.setHeader(key, value));
      res.end(Buffer.from(await response.arrayBuffer()));
    } catch (error) {
      next(error as Error);
    }
  };
}

export function orpcPlugin(): Plugin {
  return {
    name: "tokenizer-orpc-api",
    configureServer(server) {
      server.middlewares.use(rpcMiddleware());
    },
    configurePreviewServer(server) {
      server.middlewares.use(rpcMiddleware());
    },
  };
}
