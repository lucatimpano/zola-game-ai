import math
import random
import time


# Profondita di ricerca fissa. Puoi cambiarla senza toccare il resto del file.
#SEARCH_DEPTH = 2


def evaluate_state(game, state, root_player):
    """Valuta lo stato dal punto di vista di root_player."""
    winner = game.winner(state)
    if winner == root_player:
        return 10_000
    if winner == game.opponent(root_player):
        return -10_000
    if winner is not None:
        return 0

    # root_player rappresenta la nostra IA, opponent e l'avversario
    opponent = game.opponent(root_player)
    root_count = state.count(root_player)
    opponent_count = state.count(opponent)

    # In Zola le mosse NON catturanti portano i pezzi verso i bordi (livello distanza
    # crescente) — uno svantaggio strategico. Contiamo SOLO le mosse catturanti come
    # indicatore di forza posizionale.
    root_moves = game._actions_for_player(state, root_player)
    opponent_moves = game._actions_for_player(state, opponent)
    
    # m[2] indica se la mossa e una cattura (True) o uno spostamento (False).
    # Filtriamo e contiamo solo le catture disponibili per entrambi.
    root_captures = sum(1 for m in root_moves if m[2])
    opponent_captures = sum(1 for m in opponent_moves if m[2])

    # Il numero di pedine e dominante (obiettivo: eliminare tutte le avversarie).
    # Le catture disponibili pesano come indicatore di posizione offensiva.
    return 10 * (root_count - opponent_count) + 3 * (root_captures - opponent_captures)

class TimeoutError(Exception):
    pass

def sort_moves_by_capture(moves):
    return sorted(moves, key=lambda move: move[2], reverse=True)

def alphabeta(game, state, depth, alpha, beta, maximizing_player, root_player, deadline=None):
    
    #controllo la deadline 
    if time.time() >= deadline:
        raise TimeoutError()
    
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
            not maximizing_player, root_player, deadline
        )

    # ordinare le mosse per cattura per migliorare l'efficienza dell'alpha-beta
    legal_moves = sort_moves_by_capture(legal_moves)
    best_moves = []

    if maximizing_player:
        value = -math.inf
        for move in legal_moves:
            child_state = game.result(state, move)
            child_value, _ = alphabeta(
                game,
                child_state,
                depth - 1,
                alpha,
                beta,
                False,
                root_player,
                deadline
            )

            if child_value > value:
                value = child_value
                best_moves = [move]
            elif child_value == value:
                best_moves.append(move)

            alpha = max(alpha, value)
            if alpha >= beta:
                break

        return value, random.choice(best_moves) if best_moves else None     #random.choise forse da cambiare

    value = math.inf
    for move in legal_moves:
        child_state = game.result(state, move)
        child_value, _ = alphabeta(
            game,
            child_state,
            depth - 1,
            alpha,
            beta,
            True,
            root_player,
            deadline
        )

        if child_value < value:
            value = child_value
            best_moves = [move]
        elif child_value == value:
            best_moves.append(move)

        beta = min(beta, value)
        if alpha >= beta:
            break

    return value, random.choice(best_moves) if best_moves else None


def playerStrategy(game, state, timeout=3):
    """Strategia di esempio: alpha-beta con profondita fissa SEARCH_DEPTH."""
    legal_moves = game.actions(state)
    if not legal_moves:
        return None
    
    best_move = random.choice(legal_moves)  # Default move in case of timeout

    deadline = time.time() + timeout * 0.9

    for depth in range(1, 100):  # Iterative deepening
        try:
            val , move = alphabeta(
                game,
                state,
                depth,
                -math.inf,
                math.inf,
                True,
                state.to_move,
                deadline
            )

            best_move = move # Aggiorna la mossa migliore trovata finora
            print(f"Livello {depth} completato")


            # Se troviamo gia un nodo vincente inutile andare avanti
            if move is not None:
                if val >= 10_000:
                    break
        except TimeoutError:
            break   
    return best_move
