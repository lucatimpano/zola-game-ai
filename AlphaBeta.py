import math
import random
import time

# --- ZOBRIST HASHING INITIALIZATION ---
# Tabella 3D: [riga][colonna][pezzo]
ZOBRIST_TABLE = [[[random.getrandbits(64) for _ in range(2)] for _ in range(8)] for _ in range(8)]
ZOBRIST_TURN = random.getrandbits(64)

def get_player_idx(piece, root_player):
    return 0 if piece == root_player else 1

def compute_initial_hash(game, state, root_player):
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
# ----------------------------------------

def _has_ally_on_line(board, r, c, player, size, distance_levels):
    """Controlla se la pedina in (r,c) ha almeno un alleato su una linea retta
    che la copre (cioè un alleato a livello >= il suo, visibile attraverso celle vuote).
    Si interrompe al primo alleato trovato → O(8*N) nel caso peggiore per pedina."""
    DIRECTIONS = ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1))
    current_level = distance_levels[r][c]
    for dr, dc in DIRECTIONS:
        nr, nc = r + dr, c + dc
        while 0 <= nr < size and 0 <= nc < size and board[nr][nc] is None:
            nr += dr
            nc += dc
        if (0 <= nr < size and 0 <= nc < size
                and board[nr][nc] == player
                and distance_levels[nr][nc] >= current_level):
            return True
    return False


def evaluate_state(game, state, root_player, depth):
    """Valuta lo stato dal punto di vista di root_player.
    Implementa la gestione del 'Distance-to-Mate' per risolvere il Paradosso dell'Orizzonte,
    premiando le vittorie più vicine alla radice della ricerca e ritardando le sconfitte.

    OTTIMIZZAZIONE: tutto il calcolo (posizione, conteggio, copertura) è fuso in un
    singolo loop O(N²) sulla board, evitando 3+ passaggi separati."""
    winner = game.winner(state)
    if winner == root_player:
        # Se vinciamo, più profondità rimanente (depth) c'è, più la vittoria è stata veloce.
        # Es: depth=4 (1 mossa dalla radice) -> 10.004 > depth=2 (3 mosse dalla radice) -> 10.002
        return 10_000 + depth  # Vittoria più veloce = punteggio più alto
    if winner == game.opponent(root_player):
        # Se perdiamo, vogliamo massimizzare il punteggio (avvicinarci a 0).
        # Es: depth=2 (3 mosse) -> -10.002 > depth=4 (1 mossa) -> -10.004. Scegliamo di perdere il più tardi possibile!
        return -10_000 - depth # Sconfitta più lenta = punteggio 'meno peggio'
    opponent = game.opponent(root_player)

    # === SINGOLO LOOP: posizione + conteggio + copertura in un unico passaggio ===
    board = state.board
    size = game.size
    dl = game.distance_levels

    # La coverage (cecchini) è il calcolo più costoso: O(8*N) per pedina.
    # La calcoliamo solo a depth >= 2, saltando le foglie più profonde (depth 0-1)
    # dove la velocità è critica e la coverage aggiunge poco alla decisione.
    compute_coverage = (depth >= 2)

    root_pos = 0
    root_count = 0
    root_coverage = 0
    opponent_pos = 0
    opponent_count = 0
    opponent_coverage = 0

    for r in range(size):
        row = board[r]
        dl_row = dl[r]
        for c in range(size):
            piece = row[c]
            if piece is None:
                continue
            lv = dl_row[c]
            if piece == root_player:
                root_count += 1
                root_pos += lv
                if compute_coverage and _has_ally_on_line(board, r, c, root_player, size, dl):
                    root_coverage += 1
            else:
                opponent_count += 1
                opponent_pos += lv
                if compute_coverage and _has_ally_on_line(board, r, c, opponent, size, dl):
                    opponent_coverage += 1

    # === CATTURE e HANGING PENALTY ===
    root_moves = game._actions_for_player(state, root_player)
    opponent_moves = game._actions_for_player(state, opponent)

    root_captures = sum(1 for m in root_moves if m[2])
    opponent_captures = sum(1 for m in opponent_moves if m[2])

    # === DIFESA TATTICA: Calcolo delle pedine "appese" (in pericolo immediato) ===
    # m[1] è (r2, c2), ovvero la casella di destinazione (corrispondente a una nostra pedina catturata)
    opponent_captures_targets = set()
    for m in opponent_moves:
        if m[2]:
            opponent_captures_targets.add(m[1])

    # La hanging_penalty conta quanti dei nostri pezzi l'avversario può catturare immediatamente.
    # Serve come radar a fine ricerca (depth == 0) per evitare mosse apparentemente vantaggiose
    # che però espongono i nostri pezzi a catture gratuite nel turno immediatamente successivo.
    hanging_penalty = len(opponent_captures_targets)

    # Il conteggio pedine domina sempre (x100), per non sacrificarle MAI.
    # Posizione, catture e copertura sono hint secondari, mitigati dalla hanging_penalty.
    return (
        100 * (root_count - opponent_count)
        + 1 * (root_pos - opponent_pos)
        + 3 * (root_captures - opponent_captures)
        - 15 * hanging_penalty   # Penalità calibrata per evitare suicidi posizionali
        + 3 * (root_coverage - opponent_coverage)  # Bonus rete di copertura / cecchini
    )

class TimeoutError(Exception):
    pass


class SearchContext:
    """Tiene traccia del numero di nodi visitati e della deadline.
    Controlla il tempo solo ogni N nodi (check_interval) invece che a ogni nodo,
    riducendo il costo delle system call a time.time()."""

    def __init__(self, deadline, check_interval=32, tt=None, killers=None):
        self.deadline = deadline
        self.check_interval = check_interval
        self.nodes = 0
        self.tt = tt if tt is not None else {}
        self.killer_moves = killers if killers is not None else {}

    def tick(self):
        """Va chiamato a ogni nodo. Controlla il tempo solo ogni check_interval nodi."""
        self.nodes += 1
        if self.nodes % self.check_interval == 0:
            if time.time() >= self.deadline:
                raise TimeoutError()

    def record_killer(self, depth, move):
        """Salva una mossa non catturante che ha causato una potatura (beta-cutoff).
        Tiene traccia al massimo delle ultime 2 mosse killer per ciascun livello di profondità."""
        if move[2]:  # Le catture sono già gestite prioritariamente dall'ordinamento statico
            return
        if depth not in self.killer_moves:
            self.killer_moves[depth] = []
        if move not in self.killer_moves[depth]:
            self.killer_moves[depth].append(move)
            # Manteniamo solo i 2 killer più recenti per questo livello
            if len(self.killer_moves[depth]) > 2:
                self.killer_moves[depth].pop(0)


def sort_moves_by_capture(moves):
    return sorted(moves, key=lambda move: move[2], reverse=True)

def alphabeta(game, state, depth, alpha, beta, maximizing_player, root_player, ctx, current_hash=None):
    # Incrementa il contatore di nodi e controlla il tempo ogni 32 nodi
    ctx.tick()

    if current_hash is None:
        current_hash = compute_initial_hash(game, state, root_player)
        
    # Scommenta questo assert per testare se l'hash incrementale è matematicamente perfetto (disattivato in prod per velocità)
    # assert current_hash == compute_initial_hash(game, state, root_player)

    key = current_hash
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
        return evaluate_state(game, state, root_player, depth), None

    # Se non ci sono mosse, in Zola si e obbligati a PASSARE il turno.
    # Invece di fermarci e valutare subito lo stato (sbagliato), simuliamo
    # il passaggio del turno e continuiamo a calcolare per vedere cosa fara l'avversario.
    if not legal_moves:
        passed_state = game.pass_turn(state)
        passed_hash = current_hash ^ ZOBRIST_TURN
        return alphabeta(
            game, passed_state, depth, alpha, beta,
            not maximizing_player, root_player, ctx, passed_hash
        )

    # === ORDINAMENTO DELLE MOSSE (Move Ordering) ===
    # Un ordinamento efficace accelera drammaticamente la potatura alpha-beta.
    # Raccogliamo i killer salvati a questa specifica profondità per questa iterazione.
    killers = ctx.killer_moves.get(depth, [])

    def move_score(m):
        # 1. Priorità assoluta alla mossa consigliata dalla Transposition Table (TT)
        if m == tt_best_move:
            return 10000
        # 2. Priorità alta alle mosse di cattura (migliorano subito il materiale)
        if m[2]:  
            return 1000
        # 3. Priorità media alle mosse killer (mosse tranquille che hanno causato potature altrove)
        if m in killers:
            return 500 + killers.index(m)
        # 4. Mosse ordinarie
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
                break  # Potatura alpha-beta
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
    root_hash = compute_initial_hash(game, state, state.to_move)
    for depth in range(1, 100):  # Iterative deepening: esplora livelli crescenti
        # IMPORTANTISSIMO: Resettiamo i killer ad ogni incremento di profondità del ciclo principale.
        # Poiché 'depth' nell'albero indica la profondità rimanente (es. rami mancanti alle foglie),
        # lo stesso numero di depth rappresenta posizioni scacchiere diverse a seconda della profondità massima.
        # Resettando i killer evitiamo il bug dello "shift delle profondità" mantenendo i dati coerenti.
        killers = {}  
        ctx = SearchContext(deadline, check_interval=32, tt=tt, killers=killers)
        try:
            val, move = alphabeta(
                game, state, depth,
                -math.inf, math.inf,
                True, state.to_move, ctx, root_hash
            )

            # Il livello e stato completato interamente: aggiorna la mossa migliore
            best_move = move
            print(f"Livello {depth} completato ({ctx.nodes} nodi) - Val: {val}")

            # Se abbiamo gia trovato una vittoria sicura, inutile andare oltre
            if move is not None and val >= 10_000:
                break

        except TimeoutError:
            print(f"Timeout a livello {depth} dopo {ctx.nodes} nodi, uso livello {depth - 1}")
            break
    return best_move


    
