import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { createHandler } from "../functions/leaderboard.mjs";

const original = await readFile(new URL("../../../staff-ghosts/zone01_aiz1_tails.s3rec", import.meta.url));
const path = "/v1/boards/638063872/0/32";
const sha = (input) => createHash("sha256").update(input).digest("hex");
const token = (i) => i.toString(16).padStart(32, "0");

class MemoryStore {
  values = new Map();
  versions = 0;
  async getWithMetadata(key, options) {
    assert.equal(options.consistency, "strong");
    const entry = this.values.get(key);
    return entry ? { data: structuredClone(entry.data), etag: entry.etag } : null;
  }
  async setJSON(key, value, options) {
    await new Promise((resolve) => setImmediate(resolve));
    const current = this.values.get(key);
    if ((options.onlyIfNew && current) || (options.onlyIfMatch && options.onlyIfMatch !== current?.etag)) {
      return { modified: false };
    }
    const etag = String(++this.versions);
    this.values.set(key, { etag, data: structuredClone(value) });
    return { modified: true, etag };
  }
}

function fixture(frames) {
  const result = Buffer.from(original.subarray(0, 23 + frames * 14));
  result.writeUInt32LE(frames, 19);
  return result;
}

async function call(handler, method, route, data, runner = token(1), extra = {}) {
  const headers = data === undefined ? {} : { "content-type": "application/octet-stream", "x-runner-token": runner };
  const req = new Request("https://leaderboard.test" + route, { method, headers: { ...headers, ...extra }, ...(data === undefined ? {} : { body: data }) });
  return handler(req);
}

test("posts a personal best, orders runs and returns exact ghost bytes", async () => {
  const store = new MemoryStore();
  const handle = createHandler(() => store);
  assert.deepEqual(await (await call(handle, "GET", "/health")).json(), { status: "ok" });
  assert.deepEqual(await (await call(handle, "GET", path)).json(), { runs: [] });
  assert.deepEqual(await (await call(handle, "POST", path, original)).json(), { listed: true });
  assert.deepEqual(await (await call(handle, "POST", path, original, token(2))).json(), { listed: false });
  const slower = fixture(6200), faster = fixture(6100);
  assert.deepEqual(await (await call(handle, "POST", path, slower, token(2))).json(), { listed: true });
  assert.deepEqual(await (await call(handle, "POST", path, faster)).json(), { listed: true });
  assert.deepEqual(await (await call(handle, "POST", path, original)).json(), { listed: false });
  const rows = (await (await call(handle, "GET", path)).json()).runs;
  assert.deepEqual(rows.map((x) => x.frames), [6100, 6200]);
  assert.deepEqual(Object.keys(rows[0]).sort(), ["frames", "id", "runner"]);
  assert.equal(rows[0].runner, sha(token(1)).slice(0, 8));
  const ghost = await call(handle, "GET", path + "/" + rows[0].id);
  assert.equal(ghost.headers.get("content-type"), "application/octet-stream");
  assert.deepEqual(Buffer.from(await ghost.arrayBuffer()), faster);
  assert.equal((await call(handle, "GET", path + "/" + sha(original))).status, 404);
  assert.equal((await call(handle, "GET", path.replace("/32", "/48") + "/" + rows[0].id)).status, 404);
});

test("rejects malformed, incompatible, oversized and unauthorized inputs", async () => {
  const handle = createHandler(() => new MemoryStore());
  const wrongMagic = Buffer.from(original); wrongMagic[0] ^= 0x80;
  const badPosition = Buffer.from(original); badPosition.writeUInt32LE(65536, 25);
  const badFlags = Buffer.from(original); badFlags[36] = 0x80;
  for (const bytes of [wrongMagic, original.subarray(0, -1), badPosition, badFlags, Buffer.alloc(0)]) {
    assert.equal((await call(handle, "POST", path, bytes)).status, 400);
  }
  assert.equal((await call(handle, "POST", path.replace("/32", "/48"), original)).status, 400);
  assert.equal((await call(handle, "POST", path, original, "invalid")).status, 400);
  assert.equal((await call(handle, "POST", path, original, token(1), { "content-type": "text/plain" })).status, 400);
  assert.equal((await call(handle, "POST", path, Buffer.alloc(23 + 65536 * 14 + 1))).status, 413);
  assert.equal((await call(handle, "GET", path.replace("638063872", "638063873"))).status, 404);
  assert.equal((await call(handle, "GET", "/v1/boards/638063872/2561/32")).status, 404);
  assert.equal((await call(handle, "GET", path + "?foo=bar")).status, 404);
  assert.equal((await call(handle, "POST", path + "/" + "a".repeat(64), original)).status, 405);
});

test("concurrent updates use conditional writes and keep one best per runner", async () => {
  const store = new MemoryStore();
  const handle = createHandler(() => store);
  const a = fixture(6000), b = fixture(5900), c = fixture(5800);
  const replies = await Promise.all([
    call(handle, "POST", path, a, token(1)),
    call(handle, "POST", path, b, token(2)),
    call(handle, "POST", path, c, token(1)),
  ]);
  assert.ok(replies.every((r) => r.status === 200));
  const rows = (await (await call(handle, "GET", path)).json()).runs;
  assert.deepEqual(rows.map((x) => x.frames), [5800, 5900]);
  assert.ok(store.versions >= 2);
});

test("retries repeated write conflicts without losing a submission", async () => {
  const store = new MemoryStore();
  const save = store.setJSON.bind(store);
  let conflicts = 0;
  store.setJSON = async (...args) => ++conflicts <= 12 ? { modified: false } : save(...args);
  const handle = createHandler(() => store);
  const result = await call(handle, "POST", path, fixture(100));
  assert.equal(result.status, 200);
  assert.deepEqual(await result.json(), { listed: true });
  assert.equal((await (await call(handle, "GET", path)).json()).runs.length, 1);
  assert.equal(conflicts, 13);
});

test("keeps at most 25 fastest entries and checks storage integrity", async () => {
  const store = new MemoryStore();
  const handle = createHandler(() => store);
  for (let i = 1; i <= 28; i++) {
    assert.equal((await call(handle, "POST", path, fixture(100 - i), token(i))).status, 200);
  }
  const rows = (await (await call(handle, "GET", path)).json()).runs;
  assert.equal(rows.length, 25);
  assert.deepEqual(rows.map((x) => x.frames), Array.from({ length: 25 }, (_, i) => 72 + i));
  const saved = [...store.values.values()][0].data.runs[0];
  saved.ghost = "invalid";
  assert.equal((await call(handle, "GET", path + "/" + saved.id)).status, 503);
});

test("fails closed when storage is unavailable or contention persists", async () => {
  const store = new MemoryStore();
  store.setJSON = async () => ({ modified: false });
  assert.equal((await call(createHandler(() => store), "POST", path, original)).status, 503);
  const badStore = { getWithMetadata: async () => { throw new Error("offline"); } };
  const response = await call(createHandler(() => badStore), "GET", path);
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { error: "Leaderboard unavailable" });
});
