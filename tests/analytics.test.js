'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const engine = require('../js/engine/game.js');
const { createStreams } = require('../analytics/simulator/rng.js');
const { simulateMatch } = require('../analytics/simulator/simulate.js');
const { COMBINATIONS, parseArgs, matchAt, runExperiment } = require('../analytics/simulator/run.js');

const options = parseArgs([]);
const input = matchAt(5, options);

for (const [index, name] of COMBINATIONS.entries()) {
  test(`${name} completes with only real dice events and engine-matching totals`, () => {
    const expectedEvents = [];
    const attacks = [0, 0];
    const shields = [0, 0];
    let rolls = 0;
    let final;
    const setup = matchAt(index, options);
    const { match, events } = simulateMatch({
      ...setup,
      onAction(before, after) {
        final = after;
        const actor = before.currentPlayer;
        const action = after.lastAction;
        const add = (event_type, dice_value, original_value = null) =>
          expectedEvents.push({ match_id: setup.matchId, event_id: expectedEvents.length + 1,
            player: actor, event_type, dice_value, original_value });
        for (const line of after.boards.flat()) assert.ok(line.length <= 3);
        if (before.phase === 'roll') {
          rolls++;
          add(rolls === 1 ? 'start_shield' : 'normal_roll', action.value);
        } else if (action.type === 'reroll') {
          assert.notEqual(action.candidate, action.original);
          add('reroll_candidate', action.candidate, action.original);
        } else if (action.type === 'attack') {
          attacks[actor]++;
          add('reward_shield', action.shieldValue);
        } else if (action.type === 'place' && action.shield) {
          shields[actor]++;
        }
      }
    });
    assert.equal(final.phase, 'finished');
    assert.deepEqual(events, expectedEvents);
    for (const event of events) assert.ok(Number.isInteger(event.dice_value) && event.dice_value >= 1 && event.dice_value <= 6);
    assert.equal(match.turn_count, rolls);
    assert.deepEqual([match.p0_attacks, match.p1_attacks], attacks);
    assert.deepEqual([match.p0_shields, match.p1_shields], shields);
    assert.deepEqual([match.p0_reroll_used, match.p1_reroll_used], final.rerollUsed);
    assert.deepEqual(final.result, engine.resultFor(final));
    assert.deepEqual([match.p0_total_score, match.p1_total_score], final.result.totals);
    assert.deepEqual([match.p0_lines_won, match.p1_lines_won], final.result.wins);
    assert.equal(match.winner, final.result.winner);
    assert.equal(match.is_draw, final.result.isDraw);
  });
}

test('turn accounting covers a reward on the opposing board and an unchanged next actor', () => {
  let sameActor = false;
  let opponentShield = false;
  let attackPending = false;
  const { match, events } = simulateMatch({
    ...input, seed: 42,
    onAction(before, after) {
      if (after.lastAction.type === 'attack' && after.pending?.kind === 'reward-shield') attackPending = true;
      if (after.lastAction.kind === 'reward-shield' && after.lastAction.type === 'place' &&
          after.lastAction.player !== before.currentPlayer) opponentShield = true;
      if (before.phase === 'place' && after.phase === 'roll' && before.currentPlayer === after.currentPlayer) sameActor = true;
    }
  });
  assert.ok(attackPending);
  assert.ok(opponentShield);
  assert.ok(sameActor);
  assert.equal(match.turn_count, events.filter(event => ['start_shield', 'normal_roll'].includes(event.event_type)).length);
});

test('fixed seed reproduces rows and uses no implicit Math.random', () => {
  const random = Math.random;
  Math.random = () => { throw new Error('Unexpected Math.random'); };
  try {
    assert.deepEqual(simulateMatch(input), simulateMatch(input));
    assert.notDeepEqual(simulateMatch(input).events, simulateMatch({ ...input, seed: 43 }).events);
  } finally {
    Math.random = random;
  }
});

test('additional AI draws do not advance the dice stream or the other AI stream', () => {
  const a = createStreams(42);
  const b = createStreams(42);
  for (let i = 0; i < 20; i++) a.ai[0]();
  for (let i = 0; i < 10; i++) {
    assert.equal(a.dice(), b.dice());
    assert.equal(a.ai[1](), b.ai[1]());
  }
  b.dice();
  assert.notEqual(a.dice(), a.ai[0]());
});

test('schedule balances combinations, first player, and mixed seats across complete blocks', () => {
  for (const count of [1, 7, 24, 100, 1000, 12000]) {
    const groups = COMBINATIONS.map(() => []);
    const first = [0, 0];
    for (let i = 0; i < count; i++) {
      const match = matchAt(i, options);
      groups[i % groups.length].push(match);
      first[match.firstPlayer]++;
    }
    assert.ok(Math.abs(first[0] - first[1]) <= 1);
    assert.ok(Math.max(...groups.map(g => g.length)) - Math.min(...groups.map(g => g.length)) <= 1);
    for (const group of groups) {
      assert.ok(Math.abs(2 * group.filter(row => row.firstPlayer === 0).length - group.length) <= 1);
      if (group.length && group[0].difficulties[0] !== group[0].difficulties[1]) {
        const [a, b] = group[0].difficulties;
        const cells = [`${a}-${b}:0`, `${a}-${b}:1`,
                       `${b}-${a}:0`, `${b}-${a}:1`];
        const counts = cells.map(cell => group.filter(row =>
          `${row.difficulties.join('-')}:${row.firstPlayer}` === cell).length);
        assert.equal(counts.reduce((sum, n) => sum + n, 0), group.length);
        assert.ok(Math.max(...counts) - Math.min(...counts) <= 1);
        if (count === 12000) {
          assert.deepEqual(counts, [500, 500, 500, 500]);
        }
      }
      if (count === 12000) {
        assert.equal(group.length, 2000);
      }
    }
  }
  assert.equal(matchAt(1, { ...options, seed: 0xffffffff }).seed, 0);
});

function readCsv(directory, name) {
  const [header, ...rows] = fs.readFileSync(path.join(directory, name), 'utf8').trimEnd().split('\n');
  const columns = header.split(',');
  return rows.map(line => Object.fromEntries(line.split(',').map((value, i) => [columns[i], value])));
}

test('CSV uses unique keys and valid match references', t => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'dice-match-analytics-'));
  t.after(() => {
    for (const name of ['matches.csv', 'dice_events.csv', 'failures.json', 'metadata.json']) fs.unlinkSync(path.join(out, name));
    fs.rmdirSync(out);
  });
  const summary = runExperiment({ ...options, count: 6, out });
  const matches = readCsv(out, 'matches.csv');
  const events = readCsv(out, 'dice_events.csv');
  const ids = new Set(matches.map(row => row.match_id));
  assert.equal(summary.succeeded, 6);
  assert.equal(summary.eventRows, events.length);
  assert.equal(ids.size, matches.length);
  assert.equal(new Set(events.map(row => row.match_id + ':' + row.event_id)).size, events.length);
  for (const event of events) assert.ok(ids.has(event.match_id));
  for (const match of matches) {
    assert.equal(match.winner === '', match.is_draw === 'true');
    const playerEvents = events.filter(event => event.match_id === match.match_id);
    assert.deepEqual(playerEvents.map(e => Number(e.event_id)), playerEvents.map((_, i) => i + 1));
  }
  assert.match(summary.gitCommit, /^[a-f0-9]{40}$/);
  assert.equal(summary.engineVersion, engine.newGame().version);
  assert.equal(summary.simulatorVersion, '1.0.0');
  assert.equal(summary.rngAlgorithm, 'Mulberry32');
  assert.equal(typeof summary.gitDirty, 'boolean');
  assert.equal(new Date(summary.generatedAt).toISOString(), summary.generatedAt);
  const metadata = JSON.parse(fs.readFileSync(path.join(out, 'metadata.json'), 'utf8'));
  assert.deepEqual(metadata, summary);
});

test('action limit reports seed and phase without emitting partial rows', t => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'dice-match-analytics-'));
  t.after(() => {
    for (const name of ['matches.csv', 'dice_events.csv', 'failures.json', 'metadata.json']) fs.unlinkSync(path.join(out, name));
    fs.rmdirSync(out);
  });
  assert.throws(() => simulateMatch({ ...input, maxActions: 1 }), /Maximum action count 1 exceeded/);
  const summary = runExperiment({ ...options, count: 1, maxActions: 1, out });
  assert.equal(summary.succeeded, 0);
  assert.equal(summary.failed, 1);
  const failures = JSON.parse(fs.readFileSync(path.join(out, 'failures.json'), 'utf8'));
  assert.equal(failures[0].seed, options.seed);
  assert.match(failures[0].reason, /phase place/);
  assert.equal(readCsv(out, 'matches.csv').length, 0);
  assert.equal(readCsv(out, 'dice_events.csv').length, 0);
});
