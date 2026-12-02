'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { performance } = require('node:perf_hooks');
const { validateSeed } = require('./rng.js');
const { simulateMatch, DIFFICULTIES, ENGINE_VERSION, DEFAULT_MAX_ACTIONS } = require('./simulate.js');

const COMBINATIONS = DIFFICULTIES.flatMap((a, i) => DIFFICULTIES.slice(i).map(b => `${a}-${b}`));
const MATCH_COLUMNS = [
  'match_id', 'seed', 'p0_difficulty', 'p1_difficulty', 'first_player', 'winner', 'is_draw',
  'p0_total_score', 'p1_total_score', 'p0_lines_won', 'p1_lines_won', 'turn_count',
  'p0_reroll_used', 'p1_reroll_used', 'p0_attacks', 'p1_attacks', 'p0_shields', 'p1_shields'
];
const EVENT_COLUMNS = ['match_id', 'event_id', 'player', 'event_type', 'dice_value', 'original_value'];
const USAGE = 'node analytics/simulator/run.js [--matches 100] [--seed 42] [--out analytics/output/trial] ' +
  '[--combinations all|easy-easy,easy-normal,easy-hard,normal-normal,normal-hard,hard-hard] [--max-actions 500]';

function parseArgs(args) {
  const options = {
    count: 100, seed: 42, out: 'analytics/output/trial',
    combinations: COMBINATIONS, maxActions: DEFAULT_MAX_ACTIONS
  };
  const keys = new Map([
    ['--matches', 'count'], ['--seed', 'seed'], ['--out', 'out'],
    ['--combinations', 'combinations'], ['--max-actions', 'maxActions']
  ]);
  const seen = new Set();
  for (let i = 0; i < args.length; i += 2) {
    const flag = args[i];
    const key = keys.get(flag);
    const value = args[i + 1];
    if (!key || !value || value.startsWith('--') || seen.has(flag)) throw new Error(`Invalid option: ${flag}`);
    seen.add(flag);
    if (key === 'combinations') {
      options.combinations = value === 'all' ? COMBINATIONS : value.split(',');
    } else if (key === 'out') {
      options.out = value;
    } else {
      if (!/^\d+$/.test(value)) throw new Error(`${flag} requires an unsigned decimal integer`);
      options[key] = Number(value);
    }
  }
  validateSeed(options.seed);
  if (!Number.isInteger(options.count) || options.count < 1 || options.count > 0x100000000) {
    throw new Error('--matches must be between 1 and 4294967296');
  }
  if (!Number.isSafeInteger(options.maxActions) || options.maxActions < 1) {
    throw new Error('--max-actions must be a positive safe integer');
  }
  if (new Set(options.combinations).size !== options.combinations.length ||
      options.combinations.some(name => !COMBINATIONS.includes(name))) {
    throw new Error('--combinations requires distinct supported combinations');
  }
  return options;
}

function matchAt(index, { seed, combinations, maxActions }) {
  const group = index % combinations.length;
  const round = Math.floor(index / combinations.length);
  const difficulties = combinations[group].split('-');
  if (Math.floor(round / 2) % 2) difficulties.reverse();
  return {
    matchId: index + 1, seed: (seed + index) >>> 0,
    difficulties, firstPlayer: (group + round) % 2, maxActions
  };
}

function appendRows(fd, columns, rows) {
  // All values are numbers, booleans, nulls or fixed tokens with no CSV delimiters.
  if (rows.length) fs.writeFileSync(fd, rows.map(row => columns.map(key => row[key]).join(',')).join('\n') + '\n');
}

function runExperiment(options) {
  const generatedAt = new Date().toISOString();
  const gitDirty = execFileSync('git', ['status', '--porcelain', '--untracked-files=all'], {
    cwd: path.join(__dirname, '../..'), encoding: 'utf8'
  }).trim().length > 0;
  const gitCommit = execFileSync('git', ['rev-parse', 'HEAD'], {
    cwd: path.join(__dirname, '../..'), encoding: 'utf8'
  }).trim();
  const out = path.resolve(options.out);
  fs.mkdirSync(out, { recursive: true });
  if (fs.readdirSync(out).length) throw new Error(`Output directory must be empty: ${out}`);
  const files = [];
  const failures = [];
  let succeeded = 0;
  let eventRows = 0;
  const start = performance.now();
  try {
    for (const name of ['matches.csv', 'dice_events.csv', 'metadata.json', 'failures.json']) {
      files.push(fs.openSync(path.join(out, name), 'wx'));
    }
    const [matches, events, metadata, failureLog] = files;
    fs.writeFileSync(matches, MATCH_COLUMNS.join(',') + '\n');
    fs.writeFileSync(events, EVENT_COLUMNS.join(',') + '\n');
    for (let index = 0; index < options.count; index++) {
      const input = matchAt(index, options);
      let result;
      try {
        result = simulateMatch(input);
      } catch (error) {
        failures.push({ ...input, reason: error.message });
        continue;
      }
      appendRows(matches, MATCH_COLUMNS, [result.match]);
      appendRows(events, EVENT_COLUMNS, result.events);
      succeeded++;
      eventRows += result.events.length;
    }
    const summary = {
      baseSeed: options.seed, engineVersion: ENGINE_VERSION,
      simulatorVersion: '1.0.0', rngAlgorithm: 'Mulberry32',
      gitCommit, gitDirty, generatedAt, nodeVersion: process.version,
      conditions: { matches: options.count, combinations: options.combinations, maxActions: options.maxActions, output: out },
      succeeded, failed: failures.length, eventRows,
      durationMs: Math.round(performance.now() - start)
    };
    fs.writeFileSync(failureLog, JSON.stringify(failures, null, 2) + '\n');
    fs.writeFileSync(metadata, JSON.stringify(summary, null, 2) + '\n');
    return summary;
  } finally {
    for (const fd of files) fs.closeSync(fd);
  }
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (args.length === 1 && args[0] === '--help') {
    console.log(USAGE);
  } else {
    try {
      const result = runExperiment(parseArgs(args));
      console.log(JSON.stringify(result, null, 2));
      if (result.failed) {
        console.error('Failed match seeds and reasons are in failures.json.');
        process.exitCode = 1;
      }
    } catch (error) {
      console.error(error.message);
      console.error(USAGE);
      process.exitCode = 1;
    }
  }
}

module.exports = { COMBINATIONS, parseArgs, matchAt, runExperiment };
