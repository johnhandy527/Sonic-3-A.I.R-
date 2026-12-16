import { createHash } from "node:crypto";
import { getStore } from "@netlify/blobs";

const BUILD = 638063872;
const MAX_FRAMES = 65536;
const MAX_GHOST = 23 + MAX_FRAMES * 14;
const LIMIT = 25;
const CATEGORIES = new Set([0x10, 0x11, 0x20, 0x30]);
const BOARD_PATH = /^\/v1\/boards\/([0-9]{1,10})\/([0-9]{1,4})\/([0-9]{1,2})(?:\/([a-f0-9]{64}))?$/;
const HEX64 = /^[a-f0-9]{64}$/;
const EMPTY = () => ({ version: 1, runs: [] });
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");

function response(status, body = "", type = "application/json") {
  return new Response(body, {
    status,
    headers: { "Content-Type": type, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" },
  });
}

function parseBoard(path) {
  const match = BOARD_PATH.exec(path);
  if (!match) return null;
  const build = Number(match[1]);
  const zone = Number(match[2]);
  const category = Number(match[3]);
  const stage = Math.floor(zone / 256);
  const act = zone % 256;
  const validStage = ((stage <= 9 || stage === 11) && act <= 1) || (stage === 10 && act === 0);
  if (build !== BUILD || !CATEGORIES.has(category) || !validStage) return null;
  return { zone, category, id: match[4], key: `boards/${BUILD}/${zone}/${category}` };
}

function validSnapshot(value) {
  return value && value.version === 1 && Array.isArray(value.runs) && value.runs.length <= LIMIT &&
    value.runs.every((row) => row && HEX64.test(row.id) && HEX64.test(row.runner) &&
      Number.isInteger(row.frames) && row.frames > 0 && row.frames <= MAX_FRAMES &&
      typeof row.ghost === "string" && row.ghost.length <= Math.ceil(MAX_GHOST / 3) * 4);
}

function parseRecording(bytes, zone, category) {
  if (bytes.length < 23 || bytes.length > MAX_GHOST || !bytes.subarray(0, 8).equals(Buffer.from("S3AIRREC"))) return null;
  if (bytes.readUInt16LE(8) !== 0x106 || bytes.readUInt32LE(10) !== BUILD ||
      bytes.readUInt16LE(14) !== 0 || bytes.readUInt16LE(16) !== zone || bytes[18] !== category) return null;
  const frames = bytes.readUInt32LE(19);
  if (frames < 1 || frames > MAX_FRAMES || bytes.length !== 23 + frames * 14) return null;
  for (let i = 23; i < bytes.length; i += 14) {
    if (bytes.readUInt32LE(i + 2) > 65535 || bytes.readUInt32LE(i + 6) > 65535 || (bytes[i + 13] & ~0x3f) !== 0) return null;
  }
  return frames;
}

async function readBounded(request) {
  const length = request.headers.get("content-length");
  if (length !== null && (!/^[0-9]{1,7}$/.test(length) || Number(length) > MAX_GHOST)) return null;
  if (!request.body) return Buffer.alloc(0);
  const reader = request.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_GHOST) {
        await reader.cancel();
        return null;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  return Buffer.concat(chunks, size);
}

async function snapshot(store, key) {
  const entry = await store.getWithMetadata(key, { type: "json", consistency: "strong" });
  if (entry === null) return { value: EMPTY(), etag: null };
  if (!entry.etag || !validSnapshot(entry.data)) throw new Error("Invalid leaderboard data");
  return { value: entry.data, etag: entry.etag };
}

async function submit(store, board, runner, id, bytes, frames) {
  // Leave time for a response before the game's 15-second request timeout.
  const deadline = Date.now() + 12000;
  for (let attempt = 0; attempt < 32 && Date.now() < deadline; attempt++) {
    const { value, etag } = await snapshot(store, board.key);
    if (value.runs.some((run) => run.id === id)) {
      return value.runs.some((run) => run.id === id && run.runner === runner);
    }
    const existing = value.runs.find((run) => run.runner === runner);
    if (existing && existing.frames <= frames) return false;
    const runs = value.runs.filter((run) => run.runner !== runner);
    runs.push({ runner, id, frames, ghost: bytes.toString("base64") });
    runs.sort((a, b) => a.frames - b.frames || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
    runs.splice(LIMIT);
    const listed = runs.some((run) => run.id === id && run.runner === runner);
    if (!listed && !existing) return false;
    const result = await store.setJSON(board.key, { version: 1, runs }, etag ? { onlyIfMatch: etag } : { onlyIfNew: true });
    if (result.modified) return listed;
    // Spread out writers that read the same version rather than repeatedly colliding.
    const delay = Math.random() * Math.min(100, 5 * (attempt + 1));
    await new Promise((resolve) => setTimeout(resolve, delay));
  }
  throw new Error("Leaderboard contention");
}

export function createHandler(getLeaderboardStore) {
  return async function handler(request) {
    const url = new URL(request.url);
    if (url.search || url.hash) return response(404);
    if (url.pathname === "/health") {
      return request.method === "GET" ? response(200, JSON.stringify({ status: "ok" })) : response(405);
    }
    const board = parseBoard(url.pathname);
    if (!board) return response(404);
    if (request.method !== "GET" && request.method !== "POST") return response(405);
    if (request.method === "POST" && board.id) return response(405);

    try {
      if (request.method === "GET") {
        const store = getLeaderboardStore();
        const { value } = await snapshot(store, board.key);
        if (!board.id) {
          const runs = value.runs.map(({ id, runner, frames }) => ({ id, runner: runner.slice(0, 8), frames }));
          return response(200, JSON.stringify({ runs }));
        }
        const run = value.runs.find((row) => row.id === board.id);
        if (!run) return response(404);
        const ghost = Buffer.from(run.ghost, "base64");
        if (sha256(ghost) !== run.id || parseRecording(ghost, board.zone, board.category) !== run.frames) return response(503);
        return response(200, ghost, "application/octet-stream");
      }

      const token = request.headers.get("x-runner-token") || "";
      const contentType = (request.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
      if (!/^[a-f0-9]{32}$/.test(token) || contentType !== "application/octet-stream") return response(400);
      const bytes = await readBounded(request);
      if (bytes === null) return response(413);
      const frames = parseRecording(bytes, board.zone, board.category);
      if (frames === null) return response(400);
      const listed = await submit(getLeaderboardStore(), board, sha256(token), sha256(bytes), bytes, frames);
      return response(200, JSON.stringify({ listed }));
    } catch {
      // Never expose runner tokens, ghost contents, or storage details to clients.
      return response(503, JSON.stringify({ error: "Leaderboard unavailable" }));
    }
  };
}

export const config = { path: ["/health", "/v1/boards/*"] };
export default createHandler(() => getStore({ name: "time-attack-leaderboard-v1", consistency: "strong" }));
