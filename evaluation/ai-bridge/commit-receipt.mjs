import { BoundaryError } from "./boundary.mjs";

const VERSION = 1;
const TTL_MS = 300_000;
const id = value => typeof value === "string" && value.length > 0 && value.length <= 128;

function requireCondition(condition, code) {
  if (!condition) throw new BoundaryError(code);
}

// Pass this same value to the draft controller when preparing and accepting.
export function confirmationScope({ appId, actor, scope }) {
  requireCondition([appId, actor, scope].every(id), "denied");
  const binding = JSON.stringify([appId, actor, scope]);
  requireCondition(id(binding), "confirmation_scope");
  return binding;
}

// The calling app owns the trusted UI context and the storage transaction.
// transact resolves only after commit, rolls back on throw, and serializes
// access with the app's ordinary writer in this scope.
export function createCommitReceipt({
  transact, authorize, clock = Date.now, newId = () => crypto.randomUUID(),
}) {
  function run(context, action, work) {
    const { appId, actor, scope } = context;
    requireCondition([appId, actor, scope].every(id), "denied");
    const owner = Object.freeze({ appId, actor, scope });
    return transact(owner, async tx => {
      const checkPermission = () => requireCondition(authorize(owner, action) === true, "denied");
      checkPermission();
      return work(tx, checkPermission);
    });
  }

  function now() {
    const timestamp = clock();
    requireCondition(Number.isSafeInteger(timestamp) && timestamp >= 0, "clock");
    return timestamp;
  }

  async function loadOperation(tx, reference) {
    const { operationId, draftId } = reference;
    requireCondition(id(operationId) && id(draftId), "operation_mismatch");
    const operation = await tx.getOperation(operationId);
    requireCondition(operation?.version === VERSION && operation.draftId === draftId,
      "operation_mismatch");
    return operation;
  }

  // Called directly from the trusted UI confirmation handler, with the
  // snapshot returned by E3c accept. The preview is the immutable write input.
  function confirm(context, accepted) {
    const { status, draft_id: draftId, expected_revision: revision } = accepted;
    requireCondition(status === "accepted_for_app" && id(draftId) && id(revision),
      "confirmation_required");
    requireCondition(accepted.scope === confirmationScope(context), "confirmation_scope");
    const preview = structuredClone(accepted.preview);
    const confirmedAt = now();
    const expiresAt = confirmedAt + TTL_MS;
    const operationId = newId();
    requireCondition(id(operationId) && Number.isSafeInteger(expiresAt), "policy");
    return run(context, "confirm", async (tx, checkPermission) => {
      requireCondition(await tx.getRevision() === revision, "conflict");
      requireCondition(await tx.getOperationForDraft(draftId) === null, "already_confirmed");
      requireCondition(await tx.getOperation(operationId) === null, "operation_collision");
      const duplicateWarning = await tx.hasSimilarContent(structuredClone(preview));
      requireCondition(typeof duplicateWarning === "boolean", "writer_contract");
      const timestamp = now();
      requireCondition(timestamp >= confirmedAt && timestamp < expiresAt, "expired");
      checkPermission();
      await tx.putOperation(operationId, {
        version: VERSION, status: "confirmed", draftId, revision, preview, confirmedAt, expiresAt,
      });
      return { status: "confirmed", operationId, draftId, duplicateWarning };
    });
  }

  function commit(context, reference) {
    const binding = { ...reference };
    return run(context, "commit", async (tx, checkPermission) => {
      const operation = await loadOperation(tx, binding);
      checkPermission();
      if (operation.status === "committed") return operation.receipt;
      requireCondition(operation.status === "confirmed", "cancelled");
      requireCondition(await tx.getRevision() === operation.revision, "conflict");
      const duplicateWarning = await tx.hasSimilarContent(structuredClone(operation.preview));
      requireCondition(typeof duplicateWarning === "boolean", "writer_contract");
      const committedAt = now();
      requireCondition(committedAt >= operation.confirmedAt && committedAt < operation.expiresAt,
        "expired");
      checkPermission();
      const revision = await tx.writeRecord(structuredClone(operation.preview), operation.revision);
      requireCondition(id(revision) && revision !== operation.revision && await tx.getRevision() === revision,
        "writer_contract");
      checkPermission();
      const receipt = {
        version: VERSION, status: "committed", operationId: binding.operationId,
        revision, committedAt, duplicateWarning,
      };
      await tx.putOperation(binding.operationId, {
        version: VERSION, status: "committed", draftId: operation.draftId, receipt,
      });
      return receipt;
    });
  }

  function cancel(context, reference) {
    const binding = { ...reference };
    return run(context, "cancel", async (tx, checkPermission) => {
      const operation = await loadOperation(tx, binding);
      requireCondition(operation.status !== "committed", "already_committed");
      checkPermission();
      await tx.putOperation(binding.operationId, {
        version: VERSION, status: "cancelled", draftId: operation.draftId,
      });
      return { status: "cancelled" };
    });
  }

  function getReceipt(context, reference) {
    const binding = { ...reference };
    return run(context, "read_receipt", async (tx, checkPermission) => {
      const operation = await loadOperation(tx, binding);
      checkPermission();
      return operation.status === "committed" ? operation.receipt : null;
    });
  }

  return Object.freeze({ confirm, commit, cancel, getReceipt });
}
