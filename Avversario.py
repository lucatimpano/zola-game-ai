import math
import random
import time


def evaluate_state(game, state, root_player):
    """Valuta lo stato dal punto di vista di root_player."""
    winner = game.winner(state)
    if winner == root_player:
        return 10_000
    if winner == game.opponent(root_player):
        return -10_000
    opponent = game.opponent(root_player)
    
    root_count = state.count(root_player)
    opponent_count = state.count(opponent)

    # Bonus posizionale secondario (somma livelli)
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

    # Il conteggio pedine domina sempre (x100), per non sacrificarle MAI.
    # Posizione e catture sono hint secondari
    return (
        100 * (root_count - opponent_count)
        + 1 * (root_pos - opponent_pos)
        + 3 * (root_captures - opponent_captures)
    )

class TimeoutError(Exception):
    pass


class SearchContext:
    """Tiene traccia del numero di nodi visitati e della deadline.
    Controlla il tempo solo ogni N nodi (check_interval) invece che a ogni nodo,
    riducendo il costo delle system call a time.time()."""

    def __init__(self, deadline, check_interval=32, tt=None):
        self.deadline = deadline
        self.check_interval = check_interval
        self.nodes = 0
        self.tt = tt if tt is not None else {}

    def tick(self):
        """Va chiamato a ogni nodo. Controlla il tempo solo ogni check_interval nodi."""
        self.nodes += 1
        if self.nodes % self.check_interval == 0:
            if time.time() >= self.deadline:
                raise TimeoutError()


def sort_moves_by_capture(moves):
    return sorted(moves, key=lambda move: move[2], reverse=True)

def make_key(state):
    # Creaimo una chiave univoca per lo stato corrente immutabile per il dizionario
    return (tuple(tuple(row) for row in state.board), state.to_move)

def alphabeta(game, state, depth, alpha, beta, maximizing_player, root_player, ctx):
    # Incrementa il contatore di nodi e controlla il tempo ogni 32 nodi
    ctx.tick()

    key = make_key(state)
    tt_best_move = None

    if key in ctx.tt:
        entry = ctx.tt[key]
        tt_best_move = entry.get("best_move")
        
        # Possiamo usare il valore memorizzato solo se la ricerca passata
        # era profonda almeno quanto quella che stiamo effettuando ora.
        if entry["depth"] >= depth:
            if entry["flag"] == "EXACT":
                # if depth >= 2:
                #     print(f"  [TT CUT] Trovato valore EXACT per profondità {depth} (salvati {entry['depth']} livelli di ricerca)")
                return entry["value"], entry["best_move"]
            elif entry["flag"] == "LOWER":
                alpha = max(alpha, entry["value"])
            elif entry["flag"] == "UPPER":
                beta = min(beta, entry["value"])
            
            # Se i limiti si incrociano, facciamo un taglio immediato
            if alpha >= beta:
                # if depth >= 2:
                #     print(f"  [TT CUT] Taglio Alpha-Beta tramite limiti LOWER/UPPER a profondità {depth}!")
                return entry["value"], entry["best_move"]

    # Salviamo i limiti reali (dopo che la TT li ha eventualmente ristretti)
    alpha_post_tt = alpha
    beta_post_tt = beta

    legal_moves = game.actions(state)

    if depth == 0 or game.is_terminal(state):
        return evaluate_state(game, state, root_player), None

    # Se non ci sono mosse, in Zola si e obbligati a PASSARE il turno.
    # Invece di fermarci e valutare subito lo stato (sbagliato), simuliamo
    # il passaggio del turno e continuiamo a calcolare per vedere cosa fara l'avversario.
    if not legal_moves:
        passed_state = game.pass_turn(state)
        return alphabeta(
            game, passed_state, depth, alpha, beta,
            not maximizing_player, root_player, ctx
        )

    # Metti le catture prima per migliorare il pruning alpha-beta
    legal_moves = sort_moves_by_capture(legal_moves)

    if tt_best_move is not None and tt_best_move in legal_moves:
        # if depth >= 2:
        #     print(f"  [TT HINT] Metto mossa suggerita {tt_best_move} in cima alle mosse (profondità {depth})")
        legal_moves.remove(tt_best_move)
        legal_moves.insert(0, tt_best_move)

    best_moves = []

    if maximizing_player:
        value = -math.inf
        for move in legal_moves:
            child_state = game.result(state, move)
            child_value, _ = alphabeta(
                game, child_state, depth - 1,
                alpha, beta, False, root_player, ctx
            )

            if child_value > value:
                value = child_value
                best_moves = [move]
            elif child_value == value:
                best_moves.append(move)

            alpha = max(alpha, value)
            if alpha >= beta:
                break  # Potatura alpha-beta
    else:
        value = math.inf
        for move in legal_moves:
            child_state = game.result(state, move)
            child_value, _ = alphabeta(
                game, child_state, depth - 1,
                alpha, beta, True, root_player, ctx
            )

            if child_value < value:
                value = child_value
                best_moves = [move]
            elif child_value == value:
                best_moves.append(move)

            beta = min(beta, value)
            if alpha >= beta:
                break  # Potatura alpha-beta

    # 1. Scegliamo la mossa migliore da salvare
    best_move = random.choice(best_moves) if best_moves else None

    # 2. Determiniamo il flag corretto confrontando con i limiti post-TT
    if value <= alpha_post_tt:
        flag = "UPPER"
    elif value >= beta_post_tt:
        flag = "LOWER"
    else:
        flag = "EXACT"

    # 3. Salviamo l'entry nella tabella
    ctx.tt[key] = {
        "value": value,
        "depth": depth,
        "flag": flag,
        "best_move": best_move
    }

    return value, best_move


def playerStrategy(game, state, timeout=3):
    """Iterative deepening alpha-beta con gestione del tempo tramite SearchContext."""
    legal_moves = game.actions(state)
    if not legal_moves:
        return None

    best_move = random.choice(legal_moves)  # Mossa di default in caso di timeout immediato

    deadline = time.time() + timeout * 0.9
    tt = {}
    for depth in range(1, 100):  # Iterative deepening: esplora livelli crescenti
        ctx = SearchContext(deadline, check_interval=32, tt=tt)
        try:
            val, move = alphabeta(
                game, state, depth,
                -math.inf, math.inf,
                True, state.to_move, ctx
            )

            # Il livello e stato completato interamente: aggiorna la mossa migliore
            best_move = move
            print(f"Livello {depth} completato ({ctx.nodes} nodi)")

            # Se abbiamo gia trovato una vittoria sicura, inutile andare oltre
            if move is not None and val >= 10_000:
                break

        except TimeoutError:
            print(f"Timeout a livello {depth} dopo {ctx.nodes} nodi, uso livello {depth - 1}")
            break

    return best_move


    
