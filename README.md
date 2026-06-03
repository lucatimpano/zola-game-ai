# Zola Game AI

This repository contains the implementation of the Zola game and various artificial intelligence agents. This is an academic project developed for the **Artificial Intelligence** course, designed for a tournament competition among students.

## Main File
Our main agent is implemented in `finalPlayer.py`.

## How to Run
### Graphical User Interface (GUI)
To start a game with the UI, run `ZolaGameS.py`:
```bash
python ZolaGameS.py
```

### Benchmarks
To run performance tests and compare different agents, use `benchmark.py`:
```bash
python benchmark.py
```

## Repository Structure
- `finalPlayer.py`: The primary AI agent. It uses an **Alpha-Beta Pruning** algorithm enhanced with several advanced techniques:
    - **Iterative Deepening**: Explores increasing depths to manage time constraints effectively.
    - **Transposition Table & Zobrist Hashing**: Stores previously evaluated states to avoid redundant calculations.
    - **Move Ordering**: Prioritizes moves from the transposition table, captures, and "killer moves" (moves that caused pruning in other branches) to accelerate search.
    - **Heuristic Evaluation**: A sophisticated scoring function that considers material advantage, piece positioning (distance from center), available captures, and protection of vulnerable pieces ("hanging" pieces).
- `ZolaGameS.py`: Main game logic and graphical interface.
- `benchmark.py`: Script for performance testing and agent comparison.
- `Avversario.py`: Contains the agent used as an opponent in benchmarks and the UI. It can be configured with the same or different logic to test strategies against `finalPlayer`.
- `Zola.pdf`: Official rules of the Zola game.

## Tournament Context
This project was developed as part of a university course to compete in a Zola tournament. The `finalPlayer.py` agent is optimized for competitive play, balancing search depth and tactical evaluation to defeat other student-developed agents.

## Notes
All strategies can be modified and tested using the benchmark script to evaluate the effectiveness of different heuristics and search parameters.
