"""
benchmark.py  —  Esegui N partite di Zola (AI vs AI) senza GUI.

Uso:
    python3 benchmark.py [N_PARTITE] [TIMEOUT_SECONDI]

Esempi:
    python3 benchmark.py          # 10 partite, 3 secondi ciascuna
    python3 benchmark.py 20       # 20 partite, 3 secondi
    python3 benchmark.py 20 5     # 20 partite, 5 secondi

I risultati vengono salvati in benchmark_results_<timestamp>.txt
"""

import sys
import random
import time

# Importa la logica di gioco (senza tkinter/GUI)
from ZolaGameS import ZolaGame

# Importa i due giocatori
import AlphaBeta        as blue_module   # Il tuo algoritmo  →  Blue
import Avversario as red_module # Avversario depth-2 →  Red


def log(msg, file):
    """Stampa a console e scrive sul file."""
    print(msg)
    file.write(msg + "\n")


def run_one_game(game, red_strategy, blue_strategy, timeout, game_number, file):
    """Esegue una singola partita e restituisce il vincitore ('Red' o 'Blue')."""
    state = game.initial
    move_count = 0

    while not game.is_terminal(state):
        current_player = state.to_move
        legal_moves = game.actions(state)

        # Nessuna mossa disponibile → passa il turno
        if not legal_moves:
            state = game.pass_turn(state)
            continue

        # Chiama la strategia del giocatore corrente
        try:
            if current_player == "Red":
                move = red_strategy(game, state, timeout)
            else:
                move = blue_strategy(game, state, timeout)
        except Exception as e:
            print(f"  [ERRORE] Giocatore {current_player}: {e} — mossa casuale scelta.")
            move = None

        # Fallback: mossa casuale se la strategia restituisce None o mossa invalida
        if move is None or move not in legal_moves:
            move = random.choice(legal_moves)

        state = game.result(state, move)
        move_count += 1

    winner = game.winner(state)
    red_count  = state.count("Red")
    blue_count = state.count("Blue")
    line = (f"  Partita {game_number:>3} — Vincitore: {winner or 'PAREGGIO':5}  "
            f"(Red: {red_count} pedine, Blue: {blue_count} pedine, {move_count} mosse)")
    log(line, file)
    return winner


def main():
    # --- Parametri ---
    n_games = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    timeout  = int(sys.argv[2]) if len(sys.argv) > 2 else 3

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    out_path  = f"benchmark_results_{timestamp}.txt"

    with open(out_path, "w") as f:
        header = [
            "=" * 60,
            f"  BENCHMARK ZOLA  —  {n_games} partite, timeout {timeout}s",
            f"  Red  : playerExampleAlpha2 (depth 2 fisso)",
            f"  Blue : AlphaBeta (iterative deepening)",
            f"  Data : {time.strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60,
        ]
        for line in header:
            log(line, f)

        wins = {"Red": 0, "Blue": 0, None: 0}
        start_total = time.time()

        for i in range(1, n_games + 1):
            # Alterna chi muove per primo per evitare vantaggi sistematici
            first = "Red" if i % 2 == 1 else "Blue"
            game = ZolaGame(size=8, first_player=first)
            winner = run_one_game(
                game, red_module.playerStrategy, blue_module.playerStrategy, timeout, i, f
            )
            wins[winner] = wins.get(winner, 0) + 1

        elapsed = time.time() - start_total

        footer = [
            "",
            "=" * 60,
            "  RISULTATI FINALI",
            "=" * 60,
            f"  Blue (AlphaBeta):          {wins['Blue']:>3} vittorie  "
            f"({wins['Blue']/n_games*100:.1f}%)",
            f"  Red  (Alpha2 depth-2):     {wins['Red']:>3} vittorie  "
            f"({wins['Red']/n_games*100:.1f}%)",
            f"  Pareggi:                   {wins[None]:>3}",
            f"  Tempo totale:              {elapsed:.1f}s  "
            f"(~{elapsed/n_games:.1f}s per partita)",
            "=" * 60,
        ]
        for line in footer:
            log(line, f)

    print(f"\nRisultati salvati in: {out_path}")


if __name__ == "__main__":
    main()
