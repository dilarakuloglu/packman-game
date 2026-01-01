import pygame
import random
from settings import *

class Ghost:
    def __init__(self, game, start_pos, color, release_delay=0):
        self.game = game
        self.grid_x, self.grid_y = start_pos
        self.start_x, self.start_y = start_pos
        self.color = color
        
        # --- HAYALET EVİ MANTIĞI ---
        self.release_delay = release_delay  # bütün hayaletler aynı anda çıkmıyor.
        self.spawn_time = pygame.time.get_ticks() 
        self.state = "WAITING" 
        
        self.direction = UP 
        self.frightened = False
        self.frightened_timer = 0
        
        self.move_timer = 0
        self.move_interval = GHOST_SPEED

        # --- GELİŞMİŞ KİŞİLİK AYARLARI ---
        if color == (255, 0, 0): # Kırmızı : İnatçı Takipçi
            self.personality = "chaser"
            self.intelligence = 0.95
        elif color == (255, 184, 255): # Pembe : Pusu Kurucu pacmanin önüne kırmaya çalışır.
            self.personality = "ambusher"
            self.intelligence = 0.90
        elif color == (0, 255, 255): # Mavi : Stochastic Process
            self.personality = "random"
            self.intelligence = 0.40 
        else: # Turuncu : Dengesiz , Pac-Man'e çok yaklaşınca (8 birim) korkar ve vazgeçip rastgele gezmeye başlar.
            self.personality = "fickle" 
            self.intelligence = 0.60

    def draw(self, screen):
        pixel_x = (self.grid_x * GRID_SIZE) + (GRID_SIZE // 2)
        pixel_y = (self.grid_y * GRID_SIZE) + (GRID_SIZE // 2)
        
        draw_color = (0, 0, 255) if self.frightened else self.color
        
        # Kafa
        head_radius = GRID_SIZE // 2 - 2
        center_y = pixel_y - 2 
        pygame.draw.circle(screen, draw_color, (pixel_x, center_y), head_radius)
        
        # Gövde
        rect_top = center_y
        rect_height = 8 
        rect_left = pixel_x - head_radius
        pygame.draw.rect(screen, draw_color, (rect_left, rect_top, head_radius * 2, rect_height))
        
        # Ayaklar
        foot_radius = head_radius // 3
        foot_y = center_y + rect_height
        pygame.draw.circle(screen, draw_color, (rect_left + foot_radius, foot_y), foot_radius)
        pygame.draw.circle(screen, draw_color, (rect_left + 3 * foot_radius, foot_y), foot_radius)
        pygame.draw.circle(screen, draw_color, (rect_left + 5 * foot_radius, foot_y), foot_radius)

        # Gözler
        eye_radius = 4
        pupil_radius = 2
        eye_offset_x = 4 
        eye_y = center_y - 2 

        pygame.draw.circle(screen, (255, 255, 255), (pixel_x - eye_offset_x, eye_y), eye_radius)
        pygame.draw.circle(screen, (255, 255, 255), (pixel_x + eye_offset_x, eye_y), eye_radius)

        pupil_dx = self.direction[0] * 2
        pupil_dy = self.direction[1] * 2
        
        pygame.draw.circle(screen, (0, 0, 50), (pixel_x - eye_offset_x + pupil_dx, eye_y + pupil_dy), pupil_radius)
        pygame.draw.circle(screen, (0, 0, 50), (pixel_x + eye_offset_x + pupil_dx, eye_y + pupil_dy), pupil_radius)

    def get_target(self, player_x, player_y, player_dir):
        """Her hayalet için farklı bir hedef belirler."""
        if player_x is None or player_y is None:
            return None

        if self.personality == "chaser":
            return (player_x, player_y) 
            
        elif self.personality == "ambusher":
            # Pac-Man'in 4 kare ilerisine git -pusu kuran hayalet
            return (player_x + player_dir[0]*4, player_y + player_dir[1]*4)
            
        elif self.personality == "fickle":
            # Uzaktaysa takip et, ama 8 kareden fazla yaklaşırsa unut
            dist = abs(self.grid_x - player_x) + abs(self.grid_y - player_y)
            if dist < 8:
                return None # Hedefi unut rastgele gez
            else:
                return (player_x, player_y) # Uzaksa takip et
        
        else: # random 
            return None # Hep rastgele takıl

    def move(self, target_x=None, target_y=None):
        current_time = pygame.time.get_ticks()

        #tüm hayaletler aynı anda aktif olamasın diye -kademeli doğuş
        if self.state == "WAITING":
            if current_time - self.spawn_time > self.release_delay:
                self.state = "EXITING"
            return 
        if self.state == "EXITING":
            # Önce YUKARI gitmeyi dene
            nx = self.grid_x
            ny = self.grid_y - 1 
            
            # Eğer yukarısı müsaitse (Duvar değilse) çık
            if self.game.grid[ny][nx] != WALL_ID:
                self.grid_y = ny
                self.direction = UP
                # Kapıdan çıkınca aktif ol
                if self.game.grid[ny][nx] in [EMPTY_ID, FOOD_ID, 0]: 
                    self.state = "ACTIVE"
            else:
                # Eğer çıkış tıkalıysa (duvar varsa), sağa/sola kayarak kapıyı ara
                side_moves = [LEFT, RIGHT]
                random.shuffle(side_moves)
                for side in side_moves:
                    sx = self.grid_x + side[0]
                    sy = self.grid_y 
                    if self.game.grid[sy][sx] != WALL_ID:
                        self.grid_x = sx
                        self.direction = side
                        break 
            return

        # aktif hayalet hareketi -STOKASTİK tol bulam
        
        opposites = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT}
        possible_moves = []
        
        for d in [UP, DOWN, LEFT, RIGHT]:
            nx = (self.grid_x + d[0]) % self.game.cols 
            ny = (self.grid_y + d[1]) % self.game.rows
            
            if self.game.grid[ny][nx] != WALL_ID:
                if d != opposites.get(self.direction, STOP):
                    possible_moves.append(d)
        
        if not possible_moves:
            nx = (self.grid_x + opposites[self.direction][0]) % self.game.cols
            ny = (self.grid_y + opposites[self.direction][1]) % self.game.rows
            if self.game.grid[ny][nx] != WALL_ID:
                possible_moves.append(opposites[self.direction])

        if not possible_moves: return 

        # HEDEF SEÇİMİ
        player_dir = self.game.player.last_move if hasattr(self.game.player, 'last_move') else (0,0)
        final_target = self.get_target(target_x, target_y, player_dir)
        
        best_move = possible_moves[0]

        # Eğer korkmuşsa veya hedefi yoksa  rastgele hareket et
        if self.frightened or final_target is None:
            best_move = random.choice(possible_moves)
        else:
            # Zeka testi
            if random.random() < self.intelligence:
                min_dist = float('inf')
                tx, ty = final_target
                
                for move in possible_moves:
                    nx = self.grid_x + move[0]
                    ny = self.grid_y + move[1]
                    dist = abs(nx - tx) + abs(ny - ty)
                    
                    if dist < min_dist:
                        min_dist = dist
                        best_move = move
            else:
                best_move = random.choice(possible_moves)

        self.direction = best_move
        self.grid_x = (self.grid_x + self.direction[0]) % self.game.cols
        self.grid_y = (self.grid_y + self.direction[1]) % self.game.rows

    def start_frightened(self):
        if self.state == "ACTIVE":
            self.frightened = True
            self.frightened_timer = pygame.time.get_ticks()
            self.game.play_sound('power') 

    def update_frightened_state(self):
        if self.frightened and (pygame.time.get_ticks() - self.frightened_timer > 10000):
            self.frightened = False

    def reset(self):
        self.grid_x = self.start_x
        self.grid_y = self.start_y
        self.frightened = False
        self.direction = UP
        
        # Eve dön ve bekle
        self.state = "WAITING" 
        self.spawn_time = pygame.time.get_ticks() 
        self.release_delay = 500