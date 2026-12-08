import { createORPCClient } from "@orpc/client";
import { RPCLink } from "@orpc/client/fetch";
import type { ContractRouterClient } from "@orpc/contract";
import type { contract } from "../shared/contract";

const link = new RPCLink({
  url: `${window.location.origin}/rpc`,
});

export const client = createORPCClient(link) as ContractRouterClient<typeof contract>;
