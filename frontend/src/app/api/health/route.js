import { proxy } from "../../../lib/backend";

export const dynamic = "force-dynamic";

export async function GET(req) {
  return proxy("/health", req);
}