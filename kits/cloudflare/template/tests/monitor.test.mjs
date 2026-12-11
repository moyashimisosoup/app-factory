import test from "node:test";
import assert from "node:assert/strict";
import {quotaStatus} from "../modules/monitor.mjs";
test("usage thresholds",()=>{assert.equal(quotaStatus(79999,100000),"normal");assert.equal(quotaStatus(80000,100000),"warning");assert.equal(quotaStatus(100000,100000),"limit");assert.throws(()=>quotaStatus(-1,100000));});
