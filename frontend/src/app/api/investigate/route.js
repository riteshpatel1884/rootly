import { proxy } from "../../../lib/backend";

export const dynamic = "force-dynamic";
export const maxDuration = 200;

export async function POST(req) {
  return proxy("/investigate", req);
}