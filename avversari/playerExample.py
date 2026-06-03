"""
Esercizio svolto da:
- Angelo Capogrosso 276719
- Rossana Svizzero 276622
- Mattia Gravina 281454
"""

import time

def playerStrategy(game, state, timeout):
    """
    Minimax con Alpha-Beta Pruning e Iterative Deepening.
    """
    start_time = time.perf_counter()
    time_limit = timeout - 0.3 
    
    player = state.to_move
    legal_moves = game.actions(state)
    
    if not legal_moves:
        return None

    # Ordiniamo le mosse: le catture per prime (spesso sono le migliori)
    legal_moves.sort(key=lambda m: m[2], reverse=True)

    best_move = legal_moves[0]
    
    # Ricerca a profondità crescente (Iterative Deepening)
    for depth in range(2, 100):
        try:
            current_best = find_best_move(game, state, depth, player, start_time, time_limit)
            if current_best:
                best_move = current_best
        except TimeoutError:
            # Se il tempo scade durante la ricerca a una certa profondità, 
            # usiamo la mossa della profondità precedente
            break
            
    return best_move

def find_best_move(game, state, depth, player, start_time, time_limit):
    """Esegue la ricerca Alpha-Beta a una profondità fissa."""
    alpha = -float('inf')
    beta = float('inf')
    best_m = None
    
    moves = game.actions(state)
    moves.sort(key=lambda m: m[2], reverse=True)

    for move in moves:
        # Controllo tempo
        if time.perf_counter() - start_time > time_limit:
            raise TimeoutError
            
        new_state = game.result(state, move)
        val = minimax(game, new_state, depth - 1, alpha, beta, False, player, start_time, time_limit)
        
        if val > alpha:
            alpha = val
            best_m = move
            
    return best_m

def minimax(game, state, depth, alpha, beta, maximizing, player, start_time, time_limit):
    """Algoritmo Alpha-Beta ricorsivo."""
    # Controllo tempo
    if time.perf_counter() - start_time > time_limit:
        raise TimeoutError

    if depth == 0 or game.is_terminal(state):
        return evaluate(game, state, player)

    moves = game.actions(state)
    
    # Gestione del salto del turno
    if not moves:
        new_state = game.pass_turn(state)
        return minimax(game, new_state, depth, alpha, beta, not maximizing, player, start_time, time_limit)

    moves.sort(key=lambda m: m[2], reverse=True)

    if maximizing:
        v = -float('inf')
        for move in moves:
            v = max(v, minimax(game, game.result(state, move), depth - 1, alpha, beta, False, player, start_time, time_limit))
            alpha = max(alpha, v)
            if beta <= alpha:
                break
        return v
    else:
        v = float('inf')
        for move in moves:
            v = min(v, minimax(game, game.result(state, move), depth - 1, alpha, beta, True, player, start_time, time_limit))
            beta = min(beta, v)
            if beta <= alpha:
                break
        return v


def evaluate(game, state, player):
    opp = game.opponent(player)
    
    # 1. Utility Terminale
    winner = game.winner(state)
    if winner:
        return 1000000 if winner == player else -1000000

    my_pieces = state.count(player)
    opp_pieces = state.count(opp)
    # Più la scacchiera è vuota, più ogni pezzo è prezioso
    material_weight = 1000 + (64 - (my_pieces + opp_pieces)) * 10
    material_score = (my_pieces - opp_pieces) * material_weight

    # 3. Potenziale di Fuoco (Gittata Queen-like)
    # Valutiamo quante caselle nemiche o vuote "vediamo" in linea retta
    # Questo premia il centro naturalmente, ma solo se è libero da ostacoli.
    my_actions = game._actions_for_player(state, player)
    opp_actions = game._actions_for_player(state, opp)
    
    # Mobilità pura (capacità di manovra)
    mobility_score = (len(my_actions) - len(opp_actions)) * 25
    
    # Attacco diretto: quante catture diverse possiamo fare?
    my_captures = sum(1 for m in my_actions if m[2])
    opp_captures = sum(1 for m in opp_actions if m[2])
    attack_score = (my_captures - opp_captures) * 50

    # 4. Sicurezza (Pezzi sotto attacco)
    # Un pezzo è sicuro se non è nella destinazione di una cattura nemica
    threatened_positions = {m[1] for m in opp_actions if m[2]}
    my_threatened = 0
    for r in range(state.size):
        for c in range(state.size):
            if state.board[r][c] == player and (r, c) in threatened_positions:
                my_threatened += 1
    
    safety_score = my_threatened * -200 # Penalità per pezzi esposti

    # 5. Centralità 
    # Bonus = (Distanza massima - Distanza corrente)
    pos_score = 0
    max_lvl = 9 
    for r in range(state.size):
        for c in range(state.size):
            if state.board[r][c] == player:
                pos_score += (max_lvl - game.get_distance_level(r, c))
            elif state.board[r][c] == opp:
                pos_score -= (max_lvl - game.get_distance_level(r, c))

    return material_score + mobility_score + attack_score + safety_score + (pos_score * 5)