import pygame
import sys
import time
import array 
from settings import *
from agent import Agent
from ghost import Ghost 

class Game:
    def __init__(self):
        # --- SES AYARLARI ---
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        pygame.mixer.set_num_channels(8) 

        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Pac-Man: Human vs AI")
        self.font = pygame.font.SysFont("Arial", 20, bold=True) 
        self.large_font = pygame.font.SysFont("Arial", 50, bold=True) 
        self.clock = pygame.time.Clock()
        
        # Sesleri Oluştur
        self.sounds = {}
        self.generate_sounds()
        
        # Oyun Durumu
        self.running = True
        self.state = "MENU"
        self.game_won = False 
        
        # --- CAN SİSTEMİ ---
        self.lives = 3 
        
        # İnsan oyuncu için hareket yönü
        self.human_next_direction = STOP 
        self.human_current_direction = STOP

        self.wall_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.wall_surface.fill(BLACK) 
        self.pre_draw_walls()
        
        # İlk reset (Menu için)
        self.reset_game(full_reset=True)

    def generate_sounds(self):
        def make_sound(freq, duration, vol=0.1):
            sample_rate = 44100
            n_samples = int(sample_rate * duration)
            buffer = array.array('h')
            for i in range(n_samples):
                t = float(i) / sample_rate
                val = 1 if int(t * freq * 2) % 2 else -1
                buffer.append(int(val * 32767 * vol))
            return pygame.mixer.Sound(buffer=buffer)

        self.sounds['chomp'] = make_sound(150, 0.05, 0.1)      
        self.sounds['power'] = make_sound(300, 0.1, 0.1)       
        self.sounds['eat_ghost'] = make_sound(600, 0.1, 0.2)   
        self.sounds['death'] = make_sound(100, 0.5, 0.2)       
        self.sounds['win'] = make_sound(400, 0.5, 0.2)         

    def play_sound(self, name):
        if name in self.sounds:
            self.sounds[name].play()

    def reset_game(self, full_reset=True):
        """
        full_reset=True -> Oyun tamamen sıfırlanır (Skor, Can, Harita).
        full_reset=False -> Sadece karakterler başlangıca döner (Can kaybedince).
        """
        if full_reset:
            self.grid = [row[:] for row in LAYOUT] 
            self.score = 0
            self.start_time = pygame.time.get_ticks()
            self.elapsed_time = 0
            self.lives = 3 
            self.game_won = False
        
        self.rows = len(self.grid)
        self.cols = len(self.grid[0])
        self.last_ai_move_time = 0
        
        self.human_next_direction = STOP
        self.human_current_direction = STOP
        
        is_human_mode = True 
        if hasattr(self, 'player'):
            is_human_mode = self.player.is_human
            
        self.player = Agent(self, is_human=is_human_mode)
        
        # Hayaletler
        self.ghosts = []
        ghost_idx = 0
        found_ghosts = 0
        
        for r, row in enumerate(self.grid):
            for c, val in enumerate(row):
                if val == GHOST_START_ID:
                    color = GHOST_COLORS[ghost_idx % len(GHOST_COLORS)]
                    delay = 5000 + (found_ghosts * 8000)
                    self.ghosts.append(Ghost(self, (c, r), color, release_delay=delay))
                    ghost_idx += 1
                    found_ghosts += 1

    def pre_draw_walls(self):
        for row in range(len(LAYOUT)):
            for col in range(len(LAYOUT[0])):
                cell_value = LAYOUT[row][col]
                x = col * GRID_SIZE
                y = row * GRID_SIZE

                if cell_value == WALL_ID:
                    gap = 2
                    pygame.draw.rect(self.wall_surface, WALL_COLOR, 
                                     (x + gap, y + gap, GRID_SIZE - gap*2, GRID_SIZE - gap*2), 
                                     border_radius=8)
                    pygame.draw.rect(self.wall_surface, WALL_BORDER_COLOR, 
                                     (x + gap, y + gap, GRID_SIZE - gap*2, GRID_SIZE - gap*2), 
                                     2, border_radius=8)

    def draw_text(self, text, size, color, x, y, font_obj=None, align="center"):
        if font_obj:
            font = font_obj
        else:
            font = pygame.font.SysFont("Arial", size, bold=True)
            
        surface = font.render(text, True, color)
        rect = surface.get_rect()
        
        if align == "center":
            rect.center = (x, y)
        elif align == "topleft":
            rect.topleft = (x, y)
        elif align == "topright":
            rect.topright = (x, y)
            
        self.screen.blit(surface, rect)

    def update(self):
        current_time = pygame.time.get_ticks()
        
        if self.state == "PLAYING":
            if self.start_time > 0:
                self.elapsed_time = (current_time - self.start_time) / 1000 

            # --- PACMAN HAREKETİ ---
            if current_time - self.last_ai_move_time > PACMAN_SPEED:
                move = STOP
                
                if not self.player.is_human:
                    move = self.player.get_ai_move()
                else:
                    nx, ny = self.player.grid_x + self.human_next_direction[0], self.player.grid_y + self.human_next_direction[1]
                    if 0 <= nx < self.cols and 0 <= ny < self.rows and self.grid[ny][nx] != WALL_ID:
                        self.human_current_direction = self.human_next_direction
                        move = self.human_current_direction
                    else:
                        cx, cy = self.player.grid_x + self.human_current_direction[0], self.player.grid_y + self.human_current_direction[1]
                        if 0 <= cx < self.cols and 0 <= cy < self.rows and self.grid[cy][cx] != WALL_ID:
                            move = self.human_current_direction
                        else:
                            move = STOP 

                if move != STOP:
                    self.player.move(move)
                    
                self.last_ai_move_time = current_time 

            # Hayaletler
            for ghost in self.ghosts:
                ghost.update_frightened_state()
                if current_time - ghost.move_timer > ghost.move_interval:
                    if ghost.frightened:
                        ghost.move(target_x=None, target_y=None)
                    else:
                        ghost.move(target_x=self.player.grid_x, target_y=self.player.grid_y)
                    ghost.move_timer = current_time

            # --- ÇARPIŞMA ---
            for ghost in self.ghosts:
                if ghost.grid_x == self.player.grid_x and ghost.grid_y == self.player.grid_y:
                    if ghost.frightened:
                        self.score += SCORE_GHOST
                        self.play_sound('eat_ghost') 
                        ghost.reset() 
                    else:
                        if ghost.state == "ACTIVE":
                            self.play_sound('death') 
                            self.lives -= 1 
                            
                            if self.lives > 0:
                                self.reset_game(full_reset=False) 
                            else:
                                self.game_won = False
                                self.state = "GAME_OVER"

            food_left = 0
            for row in self.grid:
                food_left += row.count(FOOD_ID)
                food_left += row.count(POWER_PELLET_ID)

            if food_left == 0:
                self.play_sound('win') 
                self.game_won = True
                self.state = "GAME_OVER"

    def draw_world(self):
        self.screen.blit(self.wall_surface, (0, 0))
        
        for row in range(self.rows):
            for col in range(self.cols):
                cell_value = self.grid[row][col]
                x = col * GRID_SIZE
                y = row * GRID_SIZE
                
                if cell_value == FOOD_ID:
                    pygame.draw.circle(self.screen, FOOD_COLOR, (x + GRID_SIZE//2, y + GRID_SIZE//2), 3)
                elif cell_value == POWER_PELLET_ID:
                    if int(time.time() * 5) % 2 == 0:
                        pygame.draw.circle(self.screen, (255, 255, 150), (x + GRID_SIZE//2, y + GRID_SIZE//2), 9)
                    else:
                        pygame.draw.circle(self.screen, (200, 200, 50), (x + GRID_SIZE//2, y + GRID_SIZE//2), 7)

        self.player.draw(self.screen)
        for ghost in self.ghosts:
            ghost.draw(self.screen)
        
        
        self.draw_text(f"SKOR: {self.score}", 20, WHITE, 10, 5, align="topleft")
        self.draw_text(f"SÜRE: {self.elapsed_time:.1f}", 20, WHITE, SCREEN_WIDTH - 10, 5, align="topright")

        self.draw_text("CAN :   ", 18, (255, 255, 0), 10, SCREEN_HEIGHT - 25, align="topleft")
        for i in range(self.lives):
            pygame.draw.circle(self.screen, PACMAN_COLOR, (60 + (i * 25), SCREEN_HEIGHT - 15), 8)

    def run(self):
        while self.running:
            self.clock.tick(FPS)
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                
                if event.type == pygame.KEYDOWN:
                    # ----- MENÜ -----
                    if self.state == "MENU":
                        if event.key == pygame.K_1:
                            self.player.is_human = True 
                            self.play_sound('power') 
                            self.reset_game(full_reset=True)
                            self.state = "PLAYING"
                            
                        elif event.key == pygame.K_2:
                            self.player.is_human = False 
                            self.play_sound('power') 
                            self.reset_game(full_reset=True)
                            self.state = "PLAYING"
                    
                    # ----- OYUN İÇİ -----
                    elif self.state == "PLAYING" and self.player.is_human:
                        if event.key == pygame.K_UP: self.human_next_direction = UP
                        elif event.key == pygame.K_DOWN: self.human_next_direction = DOWN
                        elif event.key == pygame.K_LEFT: self.human_next_direction = LEFT
                        elif event.key == pygame.K_RIGHT: self.human_next_direction = RIGHT
                    
                    # ----- GAME OVER -----
                    elif self.state == "GAME_OVER":
                        if event.key == pygame.K_r: 
                            self.reset_game(full_reset=True)
                            self.state = "PLAYING"
                        elif event.key == pygame.K_m:
                            self.state = "MENU"

            # ----- MENÜ ÇİZİMİ -----
            if self.state == "MENU":
                self.screen.fill(BLACK)
                self.draw_text("PAC-MAN: HUMAN vs AI", 40, PACMAN_COLOR, SCREEN_WIDTH//2, 160, align="center")

                self.draw_text("1. İnsan Oyuncu", 30, WHITE, SCREEN_WIDTH//2, 250, align="center")
                self.draw_text("2. Bilgisayar (Utility Agent)", 30, WHITE, SCREEN_WIDTH//2, 300, align="center")

                # --- KONTROL REHBERİ ---
                self.draw_text("KONTROL REHBERİ", 26, (200, 200, 200), SCREEN_WIDTH//2, 380)
                self.draw_text("→ Yön Tuşları ile Pac-Man kontrol edilir", 20, (180, 180, 180), SCREEN_WIDTH//2, 420)
                self.draw_text("→ Oyun Bittiğinde:  R = Tekrar Oyna | M = Menü", 20, (180, 180, 180), SCREEN_WIDTH//2, 455)

                pygame.display.flip()
            
            # ----- OYUN EKRANI -----
            elif self.state == "PLAYING":
                self.update()
                self.draw_world()
                pygame.display.flip()

            # ----- GAME OVER -----
            elif self.state == "GAME_OVER":
                self.screen.fill(BLACK)
                if self.game_won:
                    self.draw_text("TEBRİKLER!", 60, (0, 255, 0), SCREEN_WIDTH//2, 200)
                    self.draw_text("TÜM YEMLERİ YEDİN", 30, WHITE, SCREEN_WIDTH//2, 270)
                else:
                    self.draw_text("YAKALANDIN!", 60, (255, 0, 0), SCREEN_WIDTH//2, 200)
                    self.draw_text("HAYALETLERE YEM OLDUN", 30, WHITE, SCREEN_WIDTH//2, 270)
                
                self.draw_text(f"Final Skor: {self.score}", 40, (255, 255, 0), SCREEN_WIDTH//2, 350)
                self.draw_text(f"Süre: {self.elapsed_time:.1f} sn", 30, WHITE, SCREEN_WIDTH//2, 400)
                
                self.draw_text("'R' - Tekrar Oyna", 25, (200, 200, 200), SCREEN_WIDTH//2, 500)
                self.draw_text("'M' - Ana Menü", 25, (200, 200, 200), SCREEN_WIDTH//2, 540)
                
                pygame.display.flip()
            
        pygame.quit()
        sys.exit()

if __name__ == '__main__':
    game = Game()
    game.run()
