import assert from "node:assert/strict";
import test from "node:test";
import { confirmationScope, createCommitReceipt } from "./commit-receipt.mjs";
import { createDraftController } from "./draft-controller.mjs";

function fixture() {
  const owner = { appId: "synthetic-example", actor: "tester", scope: "local" };
  let stored = { revision: "0", operations: new Map(), records: [] };
  let queue = Promise.resolve();
  let clock = 1000;
  let nextId = 0;
  let failure;
  let deniedAction;
  const transact = (context, work) => {
    const pending = queue.then(async () => {
      const snapshot = structuredClone(stored);
      const scopeKey = JSON.stringify(context);
      const key = operationId => JSON.stringify([scopeKey, operationId]);
      const result = await work({
        getRevision: () => snapshot.revision,
        getOperation: operationId => snapshot.operations.get(key(operationId)) ?? null,
        getOperationForDraft: draftId => [...snapshot.operations].find(([indexed, op]) =>
          JSON.parse(indexed)[0] === scopeKey && op.draftId === draftId) ?? null,
        putOperation: (operationId, operation) => {
          snapshot.operations.set(key(operationId), operation);
          if (failure === "receipt" && operation.status === "committed") throw new Error("receipt failed");
        },
        hasSimilarContent: preview => snapshot.records.some(record => record.value === preview.value),
        writeRecord: (preview, expected) => {
          assert.equal(snapshot.revision, expected);
          if (failure === "writer") throw new Error("writer failed");
          snapshot.records.push(preview);
          snapshot.revision = String(Number(expected) + 1);
          return snapshot.revision;
        },
      });
      if (failure === "abort") throw new Error("transaction aborted after callback");
      stored = structuredClone(snapshot);
      if (failure === "response") throw new Error("response lost after commit");
      return result;
    });
    queue = pending.catch(() => {});
    return pending;
  };
  const app = () => createCommitReceipt({
    transact, authorize: (_, action) => action !== deniedAction,
    clock: () => clock, newId: () => `op-${++nextId}`,
  });
  const bridge = createDraftController({
    validate: raw => ({ status: "ready_for_review", preview: JSON.parse(raw) }),
    authorize: () => true, clock: () => clock, newId: () => `draft-${++nextId}`,
  });
  function accept(value = "synthetic") {
    const context = { scope: confirmationScope(owner), revision: stored.revision };
    const raw = JSON.stringify({ value });
    const draft = bridge.prepare(raw, context);
    return bridge.accept({ ...context, raw, draft_id: draft.draft_id, shown_preview: draft.preview });
  }
  return {
    app, owner, accept, snapshot: () => structuredClone(stored),
    ordinaryWrite: value => transact(owner, async tx => tx.writeRecord({ value }, await tx.getRevision())),
    advance: ms => { clock += ms; },
    fail: stage => { failure = stage; },
    deny: action => { deniedAction = action; },
  };
}

test("one confirmed draft commits once across concurrent retries and returns a minimal receipt", async () => {
  const f = fixture();
  const app = f.app();
  const accepted = f.accept();
  const confirmation = app.confirm(f.owner, accepted);
  accepted.preview.value = "modified after click";
  const ref = await confirmation;
  assert.equal(f.snapshot().records.length, 0);
  await assert.rejects(app.confirm(f.owner, accepted), /already_confirmed/);
  const [first, retry] = await Promise.all([app.commit(f.owner, ref), app.commit(f.owner, ref)]);
  assert.deepEqual(first, { version: 1, status: "committed", operationId: ref.operationId,
    revision: "1", committedAt: 1000, duplicateWarning: false });
  assert.deepEqual(retry, first);
  assert.deepEqual(f.snapshot().records, [{ value: "synthetic" }]);
});

test("new confirmation may record equivalent content with an advisory warning", async () => {
  const f = fixture();
  const app = f.app();
  const one = await app.confirm(f.owner, f.accept());
  assert.equal(one.duplicateWarning, false);
  await app.commit(f.owner, one);
  const two = await app.confirm(f.owner, f.accept());
  assert.equal(two.duplicateWarning, true);
  assert.notEqual(two.operationId, one.operationId);
  assert.equal((await app.commit(f.owner, two)).duplicateWarning, true);
  assert.equal((await app.commit(f.owner, one)).duplicateWarning, false);
  assert.equal(f.snapshot().records.length, 2);
});

test("receipt lookup and retry survive bridge reload and a lost commit response", async () => {
  const f = fixture();
  const ref = await f.app().confirm(f.owner, f.accept());
  assert.equal(await f.app().getReceipt(f.owner, ref), null);
  f.fail("response");
  await assert.rejects(f.app().commit(f.owner, ref), /response lost/);
  f.fail(null);
  f.advance(300_001);
  const resumed = f.app();
  const receipt = await resumed.getReceipt(f.owner, ref);
  assert.equal(receipt.status, "committed");
  assert.deepEqual(await resumed.commit(f.owner, ref), receipt);
  assert.equal(f.snapshot().records.length, 1);
});

test("writer, receipt and final transaction failures leave zero writes and allow retry", async () => {
  const f = fixture();
  const ref = await f.app().confirm(f.owner, f.accept());
  const before = f.snapshot();
  for (const stage of ["writer", "receipt", "abort"]) {
    f.fail(stage);
    await assert.rejects(f.app().commit(f.owner, ref), /failed|aborted/);
    assert.deepEqual(f.snapshot(), before);
  }
  f.fail(null);
  assert.equal((await f.app().commit(f.owner, ref)).status, "committed");
});

test("an ordinary app write invalidates a confirmed draft's revision", async () => {
  const f = fixture();
  const app = f.app();
  const old = await app.confirm(f.owner, f.accept());
  await f.ordinaryWrite("other");
  await assert.rejects(app.commit(f.owner, old), /conflict/);
  assert.equal(await app.getReceipt(f.owner, old), null);
  assert.deepEqual(f.snapshot().records, [{ value: "other" }]);
});

test("cancel, expiry and clock regression reject an uncommitted confirmation", async () => {
  const f = fixture();
  const app = f.app();
  const cancelled = await app.confirm(f.owner, f.accept());
  await app.cancel(f.owner, cancelled);
  const expired = await app.confirm(f.owner, f.accept());
  f.advance(300_000);
  await assert.rejects(app.commit(f.owner, expired), /expired/);
  const future = await app.confirm(f.owner, f.accept());
  f.advance(-1);
  await assert.rejects(app.commit(f.owner, future), /expired/);
  await assert.rejects(app.commit(f.owner, cancelled), /cancelled/);
  assert.equal(f.snapshot().records.length, 0);
});

test("draft binding, app, actor, scope and authorization are checked, including on replay", async () => {
  const f = fixture();
  const app = f.app();
  assert.throws(() => app.confirm(f.owner, { status: "ready_for_review" }), /confirmation_required/);
  const accepted = f.accept();
  for (const key of ["appId", "actor", "scope"]) {
    assert.throws(() => app.confirm({ ...f.owner, [key]: "other" }, accepted), /confirmation_scope/);
  }
  const ref = await app.confirm(f.owner, accepted);
  await assert.rejects(app.commit(f.owner, { ...ref, draftId: "other" }), /operation_mismatch/);
  for (const key of ["appId", "actor", "scope"]) {
    await assert.rejects(app.getReceipt({ ...f.owner, [key]: "other" }, ref), /operation_mismatch/);
  }
  await app.commit(f.owner, ref);
  f.deny("commit");
  await assert.rejects(app.commit(f.owner, ref), /denied/);
  f.deny("read_receipt");
  await assert.rejects(app.getReceipt(f.owner, ref), /denied/);
  await assert.rejects(app.cancel(f.owner, ref), /already_committed/);
});
