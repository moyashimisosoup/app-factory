import { confirmationScope, createCommitReceipt } from "./commit-receipt.mjs";
import { createDraftController } from "./draft-controller.mjs";

const databaseName = "af-commit-receipt-synthetic";
const referenceKey = "af-commit-receipt-reload";
const owner = { appId: "synthetic-browser", actor: "fixture", scope: "local" };
const stores = ["operations", "records", "revision"];
const output = document.querySelector("#result");

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function requestResult(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function openStore() {
  const request = indexedDB.open(databaseName, 1);
  request.onupgradeneeded = () => {
    const db = request.result;
    const operations = db.createObjectStore("operations");
    operations.createIndex("byDraft", "draftKey", { unique: true });
    db.createObjectStore("records", { autoIncrement: true });
    db.createObjectStore("revision");
  };
  return requestResult(request);
}

function transact(db, context, work, abortAfterWrite = false) {
  const tx = db.transaction(stores, "readwrite");
  const revision = tx.objectStore("revision");
  const records = tx.objectStore("records");
  const operations = tx.objectStore("operations");
  const scope = confirmationScope(context);
  let result;
  let failure;
  const done = new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve(result);
    tx.onabort = () => reject(failure ?? tx.error ?? new Error("fixture_abort"));
  });
  const getRevision = async () => await requestResult(revision.get(scope)) ?? "0";
  const adapter = {
    getRevision,
    getOperation: async id => await requestResult(operations.get([scope, id])) ?? null,
    getOperationForDraft: async id =>
      await requestResult(operations.index("byDraft").get([scope, id])) ?? null,
    putOperation: async (id, operation) => {
      await requestResult(operations.put({ ...operation, draftKey: [scope, operation.draftId] }, [scope, id]));
      if (abortAfterWrite && operation.status === "committed") throw new Error("fixture_abort");
    },
    hasSimilarContent: async preview => (await requestResult(records.getAll()))
      .some(record => record.scope === scope && record.value === preview.value),
    writeRecord: async (preview, expected) => {
      check(await getRevision() === expected, "writer_conflict");
      const next = String(Number(expected) + 1);
      await requestResult(records.add({ scope, value: preview.value }));
      await requestResult(revision.put(next, scope));
      return next;
    },
  };
  work(adapter).then(value => { result = value; }, error => {
    failure = error;
    try { tx.abort(); } catch (abortError) {
      if (abortError.name !== "InvalidStateError") throw abortError;
    }
  });
  return done;
}

function bridge(db, abortAfterWrite = false) {
  return createCommitReceipt({
    transact: (context, work) => transact(db, context, work, abortAfterWrite),
    authorize: () => true,
  });
}

async function rejection(promise, expected) {
  try {
    await promise;
  } catch (error) {
    check(error.message === expected, `wrong_error_${expected}`);
    return;
  }
  throw new Error(`expected_${expected}`);
}

async function main() {
  const connection = await openStore();
  try {
    const mainBridge = bridge(connection);
    const previous = sessionStorage.getItem(referenceKey);
    if (previous) {
      const saved = JSON.parse(previous);
      const actual = await mainBridge.getReceipt(owner, saved.reference);
      check(JSON.stringify(actual) === JSON.stringify(saved.receipt), "receipt_after_reload");
      const retry = await mainBridge.commit(owner, saved.reference);
      check(JSON.stringify(retry) === JSON.stringify(actual), "retry_after_reload");
      check(await transact(connection, owner, tx => tx.getRevision()) === "2", "reload_did_write");
      sessionStorage.removeItem(referenceKey);
      output.textContent = "PASS:IndexedDB abort, concurrency, conflict and reload";
      return;
    }

    const draft = createDraftController({
      validate: raw => ({ status: "ready_for_review", preview: JSON.parse(raw) }),
      authorize: () => true,
    });
    async function confirm(value) {
      const revision = await transact(connection, owner, tx => tx.getRevision());
      const context = { scope: confirmationScope(owner), revision };
      const raw = JSON.stringify({ value });
      const prepared = draft.prepare(raw, context);
      const accepted = draft.accept({
        ...context, raw, draft_id: prepared.draft_id, shown_preview: prepared.preview,
      });
      return mainBridge.confirm(owner, accepted);
    }

    const reference = await confirm("fictional");
    await rejection(bridge(connection, true).commit(owner, reference), "fixture_abort");
    check(await mainBridge.getReceipt(owner, reference) === null, "aborted_receipt");
    const revisionAfterAbort = await transact(connection, owner, async tx => {
      check(!await tx.hasSimilarContent({ value: "fictional" }), "aborted_record");
      return tx.getRevision();
    });
    check(revisionAfterAbort === "0", "aborted_revision");

    const concurrent = await openStore();
    let receipt;
    try {
      const [first, second] = await Promise.all([
        mainBridge.commit(owner, reference), bridge(concurrent).commit(owner, reference),
      ]);
      check(first.revision === "1" && JSON.stringify(first) === JSON.stringify(second), "racing_replay");
      receipt = first;
      const staleDraft = await confirm("stale");
      await transact(concurrent, owner, tx => tx.writeRecord({ value: "ordinary writer" }, "1"));
      await rejection(mainBridge.commit(owner, staleDraft), "conflict");
      check(await mainBridge.getReceipt(owner, staleDraft) === null, "conflict_receipt");
    } finally {
      concurrent.close();
    }
    sessionStorage.setItem(referenceKey, JSON.stringify({ reference, receipt }));
  } finally {
    connection.close();
  }
  location.reload();
}

async function signalResult() {
  await fetch("/commit-receipt-done", { method: "POST" });
}

try {
  await main();
  if (output.textContent.startsWith("PASS:")) await signalResult();
} catch (error) {
  output.textContent = `FAIL:${error.message}`;
  await signalResult();
}
