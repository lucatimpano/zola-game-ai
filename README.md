# Zola Game AI

Questo repository contiene l'implementazione di diversi agenti di intelligenza artificiale per il gioco Zola.

## Algoritmi inclusi
- **Alpha-Beta Pruning**: Ricerca ottimale con potatura per migliorare le prestazioni.
- **MCTS (Monte Carlo Tree Search)**: Algoritmo probabilistico per la ricerca dell'azione migliore.
- **Random Player**: Un giocatore semplice che effettua mosse casuali per test e benchmark.

## Contenuto del repository
- `ZolaGameS.py`: Definizione principale del gioco e delle sue regole.
- `AlphaBeta.py` & `mcts.py`: Implementazioni degli algoritmi di ricerca.
- `benchmark.py`: Script per confrontare le prestazioni dei diversi giocatori.

## Installazione
Assicurati di avere Python installato. Puoi creare un ambiente virtuale e installare le dipendenze (se presenti):
```bash
python -m venv .venv
source .venv/bin/activate
```

## Utilizzo
Per avviare un benchmark tra i giocatori:
```bash
python benchmark.py
```
