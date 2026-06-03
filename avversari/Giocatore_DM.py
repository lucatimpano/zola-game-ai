import time
import math
from collections import defaultdict

# ──────────────────────────────────────────────────────────────────────────────
# ZolaApex 400 IQ Edition - Pure Math & Speed
# ──────────────────────────────────────────────────────────────────────────────

EXACT = 0
LOWERBOUND = 1
UPPERBOUND = 2

class TimeExpiredException(Exception): pass

class ZolaApex:
    __slots__ = ['game', 'deadline', 'nodes', 'tt', 'history', 'killers',
                 'size', 'squares', 'sq_weights', 'W_MATERIAL', '_DELTA_MARGIN',
                 '_game_actions', '_game_result', 'root_player']

    LMR_MIN_DEPTH = 3
    LMR_THRESHOLD = 4

    def __init__(self, game, timeout=3.0, tt=None):
        self.game = game
        self.deadline = time.perf_counter() + timeout - 0.05
        self.nodes = 0
        self.tt = tt if tt is not None else {}
        self.history = defaultdict(int)
        self.killers = [[None, None] for _ in range(64)]

        self.size = getattr(game, 'size', 8)
        self.squares = self.size * self.size
        # Torna la tua geniale mappa dei pesi, ma iper-ottimizzata!
        self.sq_weights = self._precompute_1d_weights()
        self.W_MATERIAL = 100_000
        self._DELTA_MARGIN = self.W_MATERIAL + 1000

        self._game_actions = game.actions
        self._game_result = game.result

    def _precompute_1d_weights(self):
        raw = {}
        for r in range(self.size):
            for c in range(self.size):
                raw[(r, c)] = (2 * r - (self.size - 1)) ** 2 + (2 * c - (self.size - 1)) ** 2
        ordered = sorted(set(raw.values()))
        lv = {v: i + 1 for i, v in enumerate(ordered)}
        weights_1d = [0] * self.squares
        for r in range(self.size):
            for c in range(self.size):
                lvl = lv[raw[(r, c)]]
                weights_1d[r * self.size + c] = 100_000 + (10 - lvl) * 35
        return tuple(weights_1d) # Immutabile e veloce in RAM

    def evaluate_flat(self, board_tuple, rem_depth):
        """La tua valutazione originale: intoccabile e letale."""
        score = 0
        my_pieces = 0
        opp_pieces = 0
        pesi = self.sq_weights
        rp = self.root_player

        for i in range(self.squares):
            p = board_tuple[i]
            if p is None: continue
            if p == rp:
                score += pesi[i]
                my_pieces += 1
            else:
                score -= pesi[i]
                opp_pieces += 1

        if opp_pieces == 0: return 10_000_000 + rem_depth * 1000
        if my_pieces == 0: return -10_000_000 - rem_depth * 1000
        return score

    def _order(self, moves, depth, tt_move):
        """Move Ordering vettorializzato in C tramite Tuple. Niente overhead."""
        d = depth if depth < 63 else 63
        k0, k1 = self.killers[d]
        pesi = self.sq_weights
        size = self.size
        hist_get = self.history.get

        scored = [(
            3_000_000 if m == tt_move else
            2_000_000 + pesi[m[1][0] * size + m[1][1]] if m[2] else
            1_500_000 if m == k0 else
            1_400_000 if m == k1 else
            hist_get(m, 0), m
        ) for m in moves]

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored]

    def _store_killer(self, move, depth):
        if move[2]: return
        d = depth if depth < 63 else 63
        kd = self.killers[d]
        if move != kd[0]:
            kd[1] = kd[0]
            kd[0] = move

    def _quiesce(self, state, alpha, beta, maximizing, qdepth):
        self.nodes += 1
        if self.nodes & 255 == 0 and time.perf_counter() > self.deadline:
            raise TimeExpiredException()

        # Generatore inline C-Optimized
        board_tuple = tuple(cell for row in state.board for cell in row)
        stand_pat = self.evaluate_flat(board_tuple, qdepth)

        if abs(stand_pat) > 9_000_000: return stand_pat

        if maximizing:
            if stand_pat >= beta: return beta
            if stand_pat + self._DELTA_MARGIN < alpha: return stand_pat
            if stand_pat > alpha: alpha = stand_pat
        else:
            if stand_pat <= alpha: return alpha
            if stand_pat - self._DELTA_MARGIN > beta: return stand_pat
            if stand_pat < beta: beta = stand_pat

        captures = [m for m in self._game_actions(state) if m[2]]
        if not captures: return stand_pat

        pesi = self.sq_weights
        size = self.size
        captures.sort(key=lambda m: pesi[m[1][0] * size + m[1][1]], reverse=True)
        res_func = self._game_result

        for m in captures:
            child = res_func(state, m)
            if maximizing:
                val = self._quiesce(child, alpha, beta, False, qdepth - 1)
                if val > stand_pat: stand_pat = val
                if stand_pat > alpha: alpha = stand_pat
                if alpha >= beta: break
            else:
                val = self._quiesce(child, alpha, beta, True, qdepth - 1)
                if val < stand_pat: stand_pat = val
                if stand_pat < beta: beta = stand_pat
                if alpha >= beta: break

        return stand_pat

    def _ab(self, state, depth, alpha, beta, maximizing):
        self.nodes += 1
        if self.nodes & 255 == 0 and time.perf_counter() > self.deadline:
            raise TimeExpiredException()

        board_tuple = tuple(cell for row in state.board for cell in row)
        h = (board_tuple, state.to_move)

        alpha_orig = alpha
        beta_orig = beta
        tt_move = None

        tt_entry = self.tt.get(h)
        if tt_entry:
            td, tf, tv, tm = tt_entry
            tt_move = tm
            if td >= depth:
                if tf == EXACT: return tv, tm
                elif tf == LOWERBOUND and tv > alpha: alpha = tv
                elif tf == UPPERBOUND and tv < beta: beta = tv
                if alpha >= beta: return tv, tm

        static_eval = self.evaluate_flat(board_tuple, depth)
        if abs(static_eval) > 9_000_000: return static_eval, None

        legal = self._game_actions(state)
        if not legal: return static_eval, None

        if depth <= 0:
            return self._quiesce(state, alpha, beta, maximizing, 0), None

        # Static Null Move
        if depth < 3:
            margin = 250 * depth
            if maximizing and static_eval - margin >= beta: return static_eval, None
            if not maximizing and static_eval + margin <= alpha: return static_eval, None

        # Internal Iterative Deepening (IID) 400 IQ
        if depth >= 4 and not tt_move:
            self._ab(state, depth - 2, alpha, beta, maximizing)
            if h in self.tt: tt_move = self.tt[h][3]

        ordered = self._order(legal, depth, tt_move)
        best_move = ordered[0]
        pv_node = True

        res_func = self._game_result

        if maximizing:
            best_val = -math.inf
            for i, move in enumerate(ordered):
                child = res_func(state, move)

                reduction = 0
                if depth >= self.LMR_MIN_DEPTH and i >= self.LMR_THRESHOLD and not move[2] and move != tt_move:
                    reduction = 1 + (1 if i >= 8 else 0)

                # NegaScout/PVS Applicato a Minimax
                if pv_node:
                    val, _ = self._ab(child, depth - 1, alpha, beta, False)
                    pv_node = False
                else:
                    val, _ = self._ab(child, depth - 1 - reduction, alpha, alpha + 1, False)
                    if val > alpha and reduction > 0:
                        val, _ = self._ab(child, depth - 1, alpha, alpha + 1, False)
                    if alpha < val < beta:
                        val, _ = self._ab(child, depth - 1, alpha, beta, False)

                if val > best_val:
                    best_val = val
                    best_move = move
                if best_val > alpha: alpha = best_val

                if alpha >= beta:
                    self._store_killer(move, depth)
                    if not move[2]: self.history[move] += depth * depth
                    break

            tf = EXACT if (alpha_orig < best_val < beta_orig) else (LOWERBOUND if best_val >= beta_orig else UPPERBOUND)
            self.tt[h] = (depth, tf, best_val, best_move)
            return best_val, best_move

        else:
            best_val = math.inf
            for i, move in enumerate(ordered):
                child = res_func(state, move)

                reduction = 0
                if depth >= self.LMR_MIN_DEPTH and i >= self.LMR_THRESHOLD and not move[2] and move != tt_move:
                    reduction = 1 + (1 if i >= 8 else 0)

                if pv_node:
                    val, _ = self._ab(child, depth - 1, alpha, beta, True)
                    pv_node = False
                else:
                    val, _ = self._ab(child, depth - 1 - reduction, beta - 1, beta, True)
                    if val < beta and reduction > 0:
                        val, _ = self._ab(child, depth - 1, beta - 1, beta, True)
                    if alpha < val < beta:
                        val, _ = self._ab(child, depth - 1, alpha, beta, True)

                if val < best_val:
                    best_val = val
                    best_move = move
                if best_val < beta: beta = best_val

                if alpha >= beta:
                    self._store_killer(move, depth)
                    if not move[2]: self.history[move] += depth * depth
                    break

            tf = EXACT if (alpha_orig < best_val < beta_orig) else (LOWERBOUND if best_val >= beta_orig else UPPERBOUND)
            self.tt[h] = (depth, tf, best_val, best_move)
            return best_val, best_move

    def search(self, state):
        self.root_player = state.to_move
        legal = self._game_actions(state)
        if not legal: return None

        best_move = sorted(legal, key=lambda m: 1 if m[2] else 0, reverse=True)[0]
        depth = 1
        best_val_iter = -math.inf

        try:
            while True:
                # Aspiration Windows
                if depth >= 3 and abs(best_val_iter) < 9_000_000:
                    delta = 2000
                    alpha = best_val_iter - delta
                    beta = best_val_iter + delta
                else:
                    delta = math.inf
                    alpha = -math.inf
                    beta = math.inf

                while True:
                    root_ordered = self._order(legal, depth, best_move)
                    current_best_val = -math.inf
                    current_best_move = root_ordered[0]

                    for i, move in enumerate(root_ordered):
                        self.nodes += 1
                        if self.nodes & 255 == 0 and time.perf_counter() > self.deadline:
                            raise TimeExpiredException()

                        child = self._game_result(state, move)

                        if i == 0:
                            v, _ = self._ab(child, depth - 1, alpha, beta, False)
                        else:
                            v, _ = self._ab(child, depth - 1, alpha, alpha + 1, False)
                            if alpha < v < beta:
                                v, _ = self._ab(child, depth - 1, alpha, beta, False)

                        if v > current_best_val:
                            current_best_val = v
                            current_best_move = move

                        if current_best_val > alpha: alpha = current_best_val

                    if current_best_val <= alpha - delta + 1:
                        delta *= 4
                        alpha = best_val_iter - delta
                    elif current_best_val >= beta + delta - 1:
                        delta *= 4
                        beta = best_val_iter + delta
                    else:
                        break

                best_val_iter = current_best_val
                best_move = current_best_move
                depth += 1

                if depth % 4 == 0:
                    for k in self.history: self.history[k] >>= 1

        except TimeExpiredException:
            pass

        return best_move

def playerStrategy(game, state, timeout=3):
    if not hasattr(playerStrategy, "tt_cache"): playerStrategy.tt_cache = {}
    if len(playerStrategy.tt_cache) > 2_500_000: playerStrategy.tt_cache.clear()

    engine = ZolaApex(game, timeout=timeout, tt=playerStrategy.tt_cache)
    return engine.search(state)
