# Zola Game AI

Questo repository contiene l'implementazione del gioco Zola e diversi agenti di intelligenza artificiale.

## File Principale
Il nostro file principale è `finalPlayer.py`.

## Come Avviare
### Partita con Interfaccia Grafica (UI)
Per avviare una partita con la UI, esegui il file `ZolaGameS.py`:
```bash
python ZolaGameS.py
```

### Benchmark
Per eseguire i benchmark tra le AI, usa il file `benchmark.py`:
```bash
python benchmark.py
```

## Struttura del Repository
- `finalPlayer.py`: L'agente IA principale basato su Alpha-Beta Pruning.
- `ZolaGameS.py`: Logica del gioco e interfaccia grafica.
- `benchmark.py`: Script per i test prestazionali e il confronto tra agenti.
- `Avversario.py`: Contiene l'agente utilizzato come avversario nei benchmark e nella UI. È possibile che contenga lo stesso codice dell'algoritmo principale o una versione differente; può essere modificato per testare diverse strategie contro `finalPlayer`.
- `Zola.pdf`: Regolamento ufficiale del gioco Zola.

## Note
Tutte le strategie possono essere modificate e testate tramite gli script di benchmark per valutare l'efficacia delle diverse euristiche.
