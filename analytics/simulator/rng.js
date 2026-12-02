'use strict';

const { createHash } = require('node:crypto');

function validateSeed(seed) {
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff) {
    throw new RangeError('seed must be an unsigned 32-bit integer');
  }
}

function createRng(seed) {
  validateSeed(seed);
  // Mulberry32 with 32-bit integer arithmetic.
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let value = Math.imul(state ^ (state >>> 15), state | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 0x100000000;
  };
}

function createStreams(seed) {
  validateSeed(seed);
  const stream = name => createRng(createHash('sha256')
    .update(`dice-match-step22:${seed}:${name}`, 'utf8').digest().readUInt32LE(0));
  return { dice: stream('dice'), ai: [stream('ai-0'), stream('ai-1')] };
}

module.exports = { validateSeed, createStreams };
