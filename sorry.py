import random
from enum import Enum
from dataclasses import dataclass
from typing import List, Optional, Tuple
from collections import defaultdict


class CardType(Enum):
    ONE = 1
    TWO = 2
    THREE = 3
    FOUR = 4
    FIVE = 5
    SEVEN = 7
    EIGHT = 8
    TEN = 10
    ELEVEN = 11
    TWELVE = 12
    SORRY = 'SORRY'


@dataclass
class Pawn:
    player_id: int
    pawn_id: int
    position: int  # -1 = start, 0-59 = board, 60-64 = safety zone, 65 = home
    
    def is_in_start(self) -> bool:
        return self.position == -1
    
    def is_in_safety(self) -> bool:
        return 60 <= self.position < 65
    
    def is_home(self) -> bool:
        return self.position == 65


class SorryGame:
    BOARD_SIZE = 60
    PAWNS_PER_PLAYER = 4
    SAFETY_ZONE_START = 60
    HOME = 65
    
    def __init__(self, num_players: int = 4):
        self.num_players = num_players
        self.pawns = []
        self.current_player = 0
        self.turn_count = 0
        
        # Initialize pawns for each player
        for player_id in range(num_players):
            for pawn_id in range(self.PAWNS_PER_PLAYER):
                self.pawns.append(Pawn(player_id, pawn_id, -1))
        
        self.deck = self._create_deck()
        random.shuffle(self.deck)
    
    def _create_deck(self) -> List[CardType]:
        """Create a standard Sorry deck"""
        deck = []
        deck.extend([CardType.ONE] * 5)
        for card in [CardType.TWO, CardType.THREE, CardType.FOUR, CardType.FIVE,
                     CardType.SEVEN, CardType.EIGHT, CardType.TEN, 
                     CardType.ELEVEN, CardType.TWELVE, CardType.SORRY]:
            deck.extend([card] * 4)
        return deck
    
    def draw_card(self) -> CardType:
        """Draw a card from the deck, reshuffle if empty"""
        if not self.deck:
            self.deck = self._create_deck()
            random.shuffle(self.deck)
        return self.deck.pop()
    
    def get_legal_moves(self, player_id: int, card: CardType) -> List[Tuple[int, int]]:
        """Get legal moves for a player given a card. Returns list of (pawn_id, new_position)"""
        moves = []
        player_pawns = [p for p in self.pawns if p.player_id == player_id]
        
        for pawn in player_pawns:
            if card in [CardType.ONE, CardType.TWO] and pawn.is_in_start():
                moves.append((pawn.pawn_id, 0))  # Move out of start
            elif not pawn.is_in_start() and not pawn.is_home():
                if card == CardType.SORRY:
                    # Can bump opponent back to start
                    for opp_pawn in self.pawns:
                        if opp_pawn.player_id != player_id and not opp_pawn.is_in_start():
                            moves.append((pawn.pawn_id, opp_pawn.position))
                else:
                    # Normal move forward
                    distance = card.value if isinstance(card.value, int) else 1
                    new_pos = pawn.position + distance
                    if new_pos <= self.HOME:
                        moves.append((pawn.pawn_id, new_pos))
        
        return moves if moves else [(None, None)]  # Pass if no moves
    
    def apply_move(self, player_id: int, pawn_id: Optional[int], new_position: Optional[int]):
        """Apply a move to the game state"""
        if pawn_id is None:
            return  # Pass turn
        
        # Find the pawn to move
        pawn = next(p for p in self.pawns if p.player_id == player_id and p.pawn_id == pawn_id)
        
        # Check if bumping an opponent
        for other_pawn in self.pawns:
            if (other_pawn.player_id != player_id and 
                other_pawn.position == new_position and 
                not other_pawn.is_in_safety()):
                other_pawn.position = -1  # Send back to start
        
        pawn.position = new_position
    
    def is_game_over(self) -> bool:
        """Check if any player has won"""
        for player_id in range(self.num_players):
            player_pawns = [p for p in self.pawns if p.player_id == player_id]
            if all(p.is_home() for p in player_pawns):
                return True
        return False
    
    def get_winner(self) -> Optional[int]:
        """Get the winning player, or None if no winner yet"""
        for player_id in range(self.num_players):
            player_pawns = [p for p in self.pawns if p.player_id == player_id]
            if all(p.is_home() for p in player_pawns):
                return player_id
        return None
    
    def get_game_state(self):
        """Return a snapshot of the current game state"""
        return {
            'pawns': [(p.player_id, p.pawn_id, p.position) for p in self.pawns],
            'current_player': self.current_player,
            'turn_count': self.turn_count
        }


class Strategy:
    """Base strategy class"""
    def __init__(self, name: str):
        self.name = name
    
    def choose_move(self, game: SorryGame, player_id: int, 
                   card: CardType, legal_moves: List[Tuple[int, int]]) -> Tuple[int, int]:
        """Choose a move from legal moves. Override in subclasses."""
        return random.choice(legal_moves)


class SpeedStrategy(Strategy):
    """Objective 1: End the game as quickly as possible"""
    def __init__(self):
        super().__init__("Speed")
    
    def choose_move(self, game: SorryGame, player_id: int, 
                   card: CardType, legal_moves: List[Tuple[int, int]]) -> Tuple[int, int]:
        # Prioritize moving pawns closest to home
        player_pawns = [p for p in game.pawns if p.player_id == player_id]
        
        best_move = None
        best_score = -1
        
        for pawn_id, new_pos in legal_moves:
            if pawn_id is None:
                continue
            pawn = next(p for p in player_pawns if p.pawn_id == pawn_id)
            # Score based on how far the pawn progresses
            score = new_pos - pawn.position if new_pos is not None else 0
            if score > best_score:
                best_score = score
                best_move = (pawn_id, new_pos)
        
        return best_move if best_move else legal_moves[0]


class WinningStrategy(Strategy):
    """Objective 2: Win, regardless of time"""
    def __init__(self):
        super().__init__("Winning")
    
    def choose_move(self, game: SorryGame, player_id: int, 
                   card: CardType, legal_moves: List[Tuple[int, int]]) -> Tuple[int, int]:
        # Prioritize bumping opponents and advancing furthest pawn
        player_pawns = [p for p in game.pawns if p.player_id == player_id]
        
        for pawn_id, new_pos in legal_moves:
            if pawn_id is None:
                continue
            # Check if this move bumps an opponent
            for opp_pawn in game.pawns:
                if (opp_pawn.player_id != player_id and 
                    opp_pawn.position == new_pos and 
                    not opp_pawn.is_in_safety()):
                    return (pawn_id, new_pos)  # Prioritize bumping
        
        # Otherwise, move furthest advanced pawn
        best_move = None
        best_position = -2
        
        for pawn_id, new_pos in legal_moves:
            if pawn_id is None:
                continue
            pawn = next(p for p in player_pawns if p.pawn_id == pawn_id)
            if pawn.position > best_position:
                best_position = pawn.position
                best_move = (pawn_id, new_pos)
        
        return best_move if best_move else legal_moves[0]


class RandomStrategy(Strategy):
    """Baseline: Random moves"""
    def __init__(self):
        super().__init__("Random")


def simulate_game(strategies: List[Strategy], max_turns: int = 500000) -> dict:
    """Simulate a single game with given strategies"""
    game = SorryGame(num_players=len(strategies))
    
    while not game.is_game_over() and game.turn_count < max_turns:
        current_player = game.current_player
        card = game.draw_card()
        legal_moves = game.get_legal_moves(current_player, card)
        
        # Get strategy's chosen move
        strategy = strategies[current_player]
        chosen_move = strategy.choose_move(game, current_player, card, legal_moves)
        
        # Apply the move
        game.apply_move(current_player, chosen_move[0], chosen_move[1])
        
        # Next player
        game.current_player = (game.current_player + 1) % game.num_players
        game.turn_count += 1

        # print(game.get_game_state())
    
    return {
        'winner': game.get_winner(),
        'turns': game.turn_count,
        'completed': game.is_game_over()
    }


def run_tournament(strategies: List[Strategy], n_games: int = 100) -> dict:
    """Run a tournament with all combinations of strategies"""
    results = defaultdict(lambda: {'wins': 0, 'total_turns': 0, 'games': 0})
    
    print(f"Running tournament with {n_games} games...")
    
    for game_num in range(n_games):
        # Rotate strategies to test different player positions
        rotated_strategies = strategies[game_num % len(strategies):] + strategies[:game_num % len(strategies)]
        
        result = simulate_game(rotated_strategies)
        
        if result['completed']:
            winner_strategy = rotated_strategies[result['winner']].name
            results[winner_strategy]['wins'] += 1
            results[winner_strategy]['total_turns'] += result['turns']
        
        for strategy in rotated_strategies:
            results[strategy.name]['games'] += 1
        
        if (game_num + 1) % 20 == 0:
            print(f"  Completed {game_num + 1}/{n_games} games...")
    
    return dict(results)


def analyze_performance(results: dict):
    """Analyze and print tournament results"""
    print("\n" + "="*60)
    print("TOURNAMENT RESULTS")
    print("="*60)
    
    for strategy_name, stats in sorted(results.items(), 
                                      key=lambda x: x[1]['wins'], 
                                      reverse=True):
        win_rate = stats['wins'] / stats['games'] * 100 if stats['games'] > 0 else 0
        avg_turns = stats['total_turns'] / stats['wins'] if stats['wins'] > 0 else 0
        
        print(f"\n{strategy_name} Strategy:")
        print(f"  Wins: {stats['wins']}/{stats['games']} ({win_rate:.1f}%)")
        print(f"  Average turns when winning: {avg_turns:.1f}")


if __name__ == "__main__":
    # Define strategies to test
    strategies = [
        SpeedStrategy(),
        WinningStrategy(),
        #RandomStrategy(),
        RandomStrategy()  # 4 players
    ]
    
    # Run tournament
    results = run_tournament(strategies, n_games=100)
    
    # Analyze results
    analyze_performance(results)
    
    print("\n" + "="*60)
    print("Simulation complete!")
    print("="*60)

