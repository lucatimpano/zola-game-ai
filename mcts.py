import math
import random
import time

from ZolaGameS import ZolaGame

game = ZolaGame(size=8)

def check_winner_state(game, state):
    return game.winner(state)

def available_actions(state):
    return game.actions(state)

def get_current_player(state):
    current_player = state.to_move
    return current_player

# Ogni nodo rappresenta uno stato del gioco nel search tree

class MCTSNode:
    def __init__(self, state, parent=None, action=None, player=None):
        self.state = state      # scacchiera 8x8
        self.parent = parent    # nodo precedente
        self.action = action    # mossa applicata al genitore per arrivare qui
        self.player = player    # chi ha eseguito la mossa
        self.children = []      # nodi figlio
        self.visits = 0         # numero di volte in cui è stato visitato il nodo
        self.wins = 0.0         # punteggio ottenuto dalla simulazione
        self.untried_actions = available_actions(state)

    # definisco delle funzioni helper
    def is_terminal(self):
        return game.is_terminal
    
    # Funzione per verificare se il nodo è completamente espanso
    def is_fully_expanded(self):
        return len(self.untried_actions) == 0
    
    # Funzione per espandere il nodo
    def expand(self):
        action = self.untried_actions.pop()
        new_state = game.result(self.state,action)

        player_to_move = get_current_player(self.state)
        child = MCTSNode(state=new_state, parent=self, action=action, player=player_to_move)
        self.children.append(child)
        return child
    
    def best_child(self, c=1.4):

    

# Qui sta il cuore dell'algoritmo
def playerStrategy(game, state, timeout=3):
    #TODO