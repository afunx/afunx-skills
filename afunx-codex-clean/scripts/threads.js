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
  if (applying && (!pending || days !== pending.days))
    return {stopped:true, stage:"recheck", error:{code:"plan", reason:"Missing preview or days changed"}};
  const args = applying ? [days, "--at", pending.at] : [days];
  let stage = applying ? "recheck" : "preview";
  let reported = 0, verified = 0, position = 0;
  class Failure extends Error {
    constructor(detail) { super(detail.reason); this.detail = detail; }
  }
  function fail(reason) { throw new Failure({code:"guard", reason}); }
  function detail(error) {
    return error instanceof Failure ? error.detail : {code:"tool", reason:"Tool failed or returned invalid data"};
  }
  async function invoke(params) {
    const data = JSON.parse(await run(params));
    if (data.error) throw new Failure(data.error);
    return data;
  }
  let info;
  try { info = await invoke(args); }
  catch (error) { return {stopped:true, stage, error:detail(error)}; }
  const list = tools.mcp__codex_app__list_threads;
  const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
  async function page(params) {
    const label = params.mode === "recent" ? "pins" : params.archived ? "archives" : "history";
    try {
      const r = await list(params);
      if (!r.isError) {
        const data = JSON.parse(r.content[0].text);
        if (Array.isArray(data.threads)) return data;
      }
    } catch { /* Never expose raw tool data. */ }
    fail("Cannot read " + label);
  }
  async function scan() {
    const items = new Map();
    const visible = new Set();
    for (const archived of [false, true]) {
      const seen = new Set();
      let cursor;
      do {
        if (seen.has(cursor)) fail("Repeated cursor");
        seen.add(cursor);
        const r = await page({mode:"history", hostId:"local", limit:50, archived, cursor});
        for (const t of r.threads) {
          if (t.hostId !== "local" || t.kind !== "codex" || !uuid.test(t.id)) continue;
          visible.add(t.id);
          if (items.has(t.id)) fail("History changed");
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
      fail("Cannot verify pins");
    for (const t of recent.pinnedThreads) items.delete(t.id);
    for (const t of recent.threads) {
      if (!["idle","notLoaded"].includes(t.status) || t.activeFlags?.length ||
          t.updatedAt >= info.cutoff) items.delete(t.id);
    }
    return {visible, eligible:[...items.values()].filter(Boolean).sort((a,b) => a.id.localeCompare(b.id))};
  }
  let sessions = null, sessionIssue = info.sessionIssue;
  if (uuid.test(info.current) && typeof list === "function") {
    try { sessions = (await scan()).eligible; }
    catch (error) { sessionIssue = detail(error); }
  } else if (!sessionIssue) {
    sessionIssue = {code:"unavailable", reason:"Missing thread list or current thread identity"};
  }
  if (!info.supported && !sessionIssue)
    sessionIssue = {code:"unsupported", reason:"Session deletion unavailable"};
  const eligible = sessionIssue ? null : sessions;
  if (!applying) {
    if (info.files || eligible?.length)
      store(key, {days, at:info.at, current:info.current, digest:info.digest, sessions:eligible});
    return {days, cutoffUTC:new Date(info.cutoff*1000).toISOString(),
      files:info.files, bytes:info.bytes, groups:info.groups, protected:info.protected,
      fileCleanup:info.fileCleanup, sessionsAvailable:eligible !== null, sessionIssue,
      ordinary:eligible?.filter(t=>!t.archived).length, archived:eligible?.filter(t=>t.archived).length,
      blockedOrdinary:sessionIssue ? sessions?.filter(t=>!t.archived).length : undefined,
      blockedArchived:sessionIssue ? sessions?.filter(t=>t.archived).length : undefined};
  }
  const approved = pending.sessions || [];
  try {
    if (info.current !== pending.current || info.digest !== pending.digest)
      fail("Current session or file selection changed");
    if (approved.length && sessionIssue) throw new Failure(sessionIssue);
    if (approved.length && JSON.stringify(eligible) !== JSON.stringify(approved))
      fail("Session selection changed");
    for (const t of approved) {
      position++;
      stage = "session_recheck";
      if (reported) {
        const fresh = (await scan()).eligible.find(row => row.id === t.id);
        if (!fresh || fresh.stamp !== t.stamp || fresh.archived !== t.archived)
          fail("Session changed or is now protected");
      }
      stage = "session_delete";
      const response = await invoke([...args, "--confirmed-session", t.id]);
      if (response.cliExit !== 0) fail("Missing CLI success response");
      reported++;
    }
    if (reported) {
      stage = "session_verify";
      const {visible} = await scan();
      verified = approved.filter(t=>!visible.has(t.id)).length;
      if (verified !== reported) fail("CLI reported success but session still listed");
    }
    stage = "files";
    const files = await invoke([...args, "--confirmed-cache", pending.digest]);
    return {sessionsDeleted:verified, files};
  } catch (error) {
    return {stopped:true, stage, error:detail(error), sessionNumber:position || undefined,
      sessionsPlanned:approved.length, sessionsReportedDeleted:reported, sessionsVerified:verified,
      filesAttempted:stage === "files", verifyBeforeRetry:true};
  }
}
