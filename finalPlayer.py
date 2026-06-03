"""
ZOLA AI
Luca Timpano 276570
Giada Scanga 280865
Greta Tigano 281453
"""

import math
import random
import time

ZOBRIST_TABLE = [[[random.getrandbits(64) for _ in range(2)] for _ in range(8)] for _ in range(8)]
ZOBRIST_TURN = random.getrandbits(64)

def get_player_idx(piece, root_player):
    """Restituisce l'indice (0 o 1) associato al giocatore ai fini dell'hashing."""
    return 0 if piece == root_player else 1

def compute_initial_hash(game, state, root_player):
    """Calcola l'hash Zobrist iniziale per lo stato corrente."""
    h = 0
    for r in range(game.size):
        for c in range(game.size):
            piece = state.board[r][c]
            if piece is not None:
                pidx = get_player_idx(piece, root_player)
                h ^= ZOBRIST_TABLE[r][c][pidx]
    if state.to_move != root_player:
        h ^= ZOBRIST_TURN
    return h


def evaluate_state(game, state, root_player, depth):
    """
    Valuta lo stato di gioco dal punto di vista del giocatore radice.
    Incorpora logiche di distance-to-mate e penalità per mosse vulnerabili.
    """
    winner = game.winner(state)
    if winner == root_player:
        return 10_000 + depth 
    if winner == game.opponent(root_player):
        return -10_000 - depth
    opponent = game.opponent(root_player)
    
    root_count = state.count(root_player)
    opponent_count = state.count(opponent)

    root_pos = sum(
        game.distance_levels[r][c]
        for r in range(game.size) for c in range(game.size)
        if state.board[r][c] == root_player
    )
    opponent_pos = sum(
        game.distance_levels[r][c]
        for r in range(game.size) for c in range(game.size)
        if state.board[r][c] == opponent
    )

    root_moves = game._actions_for_player(state, root_player)
    opponent_moves = game._actions_for_player(state, opponent)
    
    root_captures = sum(1 for m in root_moves if m[2])
    opponent_captures = sum(1 for m in opponent_moves if m[2])

    opponent_captures_targets = set()
    for m in opponent_moves:
        if m[2]:
            opponent_captures_targets.add(m[1])
            
    hanging_penalty = len(opponent_captures_targets)

    return (
        100 * (root_count - opponent_count)
        + 1 * (root_pos - opponent_pos)
        + 3 * (root_captures - opponent_captures)
        - 15 * hanging_penalty
    )


class TimeoutError(Exception):
    """Eccezione sollevata quando viene superato il limite di tempo per la ricerca."""
    pass


class SearchContext:
    """
    Gestisce il contesto della ricerca: limiti di tempo, nodi esplorati, 
    Transposition Table (TT) e Killer Moves.
    """
    def __init__(self, deadline, check_interval=32, tt=None, killers=None):
        self.deadline = deadline
        self.check_interval = check_interval
        self.nodes = 0
        self.tt = tt if tt is not None else {}
        self.killer_moves = killers if killers is not None else {}

    def tick(self):
        """Incrementa i nodi visitati e verifica il superamento del timeout periodico."""
        self.nodes += 1
        if self.nodes % self.check_interval == 0:
            if time.time() >= self.deadline:
                raise TimeoutError()

    def record_killer(self, depth, move):
        """Memorizza una mossa killer per una specifica profondità di ricerca."""
        if move[2]:  
            return
        if depth not in self.killer_moves:
            self.killer_moves[depth] = []
        if move not in self.killer_moves[depth]:
            self.killer_moves[depth].append(move)
            if len(self.killer_moves[depth]) > 2:
                self.killer_moves[depth].pop(0)


def sort_moves_by_capture(moves):
    """Ordina le mosse dando priorità a quelle di cattura."""
    return sorted(moves, key=lambda move: move[2], reverse=True)


def alphabeta(game, state, depth, alpha, beta, maximizing_player, root_player, ctx, current_hash=None):
    """
    Implementazione dell'algoritmo Alpha-Beta Pruning.
    Include Transposition Table, Move Ordering e Zobrist Hashing per ottimizzare l'esplorazione.
    """
    ctx.tick()

    if current_hash is None:
        current_hash = compute_initial_hash(game, state, root_player)
        
    key = current_hash
    tt_best_move = None

    if key in ctx.tt:
        entry = ctx.tt[key]
        tt_best_move = entry.get("best_move")
        
        if entry["depth"] >= depth:
            if entry["flag"] == "EXACT":
                return entry["value"], entry["best_move"]
            elif entry["flag"] == "LOWER":
                alpha = max(alpha, entry["value"])
            elif entry["flag"] == "UPPER":
                beta = min(beta, entry["value"])
            
            if alpha >= beta:
                return entry["value"], entry["best_move"]

    alpha_post_tt = alpha
    beta_post_tt = beta

    legal_moves = game.actions(state)

    if depth == 0 or game.is_terminal(state):
        return evaluate_state(game, state, root_player, depth), None

    if not legal_moves:
        passed_state = game.pass_turn(state)
        passed_hash = current_hash ^ ZOBRIST_TURN
        return alphabeta(
            game, passed_state, depth, alpha, beta,
            not maximizing_player, root_player, ctx, passed_hash
        )

    killers = ctx.killer_moves.get(depth, [])

    def move_score(m):
        if m == tt_best_move:
            return 10000
        if m[2]:  
            return 1000
        if m in killers:
            return 500 + killers.index(m)
        return 0

    legal_moves.sort(key=move_score, reverse=True)

    best_moves = []

    mover_idx = 0 if maximizing_player else 1
    captured_idx = 1 - mover_idx

    if maximizing_player:
        value = -math.inf
        for move in legal_moves:
            (r1, c1), (r2, c2), is_capture = move
            
            child_hash = current_hash ^ ZOBRIST_TABLE[r1][c1][mover_idx]
            if is_capture:
                child_hash ^= ZOBRIST_TABLE[r2][c2][captured_idx]
            child_hash ^= ZOBRIST_TABLE[r2][c2][mover_idx] ^ ZOBRIST_TURN
            
            child_state = game.result(state, move)
            child_value, _ = alphabeta(
                game, child_state, depth - 1,
                alpha, beta, False, root_player, ctx, child_hash
            )

            if child_value > value:
                value = child_value
                best_moves = [move]
            elif child_value == value:
                best_moves.append(move)

            alpha = max(alpha, value)
            if alpha >= beta:
                ctx.record_killer(depth, move)
                break
    else:
        value = math.inf
        for move in legal_moves:
            (r1, c1), (r2, c2), is_capture = move
            
            child_hash = current_hash ^ ZOBRIST_TABLE[r1][c1][mover_idx]
            if is_capture:
                child_hash ^= ZOBRIST_TABLE[r2][c2][captured_idx]
            child_hash ^= ZOBRIST_TABLE[r2][c2][mover_idx] ^ ZOBRIST_TURN
            
            child_state = game.result(state, move)
            child_value, _ = alphabeta(
                game, child_state, depth - 1,
                alpha, beta, True, root_player, ctx, child_hash
            )

            if child_value < value:
                value = child_value
                best_moves = [move]
            elif child_value == value:
                best_moves.append(move)

            beta = min(beta, value)
            if alpha >= beta:
                ctx.record_killer(depth, move)
                break

    best_move = random.choice(best_moves) if best_moves else None

    if value <= alpha_post_tt:
        flag = "UPPER"
    elif value >= beta_post_tt:
        flag = "LOWER"
    else:
        flag = "EXACT"

    ctx.tt[key] = {
        "value": value,
        "depth": depth,
        "flag": flag,
        "best_move": best_move
    }

    return value, best_move


def playerStrategy(game, state, timeout=3):
    """
    Rappresenta l'entry point per la decisione del giocatore IA.
    Utilizza Iterative Deepening Search con l'algoritmo Alpha-Beta e gestione del timeout.
    """
    legal_moves = game.actions(state)
    if not legal_moves:
        return None

    best_move = random.choice(legal_moves)

    deadline = time.time() + timeout * 0.9
    tt = {}
    root_hash = compute_initial_hash(game, state, state.to_move)
    for depth in range(1, 100):
        killers = {}  
        ctx = SearchContext(deadline, check_interval=32, tt=tt, killers=killers)
        try:
            val, move = alphabeta(
                game, state, depth,
                -math.inf, math.inf,
                True, state.to_move, ctx, root_hash
            )

            best_move = move
            #print(f"Livello {depth} completato ({ctx.nodes} nodi)")

            if move is not None and val >= 10_000:
                break

        except TimeoutError:
            #print(f"Timeout a livello {depth} dopo {ctx.nodes} nodi, uso livello {depth - 1}")
            break
    #print(f"Livello {depth} completato ({ctx.nodes} nodi)")
    return best_move
