// Codex functions.exec helper. Supply run(args) for the adjacent clean.py.
// run must return stdout on success, throw on nonzero exit or unknown outcome.
async function cleanup(days, run, action = "preview") {
  const key = "afunx-codex-clean.pending";
  const pending = load(key);
  store(key, null); // Never reuse an approval, including after an interrupted apply.
  if (action === "cancel") return;
  if (!Number.isSafeInteger(days) || days < 1) throw Error("Expected positive days");
  const applying = action === "confirmed";
  if (!applying && action !== "preview") throw Error("Unknown action");
  if (applying && (!pending || days !== pending.days)) throw Error("Preview again");
  const args = applying ? [days, "--at", pending.at] : [days];
  const info = JSON.parse(await run(args));
  const list = tools.mcp__codex_app__list_threads;
  const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
  async function page(params) {
    const r = await list(params);
    if (r.isError) throw Error("Cannot read thread list");
    return JSON.parse(r.content[0].text);
  }
  async function scan() {
    const items = new Map();
    for (const archived of [false, true]) {
      const seen = new Set();
      let cursor;
      do {
        if (seen.has(cursor)) throw Error("Repeated cursor");
        seen.add(cursor);
        const r = await page({mode:"history", hostId:"local", limit:50, archived, cursor});
        for (const t of r.threads) {
          if (t.hostId !== "local" || t.kind !== "codex" || !uuid.test(t.id)) continue;
          if (items.has(t.id)) throw Error("History changed");
          const stamp = Math.max(t.updatedAt, t.createdAt);
          const ok = t.id !== info.current && Number.isSafeInteger(stamp) &&
            t.updatedAt > 0 && t.createdAt > 0 && stamp < info.cutoff &&
            ["idle","notLoaded"].includes(t.status) && !t.activeFlags?.length;
          items.set(t.id, ok ? {id:t.id, stamp, archived} : null);
        }
        cursor = r.nextCursor;
      } while (cursor);
    }
    const recent = await page({mode:"recent", limit:50});
    if (!Array.isArray(recent.pinnedThreads) || recent.unavailableHosts?.length)
      throw Error("Cannot verify pins");
    for (const t of recent.pinnedThreads) items.delete(t.id);
    for (const t of recent.threads) {
      if (!["idle","notLoaded"].includes(t.status) || t.activeFlags?.length ||
          t.updatedAt >= info.cutoff) items.delete(t.id);
    }
    return [...items.values()].filter(Boolean).sort((a,b) => a.id.localeCompare(b.id));
  }
  let sessions = null;
  if (info.supported && uuid.test(info.current) && typeof list === "function") {
    try { sessions = await scan(); } catch { sessions = null; }
  }
  if (!applying) {
    if (info.files || sessions?.length)
      store(key, {days, at:info.at, current:info.current, digest:info.digest, sessions});
    return {days, cutoffUTC:new Date(info.cutoff*1000).toISOString(),
      files:info.files, bytes:info.bytes, groups:info.groups, protected:info.protected,
      fileCleanup:info.fileCleanup, sessionsAvailable:sessions !== null,
      ordinary:sessions?.filter(t=>!t.archived).length, archived:sessions?.filter(t=>t.archived).length};
  }
  if (info.current !== pending.current || info.digest !== pending.digest ||
      JSON.stringify(sessions) !== JSON.stringify(pending.sessions))
    throw Error("Scope changed. Preview and confirm again.");
  let deleted = 0;
  try {
    for (const t of sessions || []) {
      if (deleted) {
        const fresh = (await scan()).find(row => row.id === t.id);
        if (!fresh || fresh.stamp !== t.stamp || fresh.archived !== t.archived)
          throw Error("Thread changed");
      }
      await run([...args, "--confirmed-session", t.id]);
      deleted++;
    }
    if (deleted) {
      const remaining = new Set((await scan()).map(t=>t.id));
      if (sessions.some(t=>remaining.has(t.id))) throw Error("Recheck deletion");
    }
    const files = JSON.parse(await run([...args, "--confirmed-cache", pending.digest]));
    return {sessionsDeleted:deleted, files};
  } catch {
    return {sessionsReportedDeleted:deleted, stopped:true, verifyBeforeRetry:true};
  }
}
