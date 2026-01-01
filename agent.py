import pygame
import math
import random
from collections import deque
from settings import *

class Agent:
    def __init__(self, game, is_human=True):
        self.game = game
        self.is_human = is_human 
        self.grid_x = 0
        self.grid_y = 0
        
        # --- GÖRSEL ---
        self.mouth_open = 0       
        self.mouth_speed = 10     
        self.mouth_max = 45       
        self.mouth_direction = 1  
        self.rotation = 0         
        
        self.find_start_position()
        
        # AI DEĞİŞKENLERİ
        self.current_target = None 
        self.path_queue = []
        self.panic_mode = False 
        
        # UTILITY HAFIZASI 
        self.last_move = (0, 0)
        self.visit_history = {} 
        self.vision_range = 40 
        
        # Kararlılık için son karar zamanı
        self.last_decision_time = 0

    def find_start_position(self):
        for row_index, row in enumerate(LAYOUT):
            for col_index, cell in enumerate(row):
                if cell == PLAYER_START_ID:
                    self.grid_x = col_index
                    self.grid_y = row_index
                    return

    def draw(self, screen):
        pixel_x = (self.grid_x * GRID_SIZE) + (GRID_SIZE // 2)
        pixel_y = (self.grid_y * GRID_SIZE) + (GRID_SIZE // 2)
        radius = GRID_SIZE // 2 - 2

        self.mouth_open += self.mouth_speed * self.mouth_direction
        if self.mouth_open >= self.mouth_max or self.mouth_open <= 0:
            self.mouth_direction *= -1 

        pygame.draw.circle(screen, PACMAN_COLOR, (pixel_x, pixel_y), radius)
        
        angle = self.rotation 
        start_angle = math.radians(angle + self.mouth_open)
        end_angle = math.radians(angle - self.mouth_open)
        
        mouth_points = [
            (pixel_x, pixel_y),
            (pixel_x + radius * math.cos(start_angle), pixel_y - radius * math.sin(start_angle)),
            (pixel_x + radius * math.cos(end_angle), pixel_y - radius * math.sin(end_angle))
        ]
        pygame.draw.polygon(screen, BLACK, mouth_points) 
        
        eye_angle = math.radians(angle + 70)
        eye_x = pixel_x + (radius * 0.6) * math.cos(eye_angle)
        eye_y = pixel_y - (radius * 0.6) * math.sin(eye_angle)
        pygame.draw.circle(screen, (0, 0, 0), (eye_x, eye_y), 3) 

    def move(self, direction):
        new_x = self.grid_x + direction[0]
        new_y = self.grid_y + direction[1]

        if direction != STOP:
            self.last_move = direction
            if direction == RIGHT: self.rotation = 0
            elif direction == UP: self.rotation = 90
            elif direction == LEFT: self.rotation = 180
            elif direction == DOWN: self.rotation = 270

        if (0 <= new_x < self.game.cols) and (0 <= new_y < self.game.rows):
            if self.game.grid[new_y][new_x] != WALL_ID:
                self.grid_x = new_x
                self.grid_y = new_y
                
                pos = (self.grid_x, self.grid_y)
                self.visit_history[pos] = self.visit_history.get(pos, 0) + 1
                
                self.check_collisions()

    def check_collisions(self):
        current_position = self.game.grid[self.grid_y][self.grid_x]
        
        if current_position == FOOD_ID:
            self.game.score += SCORE_FOOD
            self.game.grid[self.grid_y][self.grid_x] = EMPTY_ID       
            self.game.play_sound('chomp')
            self.visit_history[(self.grid_x, self.grid_y)] = 0
            if self.current_target == (self.grid_x, self.grid_y):
                self.current_target = None  # hedefi kaldır. zombi yürüyüşü engeller.
                self.path_queue = [] # rotayı temziliyoruz ki yeni karar alalım.
        
        elif current_position == POWER_PELLET_ID:
            self.game.score += SCORE_FOOD * 5  
            self.game.grid[self.grid_y][self.grid_x] = EMPTY_ID     
            self.game.play_sound('power')
            self.visit_history[(self.grid_x, self.grid_y)] = 0
            self.current_target = None 
            self.path_queue = []
            for ghost in self.game.ghosts: ## hayaletler korku moduna geçecek
                ghost.start_frightened() #ajan diğer nesnelerin durumunu tetikliyor.

        for ghost in self.game.ghosts:
            if self.grid_x == ghost.grid_x and self.grid_y == ghost.grid_y:
                if ghost.frightened:
                    self.game.score += SCORE_GHOST
                    self.game.play_sound('eat_ghost')
                    ghost.reset() # hayaleti evine gönder.

    # KARAR VERME
    def get_ai_move(self):
        """
        Öncelik Sırası:
        1. Panik  - Sadece normal hayalet çok yakınsa
        2. Saldırı (Mavi Hayalet Varsa Kesinlikle Git)
        3. Fırsatçılık (Dibinde Yem Varsa Al)
        4. Rota Takibi
        5. Yeni Hedef
        """
        
        # 1. PANİK MODU 
        min_ghost_dist = float('inf')
        for ghost in self.game.ghosts:
            if not ghost.frightened: # Sadece korkmamış hayaletlerden kaç
                dist = abs(ghost.grid_x - self.grid_x) + abs(ghost.grid_y - self.grid_y)
                min_ghost_dist = min(min_ghost_dist, dist)

        if min_ghost_dist <= 2: self.panic_mode = True
        elif min_ghost_dist >= 5: self.panic_mode = False
        
        if self.panic_mode:
            self.current_target = None
            self.path_queue = [] 
            return self.get_escape_move()

        # 2. SALDIRI MODU 
        frightened_ghosts = [g for g in self.game.ghosts if g.frightened]
        if frightened_ghosts:
            # en yakın. korkmuş hayalete saldır.
            target_ghost = min(frightened_ghosts, key=lambda g: abs(g.grid_x - self.grid_x) + abs(g.grid_y - self.grid_y))
            target_pos = (target_ghost.grid_x, target_ghost.grid_y)
            
            self.path_queue = [] 
            self.current_target = target_pos
            
            path = self.bfs_find_path(self.grid_x, self.grid_y, target_pos)
            if path: return path[0] 

        # 3. FIRSATÇILIK
        for move in [UP, DOWN, LEFT, RIGHT]:
            nx, ny = self.grid_x + move[0], self.grid_y + move[1]
            if 0 <= nx < self.game.cols and 0 <= ny < self.game.rows:
                if self.game.grid[ny][nx] in [FOOD_ID, POWER_PELLET_ID]:
                    safe = True
                    for ghost in self.game.ghosts:
                        if not ghost.frightened and ghost.grid_x == nx and ghost.grid_y == ny:
                            safe = False
                    if safe:
                        if self.path_queue and self.path_queue[0] == move:
                            return self.path_queue.pop(0)
                        else:
                            self.path_queue = []
                            self.current_target = None
                            return move

        # 4. ROTA TAKİBİ
        if self.path_queue:
            next_move = self.path_queue[0]
            nx, ny = self.grid_x + next_move[0], self.grid_y + next_move[1]
            
            safe_step = True
            for ghost in self.game.ghosts:
                if not ghost.frightened and ghost.grid_x == nx and ghost.grid_y == ny:
                    safe_step = False
            
            if safe_step:
                return self.path_queue.pop(0)
            else:
                self.path_queue = []
                self.current_target = None

        # 5. YENİ HEDEF PLANLA
        return self.get_bfs_move_to_closest_food() # tehdit yok, av yok, dibimde yem yok o zaman araştır.


    # utility- based decision , Heuristic Evaluation Function
    def get_escape_move(self):
        best_move = STOP
        max_utility = -float('inf')
        possible_moves = []
        
        # duvar olmayan yönler
        for move in [UP, DOWN, LEFT, RIGHT]:
            nx, ny = self.grid_x + move[0], self.grid_y + move[1]
            if 0 <= nx < self.game.cols and 0 <= ny < self.game.rows and self.game.grid[ny][nx] != WALL_ID:
                possible_moves.append(move)
        
        if not possible_moves: return STOP

        reverse_move = (-self.last_move[0], -self.last_move[1]) if self.last_move != (0,0) else (0,0)
        # geldiğim yolun tersi -> titremeyi önleyecek
        
        for move in possible_moves:
            nx, ny = self.grid_x + move[0], self.grid_y + move[1]
            utility = 0
            
            for ghost in self.game.ghosts:
                if not ghost.frightened:
                    dist = abs(ghost.grid_x - nx) + abs(ghost.grid_y - ny)
                    if dist <= 1: utility -= 10000 # eğer ghosta 1 adım yakınsam yüksek ceza
                    else: utility += dist * 20 # ne kadar uzaklaşırsam o kadar puan

            exits = 0
            for check_move in [UP, DOWN, LEFT, RIGHT]:
                nnx, nny = nx + check_move[0], ny + check_move[1]
                if 0 <= nnx < self.game.cols and 0 <= nny < self.game.rows:
                    if self.game.grid[nny][nnx] != WALL_ID:
                        exits += 1
            
            if exits <= 1: utility -= 200  # çıkmaz sokağa girmeyi engelleme -hayalet vs için
            
            if move == self.last_move: utility += 50 
            
            if move == reverse_move: utility -= 500

            # Kaçarken yem yeme bonusu -greedy kaçış
            cell_content = self.game.grid[ny][nx]
            if cell_content == FOOD_ID:
                utility += 100 
            elif cell_content == POWER_PELLET_ID:
                utility += 500  # avcı konumuna geçebileceği için yüksek puanlı

            if utility > max_utility: # en yüksek faydayı seç ve ona göre hareket et.
                max_utility = utility
                best_move = move
        
        return best_move
    
    
    # Bana en yakın yemi bul
    def get_bfs_move_to_closest_food(self):
        start = (self.grid_x, self.grid_y)
        queue = deque([(start, [])])
        visited = set([start])

        while queue:
            (cx, cy), path = queue.popleft()

            if self.game.grid[cy][cx] in [FOOD_ID, POWER_PELLET_ID]:
                self.current_target = (cx, cy) # hedefi hafızaya al böylece pacman sürekli bfs çalıştırmıyor
                self.path_queue = path # tüm rotayı hafızaya kaydet
                if path: return path.pop(0)
                return STOP

            for move in [UP, DOWN, LEFT, RIGHT]:
                nx, ny = cx + move[0], cy + move[1]
                if 0 <= nx < self.game.cols and 0 <= ny < self.game.rows:
                    if self.game.grid[ny][nx] != WALL_ID and (nx, ny) not in visited:
                        visited.add((nx, ny))
                        new_path = list(path)
                        new_path.append(move)
                        queue.append(((nx, ny), new_path))
        return STOP
    
    # avcı modunda korkmuş hayaletleri kovalamak için en kısa yolu bulur (target-pos)
    # hedef belli sadece yol lazım.
    def bfs_find_path(self, start_x, start_y, target_pos):
        start = (start_x, start_y)
        queue = deque([(start, [])]) # FIFO Kuyruk: rota geçmişi
        visited = set([start]) #algoritmanın sonsuz döngüye girmesini engeller.
        while queue:
            (cx, cy), path = queue.popleft() # Kuyruğun başındakini al - en eski eleman
            if (cx, cy) == target_pos:
                return path
            # Hedefe ulaştığımız ilk an matematiksel olarak o hedefe giden en kısa yoldur
            for move in [UP, DOWN, LEFT, RIGHT]:
                nx, ny = cx + move[0], cy + move[1]
                if 0 <= nx < self.game.cols and 0 <= ny < self.game.rows:
                    if self.game.grid[ny][nx] != WALL_ID and (nx, ny) not in visited:
                        visited.add((nx, ny)) 
                        new_path = list(path)
                        new_path.append(move)
                        queue.append(((nx, ny), new_path))
                        
                        # O(V + E)
        return []