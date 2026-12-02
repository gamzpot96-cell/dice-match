'use strict';

const engine = require('../../js/engine/game.js');
const ai = require('../../js/ai.js');
const { createStreams } = require('./rng.js');

const DIFFICULTIES = ['easy', 'normal', 'hard'];
const ENGINE_VERSION = engine.newGame().version;
const DEFAULT_MAX_ACTIONS = 500;

function simulateMatch({ matchId, seed, difficulties, firstPlayer, maxActions = DEFAULT_MAX_ACTIONS, onAction }) {
  if (difficulties.length !== 2 || difficulties.some(level => !DIFFICULTIES.includes(level))) {
    throw new Error('Two supported difficulty levels are required');
  }
  if (!Number.isSafeInteger(maxActions) || maxActions < 1) {
    throw new RangeError('maxActions must be a positive safe integer');
  }

  const rng = createStreams(seed);
  let state = engine.newGame(firstPlayer);
  let actions = 0;
  let turns = 0;
  const attacks = [0, 0];
  const shields = [0, 0];
  const events = [];

  function record(player, type, value, original = null) {
    events.push({
      match_id: matchId, event_id: events.length + 1, player,
      event_type: type, dice_value: value, original_value: original
    });
  }

  while (state.phase !== 'finished') {
    if (actions >= maxActions) {
      throw new Error(`Maximum action count ${maxActions} exceeded (seed ${seed}, phase ${state.phase})`);
    }
    actions++;
    const before = state;
    const actor = state.currentPlayer;
    const difficulty = difficulties[actor];
    switch (state.phase) {
      case 'roll':
        state = engine.roll(state, rng.dice);
        record(actor, state.pending.kind === 'normal' ? 'normal_roll' : 'start_shield', state.pending.value);
        break;
      case 'choose-reroll':
        state = engine.chooseReroll(state, ai.chooseRerollResult(state, difficulty));
        break;
      case 'place': {
        if (ai.chooseRerollAction(state, difficulty)) {
          state = engine.reroll(state, rng.dice);
          record(actor, 'reroll_candidate', state.lastAction.candidate, state.lastAction.original);
          break;
        }
        const move = ai.choosePlacement(state, difficulty, rng.ai[actor]);
        if (!move || !engine.placementsFor(state).some(p => p.player === move.player && p.line === move.line)) {
          throw new Error('AI returned no legal placement');
        }
        state = engine.place(state, move.player, move.line, rng.dice);
        if (state.lastAction.type === 'attack') {
          attacks[actor]++;
          record(actor, 'reward_shield', state.lastAction.shieldValue);
        } else if (state.lastAction.shield) {
          shields[actor]++;
        }
        // The engine settles a turn by clearing pending, even if the actor keeps the turn.
        if (state.pending === null) turns++;
        break;
      }
      default:
        throw new Error(`Unexpected engine phase: ${state.phase}`);
    }
    onAction?.(before, state);
  }

  const result = engine.resultFor(state);
  return {
    match: {
      match_id: matchId, seed, p0_difficulty: difficulties[0], p1_difficulty: difficulties[1],
      first_player: firstPlayer, winner: result.winner, is_draw: result.isDraw,
      p0_total_score: result.totals[0], p1_total_score: result.totals[1],
      p0_lines_won: result.wins[0], p1_lines_won: result.wins[1], turn_count: turns,
      p0_reroll_used: state.rerollUsed[0], p1_reroll_used: state.rerollUsed[1],
      p0_attacks: attacks[0], p1_attacks: attacks[1], p0_shields: shields[0], p1_shields: shields[1]
    },
    events
  };
}

module.exports = { simulateMatch, DIFFICULTIES, ENGINE_VERSION, DEFAULT_MAX_ACTIONS };
